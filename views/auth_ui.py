"""Shared session checks and Modern Academic Editorial auth layout."""

import streamlit as st

from plagiarism_checker.user_repository import get_user_by_id


def inject_auth_layout():
    st.markdown(
        """
        <style>
        section[data-testid="stMain"] .auth-shell-marker + div[data-testid="stVerticalBlockBorderWrapper"] {
            max-width: 480px;
            margin: 1.5rem auto 2.5rem auto;
            background: #FFFFFF;
            border: 1px solid #E2E8F0 !important;
            border-top: 3px solid #1E3A8A !important;
            border-radius: 10px;
            padding: 1.35rem 1.5rem;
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


def logout():
    keep = {"_nav_pages"}
    for key in list(st.session_state.keys()):
        if key not in keep:
            del st.session_state[key]
    st.rerun()
