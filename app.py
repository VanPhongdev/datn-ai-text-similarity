import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from views.ui_shared import (
    get_system_resources,
    init_session_state,
    inject_custom_styles,
)


st.set_page_config(
    page_title="ĐATN - Hệ thống kiểm tra trùng lặp văn bản",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_styles()
init_session_state()

try:
    with st.spinner("Đang khởi tạo Sentence-BERT và kho văn bản tham chiếu..."):
        get_system_resources()
except Exception as error:
    st.error(f"Không thể khởi tạo hệ thống: {error}")
    st.info(
        "Ứng dụng đã dừng khởi động nên chưa thể chạy kiểm tra hoặc lưu kết quả. "
        "Nếu model chưa có trong Hugging Face cache, hãy kết nối Internet để "
        "tải model/revision đã cấu hình. Sau khi tải thành công, ứng dụng có "
        "thể dùng snapshot trong cache ở lần chạy tiếp theo. Kiểm tra thêm "
        "HF_HOME/HF_HUB_CACHE và thư viện sentence-transformers nếu lỗi còn tiếp diễn."
    )
    st.stop()


home_page = st.Page(
    "views/home_page.py",
    title="Trang chủ",
    icon="🏠",
    url_path="trang-chu",
    default=True,
)
submit_page = st.Page(
    "views/submit_page.py",
    title="Kiểm tra mới",
    icon="📝",
    url_path="kiem-tra-moi",
)
results_page = st.Page(
    "views/results_page.py",
    title="Kết quả",
    icon="📊",
    url_path="ket-qua",
)
history_page = st.Page(
    "views/history_page.py",
    title="Lịch sử",
    icon="🕘",
    url_path="lich-su",
)
report_page = st.Page(
    "views/report_page.py",
    title="Báo cáo",
    icon="📑",
    url_path="bao-cao",
)
methodology_page = st.Page(
    "views/methodology_page.py",
    title="Phương pháp & đánh giá",
    icon="🔬",
    url_path="phuong-phap-danh-gia",
)

st.session_state["_nav_pages"] = {
    "home": home_page,
    "submit": submit_page,
    "results": results_page,
    "history": history_page,
    "report": report_page,
    "methodology": methodology_page,
}

navigation = st.navigation([
    home_page,
    submit_page,
    results_page,
    history_page,
    report_page,
    methodology_page,
])
navigation.run()
