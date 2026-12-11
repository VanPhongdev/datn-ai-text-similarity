from pathlib import Path

import pytest

from plagiarism_checker.services import check_service
from plagiarism_checker.db import database
from plagiarism_checker.repositories import history_repository
from plagiarism_checker.services.check_service import build_reference_catalog, run_plagiarism_check
from plagiarism_checker.services.dataset_loader import load_dataset
from plagiarism_checker.nlp.file_parser import extract_text_from_uploaded_file
from plagiarism_checker.matching.lexical_matching import TfidfLexicalMatcher
from plagiarism_checker.nlp.preprocessing import split_sentences_with_spans, normalize_text
from plagiarism_checker.matching.semantic_matching import SentenceBertMatcher
from plagiarism_checker.services.user_service import register

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("encoding", ["cp1258", "utf-16", "utf-8-sig"])
def test_txt_encoding(encoding):
    assert extract_text_from_uploaded_file("x.txt", "cá".encode(encoding)) == "cá"


def test_binary_txt():
    with pytest.raises(ValueError):
        extract_text_from_uploaded_file("x.txt", b"PK\x00\x03")


@pytest.mark.parametrize("text", ["A", "Toi hoc AI.", "  AI #13!\n\n  AI #13!  "])
def test_input_spans(text):
    normalized = normalize_text(text)
    spans = split_sentences_with_spans(text)
    assert spans
    for span in spans:
        assert normalized[span["vi_tri_bat_dau"]:span["vi_tri_ket_thuc"]] == span["text"]


def test_catalog_uses_embedding_version_text():
    dataset = [{"pair_id": "P1", "reference_text": "Phiên bản cũ."}]
    stored = dict(reference_key="dataset:P1", ma_doan=3, ma_tai_lieu=1,
                  ma_phien_ban_tai_lieu=2, hash_noi_dung="hash", embedding=None,
                  noi_dung_goc="Phiên bản mới.")
    assert build_reference_catalog(dataset, [stored])[0]["reference_text"] == stored["noi_dung_goc"]


@pytest.mark.parametrize("case", ["P001", "P026", "P051", "P076", "same_topic", "partial"])
def test_real_pair(case, record_property):
    rows = {r["pair_id"]: r for r in load_dataset()}
    row = rows.get(case, rows["P001"])
    ref, text = row["reference_text"], row["input_text"]
    if case == "same_topic":
        text = "Người học cần đăng ký khóa lập trình trí tuệ nhân tạo trước tháng ba."
    if case == "partial":
        text += " Mẹ tôi đang nấu canh rau cho bữa tối."
    result = run_plagiarism_check(text, TfidfLexicalMatcher().fit([ref]),
                                  SentenceBertMatcher().fit([ref]),
                                  [{"reference_text": ref}], persist=False)
    scores = [s["diem_tong_hop_tot_nhat"] for s in result["input_segments"]]
    flags = [s["dang_chu_y"] for s in result["input_segments"]]
    record_property("scores", str([round(x, 4) for x in scores]))
    record_property("flags", str(flags))
    for s in result["input_segments"]:
        expected = (s["diem_tu_vung_tot_nhat"] + max(0, s["diem_ngu_nghia_cosine_tot_nhat"])) / 2
        assert s["diem_tong_hop_tot_nhat"] == pytest.approx(expected)
        assert s["dang_chu_y"] == int(expected >= 0.5)
    if case in {"P026", "P051"}:
        assert flags == [1]
    elif case == "P001":
        assert scores[0] == pytest.approx(1, abs=1e-5)
    elif case in {"P076", "same_topic"}:
        assert flags == [0]
    elif case == "partial":
        assert flags == [1, 0]


def test_resources_with_manual_only_corpus(backend_database):
    from plagiarism_checker.services.reference_service import add_reference_document
    from plagiarism_checker.services.user_service import create_initial_admin_account
    from plagiarism_checker.services.resources import build_resources

    admin = create_initial_admin_account("qa_admin", "admin@example.org", "QA", "week13-test-pass", "week13-test-pass")
    source = "Trí tuệ nhân tạo đang phát triển nhanh chóng."
    add_reference_document("Nguồn kiểm thử", source, admin)
    resources = build_resources([])
    assert len(resources["reference_catalog"]) == 1
    assert resources["reference_catalog"][0]["reference_text"] == source
    assert resources["semantic_matcher"].match(source)[0]["similarity_score"] == pytest.approx(1, abs=1e-5)


def test_truncated_matcher_batch():
    class ShortBatch:
        def match_many(self, sentences):
            return [[]]
    with pytest.raises(ValueError, match="zip"):
        run_plagiarism_check("Câu thứ nhất. Câu thứ hai.", ShortBatch(), ShortBatch(),
                             [{"reference_text": "Nguồn."}], persist=False)


def test_version_counts_distinct_input_segments():
    class MultipleMatches:
        def match_many(self, sentences):
            return [[{"reference_index": i, "similarity_score": score}
                     for i, score in enumerate((1.0, 0.9))] for _ in sentences]
    catalog = [dict(reference_text=text, ma_phien_ban_tai_lieu=1)
               for text in ("Đoạn thứ nhất.", "Đoạn thứ hai.")]
    result = run_plagiarism_check("Một câu.", MultipleMatches(), MultipleMatches(), catalog, persist=False)
    assert result["top_references"][0]["so_doan_dang_chu_y"] == 1


def test_unranked_source_aggregate(backend_database):
    import numpy as np
    from plagiarism_checker.repositories.semantic_storage import get_reference_catalog, save_reference_embedding
    from plagiarism_checker.services.semantic_indexing import get_reference_segments, sync_reference_corpus

    class TwoSources:
        def match_many(self, sentences):
            scores = [(1, 0), (0, 0.6), (0, 0.8)]
            assert len(sentences) == len(scores)
            return [[{"reference_index": i, "similarity_score": s} for i, s in enumerate(row)]
                    for row in scores]

    dataset = [
        {"pair_id": "P1", "reference_text": "Tài liệu thứ nhất."},
        {"pair_id": "P2", "reference_text": "Tài liệu thứ hai."},
    ]
    sync_reference_corpus(dataset)
    for segment_id, _ in get_reference_segments():
        vector = np.zeros(384, dtype=np.float32)
        vector[0] = 1
        save_reference_embedding(segment_id, vector)
    catalog = build_reference_catalog(dataset, get_reference_catalog())
    user = register("aggregate", "user@example.org", "Week 13", "week13-test-pass", "week13-test-pass", None)
    result = run_plagiarism_check("Một câu. Hai câu. Ba câu.", TwoSources(), TwoSources(),
                                  catalog, top_k=1, user_id=user)
    with database.managed_connection() as conn:
        row = conn.execute("SELECT diem_tong_hop_cao_nhat, so_doan_dang_chu_y FROM ket_qua_so_sanh "
                           "WHERE ma_lan_kiem_tra=%s AND thu_hang IS NULL", (result["ma_lan_kiem_tra"],)).fetchone()
    assert row == (0.8, 2)
