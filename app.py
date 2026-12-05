import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from views.ui_shared import get_system_resources, inject_custom_styles


st.set_page_config(
    page_title="Kiểm tra trùng lặp",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_styles()

submit_page = st.Page("views/submit_page.py", title="Kiểm tra mới", url_path="kiem-tra-moi", default=True)
results_page = st.Page("views/results_page.py", title="Kết quả", url_path="ket-qua")
history_page = st.Page("views/history_page.py", title="Lịch sử", url_path="lich-su")
report_page = st.Page("views/report_page.py", title="Báo cáo", url_path="bao-cao")


def placeholder_page(title: str) -> None:
    from views.ui_shared import empty_state, get_system_resources, render_page_header, render_sidebar_summary

    resources = get_system_resources()
    render_sidebar_summary(resources)
    render_page_header(title)
    st.markdown(empty_state("Chưa có nội dung", "Khung ứng dụng đã sẵn sàng."), unsafe_allow_html=True)


home_page = st.Page(lambda: placeholder_page("Trang chủ"), title="Trang chủ", url_path="trang-chu")
methods_page = st.Page(lambda: placeholder_page("Phương pháp & đánh giá"), title="Phương pháp & đánh giá", url_path="phuong-phap")
settings_page = st.Page(lambda: placeholder_page("Cài đặt"), title="Cài đặt", url_path="cai-dat")

st.session_state["_nav_pages"] = {
    "home": home_page,
    "submit": submit_page,
    "results": results_page,
    "history": history_page,
    "report": report_page,
    "methods": methods_page,
    "settings": settings_page,
}

resources_error = None
try:
    resources = get_system_resources()
except Exception as error:
    resources = {"reference_catalog": []}
    resources_error = error

active = {
    "kiem-tra-moi": "submit",
    "ket-qua": "results",
    "lich-su": "history",
    "trang-chu": "home",
    "phuong-phap": "methods",
    "cai-dat": "settings",
}.get(st.query_params.get("page", ""))

navigation = st.navigation(
    [home_page, submit_page, results_page, history_page, report_page, methods_page, settings_page],
    position="hidden",
)
st.session_state["_active_nav"] = active
if resources_error:
    st.error(f"Không thể khởi tạo hệ thống: {resources_error}")
    st.info(
        "Ứng dụng chưa thể chạy kiểm tra hoặc lưu kết quả. Nếu model chưa có trong Hugging Face cache, "
        "hãy kết nối Internet để tải model/revision đã cấu hình; các lần chạy tiếp theo có thể dùng snapshot trong cache."
    )
else:
    navigation.run()
