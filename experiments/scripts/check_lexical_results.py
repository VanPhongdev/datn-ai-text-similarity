
import csv
from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

from plagiarism_checker.services.dataset_loader import load_dataset
from plagiarism_checker.matching.lexical_matching import TfidfLexicalMatcher


PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "results"
    / "lexical_results.csv"
)


def evaluate_lexical_matching(threshold=0.3):
    dataset = load_dataset()

    # Huấn luyện một vectorizer chung trên toàn bộ văn bản tham chiếu.
    reference_texts = [
        row["reference_text"]
        for row in dataset
    ]

    matcher = TfidfLexicalMatcher()
    matcher.fit(reference_texts)

    y_true = []
    y_pred = []
    results = []

    for index, row in enumerate(dataset):
        input_text = row["input_text"]
        expected_label = int(row["label"])

        # So sánh văn bản đầu vào với toàn bộ kho tham chiếu.
        similarities = matcher.match(input_text)

        # Lấy điểm tương đồng với văn bản tham chiếu tương ứng.
        target_result = next(
            (
                item for item in similarities
                if item["reference_index"] == index
            ),
            None
        )

        score = (
            target_result["similarity_score"]
            if target_result is not None
            else 0.0
        )

        predicted_label = int(score >= threshold)

        y_true.append(expected_label)
        y_pred.append(predicted_label)

        results.append({
            "pair_id": row["pair_id"],
            "category": row["category"],
            "expected_label": expected_label,
            "predicted_label": predicted_label,
            "similarity_score": round(score, 4),
            "similarity_percentage": round(score * 100, 2),
            "correct": expected_label == predicted_label
        })

    accuracy = accuracy_score(y_true, y_pred)
    precision = precision_score(
        y_true, y_pred, zero_division=0
    )
    recall = recall_score(
        y_true, y_pred, zero_division=0
    )
    f1 = f1_score(
        y_true, y_pred, zero_division=0
    )

    matrix = confusion_matrix(
        y_true,
        y_pred,
        labels=[0, 1]
    )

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

    print("\n========== LEXICAL MATCHING EVALUATION ==========")
    print(f"Total samples : {len(dataset)}")
    print(f"Threshold     : {threshold}")

    print("\n--- Evaluation Metrics ---")
    print(f"Accuracy  : {accuracy:.4f}")
    print(f"Precision : {precision:.4f}")
    print(f"Recall    : {recall:.4f}")
    print(f"F1-score  : {f1:.4f}")

    print("\n--- Confusion Matrix ---")
    print(matrix)

    print("\n--- Results by Category ---")

    categories = sorted(
        set(row["category"] for row in results)
    )

    for category in categories:
        group = [
            row for row in results
            if row["category"] == category
        ]

        correct = sum(
            row["correct"] for row in group
        )

        average_score = sum(
            row["similarity_score"] for row in group
        ) / len(group)

        print(
            f"{category:15} | "
            f"Correct: {correct}/{len(group)} | "
            f"Average similarity: {average_score:.4f}"
        )

    print("\nDetailed results saved to:")
    print(OUTPUT_PATH)


if __name__ == "__main__":
    evaluate_lexical_matching(threshold=0.3)
