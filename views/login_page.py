"""Trang Đăng nhập — Modern Academic Editorial."""

import streamlit as st

from plagiarism_checker.user_service import login
from views.auth_ui import inject_auth_layout
from views.ui_shared import navigate_to


def render_login_page() -> None:
    inject_auth_layout()

    _, mid_col, _ = st.columns([0.85, 1.7, 0.85])
    with mid_col:
        with st.container(border=True):
            st.markdown(
                "<div class='editorial-eyebrow'>AI Text Similarity · ĐATN</div>"
                "<h2 class='auth-title'>Đăng nhập hệ thống</h2>"
                "<p class='auth-subtitle'>Đăng nhập để đối chiếu văn bản và quản lý lịch sử kiểm tra.</p>",
                unsafe_allow_html=True,
            )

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

            c1, c2 = st.columns([1.25, 1.35], vertical_alignment="center")
            with c1:
                st.markdown("<p class='auth-switch-label'>Chưa có tài khoản?</p>", unsafe_allow_html=True)
            with c2:
                if st.button("Tạo tài khoản mới", key="login_to_register", width="stretch"):
                    navigate_to("register")


if __name__ == "__main__":
    render_login_page()
