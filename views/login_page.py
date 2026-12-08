"""Trang Đăng nhập — Modern Academic Editorial."""

import streamlit as st

from plagiarism_checker.user_service import login
from views.auth_ui import inject_auth_layout
from views.ui_shared import navigate_to, render_top_navbar


def render_login_page() -> None:
    render_top_navbar(active_key="login")
    inject_auth_layout()

    st.markdown("<div class='auth-shell-marker'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            "<div class='editorial-eyebrow'>Xác thực tài khoản</div>"
            "<h2 style='margin:0 0 0.25rem 0;'>Đăng nhập hệ thống</h2>",
            unsafe_allow_html=True,
        )
        st.caption("Đăng nhập để sử dụng công cụ đối chiếu văn bản và quản lý lịch sử cá nhân.")

        with st.form("login_form"):
            username = st.text_input("Tên đăng nhập", placeholder="Nhập tên đăng nhập...")
            password = st.text_input("Mật khẩu", type="password", placeholder="Nhập mật khẩu...")
            submitted = st.form_submit_button("Đăng nhập", type="primary", width="stretch")

        if submitted:
            user, error = login(username, password)
            if error:
                st.error(error)
            else:
                st.session_state["authenticated_user_id"] = user["ma_nguoi_dung"]
                st.session_state["authenticated_user"] = user
                st.session_state.pop("active_check_result", None)
                st.session_state.pop("selected_check_id", None)
                st.rerun()

        st.divider()
        c1, c2 = st.columns([1.6, 1.4])
        with c1:
            st.caption("Chưa có tài khoản?")
        with c2:
            if st.button("Tạo tài khoản mới", key="login_to_register", width="stretch"):
                navigate_to("register")


if __name__ == "__main__":
    render_login_page()
