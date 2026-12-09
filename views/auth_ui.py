"""Shared session checks and Modern Academic Editorial auth layout."""

from datetime import datetime, timedelta, timezone
from secrets import token_hex

import streamlit as st

from plagiarism_checker import browser_sessions
from plagiarism_checker.user_repository import get_user_by_id


COOKIE_NAME = "text_similarity_session"


def sync_browser_session() -> None:
    """Read the cookie before constructing routes and send pending cookie changes."""
    state = st.session_state
    if not state.get("_browser_session_checked"):
        state["_browser_session_checked"] = True
        token = st.context.cookies.get(COOKIE_NAME)
        if isinstance(token, str) and browser_sessions.get_session_user(token) is not None:
            state["_browser_session_token"] = token

    pending = state.get("_browser_session_cookie")
    if pending is not None:
        # Keep this command mounted across reruns until the browser acknowledges it.
        from extra_streamlit_components.CookieManager import _component_func

        token, command_id = pending
        max_age = browser_sessions.SESSION_SECONDS if token else 0
        acknowledged = _component_func(
            method="set", cookie=COOKIE_NAME, value=token,
            options={
                "path": "/", "secure": True, "sameSite": "lax", "maxAge": max_age,
                "expires": (datetime.now(timezone.utc) + timedelta(seconds=max_age)).isoformat(),
            },
            key=f"browser_session_cookie_{command_id}", default=False,
        )
        if acknowledged:
            state.pop("_browser_session_cookie", None)


def start_browser_session(user: dict) -> None:
    token = browser_sessions.issue_session(user["ma_nguoi_dung"])
    st.session_state["_browser_session_token"] = token
    st.session_state["_browser_session_cookie"] = (token, token_hex(8))
    st.session_state["authenticated_user_id"] = user["ma_nguoi_dung"]
    st.session_state.pop("active_check_result", None)
    st.session_state.pop("selected_check_id", None)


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
    token = st.session_state.get("_browser_session_token")
    user_id = browser_sessions.get_session_user(token) if token else st.session_state.get("authenticated_user_id")
    user = get_user_by_id(int(user_id)) if user_id is not None else None
    if not user or user["trang_thai"] != "active":
        if token or user_id is not None:
            _clear_auth_session()
        return None
    user.pop("mat_khau_bam", None)
    st.session_state["authenticated_user_id"] = user["ma_nguoi_dung"]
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
        if "home" in pages and st.button("Quay về Trang chủ", icon=":material/home:", type="primary"):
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
        if "admin" in pages and st.button("Đi tới Dashboard Admin", icon=":material/shield:", type="primary"):
            st.switch_page(pages["admin"])
        st.stop()
    return user


def require_warehouse_manager():
    """Compatibility guard: warehouse management is an admin capability."""
    return require_admin()


def _clear_auth_session() -> None:
    token = st.session_state.get("_browser_session_token")
    if token:
        browser_sessions.revoke_session(token)
    keep = {"_nav_pages"}
    for key in list(st.session_state.keys()):
        if key not in keep:
            del st.session_state[key]
    st.session_state["_browser_session_checked"] = True
    if token:
        st.session_state["_browser_session_cookie"] = ("", token_hex(8))


def logout():
    _clear_auth_session()
    st.rerun()
