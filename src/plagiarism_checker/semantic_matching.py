
from functools import lru_cache
from threading import Lock

import numpy as np

from plagiarism_checker.preprocessing import normalize_text


# ==============================
# CẤU HÌNH MÔ HÌNH
# ==============================

MODEL_NAME = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)
MODEL_REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"

EMBEDDING_DIMENSION = 384
_model_load_lock = Lock()


class SemanticModelLoadError(RuntimeError):
    """Readable error raised when the pinned Sentence-BERT cannot be loaded."""


def _get_sentence_transformer_class():
    """Import SentenceTransformer lazily so missing packages are reported cleanly."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer


# ==============================
# KHỞI TẠO SENTENCE-BERT
# ==============================

@lru_cache(maxsize=1)
def load_semantic_model():
    """
    Tải mô hình Sentence-BERT một lần.
    """

    try:
        sentence_transformer = _get_sentence_transformer_class()
        model = sentence_transformer(MODEL_NAME, revision=MODEL_REVISION)
    except Exception as error:
        error_text = str(error)
        lowered_error = error_text.lower()
        network_markers = (
            "couldn't connect",
            "could not connect",
            "connection refused",
            "winerror 10061",
            "network is unreachable",
            "offline mode",
        )
        cache_markers = (
            "cached files",
            "cache",
            "local files",
            "not found",
        )
        if any(marker in lowered_error for marker in network_markers):
            cause = (
                "Không thể kết nối tới Hugging Face; model/revision có thể chưa "
                "được tải vào cache trên máy này."
            )
        elif isinstance(error, ModuleNotFoundError):
            cause = (
                "Chưa cài đủ thư viện Sentence-Transformers trong môi trường "
                "Python hiện tại."
            )
        elif any(marker in lowered_error for marker in cache_markers):
            cause = (
                "Không tìm thấy đủ file của model/revision trong cache "
                "Sentence-Transformers."
            )
        else:
            cause = f"Lỗi khởi tạo: {type(error).__name__}: {error_text[:500]}"

        raise SemanticModelLoadError(
            f"Không thể khởi tạo model Sentence-BERT '{MODEL_NAME}' tại revision "
            f"'{MODEL_REVISION}'. {cause} Hãy kết nối Internet để tải đúng "
            "revision lần đầu, hoặc kiểm tra Hugging Face cache (HF_HOME / "
            "HF_HUB_CACHE) đã chứa snapshot này."
        ) from error

    dimension = model.get_embedding_dimension()

    if dimension != EMBEDDING_DIMENSION:
        raise RuntimeError(
            f"Số chiều embedding không hợp lệ: {dimension}"
        )

    return model


# ==============================
# SEMANTIC MATCHER
# ==============================

class SentenceBertMatcher:
    """
    Bộ so khớp ngữ nghĩa sử dụng Sentence-BERT
    kết hợp Cosine Similarity.
    """

    def __init__(self):
        # A warehouse operation can start while the app warms the corpus.
        with _model_load_lock:
            self.model = load_semantic_model()
        self.reference_embeddings = None
        self.valid_indices = []
        self.is_fitted = False

    def encode(self, texts: list[str]) -> np.ndarray:
        """
        Chuyển danh sách văn bản thành vector embedding.

        Sử dụng văn bản tự nhiên đã chuẩn hóa Unicode.
        Không sử dụng token hóa của TF-IDF.
        """

        if not isinstance(texts, list):
            raise TypeError("texts phải là danh sách")

        if not all(isinstance(text, str) for text in texts):
            raise TypeError("Các văn bản phải là chuỗi")

        normalized_texts = [
            normalize_text(text)
            for text in texts
        ]

        if any(not text for text in normalized_texts):
            raise ValueError(
                "Danh sách chứa văn bản rỗng."
            )

        if not normalized_texts:
            return np.empty(
                (0, EMBEDDING_DIMENSION),
                dtype=np.float32
            )

        embeddings = self.model.encode(
            normalized_texts,
            batch_size=32,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )

        embeddings = np.asarray(
            embeddings,
            dtype=np.float32
        )

        return embeddings

    def fit(self, reference_texts: list[str]):
        """
        Mã hóa toàn bộ văn bản tham chiếu.

        Mỗi đoạn tham chiếu chỉ cần mã hóa một lần
        trong quá trình khởi tạo matcher.
        """

        if not isinstance(reference_texts, list):
            raise TypeError(
                "reference_texts phải là danh sách"
            )

        if not all(
            isinstance(text, str)
            for text in reference_texts
        ):
            raise TypeError(
                "Các văn bản tham chiếu phải là chuỗi"
            )

        self.valid_indices = [
            index
            for index, text in enumerate(reference_texts)
            if normalize_text(text)
        ]

        self.reference_embeddings = None

        if self.valid_indices:

            valid_references = [
                reference_texts[index]
                for index in self.valid_indices
            ]

            self.reference_embeddings = self.encode(
                valid_references
            )

        self.is_fitted = True

        return self

    def fit_from_embeddings(
        self,
        reference_indices: list[int],
        embeddings: np.ndarray,
    ):
        """Load cached reference vectors without encoding the corpus again."""
        if not isinstance(reference_indices, list):
            raise TypeError("reference_indices phải là danh sách")
        if any(
            not isinstance(index, int) or isinstance(index, bool) or index < 0
            for index in reference_indices
        ):
            raise ValueError("reference_indices phải chứa số nguyên không âm")
        if len(set(reference_indices)) != len(reference_indices):
            raise ValueError("reference_indices không được trùng nhau")

        matrix = np.asarray(embeddings, dtype=np.float32)
        expected_shape = (len(reference_indices), EMBEDDING_DIMENSION)
        if matrix.shape != expected_shape:
            raise ValueError(
                f"Kích thước embedding không hợp lệ: {matrix.shape}; "
                f"cần {expected_shape}"
            )
        if not np.all(np.isfinite(matrix)):
            raise ValueError("Embedding chứa giá trị không hợp lệ")
        if len(matrix) and not np.allclose(
            np.linalg.norm(matrix, axis=1), 1.0, atol=1e-4
        ):
            raise ValueError("Embedding tham chiếu phải chuẩn hóa L2")

        self.valid_indices = list(reference_indices)
        self.reference_embeddings = matrix.copy()
        self.is_fitted = True
        return self

    @staticmethod
    def _validate_top_k(top_k: int | None):
        if top_k is not None and (
            not isinstance(top_k, int)
            or isinstance(top_k, bool)
            or top_k < 1
        ):
            raise ValueError(
                "top_k phải là số nguyên lớn hơn hoặc bằng 1"
            )

    def _build_ranked_results(
        self,
        similarities,
        top_k: int | None = None,
    ) -> list[dict]:
        results = []
        for index, score in zip(self.valid_indices, similarities):
            clipped = float(np.clip(score, -1.0, 1.0))
            results.append({
                "reference_index": index,
                "similarity_score": clipped,
                "similarity_percentage": round(clipped * 100, 2),
            })

        results.sort(
            key=lambda item: item["similarity_score"],
            reverse=True,
        )
        return results if top_k is None else results[:top_k]

    def match(
        self,
        input_text: str,
        top_k: int | None = None
    ) -> list[dict]:
        """
        So sánh văn bản đầu vào với toàn bộ
        văn bản tham chiếu bằng Cosine Similarity.
        """
        if not isinstance(input_text, str):
            raise TypeError(
                "input_text phải là chuỗi"
            )
        return self.match_many([input_text], top_k=top_k)[0]

    def match_many(
        self,
        input_texts: list[str],
        top_k: int | None = None,
    ) -> list[list[dict]]:
        """Mã hóa theo batch và so sánh nhiều văn bản đầu vào với kho tham chiếu."""
        if not self.is_fitted:
            raise RuntimeError(
                "Cần gọi fit() trước khi sử dụng match()"
            )

        if not isinstance(input_texts, list) or not all(
            isinstance(text, str) for text in input_texts
        ):
            raise TypeError("input_texts phải là danh sách chuỗi")

        self._validate_top_k(top_k)

        if not input_texts:
            return []

        if self.reference_embeddings is None:
            return [[] for _ in input_texts]

        normalized_inputs = [normalize_text(text) for text in input_texts]
        non_empty_positions = [
            pos for pos, text in enumerate(normalized_inputs) if text
        ]

        output: list[list[dict]] = [[] for _ in input_texts]
        if not non_empty_positions:
            return output

        input_embeddings = self.encode(
            [normalized_inputs[pos] for pos in non_empty_positions]
        )

        # Các vector đã chuẩn hóa L2; tích vô hướng là Cosine Similarity.
        similarity_matrix = np.dot(
            input_embeddings,
            self.reference_embeddings.T,
        )

        for row_idx, pos in enumerate(non_empty_positions):
            output[pos] = self._build_ranked_results(
                similarity_matrix[row_idx],
                top_k=top_k,
            )

        return output


def calculate_semantic_similarity(
    input_text: str,
    reference_texts: list[str],
    top_k: int | None = None
) -> list[dict]:
    """
    Hàm tiện ích: khởi tạo mô hình,
    mã hóa tập tham chiếu và thực hiện so sánh.
    """

    matcher = SentenceBertMatcher()
    matcher.fit(reference_texts)

    return matcher.match(
        input_text,
        top_k=top_k
    )
