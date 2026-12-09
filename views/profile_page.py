"""Trang Profile — Thông tin tài khoản, bảo mật và thống kê cá nhân."""

import streamlit as st

from plagiarism_checker.history_service import list_personal_check_history
from plagiarism_checker.user_service import UserInputError, change_password, update_profile
from views.auth_ui import logout, require_login
from views.ui_shared import (
    navigate_to,
    render_page_header,
)


def render_profile_page() -> None:
    user = require_login()
    notice = st.session_state.pop("profile_update_notice", None)

    render_page_header(
        "Hồ sơ tài khoản",
        "Quản lý thông tin cá nhân, cập nhật mật khẩu và theo dõi thống kê hoạt động kiểm tra của bạn.",
        eyebrow="Tài khoản · Hồ sơ & Bảo mật",
    )
    if notice:
        st.success(notice)

    my_checks = []
    if user.get("vai_tro") == "user":
        try:
            my_checks = list_personal_check_history(
                user_id=user["ma_nguoi_dung"], status="all"
            )
        except Exception:
            my_checks = []

    total_checks = len(my_checks)
    avg_score = (
        sum(float(r["diem_tong_the"]) for r in my_checks) / total_checks
        if total_checks > 0
        else 0.0
    )
    last_login = user.get("lan_dang_nhap_cuoi") or "Phiên hiện tại"
    role_map = {
        "admin": "Quản trị viên (Admin)",
        "user": "Người dùng (User)",
    }
    role_label = role_map.get(user["vai_tro"], user["vai_tro"])

    if user.get("vai_tro") == "admin":
        k1, k2 = st.columns(2)
        k1.metric("Vai trò tài khoản", role_label)
        k2.metric("Đăng nhập gần nhất", str(last_login))
    else:
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Vai trò tài khoản", role_label)
        k2.metric("Số lượt đã kiểm tra", f"{total_checks}")
        k3.metric("Tỷ lệ trùng lặp TB", f"{avg_score:.2f}%" if total_checks > 0 else "—")
        k4.metric("Đăng nhập gần nhất", str(last_login))

    st.write("")

    left_col, right_col = st.columns(2, gap="large")

    with left_col:
        st.subheader("Thông tin cá nhân")
        with st.form("profile_form"):
            st.text_input("Tên đăng nhập", value=user["ten_dang_nhap"], disabled=True)
            display_name = st.text_input("Tên hiển thị", value=user["ten_hien_thi"])
            email = st.text_input("Email", value=user["email"] or "")
            st.text_input("Trạng thái", value="Đang hoạt động" if user["trang_thai"] == "active" else "Vô hiệu hóa", disabled=True)
            st.text_input("Ngày tạo tài khoản", value=str(user["ngay_tao"]), disabled=True)
            submitted = st.form_submit_button("Lưu thông tin", icon=":material/save:", type="primary", width="stretch")

        if submitted:
            try:
                updated = update_profile(user["ma_nguoi_dung"], display_name, email)
            except UserInputError as error:
                st.error(str(error))
            else:
                updated.pop("mat_khau_bam", None)
                st.session_state["authenticated_user"] = updated
                st.session_state["profile_update_notice"] = "Đã cập nhật thông tin tài khoản."
                st.rerun()

    with right_col:
        st.subheader("Đổi mật khẩu")
        with st.form("password_form"):
            old_password = st.text_input("Mật khẩu hiện tại", type="password")
            new_password = st.text_input("Mật khẩu mới", type="password", help="Ít nhất 10 ký tự.")
            confirmation = st.text_input("Xác nhận mật khẩu mới", type="password")
            password_submitted = st.form_submit_button("Đổi mật khẩu", icon=":material/lock:", type="primary", width="stretch")

        if password_submitted:
            try:
                change_password(user["ma_nguoi_dung"], old_password, new_password, confirmation)
            except UserInputError as error:
                st.error(str(error))
            else:
                st.success("Đã đổi mật khẩu thành công.")

        st.write("")
        with st.container(border=True):
            st.markdown("**Phiên làm việc**")
            st.caption("Bạn có thể đăng xuất để chuyển đổi sang tài khoản khác.")
            if st.button("Đăng xuất khỏi hệ thống", icon=":material/logout:", key="profile_logout_btn", width="stretch"):
                logout()

    if user.get("vai_tro") == "admin":
        st.divider()
        with st.container(border=True):
            c1, c2 = st.columns([3.0, 1.2])
            with c1:
                st.markdown("**Khu vực Quản lý kho tài liệu tham chiếu**")
                st.caption("Thêm tài liệu tham chiếu, tạo phiên bản mới và kích hoạt/ngừng sử dụng tài liệu trong kho so khớp.")
            with c2:
                if st.button("Mở Quản lý kho", icon=":material/folder_open:", type="primary", width="stretch"):
                    navigate_to("warehouse")

    if user.get("vai_tro") == "admin":
        st.divider()
        with st.container(border=True):
            c1, c2 = st.columns([3.0, 1.2])
            with c1:
                st.markdown("**Khu vực Quản trị viên**")
                st.caption("Quản lý danh sách người dùng, phân quyền vai trò và giám sát toàn bộ lượt kiểm tra trong hệ thống.")
            with c2:
                if st.button("Mở Dashboard Admin", icon=":material/shield:", type="primary", width="stretch"):
                    navigate_to("admin")


if __name__ == "__main__":
    render_profile_page()
