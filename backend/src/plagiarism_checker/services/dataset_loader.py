import csv
from plagiarism_checker.core.config import DATASET_PATH
from plagiarism_checker.nlp.preprocessing import preprocess_text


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