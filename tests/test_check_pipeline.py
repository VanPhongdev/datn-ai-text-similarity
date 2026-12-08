from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest

from plagiarism_checker import database
from plagiarism_checker.check_service import (
    build_reference_catalog,
    run_plagiarism_check,
)
from plagiarism_checker.history_repository import (
    delete_check_record,
    get_check_detail,
    get_latest_check_id,
    list_check_history,
)
from plagiarism_checker.hybrid_matching import combine_similarity_results
from plagiarism_checker.lexical_matching import TfidfLexicalMatcher
from plagiarism_checker.preprocessing import split_sentences_with_spans
from plagiarism_checker.semantic_indexing import (
    get_reference_segments,
    sync_reference_corpus,
)
from plagiarism_checker.semantic_storage import (
    get_reference_catalog,
    save_reference_embedding,
)
from plagiarism_checker.user_service import register


class _StubSemanticMatcher:
    def __init__(self, count: int):
        self.count = count

    def match_many(self, input_texts: list[str], top_k: int | None = None):
        results = []
        for text in input_texts:
            lowered = text.lower()
            per_text = []
            for idx in range(self.count):
                if idx == 0 and "trí tuệ nhân tạo" in lowered:
                    score = 0.92
                elif idx == 1 and "học máy" in lowered:
                    score = 0.65
                else:
                    score = -0.05
                per_text.append({
                    "reference_index": idx,
                    "similarity_score": score,
                    "similarity_percentage": round(score * 100, 2),
                })
            per_text.sort(key=lambda item: item["similarity_score"], reverse=True)
            results.append(per_text if top_k is None else per_text[:top_k])
        return results


class _ControlledLexicalMatcher:
    def __init__(self, flagged_prefix: str | None):
        self.flagged_prefix = flagged_prefix

    def match_many(self, input_texts: list[str], top_k: int | None = None):
        results = []
        for text in input_texts:
            is_flagged = self.flagged_prefix is not None and (
                self.flagged_prefix == "" or text.startswith(self.flagged_prefix)
            )
            score = 0.8 if is_flagged else 0.1
            results.append([{"reference_index": 0, "similarity_score": score}])
        return results


class _NegativeSemanticMatcher:
    def match_many(self, input_texts: list[str], top_k: int | None = None):
        return [[{"reference_index": 0, "similarity_score": -0.2}] for _ in input_texts]


def _run_ephemeral_check(text: str, flagged_prefix: str | None):
    return run_plagiarism_check(
        input_text=text,
        lexical_matcher=_ControlledLexicalMatcher(flagged_prefix),
        semantic_matcher=_NegativeSemanticMatcher(),
        reference_catalog=[{
            "reference_index": 0,
            "reference_key": "test:ref",
            "reference_text": "Reference text.",
            "ma_doan": 1,
            "ma_phien_ban_tai_lieu": 1,
        }],
        lexical_weight=1.0,
        flag_threshold=0.5,
        persist=False,
    )


def test_split_sentences_with_spans():
    text = "Trí tuệ nhân tạo phát triển nhanh. Hôm nay trời đẹp."
    spans = split_sentences_with_spans(text)
    assert len(spans) == 2
    assert spans[0]["sentence_index"] == 0
    assert spans[0]["vi_tri_bat_dau"] == 0
    assert spans[0]["vi_tri_ket_thuc"] > spans[0]["vi_tri_bat_dau"]
    assert spans[1]["vi_tri_bat_dau"] >= spans[0]["vi_tri_ket_thuc"]
    assert text[spans[0]["vi_tri_bat_dau"]:spans[0]["vi_tri_ket_thuc"]] == spans[0]["text"]


def test_combine_similarity_results_clips_negative_semantic():
    combined = combine_similarity_results(
        [{"reference_index": 0, "similarity_score": 0.4}],
        [{"reference_index": 0, "similarity_score": -0.25}],
        lexical_weight=0.5,
    )
    assert combined[0]["semantic_score"] == 0.0
    assert combined[0]["similarity_score"] == pytest.approx(0.2)


def test_lexical_match_many_matches_single_match():
    refs = [
        "Trí tuệ nhân tạo đang phát triển.",
        "Nông nghiệp Việt Nam phát triển bền vững.",
    ]
    matcher = TfidfLexicalMatcher().fit(refs)
    queries = ["Trí tuệ nhân tạo phát triển.", ""]
    batch = matcher.match_many(queries)
    assert batch[0] == matcher.match(queries[0])
    assert batch[1] == []


def test_overall_ratio_is_zero_when_no_sentence_is_flagged():
    result = _run_ephemeral_check("Alpha beta gamma. Delta epsilon.", None)
    assert result["summary"]["so_cau_dang_chu_y"] == 0
    assert result["summary"]["diem_tong_the"] == 0.0


