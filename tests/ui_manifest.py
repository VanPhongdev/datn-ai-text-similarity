"""Expected UI inventory derived from app.py and views/*.py source."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PAGES = {
    "home": {"route": "/trang-chu", "file": "views/home_page.py", "required": ["Phát hiện trùng lặp văn bản tiếng Việt", "Cách hệ thống hoạt động", "Gần đây", "Xem tất cả"]},
    "submit": {"route": "/kiem-tra-moi", "file": "views/submit_page.py", "required": ["Kiểm tra mới", "Tải tệp", "Dán văn bản", "Tinh chỉnh mô hình", "Bắt đầu kiểm tra"]},
    "results": {"route": "/ket-qua", "file": "views/results_page.py", "required": ["Kết quả phân tích tương đồng"], "state_required": {"success": ["Câu nghi ngờ", "Cấu hình đã dùng"], "clean": ["Câu nghi ngờ", "Cấu hình đã dùng"], "pending": ["Đang xử lý văn bản"], "failed": ["Thử lại"]}},
    "history": {"route": "/lich-su", "file": "views/history_page.py", "required": ["Lịch sử kiểm tra", "Nguồn nhập", "Mức trùng lặp", "Tải CSV"]},
    "report": {"route": "/bao-cao", "file": "views/report_page.py", "required": ["Báo cáo kiểm tra trùng lặp", "Mục lục", "In / Lưu PDF"]},
    "methods": {"route": "/phuong-phap", "file": "views/methods_page.py", "required": ["Phương pháp & đánh giá", "Quy trình phân tích", "Kết quả thực nghiệm đã lưu"]},
    "settings": {"route": "/cai-dat", "file": "app.py", "required": ["Cài đặt", "Chưa có nội dung"]},
}

FORBIDDEN_TEXT = [
    "Made with Streamlit", "Deploy", "unsafe_allow_html", "[object Object]",
    "undefined", "None", "nan", "NaN", "Traceback (most recent call last)",
]

INTERACTIONS = {
    "home": [("open recent result", "if st.button(title", "views/home_page.py"), ("open all history", "home_view_all_history", "views/home_page.py")],
    "submit": [("switch input mode", "st.radio(", "views/submit_page.py"), ("load sample", "submit_sample_link", "views/submit_page.py"), ("clear pasted text", "submit_clear_text", "views/submit_page.py"), ("reset parameters", "submit_reset_parameters", "views/submit_page.py")],
    "results": [("source tab", "Nguồn trùng khớp", "views/results_page.py"), ("suspect tab", "Đoạn nghi ngờ", "views/results_page.py"), ("score tab", "Phân tích điểm", "views/results_page.py"), ("previous/next sentence", "results_prev", "views/results_page.py"), ("parallel comparison dialog", "@st.dialog(\"Đối chiếu song song\"", "views/results_page.py")],
    "history": [("trend expander", "Xu hướng tỷ lệ trùng lặp", "views/history_page.py"), ("filters and search", "history_search_query", "views/history_page.py"), ("delete confirmation dialog", "@st.dialog(\"Xác nhận xóa lịch sử\"", "views/history_page.py"), ("pagination", "history_page_next", "views/history_page.py")],
    "report": [("toggle report table", "report_toggle_table", "views/report_page.py"), ("print report iframe", "window.parent.print()", "views/report_page.py")],
    "methods": [], "settings": [],
}


def source_location(path: str, needle: str) -> str:
    """Return path:line for an item found in source (the manifest's provenance)."""
    full_path = ROOT / path
    lines = full_path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, 1):
        if needle in line:
            return f"{path}:{number}"
    raise ValueError(f"Manifest item {needle!r} no longer appears in {path}")


def source_inventory() -> dict[str, list[dict]]:
    """Collect literal labels supplied to Streamlit APIs, with exact code locations."""
    inventory: dict[str, list[dict]] = {}
    paths = [ROOT / "app.py", *sorted((ROOT / "views").glob("*.py"))]
    for path in paths:
        relative = path.relative_to(ROOT).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        items = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = ast.unparse(node.func)
            if not (func.startswith("st.") or "st." in func or func in {"render_page_header", "empty_state"}):
                continue
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.strip():
                    items.append({"type": "streamlit-argument", "text": arg.value, "source": f"{relative}:{node.lineno}"})
            for keyword in node.keywords:
                value = keyword.value
                if isinstance(value, ast.Constant) and isinstance(value.value, str) and value.value.strip():
                    items.append({"type": f"streamlit-{keyword.arg}", "text": value.value, "source": f"{relative}:{node.lineno}"})
        inventory[relative] = items
    return inventory


def build_manifest() -> dict:
    scenarios = []
    for page_name, page in PAGES.items():
        required = [
            {"type": "visible-text", "text": label, "source": source_location(page["file"], label)}
            for label in page["required"]
        ]
        required.extend({"type": "visible-text", "text": label, "source": source_location(page["file"], label), "condition": state}
                        for state, labels in page.get("state_required", {}).items() for label in labels)
        scenarios.append({
            "page": page_name,
            "state": "default",
            "interactions": [],
            "required": required,
            "dynamic": {"rule": "Values rendered from stored database records or resources; validated against the isolated database copy."},
            "forbidden": FORBIDDEN_TEXT,
        })
        for interaction, needle, source_file in INTERACTIONS.get(page_name, []):
            scenarios.append({
                "page": page_name,
                "state": "default",
                "interactions": [{"name": interaction, "source": source_location(source_file, needle)}],
                "required": required,
                "dynamic": {"rule": "Values rendered from stored database records or resources; validated against the isolated database copy."},
                "forbidden": FORBIDDEN_TEXT,
            })
    result_page = PAGES["results"]
    for state, labels in (("flagged", ["Câu nghi ngờ", "Cấu hình đã dùng"]), ("clean", ["Câu nghi ngờ", "Cấu hình đã dùng"]), ("pending", ["Đang xử lý văn bản"]), ("failed", ["Thử lại"])):
        scenarios.append({"page": "results", "state": state, "interactions": [], "required": [
            {"type": "visible-text", "text": label, "source": source_location(result_page["file"], label)} for label in [*result_page["required"], *labels]
        ], "dynamic": {"rule": "Stored result fields only; status changed only in the disposable UI database."}, "forbidden": FORBIDDEN_TEXT})
    for state in ("12-row history", "empty history"):
        scenarios.append({"page": "history", "state": state, "interactions": [], "required": [
            {"type": "visible-text", "text": label, "source": source_location(PAGES["history"]["file"], label)} for label in PAGES["history"]["required"]
        ], "dynamic": {"rule": "History rows are copied from storage/app.db into an isolated DB; empty state clears only that copy."}, "forbidden": FORBIDDEN_TEXT})
    return {"scenarios": scenarios, "source_inventory": source_inventory(), "forbidden": FORBIDDEN_TEXT}


MANIFEST = build_manifest()

