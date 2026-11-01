from plagiarism_checker.preprocessing import preprocess_text


sample = """
Trí tuệ nhân tạo đang phát triển rất nhanh.
Các ứng dụng AI được sử dụng trong nhiều lĩnh vực.
"""

result = preprocess_text(sample)

print("Văn bản gốc:")
print(result["original_text"])

print("\nVăn bản chuẩn hóa:")
print(result["normalized_text"])

print("\nDanh sách câu:")
for sentence in result["sentences"]:
    print("-", sentence)

print("\nKết quả tách từ:")
for tokens in result["tokenized_sentences"]:
    print(tokens)

test_cases = [
    "",
    "   Trí tuệ    nhân tạo   ",
    "AI rất hữu ích! AI đang phát triển?",
    "Ứng dụng trí tuệ nhân tạo trong giáo dục."
]

for i, text in enumerate(test_cases, start=1):
    print(f"\n--- Test {i} ---")
    result = preprocess_text(text)
    print("Normalized:", result["normalized_text"])
    print("Sentences:", result["sentences"])
    print("Tokens:", result["tokenized_sentences"])