def test_overall_ratio_is_full_when_all_sentences_are_flagged():
    result = _run_ephemeral_check("Alpha beta gamma. Delta epsilon.", "")
    summary = result["summary"]
    assert summary["so_cau_dang_chu_y"] == summary["so_cau_dau_vao"]
    assert summary["tong_do_dai_danh_dau"] == summary["tong_do_dai_dau_vao"]
    assert summary["diem_tong_the"] == 100.0


def test_overall_ratio_counts_units_in_flagged_sentences_only():
    text = "Alpha beta gamma. Delta epsilon."
    result = _run_ephemeral_check(text, "Alpha")
    summary = result["summary"]
    assert summary["so_cau_dang_chu_y"] == 1
    assert summary["so_cau_dau_vao"] == 2
    sentence_units = [span["word_count"] for span in split_sentences_with_spans(text)]
    assert summary["tong_do_dai_dau_vao"] == sum(sentence_units)
    assert summary["tong_do_dai_danh_dau"] == sentence_units[0]
    expected = round(
        sentence_units[0] / sum(sentence_units) * 100,
        2,
    )
    assert summary["diem_tong_the"] == expected
    assert 0.0 < expected < 100.0


@pytest.mark.parametrize("text", ["", "   ", "\n\t "])
def test_empty_or_whitespace_input_is_rejected_without_division(text):
    with pytest.raises(ValueError, match="trống"):
        _run_ephemeral_check(text, None)


def test_non_string_input_is_rejected():
    with pytest.raises(TypeError, match="input_text"):
        run_plagiarism_check(
            input_text=None,
            lexical_matcher=_ControlledLexicalMatcher(None),
            semantic_matcher=_NegativeSemanticMatcher(),
            reference_catalog=[{"reference_text": "Reference text."}],
            persist=False,
        )


def test_full_check_and_history_sqlite_round_trip(monkeypatch):
    db_path = (
        Path(__file__).resolve().parents[1]
        / "storage"
        / f".test-check-history-{uuid4().hex}.db"
    )
    monkeypatch.setattr(database, "DATABASE_PATH", db_path)

    try:
        database.initialize_schema()
        dataset = [
            {
                "pair_id": "P001",
                "category": "direct_copy",
                "reference_text": "Trí tuệ nhân tạo đang phát triển nhanh chóng.",
            },
            {
                "pair_id": "P002",
                "category": "paraphrase",
                "reference_text": "Học máy hỗ trợ phân tích dữ liệu lớn.",
            },
        ]
        user_id = register(
            "pipeline_user", "pipeline@example.com", "Pipeline User",
            "a-strong-password", "a-strong-password",
            acting_user_id=None,
        )
        sync_reference_corpus(dataset)
        for idx, (seg_id, _) in enumerate(get_reference_segments()):
            vec = np.zeros(384, dtype=np.float32)
            vec[idx] = 1.0
            save_reference_embedding(seg_id, vec)

        stored_catalog = get_reference_catalog()
        catalog = build_reference_catalog(dataset, stored_catalog)
        lexical_matcher = TfidfLexicalMatcher().fit(
            [item["reference_text"] for item in catalog]
        )
        semantic_matcher = _StubSemanticMatcher(len(catalog))

        input_text = (
            "Trí tuệ nhân tạo đang phát triển nhanh chóng. "
            "Thời tiết cuối tuần rất mát mẻ."
        )
        result = run_plagiarism_check(
            input_text=input_text,
            lexical_matcher=lexical_matcher,
            semantic_matcher=semantic_matcher,
            reference_catalog=catalog,
            source_type="paste",
            lexical_weight=0.5,
            flag_threshold=0.50,
            top_k=2,
            persist=True,
            user_id=user_id,
        )

        check_id = result["ma_lan_kiem_tra"]
        assert isinstance(check_id, int)
        assert get_latest_check_id(user_id=user_id) == check_id
        assert result["summary"]["so_cau_dau_vao"] == 2
        assert result["summary"]["so_cau_dang_chu_y"] == 1
        assert 0.0 < result["summary"]["diem_tong_the"] < 100.0
        assert result["input_segments"][0]["dang_chu_y"] == 1
        assert result["input_segments"][1]["dang_chu_y"] == 0

        history = list_check_history(search_query="Trí tuệ nhân tạo", user_id=user_id)
        assert len(history) == 1
        assert history[0]["ma_lan_kiem_tra"] == check_id

        metadata_by_key = {
            item["reference_key"]: {
                "pair_id": item["pair_id"],
                "category": item["category"],
            }
            for item in catalog
        }
        reconstructed = get_check_detail(check_id, metadata_by_key=metadata_by_key, user_id=user_id)
        assert reconstructed is not None
        assert reconstructed["summary"]["diem_tong_the"] == result["summary"]["diem_tong_the"]
        assert len(reconstructed["input_segments"]) == 2
        assert reconstructed["input_segments"][0]["matches"][0]["pair_id"] == "P001"
        assert reconstructed["top_references"][0]["thu_hang"] == 1

        assert delete_check_record(check_id, user_id=user_id) is True
        assert list_check_history(user_id=user_id) == []
    finally:
        if db_path.exists():
            db_path.unlink()
