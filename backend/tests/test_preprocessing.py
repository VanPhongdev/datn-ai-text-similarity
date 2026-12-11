
import pytest

from plagiarism_checker.nlp.preprocessing import (
    normalize_text,
    split_sentences,
    tokenize_words,
    preprocess_text,
)


def test_normalize_text():
    text = "  Trí tuệ    nhân tạo   "
    assert normalize_text(text) == "Trí tuệ nhân tạo"


def test_normalize_text_unicode():
    text = "Trí tuệ nhân tạo"
    result = normalize_text(text)
    assert result == "Trí tuệ nhân tạo"


def test_normalize_text_invalid_type():
    with pytest.raises(TypeError):
        normalize_text(123)


def test_split_sentences():
    text = "AI đang phát triển. Công nghệ rất hữu ích."
    result = split_sentences(text)
    assert len(result) == 2


def test_split_sentences_empty():
    assert split_sentences("") == []


def test_tokenize_words():
    result = tokenize_words("trí tuệ nhân tạo")
    assert isinstance(result, list)
    assert len(result) > 0


def test_tokenize_words_empty():
    assert tokenize_words("") == []


def test_preprocess_text_structure():
    result = preprocess_text(
        "Trí tuệ nhân tạo đang phát triển."
    )

    assert "original_text" in result
    assert "normalized_text" in result
    assert "sentences" in result
    assert "tokenized_sentences" in result


def test_preprocess_text_empty():
    result = preprocess_text("")

    assert result["normalized_text"] == ""
    assert result["sentences"] == []
    assert result["tokenized_sentences"] == []


def test_preprocess_text_invalid_type():
    with pytest.raises(TypeError):
        preprocess_text(None)
