"""Trang Đăng ký tài khoản — Modern Academic Editorial."""

import streamlit as st

from plagiarism_checker.user_service import UserInputError, register
from views.auth_ui import current_user, inject_auth_layout
from views.ui_shared import navigate_to, render_top_navbar


def render_register_page() -> None:
    actor = current_user()
    if actor and actor.get("vai_tro") == "admin":
        st.error("Tài khoản quản trị không được đăng ký tài khoản mới.")
        st.stop()
    render_top_navbar(active_key="register")
    inject_auth_layout()

    st.markdown("<div class='auth-shell-marker'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            "<div class='editorial-eyebrow'>Tạo tài khoản mới</div>"
            "<h2 style='margin:0 0 0.25rem 0;'>Đăng ký tài khoản</h2>",
            unsafe_allow_html=True,
        )
        st.caption("Tài khoản mới được cấp vai trò người dùng tiêu chuẩn (user).")

        with st.form("register_form"):
            username = st.text_input("Tên đăng nhập", placeholder="vd: sinhvien_cntt")
            email = st.text_input("Email", placeholder="vd: email@truong.edu.vn")
            display_name = st.text_input("Tên hiển thị", placeholder="Họ và tên hoặc bút danh")
            password = st.text_input("Mật khẩu", type="password", help="Ít nhất 10 ký tự.")
            confirmation = st.text_input("Xác nhận mật khẩu", type="password")
            submitted = st.form_submit_button("Đăng ký", type="primary", width="stretch")

        if submitted:
            try:
                register(
                    username, email, display_name, password, confirmation,
                    acting_user_id=actor["ma_nguoi_dung"] if actor else None,
                )
            except (UserInputError, PermissionError) as error:
                st.error(str(error))
            else:
                st.success("Tạo tài khoản thành công. Bạn có thể đăng nhập ngay bây giờ.")

        st.divider()
        c1, c2 = st.columns([1.6, 1.4])
        with c1:
            st.caption("Đã có tài khoản?")
        with c2:
            if st.button("Quay lại đăng nhập", key="register_to_login", width="stretch"):
                navigate_to("login")


if __name__ == "__main__":
    render_register_page()
