import sqlite3
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from plagiarism_checker import check_service, database, history_repository
from plagiarism_checker.check_service import build_reference_catalog, run_plagiarism_check
from plagiarism_checker.dataset_loader import load_dataset
from plagiarism_checker.file_parser import extract_text_from_uploaded_file
from plagiarism_checker.lexical_matching import TfidfLexicalMatcher
from plagiarism_checker.preprocessing import split_sentences_with_spans, normalize_text
from plagiarism_checker.semantic_matching import SentenceBertMatcher
from plagiarism_checker.user_service import register

ROOT = Path(__file__).resolve().parents[1]


def test_heatmap_preserves_zero_scores_and_absent_pairs():
    from views.analysis_charts import heatmap_scores

    sources = [{"ma_phien_ban_tai_lieu": 10}, {"ma_phien_ban_tai_lieu": 20}]
    segments = [
        {"matches": [{"ma_phien_ban_tai_lieu": 10, "similarity_score": 0.0}]},
        {"matches": [
            {"ma_phien_ban_tai_lieu": 20, "similarity_score": 0.85},
            {"ma_phien_ban_tai_lieu": 20, "similarity_score": 0.65},
        ]},
    ]
    assert heatmap_scores(segments, sources) == [[0.0, None], [None, 0.85]]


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


def test_unavailable_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path)
    with pytest.raises(sqlite3.OperationalError):
        database.get_connection()


def test_resources_with_manual_only_corpus(tmp_path, monkeypatch):
    from plagiarism_checker.reference_service import add_reference_document
    from plagiarism_checker.user_service import create_initial_admin_account
    from views import ui_shared

    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "manual.db")
    database.initialize_schema()
    admin = create_initial_admin_account("qa_admin", "admin@example.org", "QA", "week13-test-pass", "week13-test-pass")
    source = "Trí tuệ nhân tạo đang phát triển nhanh chóng."
    add_reference_document("Nguồn kiểm thử", source, admin)
    monkeypatch.setattr(ui_shared, "load_dataset", lambda: [])
    resources = ui_shared.initialize_system_resources()
    assert len(resources["reference_catalog"]) == 1
    assert resources["reference_catalog"][0]["reference_text"] == source
    assert resources["semantic_matcher"].match(source)[0]["similarity_score"] == pytest.approx(1, abs=1e-5)


def test_login_and_submit_form_render_during_shared_warmup(tmp_path, monkeypatch):
    from threading import Event

    from test_app_ui import _build_test_resources
    from views import ui_shared

    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "warmup.db")
    resources = _build_test_resources()
    password = "week13-test-pass"
    register("warmup", "warmup@example.org", "Week 13", password, password, None)
    started = Event()
    release = Event()
    builds = []

    def build():
        builds.append(1)
        started.set()
        if not release.wait(timeout=20):
            raise TimeoutError("Test did not release corpus build")
        return resources

    ui_shared.invalidate_system_resources()
    monkeypatch.setattr(ui_shared, "initialize_system_resources", build)
    try:
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=5).run()
        assert not started.is_set()
        at.text_input[0].set_value("warmup")
        at.text_input[1].set_value(password)
        next(b for b in at.button if b.label == "Đăng nhập").click().run()
        assert not at.exception
        assert any("Trang chủ" in m.value for m in at.markdown)
        assert started.wait(timeout=2)

        next(b for b in at.button if b.label == "Kiểm tra mới").click().run()
        assert not at.exception and at.text_area
        next(b for b in at.button if b.label == "Kiểm tra trùng lặp").click().run()
        assert at.warning
        at.text_area[0].set_value("Trí tuệ nhân tạo đang phát triển nhanh chóng.")
        release.set()
        next(b for b in at.button if b.label == "Kiểm tra trùng lặp").click().run()
        assert not at.exception
        assert at.session_state["selected_check_id"] == 1
        assert len(builds) == 1
    finally:
        release.set()
        ui_shared.invalidate_system_resources()


def test_history_pagination_resets_when_filter_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "history.db")
    database.initialize_schema()
    password = "week13-test-pass"
    user = register("history", "history@example.org", "Week 13", password, password, None)
    with database.managed_connection() as conn:
        conn.executemany(
            """INSERT INTO lan_kiem_tra (
                   ma_nguoi_dung, trang_thai, loai_nguon_dau_vao, van_ban_goc_dau_vao,
                   hash_kho_tham_chieu, so_phien_ban_kho, diem_tong_the
               ) VALUES (?, 'success', 'paste', ?, 'fixture', 1, 20)""",
            [(user, "Kỳ lân" if index == 12 else f"Văn bản {index}") for index in range(13)],
        )

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    at.session_state["authenticated_user_id"] = user
    at.session_state["_test_resources"] = {}
    at.run().switch_page("views/history_page.py").run()
    assert sum(button.label == "Xem kết quả" for button in at.button) == 12

    at.number_input(key="history_page_number").set_value(2).run()
    assert [button.key for button in at.button if button.label == "Xem kết quả"] == ["view_check_1"]
    at.text_input(key="history_search_query").set_value("Kỳ lân").run()
    assert not at.exception
    assert [button.key for button in at.button if button.label == "Xem kết quả"] == ["view_check_13"]


