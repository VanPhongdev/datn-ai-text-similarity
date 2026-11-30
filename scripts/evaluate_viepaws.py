"""Evaluate the project matchers on the Vietnamese ViePAWS benchmark.

ViePAWS is a paraphrase-identification benchmark, not a plagiarism corpus.
The script uses dev only to select thresholds and reports final metrics on
the untouched test split. Raw benchmark files stay under ignored storage/.
Dataset: https://huggingface.co/datasets/ngwgsang/ViePAWS
"""

import csv
import json
import urllib.request
from pathlib import Path

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from plagiarism_checker.hybrid_matching import combine_similarity_results
from plagiarism_checker.lexical_matching import (
    TfidfLexicalMatcher,
    prepare_text_for_matching,
)
from plagiarism_checker.semantic_matching import SentenceBertMatcher


CACHE_DIR = PROJECT_ROOT / "storage" / "benchmark_cache"
OUTPUT_PATH = PROJECT_ROOT / "data" / "experimental" / "viepaws_results.csv"
DATASET_URLS = {
    "dev": "https://huggingface.co/datasets/ngwgsang/ViePAWS/resolve/main/dev%20.json",
    "test": "https://huggingface.co/datasets/ngwgsang/ViePAWS/resolve/main/test.json",
}
LEXICAL_WEIGHT = 0.5
HYBRID_WEIGHT_CANDIDATES = (0.0, 0.25, 0.5, 0.75, 1.0)


def load_split(split: str) -> list[dict]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"viepaws-{split}.json"
    if not path.exists():
        request = urllib.request.Request(
            DATASET_URLS[split],
            headers={"User-Agent": "AI-text-similarity-thesis-evaluation/1.0"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            path.write_bytes(response.read())

    rows = json.loads(path.read_text(encoding="utf-8"))
    required = {"sentence1", "sentence2", "label"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError(f"Split {split} không đúng cấu trúc ViePAWS.")
    if any(row["label"] not in (0, 1) for row in rows):
        raise ValueError(f"Split {split} có nhãn ngoài 0/1.")
    return rows


def get_pair_scores(rows: list[dict], semantic_matcher: SentenceBertMatcher):
    references = [row["sentence1"] for row in rows]
    queries = [row["sentence2"] for row in rows]
    labels = np.asarray([row["label"] for row in rows], dtype=np.int8)

    lexical_matcher = TfidfLexicalMatcher().fit(references)
    query_texts = [prepare_text_for_matching(text) for text in queries]
    query_matrix = lexical_matcher.vectorizer.transform(query_texts)
    lexical_scores = np.asarray(
        lexical_matcher.reference_matrix.multiply(query_matrix)
        .sum(axis=1)
    ).ravel()

    reference_embeddings = semantic_matcher.encode(references)
    query_embeddings = semantic_matcher.encode(queries)
    semantic_scores = np.sum(
        reference_embeddings * query_embeddings, axis=1
    ).astype(float)

    # Call the same score-combination function used by Streamlit.
    lexical_results = [
        {"reference_index": i, "similarity_score": float(score)}
        for i, score in enumerate(lexical_scores)
    ]
    semantic_results = [
        {"reference_index": i, "similarity_score": float(score)}
        for i, score in enumerate(semantic_scores)
    ]
    hybrid_sorted = combine_similarity_results(
        lexical_results,
        semantic_results,
        lexical_weight=LEXICAL_WEIGHT,
    )
    hybrid_scores = np.empty(len(rows), dtype=float)
    for result in hybrid_sorted:
        hybrid_scores[result["reference_index"]] = result["similarity_score"]

    return labels, {
        "TF-IDF": lexical_scores,
        "Sentence-BERT": semantic_scores,
        "Hybrid": hybrid_scores,
    }


def choose_threshold(labels: np.ndarray, scores: np.ndarray) -> tuple[float, float]:
    low, high = float(scores.min()), float(scores.max())
    thresholds = np.linspace(low - 1e-8, high + 1e-8, 401)
    candidates = [
        (float(f1_score(labels, scores >= threshold, zero_division=0)), float(threshold))
        for threshold in thresholds
    ]
    # On ties, prefer the larger threshold to reduce false positives.
    best_f1, best_threshold = max(candidates, key=lambda item: (item[0], item[1]))
    return best_threshold, best_f1


def calculate_metrics(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    predictions = (scores >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(labels, predictions, labels=[0, 1]).ravel()
    return {
        "threshold": threshold,
        "accuracy": accuracy_score(labels, predictions),
        "precision": precision_score(labels, predictions, zero_division=0),
        "recall": recall_score(labels, predictions, zero_division=0),
        "f1_score": f1_score(labels, predictions, zero_division=0),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def evaluate() -> list[dict]:
    dev_rows = load_split("dev")
    test_rows = load_split("test")
    matcher = SentenceBertMatcher()

    dev_labels, dev_scores = get_pair_scores(dev_rows, matcher)
    test_labels, test_scores = get_pair_scores(test_rows, matcher)

    results = []
    for model_name, test_values in test_scores.items():
        threshold, dev_f1 = choose_threshold(dev_labels, dev_scores[model_name])
        metrics = calculate_metrics(test_labels, test_values, threshold)
        results.append({
            "dataset": "ViePAWS",
            "test_pairs": len(test_rows),
            "model": model_name,
            "lexical_weight": LEXICAL_WEIGHT if model_name == "Hybrid" else "",
            "dev_f1_at_selected_threshold": dev_f1,
            **metrics,
        })

    tuned_candidates = []
    for weight in HYBRID_WEIGHT_CANDIDATES:
        dev_hybrid = (
            weight * dev_scores["TF-IDF"]
            + (1.0 - weight) * np.maximum(dev_scores["Sentence-BERT"], 0.0)
        )
        threshold, dev_f1 = choose_threshold(dev_labels, dev_hybrid)
        tuned_candidates.append((dev_f1, weight, threshold))

    tuned_dev_f1, tuned_weight, tuned_threshold = max(
        tuned_candidates,
        key=lambda item: (item[0], -abs(item[1] - LEXICAL_WEIGHT)),
    )
    test_tuned_hybrid = (
        tuned_weight * test_scores["TF-IDF"]
        + (1.0 - tuned_weight)
        * np.maximum(test_scores["Sentence-BERT"], 0.0)
    )
    results.append({
        "dataset": "ViePAWS",
        "test_pairs": len(test_rows),
        "model": "Hybrid (dev-tuned weight)",
        "lexical_weight": tuned_weight,
        "dev_f1_at_selected_threshold": tuned_dev_f1,
        **calculate_metrics(test_labels, test_tuned_hybrid, tuned_threshold),
    })

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"ViePAWS dev: {len(dev_rows)} pairs; test: {len(test_rows)} pairs")
    print("Thresholds selected on dev; final metrics are from test only.")
    for result in results:
        print(
            f"{result['model']}: threshold={result['threshold']:.4f}, "
            f"accuracy={result['accuracy']:.4f}, "
            f"precision={result['precision']:.4f}, "
            f"recall={result['recall']:.4f}, f1={result['f1_score']:.4f}, "
            f"confusion=[tn={result['tn']}, fp={result['fp']}, "
            f"fn={result['fn']}, tp={result['tp']}]"
        )
    print(f"Saved metrics to {OUTPUT_PATH.relative_to(PROJECT_ROOT)}")
    return results


if __name__ == "__main__":
    evaluate()
