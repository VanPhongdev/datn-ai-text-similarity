from pathlib import Path
from uuid import uuid4

import numpy as np
from streamlit.testing.v1 import AppTest

from plagiarism_checker import database
from plagiarism_checker.check_service import build_reference_catalog
from plagiarism_checker.lexical_matching import TfidfLexicalMatcher
from plagiarism_checker.semantic_indexing import (
    get_reference_segments,
    sync_reference_corpus,
)
from plagiarism_checker.semantic_storage import (
    get_reference_catalog,
    save_reference_embedding,
)


class _UiStubSemanticMatcher:
    def __init__(self, count: int):
        self.count = count

    def match_many(self, input_texts: list[str], top_k: int | None = None):
        all_results = []
        for text in input_texts:
            lowered = text.lower()
            rows = []
            for idx in range(self.count):
                if idx == 0 and "trí tuệ nhân tạo" in lowered:
                    score = 0.94
                elif idx == 1 and "học sâu" in lowered:
                    score = 0.78
                else:
                    score = 0.05
                rows.append({
                    "reference_index": idx,
                    "similarity_score": score,
                    "similarity_percentage": round(score * 100, 2),
                })
            rows.sort(key=lambda item: item["similarity_score"], reverse=True)
            all_results.append(rows if top_k is None else rows[:top_k])
        return all_results


def _build_test_resources():
    dataset = [
        {
            "pair_id": "P001",
            "category": "direct_copy",
            "reference_text": "Trí tuệ nhân tạo đang phát triển nhanh chóng.",
        },
        {
            "pair_id": "P002",
            "category": "word_change",
            "reference_text": "Học sâu sử dụng mạng nơ-ron nhân tạo để học từ dữ liệu.",
        },
    ]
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
    semantic_matcher = _UiStubSemanticMatcher(len(catalog))

    return {
        "lexical_matcher": lexical_matcher,
        "semantic_matcher": semantic_matcher,
        "dataset": dataset,
        "reference_catalog": catalog,
        "metadata_by_key": {
            item["reference_key"]: {
                "pair_id": item["pair_id"],
                "category": item["category"],
            }
            for item in catalog
        },
    }


def test_multipage_submit_results_and_history_flow(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    db_path = root / "storage" / f".test-app-ui-{uuid4().hex}.db"
    monkeypatch.setattr(database, "DATABASE_PATH", db_path)

    try:
        resources = _build_test_resources()

        at = AppTest.from_file(str(root / "app.py"), default_timeout=20)
        at.session_state["_test_resources"] = resources
        at.run()

        assert not at.exception
        assert any("Trang chủ" in m.value for m in at.markdown)

        # Chuyển từ Trang chủ sang trang Kiểm tra mới
        new_check_btn = next(b for b in at.button if b.label == "Kiểm tra mới")
        new_check_btn.click().run()
        assert not at.exception
        assert any("Kiểm tra văn bản mới" in m.value for m in at.markdown)

        # Kiểm tra submit rỗng hiện cảnh báo
        submit_btn = next(b for b in at.button if b.label == "Kiểm tra trùng lặp")
        submit_btn.click().run()
        assert not at.exception
        assert len(at.warning) == 1

        # Nạp văn bản mẫu và nộp kiểm tra
        sample_btn = next(b for b in at.button if b.label == "Nạp văn bản mẫu")
        sample_btn.click().run()
        assert not at.exception
        assert len(at.text_area[0].value) > 0

        submit_btn = next(b for b in at.button if b.label == "Kiểm tra trùng lặp")
        submit_btn.click().run()
        assert not at.exception

        # Đã tự động chuyển sang trang Kết quả kiểm tra
        assert at.session_state["selected_check_id"] == 1
        metric_labels = [m.label for m in at.metric]
        assert "Tỷ lệ trùng lặp tổng thể" in metric_labels
        assert "Số câu vượt ngưỡng / tổng số câu" in metric_labels
        assert any("Nghi ngờ" in exp.label for exp in at.expander)

        # Chuyển sang trang Lịch sử kiểm tra
        history_btn = next(b for b in at.button if b.label == "Tra cứu lịch sử")
        history_btn.click().run()
        assert not at.exception
        assert any("Tra cứu lịch sử kiểm tra" in m.value for m in at.markdown)
        assert any(b.label == "Xem kết quả" for b in at.button)

        # Mở lại kết quả từ lịch sử
        view_btn = next(b for b in at.button if b.label == "Xem kết quả")
        view_btn.click().run()
        assert not at.exception
        assert "Tỷ lệ trùng lặp tổng thể" in [m.label for m in at.metric]

        # Quay lại lịch sử và thử bộ lọc tìm kiếm không khớp, rồi xóa bản ghi
        history_btn = next(b for b in at.button if b.label == "Tra cứu lịch sử")
        history_btn.click().run()
        assert not at.exception

        search_input = at.text_input[0]
        search_input.set_value("tu-khoa-khong-ton-tai").run()
        assert not at.exception
        assert any("Chưa tìm thấy" in info.value for info in at.info)

        search_input = at.text_input[0]
        search_input.set_value("").run()
        assert not at.exception

        delete_btn = next(b for b in at.button if b.label == "Xóa")
        delete_btn.click().run()
        assert not at.exception
        assert len(at.info) >= 1

        # Kiểm tra trang Kết quả khi DB rỗng
        at.switch_page("views/results_page.py").run()
        assert not at.exception
        assert any("Chưa có kết quả kiểm tra" in info.value for info in at.info)

        # Kiểm tra trang Báo cáo khi DB rỗng
        at.switch_page("views/report_page.py").run()
        assert not at.exception
        assert any("Chưa có lượt kiểm tra" in info.value for info in at.info)

        # Kiểm tra trang Phương pháp & đánh giá
        at.switch_page("views/methodology_page.py").run()
        assert not at.exception
        assert any("Quy trình xử lý 4 bước" in s.value for s in at.subheader)
    finally:
        if db_path.exists():
            db_path.unlink()
