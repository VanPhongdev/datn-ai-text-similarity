import csv
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "data" / "experimental" / "text_pairs.csv"

REQUIRED_COLUMNS = [
    "pair_id",
    "reference_text",
    "input_text",
    "category",
    "label",
    "source",
    "notes",
]

EXPECTED_CATEGORIES = {
    "direct_copy": 25,
    "word_change": 25,
    "paraphrase": 25,
    "unrelated": 25,
}

EXPECTED_LABELS = {
    "direct_copy": "1",
    "word_change": "1",
    "paraphrase": "1",
    "unrelated": "0",
}


def check_dataset():
    # Đọc dữ liệu
    with CSV_PATH.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != REQUIRED_COLUMNS:
            raise ValueError("Tên hoặc thứ tự các cột không đúng!")

        rows = list(reader)

    errors = []

    # Kiểm tra tổng số cặp
    if len(rows) != 100:
        errors.append(
            f"Số lượng dữ liệu phải là 100, hiện tại là {len(rows)}"
        )

    # Kiểm tra ID trùng lặp
    pair_ids = [row["pair_id"] for row in rows]

    if len(pair_ids) != len(set(pair_ids)):
        errors.append("Có pair_id bị trùng!")

    # Đếm số lượng từng nhóm
    category_counts = Counter(
        row["category"] for row in rows
    )

    # Kiểm tra từng nhóm dữ liệu
    for category, expected_count in EXPECTED_CATEGORIES.items():
        actual_count = category_counts[category]

        if actual_count != expected_count:
            errors.append(
                f"Nhóm {category}: cần {expected_count}, "
                f"hiện có {actual_count}"
            )

    # Kiểm tra từng bản ghi
    for row in rows:
        pair_id = row["pair_id"]

        # Kiểm tra trường bắt buộc
        for column in REQUIRED_COLUMNS:
            if not row[column].strip():
                errors.append(
                    f"{pair_id}: Trường {column} đang bị trống"
                )

        category = row["category"]
        label = row["label"]

        # Kiểm tra nhóm dữ liệu
        if category not in EXPECTED_LABELS:
            errors.append(
                f"{pair_id}: Nhóm dữ liệu không hợp lệ: {category}"
            )
            continue

        # Kiểm tra nhãn
        if label != EXPECTED_LABELS[category]:
            errors.append(
                f"{pair_id}: Nhãn không đúng với nhóm {category}"
            )

        # Kiểm tra sao chép trực tiếp
        if category == "direct_copy":
            if row["reference_text"] != row["input_text"]:
                errors.append(
                    f"{pair_id}: Hai văn bản không giống hệt nhau"
                )

    # In kết quả
    print(f"Tổng số cặp dữ liệu: {len(rows)}")
    print("\nThống kê theo nhóm:")

    for category in EXPECTED_CATEGORIES:
        print(f"- {category}: {category_counts[category]}")

    if errors:
        print(f"\nPhát hiện {len(errors)} lỗi:")

        for error in errors:
            print("-", error)

        raise SystemExit(1)

    print("\nKiểm tra dữ liệu thành công!")


if __name__ == "__main__":
    check_dataset()