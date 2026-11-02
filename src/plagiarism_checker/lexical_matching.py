
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from plagiarism_checker.preprocessing import preprocess_text


def prepare_text_for_matching(text: str) -> str:
    """Tiền xử lý và chuyển văn bản thành chuỗi token phục vụ so khớp."""
    processed = preprocess_text(text)

    tokens = [
        token
        for sentence_tokens in processed["tokenized_sentences"]
        for token in sentence_tokens
    ]

    return " ".join(tokens)


class TfidfLexicalMatcher:
    """
    Bộ so khớp từ vựng sử dụng một TF-IDF vectorizer chung
    cho toàn bộ tập văn bản tham chiếu.
    """

    def __init__(self):
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            token_pattern=r"(?u)\b\w+\b"
        )
        self.reference_matrix = None
        self.valid_indices = []
        self.is_fitted = False

    def fit(self, reference_texts: list[str]):
        """Huấn luyện TF-IDF trên toàn bộ văn bản tham chiếu."""

        if not isinstance(reference_texts, list):
            raise TypeError("reference_texts phải là danh sách")

        if not all(isinstance(text, str) for text in reference_texts):
            raise TypeError("Các văn bản tham chiếu phải là chuỗi")

        processed_references = [
            prepare_text_for_matching(text)
            for text in reference_texts
        ]

        self.valid_indices = [
            index
            for index, text in enumerate(processed_references)
            if text.strip()
        ]

        self.reference_matrix = None

        if self.valid_indices:
            valid_references = [
                processed_references[index]
                for index in self.valid_indices
            ]

            self.reference_matrix = self.vectorizer.fit_transform(
                valid_references
            )

        self.is_fitted = True
        return self

    def match(
        self,
        input_text: str,
        top_k: int | None = None
    ) -> list[dict]:
        """So sánh văn bản đầu vào với toàn bộ văn bản tham chiếu."""

        if not self.is_fitted:
            raise RuntimeError("Cần gọi fit() trước khi sử dụng match()")

        if not isinstance(input_text, str):
            raise TypeError("input_text phải là chuỗi")

        if top_k is not None and (
            not isinstance(top_k, int)
            or isinstance(top_k, bool)
            or top_k < 1
        ):
            raise ValueError("top_k phải là số nguyên lớn hơn hoặc bằng 1")

        if not input_text.strip() or self.reference_matrix is None:
            return []

        processed_input = prepare_text_for_matching(input_text)

        if not processed_input.strip():
            return []

        input_vector = self.vectorizer.transform([processed_input])

        similarities = cosine_similarity(
            input_vector,
            self.reference_matrix
        )[0]

        results = []

        for index, score in zip(self.valid_indices, similarities):
            score = float(score)

            results.append({
                "reference_index": index,
                "similarity_score": score,
                "similarity_percentage": round(score * 100, 2)
            })

        results.sort(
            key=lambda item: item["similarity_score"],
            reverse=True
        )

        if top_k is not None:
            results = results[:top_k]

        return results


def calculate_similarity(
    input_text: str,
    reference_texts: list[str],
    top_k: int | None = None
) -> list[dict]:
    """
    Hàm tiện ích: huấn luyện trên danh sách tham chiếu
    rồi so sánh một văn bản đầu vào.
    """

    matcher = TfidfLexicalMatcher()
    matcher.fit(reference_texts)

    return matcher.match(input_text, top_k=top_k)
