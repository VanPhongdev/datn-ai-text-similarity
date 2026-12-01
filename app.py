import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from views.ui_shared import get_system_resources, inject_custom_styles


st.set_page_config(
    page_title="ĐATN - Hệ thống kiểm tra trùng lặp văn bản",
    page_icon="📄",
    layout="wide",
)

inject_custom_styles()

try:
    get_system_resources()
except Exception as error:
    st.error(f"Không thể khởi tạo hệ thống: {error}")
    st.info(
        "Nếu lỗi liên quan đến Sentence-BERT, hãy kiểm tra đã cài "
        "`sentence-transformers` trong môi trường .venv và có kết nối "
        "Internet ở lần tải mô hình đầu tiên."
    )
    st.stop()


submit_page = st.Page(
    "views/submit_page.py",
    title="Nộp văn bản",
    icon="📝",
    url_path="nop-van-ban",
    default=True,
)
results_page = st.Page(
    "views/results_page.py",
    title="Kết quả kiểm tra",
    icon="📊",
    url_path="ket-qua",
)
history_page = st.Page(
    "views/history_page.py",
    title="Lịch sử kiểm tra",
    icon="🕘",
    url_path="lich-su",
)

st.session_state["_nav_pages"] = {
    "submit": submit_page,
    "results": results_page,
    "history": history_page,
}

navigation = st.navigation([submit_page, results_page, history_page])
navigation.run()
