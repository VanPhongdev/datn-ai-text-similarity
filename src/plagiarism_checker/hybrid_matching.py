"""Kết hợp điểm so khớp từ vựng và ngữ nghĩa."""


def classify_sentence_severity(score: float, flag_threshold: float) -> str:
    if score < flag_threshold:
        return "low"
    high_cutoff = max(flag_threshold + 0.25, 0.75)
    return "high" if score >= high_cutoff else "medium"


def combine_similarity_results(
    lexical_results: list[dict],
    semantic_results: list[dict],
    top_k: int | None = None,
    lexical_weight: float = 0.5,
) -> list[dict]:
    """Gộp hai danh sách kết quả theo ``reference_index``.

    Điểm cosine Sentence-BERT được chặn dưới ở 0 để đưa về cùng thang
    điểm 0–1 với TF-IDF trước khi tính trung bình có trọng số.
    ``lexical_weight`` là trọng số TF-IDF; phần còn lại dành cho semantic.
    """
    if not isinstance(lexical_results, list):
        raise TypeError("lexical_results phải là danh sách")
    if not isinstance(semantic_results, list):
        raise TypeError("semantic_results phải là danh sách")
    if not isinstance(lexical_weight, (int, float)) or isinstance(
        lexical_weight, bool
    ):
        raise TypeError("lexical_weight phải là số")
    if not 0.0 <= lexical_weight <= 1.0:
        raise ValueError("lexical_weight phải nằm trong khoảng [0, 1]")
    if top_k is not None and (
        not isinstance(top_k, int)
        or isinstance(top_k, bool)
        or top_k < 1
    ):
        raise ValueError("top_k phải là số nguyên lớn hơn hoặc bằng 1")

    scores_by_index = {}
    for item in lexical_results:
        scores_by_index[item["reference_index"]] = {
            "lexical_score": float(item["similarity_score"]),
            "semantic_score": 0.0,
        }

    for item in semantic_results:
        index = item["reference_index"]
        scores = scores_by_index.setdefault(
            index,
            {"lexical_score": 0.0, "semantic_score": 0.0},
        )
        scores["semantic_score"] = max(
            0.0, float(item["similarity_score"])
        )

    results = []
    for index, scores in scores_by_index.items():
        combined_score = (
            lexical_weight * scores["lexical_score"]
            + (1.0 - lexical_weight) * scores["semantic_score"]
        )
        results.append({
            "reference_index": index,
            "lexical_score": scores["lexical_score"],
            "semantic_score": scores["semantic_score"],
            "similarity_score": combined_score,
            "similarity_percentage": round(combined_score * 100, 2),
        })

    results.sort(
        key=lambda item: item["similarity_score"], reverse=True
    )
    return results if top_k is None else results[:top_k]
