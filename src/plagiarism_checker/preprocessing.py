import re
import unicodedata

from underthesea import sent_tokenize, word_tokenize


def normalize_text(text: str) -> str:
    """
    Chuẩn hóa Unicode và khoảng trắng.
    Không làm thay đổi dấu câu hoặc nội dung từ ngữ.
    """
    if not isinstance(text, str):
        raise TypeError("Đầu vào phải là chuỗi văn bản")

    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    """Tách văn bản thành các câu."""
    if not text:
        return []

    return sent_tokenize(text)


def tokenize_words(sentence: str) -> list[str]:
    """Tách câu thành các đơn vị từ tiếng Việt."""
    if not sentence:
        return []

    tokenized = word_tokenize(sentence, format="text")
    return tokenized.split()


def preprocess_text(text: str) -> dict:
    """Thực hiện toàn bộ quy trình tiền xử lý."""
    normalized = normalize_text(text)
    sentences = split_sentences(normalized)

    tokenized_sentences = [
        tokenize_words(sentence)
        for sentence in sentences
    ]

    return {
        "original_text": text,
        "normalized_text": normalized,
        "sentences": sentences,
        "tokenized_sentences": tokenized_sentences,
    }