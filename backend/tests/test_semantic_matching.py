
import pytest
import numpy as np

from plagiarism_checker.matching.semantic_matching import (
    SentenceBertMatcher,
    EMBEDDING_DIMENSION
)
import plagiarism_checker.matching.semantic_matching as semantic_matching


@pytest.fixture(scope="module")
def matcher():
    return SentenceBertMatcher()


def test_embedding_dimension(matcher):

    vectors = matcher.encode([
        "Trí tuệ nhân tạo đang phát triển."
    ])

    assert vectors.shape == (1, EMBEDDING_DIMENSION)


def test_embedding_normalization(matcher):

    vectors = matcher.encode([
        "Hệ thống sử dụng trí tuệ nhân tạo."
    ])

    norms = np.linalg.norm(vectors, axis=1)

    assert np.allclose(norms, 1.0, atol=1e-5)


def test_identical_text(matcher):

    text = "Trí tuệ nhân tạo đang phát triển."

    result = matcher.compare if hasattr(
        matcher, "compare"
    ) else None

    vectors = matcher.encode([text, text])

    score = np.dot(vectors[0], vectors[1])

    assert score > 0.99


def test_similar_text(matcher):

    texts = [
        "Trí tuệ nhân tạo đang phát triển mạnh mẽ.",
        "AI ngày càng có nhiều bước tiến vượt bậc."
    ]

    vectors = matcher.encode(texts)

    score = float(np.dot(vectors[0], vectors[1]))

    assert -1.0 <= score <= 1.0


def test_empty_reference(matcher):

    matcher.fit([])

    assert matcher.match("Một văn bản thử nghiệm.") == []


def test_match_without_fit(matcher):

    new_matcher = SentenceBertMatcher()

    with pytest.raises(RuntimeError):

        new_matcher.match(
            "Đây là văn bản kiểm thử."
        )


def test_match_results_order(matcher):

    references = [
        "Hôm nay tôi đi siêu thị.",
        "Trí tuệ nhân tạo đang phát triển.",
        "AI ngày càng phát triển mạnh mẽ."
    ]

    matcher.fit(references)

    results = matcher.match(
        "Trí tuệ nhân tạo phát triển rất nhanh.",
        top_k=3
    )

    assert len(results) == 3

    scores = [
        item["similarity_score"]
        for item in results
    ]

    assert scores == sorted(scores, reverse=True)


def test_top_k(matcher):

    references = [
        "Công nghệ thông tin.",
        "Trí tuệ nhân tạo.",
        "Học máy."
    ]

    matcher.fit(references)

    results = matcher.match(
        "Trí tuệ nhân tạo đang phát triển.",
        top_k=2
    )

    assert len(results) == 2


def test_invalid_top_k(matcher):

    matcher.fit(["Văn bản thử nghiệm."])

    with pytest.raises(ValueError):

        matcher.match(
            "Một nội dung khác.",
            top_k=0
        )


def test_model_load_failure_has_actionable_message(monkeypatch):
    semantic_matching.load_semantic_model.cache_clear()

    def fail_to_import_model():
        raise OSError("couldn't connect; model not found in cached files")

    monkeypatch.setattr(
        semantic_matching,
        "_get_sentence_transformer_class",
        fail_to_import_model,
    )

    try:
        with pytest.raises(semantic_matching.SemanticModelLoadError) as exc_info:
            semantic_matching.load_semantic_model()
        message = str(exc_info.value)
        assert semantic_matching.MODEL_NAME in message
        assert semantic_matching.MODEL_REVISION in message
        assert "Hugging Face" in message
        assert "HF_HOME / HF_HUB_CACHE" in message
    finally:
        semantic_matching.load_semantic_model.cache_clear()
