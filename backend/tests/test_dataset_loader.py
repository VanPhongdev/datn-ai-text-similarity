from plagiarism_checker.services.dataset_loader import prepare_dataset


def test_prepare_dataset():
    data = prepare_dataset()

    print("Tổng số bản ghi:", len(data))
    print("\nVăn bản tham chiếu sau tiền xử lý:")
    print(data[0]["reference_processed"])

    print("\nVăn bản đầu vào sau tiền xử lý:")
    print(data[0]["input_processed"])

    assert len(data) == 100
    assert "tokenized_sentences" in data[0]["reference_processed"]
    assert "tokenized_sentences" in data[0]["input_processed"]


if __name__ == "__main__":
    test_prepare_dataset()