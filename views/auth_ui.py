"""Shared session checks and Modern Academic Editorial auth layout."""

import streamlit as st

from plagiarism_checker.user_repository import get_user_by_id


def inject_auth_layout():
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {
            display: none !important;
        }
        [data-testid="stMainBlockContainer"],
        section[data-testid="stMain"] .block-container {
            padding-top: 2rem !important;
            padding-bottom: 2.5rem !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] > div {
            background: #FFFFFF;
            border-color: #E2E8F0 !important;
            border-radius: 10px;
        }
        .auth-title {
            font-family: "Source Serif 4 Variable", "Source Serif 4", Georgia, "Times New Roman", serif !important;
            font-size: 1.55rem !important;
            font-weight: 700 !important;
            color: #0F172A !important;
            margin: 0 0 0.25rem 0 !important;
            line-height: 1.25 !important;
        }
        .auth-subtitle {
            font-size: 0.9rem;
            color: #475569;
            margin: 0 0 1rem 0;
            line-height: 1.45;
        }
        .auth-switch-label {
            font-size: 0.88rem;
            color: #475569;
            margin: 0;
            line-height: 1.4;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def current_user():
    user_id = st.session_state.get("authenticated_user_id")
    if user_id is None:
        return None
    user = get_user_by_id(int(user_id))
    if not user or user["trang_thai"] != "active":
        for key in list(st.session_state.keys()):
            if key != "_nav_pages":
                del st.session_state[key]
        return None
    user.pop("mat_khau_bam", None)
    st.session_state["authenticated_user"] = user
    return user


def require_login():
    user = current_user()
    if user is None:
        pages = st.session_state.get("_nav_pages", {})
        if "login" in pages:
            st.switch_page(pages["login"])
        st.stop()
    return user


def require_admin():
    user = require_login()
    if user.get("vai_tro") != "admin":
        st.error("Tài khoản của bạn không có quyền quản trị viên để truy cập Dashboard Admin.")
        pages = st.session_state.get("_nav_pages", {})
        if "home" in pages and st.button("Quay về Trang chủ", type="primary"):
            st.switch_page(pages["home"])
        st.stop()
    return user


def require_standard_user_account():
    """Require a regular user account for personal checking workflows."""
    from plagiarism_checker.access_service import (
        UserFeaturePermissionError,
        require_standard_user,
    )

    user = require_login()
    try:
        require_standard_user(user["ma_nguoi_dung"])
    except UserFeaturePermissionError as error:
        st.error(str(error))
        pages = st.session_state.get("_nav_pages", {})
        if "admin" in pages and st.button("Đi tới Dashboard Admin", type="primary"):
            st.switch_page(pages["admin"])
        st.stop()
    return user


def require_warehouse_manager():
    """Compatibility guard: warehouse management is an admin capability."""
    return require_admin()


def logout():
    keep = {"_nav_pages"}
    for key in list(st.session_state.keys()):
        if key not in keep:
            del st.session_state[key]
    st.rerun()
