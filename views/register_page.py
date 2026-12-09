"""Trang Đăng ký tài khoản — Modern Academic Editorial."""

import streamlit as st

from plagiarism_checker.user_service import UserInputError, register
from views.auth_ui import inject_auth_layout
from views.ui_shared import navigate_to


def render_register_page() -> None:
    inject_auth_layout()

    _, mid_col, _ = st.columns([0.75, 1.9, 0.75])
    with mid_col:
        with st.container(border=True):
            st.markdown(
                "<h2 class='auth-title'>Đăng ký tài khoản</h2>"
                "<p class='auth-subtitle'>Tạo tài khoản để kiểm tra văn bản và lưu lịch sử của bạn.</p>",
                unsafe_allow_html=True,
            )

            with st.form("register_form"):
                username = st.text_input("Tên đăng nhập", placeholder="vd: sinhvien_cntt")
                email = st.text_input("Email", placeholder="vd: email@truong.edu.vn")
                display_name = st.text_input("Tên hiển thị", placeholder="Họ và tên hoặc bút danh")
                p1, p2 = st.columns(2)
                with p1:
                    password = st.text_input("Mật khẩu", type="password", help="Ít nhất 8 ký tự.")
                with p2:
                    confirmation = st.text_input("Xác nhận mật khẩu", type="password")
                submitted = st.form_submit_button("Đăng ký", icon=":material/person_add:", type="primary", width="stretch")

            if submitted:
                try:
                    register(username, email, display_name, password, confirmation, acting_user_id=None)
                except UserInputError as error:
                    st.error(str(error))
                else:
                    st.success("Tạo tài khoản thành công. Bạn có thể đăng nhập ngay bây giờ.")

            c1, c2 = st.columns([1.25, 1.35], vertical_alignment="center")
            with c1:
                st.markdown("<p class='auth-switch-label'>Đã có tài khoản?</p>", unsafe_allow_html=True)
            with c2:
                if st.button("Đăng nhập", icon=":material/login:", key="register_to_login", width="stretch"):
                    navigate_to("login")


if __name__ == "__main__":
    render_register_page()
