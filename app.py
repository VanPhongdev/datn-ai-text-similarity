import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from views.ui_shared import (
    init_session_state,
    inject_custom_styles,
)
from views.auth_ui import current_user


st.set_page_config(
    page_title="ĐATN - Hệ thống kiểm tra trùng lặp văn bản",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_styles()
init_session_state()

active_account = current_user()
active_role = active_account.get("vai_tro") if active_account else None

home_page = st.Page(
    "views/home_page.py",
    title="Trang chủ",
    icon="🏠",
    url_path="trang-chu",
    default=(active_role == "user"),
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
login_page = st.Page(
    "views/login_page.py",
    title="Đăng nhập",
    icon="🔐",
    url_path="dang-nhap",
    default=(active_role is None),
)
register_page = st.Page("views/register_page.py", title="Đăng ký", icon="📝", url_path="dang-ky")
profile_page = st.Page("views/profile_page.py", title="Profile", icon="👤", url_path="tai-khoan")
warehouse_page = st.Page("views/warehouse_page.py", title="Quản lý kho tài liệu", icon="🗄️", url_path="quan-ly-kho")
admin_page = st.Page(
    "views/admin_dashboard_page.py",
    title="Dashboard Admin",
    icon="🛡️",
    url_path="quan-tri",
    default=(active_role == "admin"),
)

st.session_state["_nav_pages"] = {
    "home": home_page,
    "submit": submit_page,
    "results": results_page,
    "history": history_page,
    "report": report_page,
    "methodology": methodology_page,
    "login": login_page,
    "register": register_page,
    "profile": profile_page,
    "warehouse": warehouse_page,
    "admin": admin_page,
}

if active_account is None:
    navigation = st.navigation([login_page, register_page])
elif active_role == "admin":
    navigation = st.navigation([
        admin_page, warehouse_page, methodology_page, profile_page,
    ])
else:
    navigation = st.navigation([
        home_page, submit_page, results_page, history_page, report_page,
        methodology_page, profile_page,
    ])
navigation.run()