def test_single_source_ui_and_atomic_failures(tmp_path, monkeypatch):
    from test_app_ui import _build_test_resources

    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "app.db")
    resources = _build_test_resources()
    resources["reference_catalog"] = resources["reference_catalog"][:1]
    resources["lexical_matcher"] = TfidfLexicalMatcher().fit([resources["reference_catalog"][0]["reference_text"]])
    resources["semantic_matcher"].count = 1
    user = register("week13", "test@example.org", "Week 13", "week13-test-pass", "week13-test-pass", None)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    at.session_state["authenticated_user_id"] = user
    at.session_state["_test_resources"] = resources
    at.run().switch_page("views/submit_page.py").run()
    assert not at.exception
    at.text_area[0].set_value("Trí tuệ nhân tạo đang phát triển nhanh chóng.").run()

    def submit():
        next(b for b in at.button if b.label == "Kiểm tra trùng lặp").click().run()
        assert not at.exception

    def fail(*args, **kwargs):
        raise RuntimeError("lỗi mã hóa thử nghiệm")

    with monkeypatch.context() as patch:
        patch.setattr(check_service, "preprocess_text", fail)
        submit()
        assert any("Không thể hoàn tất" in e.value for e in at.error)
    with monkeypatch.context() as patch:
        patch.setattr(resources["semantic_matcher"], "match_many", fail)
        submit()
        assert any("Không thể hoàn tất" in e.value for e in at.error)
    with database.managed_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM lan_kiem_tra").fetchone()[0] == 0
    # Fail the FK insert after the header and configuration have been written.
    ref = resources["reference_catalog"][0]
    with monkeypatch.context() as patch:
        patch.setitem(ref, "ma_doan", 999999)
        submit()
        assert any("chưa được lưu" in e.value for e in at.error)
    with database.managed_connection() as conn:
        for table in ("lan_kiem_tra", "cau_hinh_lan_kiem_tra", "doan_dau_vao", "ket_qua_so_sanh", "doan_tuong_dong"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    submit()
    assert at.session_state["selected_check_id"] == 1
    with monkeypatch.context() as patch:
        def failed_query(*args, **kwargs):
            raise sqlite3.OperationalError("lỗi truy vấn thử nghiệm")
        patch.setattr(history_repository, "get_check_detail", failed_query)
        at.switch_page("views/report_page.py").run()
        assert not at.exception and any("Không thể đọc chi tiết báo cáo" in e.value for e in at.error)
    del at.session_state["_test_resources"]
    from views import ui_shared
    with monkeypatch.context() as patch:
        patch.setattr(ui_shared, "initialize_system_resources", fail)
        at.switch_page("views/history_page.py").run()
        next(b for b in at.button if b.label == "Xem kết quả").click().run()
        assert not at.exception and any("Tỷ lệ trùng lặp tổng thể" in m.value for m in at.markdown)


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


def test_unranked_source_aggregate(tmp_path, monkeypatch):
    from test_app_ui import _build_test_resources

    class TwoSources:
        def match_many(self, sentences):
            scores = [(1, 0), (0, 0.6), (0, 0.8)]
            assert len(sentences) == len(scores)
            return [[{"reference_index": i, "similarity_score": s} for i, s in enumerate(row)]
                    for row in scores]

    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "app.db")
    resources = _build_test_resources()
    user = register("aggregate", "user@example.org", "Week 13", "week13-test-pass", "week13-test-pass", None)
    result = run_plagiarism_check("Một câu. Hai câu. Ba câu.", TwoSources(), TwoSources(),
                                  resources["reference_catalog"], top_k=1, user_id=user)
    with database.managed_connection() as conn:
        row = conn.execute("SELECT diem_tong_hop_cao_nhat, so_doan_dang_chu_y FROM ket_qua_so_sanh "
                           "WHERE ma_lan_kiem_tra=? AND thu_hang IS NULL", (result["ma_lan_kiem_tra"],)).fetchone()
    assert row == (0.8, 2)
