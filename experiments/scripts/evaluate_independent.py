
from pathlib import Path

import csv
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

from plagiarism_checker.services.dataset_loader import load_dataset
from plagiarism_checker.matching.lexical_matching import TfidfLexicalMatcher


THRESHOLDS = [
    0.10, 0.15, 0.20, 0.25, 0.30,
    0.35, 0.40, 0.45, 0.50
]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = (
    PROJECT_ROOT / "experiments" / "results"
    / "independent_test_results.csv"
)


def evaluate():
    dataset = load_dataset()

    indices = list(range(len(dataset)))
    labels = [int(row["label"]) for row in dataset]

    train_indices, test_indices = train_test_split(
        indices,
        test_size=0.2,
        random_state=42,
        stratify=labels,
    )

    # Fit TF-IDF trên tập văn bản tham chiếu.
    reference_texts = [
        row["reference_text"] for row in dataset
    ]

    matcher = TfidfLexicalMatcher()
    matcher.fit(reference_texts)

    # Lấy điểm tương đồng của từng cặp.
    scores = {}

    for index, row in enumerate(dataset):
        results = matcher.match(row["input_text"])

        target = next(
            (
                item for item in results
                if item["reference_index"] == index
            ),
            None,
        )

        scores[index] = (
            target["similarity_score"] if target else 0.0
        )

    # Chọn ngưỡng tốt nhất trên tập hiệu chỉnh.
    y_train = [labels[i] for i in train_indices]
    train_scores = [scores[i] for i in train_indices]

    threshold_results = []

    for threshold in THRESHOLDS:
        predictions = [
            int(score >= threshold)
            for score in train_scores
        ]

        threshold_results.append({
            "threshold": threshold,
            "f1": f1_score(
                y_train, predictions, zero_division=0
            ),
        })

    best = max(
        threshold_results,
        key=lambda item: item["f1"],
    )

    best_threshold = best["threshold"]

    # Đánh giá trên tập kiểm thử độc lập.
    y_test = [labels[i] for i in test_indices]
    test_scores = [scores[i] for i in test_indices]

    y_pred = [
        int(score >= best_threshold)
        for score in test_scores
    ]

    matrix = confusion_matrix(
        y_test, y_pred, labels=[0, 1]
    )

    metrics = {
        "threshold": best_threshold,
        "accuracy": accuracy_score(y_test, y_pred),
        "precision": precision_score(
            y_test, y_pred, zero_division=0
        ),
        "recall": recall_score(
            y_test, y_pred, zero_division=0
        ),
        "f1_score": f1_score(
            y_test, y_pred, zero_division=0
        ),
    }

    OUTPUT_PATH.parent.mkdir(
        parents=True, exist_ok=True
    )

    with OUTPUT_PATH.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=metrics.keys()
        )
        writer.writeheader()
        writer.writerow(metrics)

    print("\n===== INDEPENDENT TEST =====")
    print(f"Training/calibration pairs: {len(train_indices)}")
    print(f"Testing pairs: {len(test_indices)}")
    print(f"Selected threshold: {best_threshold:.2f}")

    for name, value in metrics.items():
        if name != "threshold":
            print(f"{name}: {value:.4f}")

    print("\nConfusion matrix:")
    print(matrix)

    print(f"\nSaved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    evaluate()
