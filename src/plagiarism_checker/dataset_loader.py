import csv
from pathlib import Path
from plagiarism_checker.preprocessing import preprocess_text

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATASET_PATH = (
    PROJECT_ROOT / "data" / "experimental" / "text_pairs.csv"
)


def load_dataset() -> list[dict]:
    with DATASET_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        reader = csv.DictReader(file)
        return list(reader)

def prepare_dataset() -> list[dict]:
    data = load_dataset()
    prepared_data = []

    for row in data:
        reference_processed = preprocess_text(
            row["reference_text"]
        )

        input_processed = preprocess_text(
            row["input_text"]
        )

        prepared_data.append({
            **row,
            "reference_processed": reference_processed,
            "input_processed": input_processed,
        })

    return prepared_data