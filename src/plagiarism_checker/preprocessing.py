import re
import unicodedata

from underthesea import sent_tokenize, word_tokenize


def normalize_text(text: str) -> str:
    """Chuẩn hóa Unicode và khoảng trắng, giữ nguyên dấu tiếng Việt."""

    if not isinstance(text, str):
        raise TypeError("Văn bản đầu vào phải là chuỗi.")

    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    lines = [
        re.sub(r"[ \t]+", " ", line).strip()
        for line in text.split("\n")
    ]

    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def preprocess_text(text: str) -> dict:
    """Tiền xử lý văn bản để phục vụ các bước so sánh sau này."""

    normalized = normalize_text(text)

    if not normalized:
        return {
            "normalized_text": "",
            "sentences": [],
            "tokens": [],
        }

    sentences = [
        sentence.strip()
        for sentence in sent_tokenize(normalized)
        if sentence.strip()
    ]

    tokenized = word_tokenize(normalized, format="text")
    tokens = tokenized.split() if tokenized else []

    return {
        "normalized_text": normalized,
        "sentences": sentences,
        "tokens": tokens,
    }