
from pathlib import Path
import csv

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score
)

from plagiarism_checker.services.dataset_loader import load_dataset
from plagiarism_checker.matching.lexical_matching import TfidfLexicalMatcher


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "results"
    / "threshold_results.csv"
)

THRESHOLDS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50]


def evaluate_thresholds():
    dataset = load_dataset()

    reference_texts = [
        row["reference_text"] for row in dataset
    ]

    matcher = TfidfLexicalMatcher()
    matcher.fit(reference_texts)

    y_true = []
    scores = []

    for index, row in enumerate(dataset):
        similarities = matcher.match(row["input_text"])

        target = next(
            (
                item for item in similarities
                if item["reference_index"] == index
            ),
            None
        )

        score = (
            target["similarity_score"]
            if target is not None
            else 0.0
        )

        y_true.append(int(row["label"]))
        scores.append(score)

    results = []

    for threshold in THRESHOLDS:
        y_pred = [
            int(score >= threshold)
            for score in scores
        ]

        result = {
            "threshold": threshold,
            "accuracy": accuracy_score(y_true, y_pred),
            "precision": precision_score(
                y_true, y_pred, zero_division=0
            ),
            "recall": recall_score(
                y_true, y_pred, zero_division=0
            ),
            "f1_score": f1_score(
                y_true, y_pred, zero_division=0
            )
        }

        results.append(result)

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_PATH.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    print("\n========== THRESHOLD EVALUATION ==========")
    print(
        f"{'Threshold':<12}"
        f"{'Accuracy':<12}"
        f"{'Precision':<12}"
        f"{'Recall':<12}"
        f"{'F1-score':<12}"
    )

    for result in results:
        print(
            f"{result['threshold']:<12.2f}"
            f"{result['accuracy']:<12.4f}"
            f"{result['precision']:<12.4f}"
            f"{result['recall']:<12.4f}"
            f"{result['f1_score']:<12.4f}"
        )

    best_result = max(
        results,
        key=lambda item: item["f1_score"]
    )

    print("\nBest threshold by F1-score:")
    print(best_result)

    print("\nResults saved to:")
    print(OUTPUT_PATH)


if __name__ == "__main__":
    evaluate_thresholds()
