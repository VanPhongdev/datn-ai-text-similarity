import re
import unicodedata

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

    from underthesea import sent_tokenize

    return sent_tokenize(text)


def tokenize_words(sentence: str) -> list[str]:
    """Tách câu thành các đơn vị từ tiếng Việt."""
    if not sentence:
        return []

    from underthesea import word_tokenize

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


def split_sentences_with_spans(text: str) -> list[dict]:
    """
    Tiền xử lý văn bản và trả về danh sách câu kèm vị trí ký tự
    (vi_tri_bat_dau, vi_tri_ket_thuc) trên văn bản đã chuẩn hóa.
    """
    return build_sentence_spans(preprocess_text(text))


def build_sentence_spans(processed: dict) -> list[dict]:
    """Build sentence positions from the result of preprocess_text."""
    normalized = processed["normalized_text"]
    sentences = processed["sentences"]
    tokenized_sentences = processed["tokenized_sentences"]

    if not normalized or not sentences:
        return []

    segments = []
    cursor = 0

    for index, (sentence, tokens) in enumerate(zip(sentences, tokenized_sentences)):
        cleaned_sentence = sentence.strip()
        if not cleaned_sentence:
            continue

        start = normalized.find(cleaned_sentence, cursor)
        if start == -1:
            start = min(cursor, max(0, len(normalized) - 1))
            end = min(len(normalized), start + len(cleaned_sentence))
            if end <= start:
                end = min(len(normalized), start + 1)
        else:
            end = start + len(cleaned_sentence)
            cursor = end

        word_count = len(tokens) if tokens else len(cleaned_sentence.split())
        if word_count <= 0:
            word_count = 1

        segments.append({
            "sentence_index": index,
            "text": cleaned_sentence,
            "tokens": tokens,
            "word_count": word_count,
            "vi_tri_bat_dau": start,
            "vi_tri_ket_thuc": end,
        })

    return segments
