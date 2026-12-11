
import pytest

from plagiarism_checker.matching.lexical_matching import (
    prepare_text_for_matching,
    calculate_similarity,
)


# ==========================================
# 1. TEST PREPARE TEXT FOR MATCHING
# ==========================================

def test_prepare_text_for_matching():
    text = "Sinh viên đang học công nghệ thông tin."

    result = prepare_text_for_matching(text)

    assert isinstance(result, str)
    assert len(result) > 0


def test_prepare_text_for_matching_empty():
    result = prepare_text_for_matching("")

    assert result == ""


# ==========================================
# 2. TEST BASIC SIMILARITY
# ==========================================

def test_identical_text_similarity():
    input_text = "Trí tuệ nhân tạo đang phát triển mạnh mẽ."

    reference_texts = [
        "Trí tuệ nhân tạo đang phát triển mạnh mẽ."
    ]

    results = calculate_similarity(
        input_text,
        reference_texts
    )

    assert len(results) == 1
    assert results[0]["similarity_score"] == pytest.approx(1.0)
    assert results[0]["similarity_percentage"] == 100.0


def test_similarity_score_range():
    input_text = "Sinh viên học công nghệ thông tin."

    reference_texts = [
        "Sinh viên nghiên cứu công nghệ thông tin.",
        "Nông nghiệp và phát triển kinh tế."
    ]

    results = calculate_similarity(
        input_text,
        reference_texts
    )

    for result in results:
        assert 0.0 <= result["similarity_score"] <= 1.0
        assert 0.0 <= result["similarity_percentage"] <= 100.0


# ==========================================
# 3. TEST RESULT RANKING
# ==========================================

def test_results_sorted_descending():
    input_text = "Trí tuệ nhân tạo và học máy."

    reference_texts = [
        "Nông nghiệp và phát triển kinh tế.",
        "Trí tuệ nhân tạo và học máy.",
        "Công nghệ thông tin và trí tuệ nhân tạo."
    ]

    results = calculate_similarity(
        input_text,
        reference_texts
    )

    scores = [
        result["similarity_score"]
        for result in results
    ]

    assert scores == sorted(scores, reverse=True)


def test_top_k_results():
    input_text = "Công nghệ thông tin."

    reference_texts = [
        "Công nghệ thông tin và phần mềm.",
        "Công nghệ thông tin và trí tuệ nhân tạo.",
        "Nông nghiệp và kinh tế.",
        "Hệ thống thông tin."
    ]

    results = calculate_similarity(
        input_text,
        reference_texts,
        top_k=2
    )

    assert len(results) == 2


def test_reference_index():
    input_text = "Trí tuệ nhân tạo."

    reference_texts = [
        "Nông nghiệp.",
        "Trí tuệ nhân tạo.",
        "Kinh tế."
    ]

    results = calculate_similarity(
        input_text,
        reference_texts
    )

    assert results[0]["reference_index"] == 1


# ==========================================
# 4. TEST EMPTY INPUT
# ==========================================

def test_empty_input_text():
    results = calculate_similarity(
        "",
        ["Văn bản tham chiếu."]
    )

    assert results == []


def test_empty_reference_list():
    results = calculate_similarity(
        "Văn bản đầu vào.",
        []
    )

    assert results == []


def test_empty_reference_text():
    results = calculate_similarity(
        "Văn bản đầu vào.",
        ["", "   "]
    )

    assert results == []


# ==========================================
# 5. TEST INVALID INPUT
# ==========================================

def test_invalid_input_type():
    with pytest.raises(TypeError):
        calculate_similarity(
            123,
            ["Văn bản tham chiếu."]
        )


def test_invalid_reference_type():
    with pytest.raises(TypeError):
        calculate_similarity(
            "Văn bản đầu vào.",
            ["Văn bản hợp lệ.", 123]
        )


def test_invalid_top_k():
    with pytest.raises(ValueError):
        calculate_similarity(
            "Văn bản đầu vào.",
            ["Văn bản tham chiếu."],
            top_k=0
        )


# ==========================================
# 6. TEST RESULT STRUCTURE
# ==========================================

def test_result_structure():
    results = calculate_similarity(
        "Trí tuệ nhân tạo.",
        ["Trí tuệ nhân tạo."]
    )

    result = results[0]

    assert "reference_index" in result
    assert "similarity_score" in result
    assert "similarity_percentage" in result
