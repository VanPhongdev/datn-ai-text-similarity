import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from views.ui_shared import get_system_resources, inject_custom_styles


st.set_page_config(
    page_title="Kiểm tra trùng lặp văn bản",
    layout="wide",
)

inject_custom_styles()

try:
    with st.spinner("Đang khởi tạo Sentence-BERT và kho văn bản tham chiếu..."):
        get_system_resources()
except Exception:
    st.error("Không thể khởi tạo hệ thống.")
    st.info(
        "Ứng dụng đã dừng khởi động nên chưa thể chạy kiểm tra hoặc lưu kết quả. "
        "Nếu model chưa có trong Hugging Face cache, hãy kết nối Internet để "
        "tải model/revision đã cấu hình. Sau khi tải thành công, ứng dụng có "
        "thể dùng snapshot trong cache ở lần chạy tiếp theo. Kiểm tra thêm "
        "HF_HOME/HF_HUB_CACHE và thư viện sentence-transformers nếu lỗi còn tiếp diễn."
    )
    st.stop()


home_page = st.Page(
    "views/history_page.py",
    title="Trang chủ / Lịch sử",
    url_path="lich-su",
    default=True,
)
submit_page = st.Page(
    "views/submit_page.py",
    title="Tạo lần kiểm tra",
    url_path="nop-van-ban",
)
results_page = st.Page(
    "views/results_page.py",
    title="Kết quả tương đồng",
    url_path="ket-qua",
)
report_page = st.Page(
    "views/report_page.py",
    title="Báo cáo",
    url_path="bao-cao",
)

st.session_state["_nav_pages"] = {
    "home": home_page,
    "history": home_page,
    "submit": submit_page,
    "results": results_page,
    "report": report_page,
}

navigation = st.navigation(
    [home_page, submit_page, results_page, report_page],
    position="top",
)
navigation.run()
