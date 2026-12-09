"""Dashboard cho Admin — Trung tâm quản trị hệ thống, tài khoản, kho tài liệu và giám sát."""

import html

import pandas as pd
import streamlit as st

from plagiarism_checker import user_repository
from plagiarism_checker.reference_service import (
    get_warehouse_overview_stats,
    list_reference_documents,
)
from plagiarism_checker.semantic_matching import MODEL_NAME
from views.analysis_charts import admin_activity_chart, show_figure
from views.auth_ui import require_admin
from views.ui_shared import (
    STATUS_LABELS,
    format_source,
    navigate_to,
    render_page_header,
)


def render_admin_dashboard_page() -> None:
    admin_user = require_admin()

    render_page_header(
        "Dashboard Quản trị viên",
        "Trung tâm quản lý tài khoản người dùng, phân quyền, kho tài liệu tham chiếu "
        "và giám sát nhật ký kiểm tra toàn hệ thống.",
        eyebrow="Admin Console · Quản trị & Vận hành",
    )

    notice = st.session_state.pop("admin_account_notice", None)
    if notice:
        st.success(notice)

    stats = user_repository.get_admin_system_stats()
    wh_stats = get_warehouse_overview_stats(admin_user["ma_nguoi_dung"])

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Tổng tài khoản", f"{stats['total_users']}", delta=f"{stats['active_users']} hoạt động")
    k2.metric(
        "Tổng lượt kiểm tra",
        f"{stats['total_checks']}",
        delta=f"{stats['success_checks']} hoàn thành · TB {stats['avg_overlap']:.1f}%",
    )
    k3.metric(
        "Tài liệu tham chiếu",
        f"{wh_stats['total_docs']}",
        delta=f"{wh_stats['active_docs']} kích hoạt · {wh_stats['inactive_docs']} ngừng",
    )
    k4.metric(
        "Tổng phiên bản kho",
        f"{wh_stats['total_versions']}",
        delta=f"{wh_stats['indexed_active_segments']} đoạn có vector",
    )

    st.write("")

    tab_overview, tab_users, tab_checks = st.tabs([
        ":material/dashboard: Tổng quan & Hoạt động",
        ":material/manage_accounts: Quản lý tài khoản & Phân quyền",
        ":material/bar_chart: Giám sát & Thống kê kiểm tra",
    ], key="admin_dashboard_tabs", on_change="rerun")

    with tab_overview:
        left_col, right_col = st.columns(2, gap="large")
        with left_col:
            st.subheader("Phiên kiểm tra gần đây")
            recent_checks = user_repository.list_recent_checks_admin(limit=5)
            if not recent_checks:
                st.info("Chưa có phiên kiểm tra nào được ghi nhận.")
            else:
                for chk in recent_checks:
                    with st.container(border=True):
                        st.markdown(
                            f"**#{chk['ma_lan_kiem_tra']}** · {html.escape(chk['ten_hien_thi'])} "
                            f"(`{html.escape(chk['ten_dang_nhap'])}`)"
                        )
                        st.caption(
                            f"{chk['thoi_gian']} · "
                            f"{format_source(chk['loai_nguon_dau_vao'], chk['ten_tap_tin_dau_vao'])} · "
                            f"Trùng lặp: **{chk['diem_tong_the']:.2f}%** · {chk['thoi_gian_xu_ly_ms']} ms"
                        )

        with right_col:
            st.subheader("Tài liệu kho cập nhật gần đây")
            recent_docs = list_reference_documents(admin_user["ma_nguoi_dung"], limit=5)
            if not recent_docs:
                st.info("Kho tài liệu tham chiếu hiện đang trống.")
            else:
                for doc in recent_docs:
                    is_active = doc["dang_hoat_dong"] == 1
                    pill_cls = "low" if is_active else "high"
                    pill_txt = "Đang kích hoạt" if is_active else "Ngừng sử dụng"
                    with st.container(border=True):
                        c_info, c_badge = st.columns([2.3, 1.1])
                        with c_info:
                            st.markdown(f"**#{doc['ma_tai_lieu']} · {html.escape(doc['tieu_de'])}**")
                            st.caption(
                                f"v{doc['so_phien_ban_hien_tai']} ({doc['so_phien_ban_hien_co']} bản) · "
                                f"Nguồn: `{doc['loai_nguon']}` · {doc['ngay_cap_nhat']}"
                            )
                        with c_badge:
                            st.markdown(
                                f"<div style='text-align:right; padding-top:0.2rem;'>"
                                f"<span class='severity-pill {pill_cls}'>{pill_txt}</span>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

        st.divider()
        with st.container(border=True):
            st.markdown(
                f"**Thông số vận hành:** Mô hình ngữ nghĩa `{MODEL_NAME}` · "
                f"Thời gian xử lý trung bình `{stats['avg_latency_ms']:.0f} ms` · "
                f"Số quản trị viên `{stats['admin_users']}` · "
                f"Lượt thất bại `{stats['failed_checks']}`"
            )

    with tab_users:
        f1, f2, f3 = st.columns([2.0, 1.0, 1.0])
        with f1:
            query = st.text_input(
                "Tìm kiếm tài khoản",
                placeholder="Tên đăng nhập, tên hiển thị hoặc email...",
                key="admin_user_search",
            )
        with f2:
            role_opt = st.selectbox(
                "Vai trò",
                options=["Tất cả", "admin", "user"],
                key="admin_role_filter",
            )
        with f3:
            status_opt = st.selectbox(
                "Trạng thái",
                options=["Tất cả", "active", "disabled"],
                key="admin_status_filter",
            )

        users = user_repository.list_users_with_stats(
            search=query,
            role_filter="all" if role_opt == "Tất cả" else role_opt,
            status_filter="all" if status_opt == "Tất cả" else status_opt,
        )

        if not users:
            st.info("Không tìm thấy tài khoản nào phù hợp với điều kiện lọc.")
        else:
            users_df = pd.DataFrame([
                {
                    "ID": u["ma_nguoi_dung"],
                    "Tên đăng nhập": u["ten_dang_nhap"],
                    "Tên hiển thị": u["ten_hien_thi"],
                    "Email": u["email"] or "—",
                    "Vai trò": user_repository.ROLE_LABELS.get(u["vai_tro"], u["vai_tro"]),
                    "Trạng thái": "Hoạt động" if u["trang_thai"] == "active" else "Vô hiệu hóa",
                    "Lượt kiểm tra": u["so_luot_kiem_tra"],
                    "Trùng lặp TB (%)": u["diem_tb"],
                    "Đăng nhập cuối": u["lan_dang_nhap_cuoi"] or "Chưa đăng nhập",
                }
                for u in users
            ])
            st.dataframe(users_df, width="stretch", hide_index=True)

            st.subheader("Thao tác quản trị tài khoản")
            with st.container(border=True):
                options = {
                    u["ma_nguoi_dung"]: u
                    for u in users
                }
                selected_id = st.selectbox(
                    "Chọn tài khoản để thay đổi quyền hoặc trạng thái",
                    options=list(options),
                    format_func=lambda uid: f"#{uid} · {options[uid]['ten_dang_nhap']}",
                    key="admin_selected_user",
                )
                target = options[selected_id]
                is_self = target["ma_nguoi_dung"] == admin_user["ma_nguoi_dung"]

                act1, act2 = st.columns(2)
                with act1:
                    next_status = "disabled" if target["trang_thai"] == "active" else "active"
                    status_btn_label = (
                        "Vô hiệu hóa tài khoản" if next_status == "disabled" else "Kích hoạt tài khoản"
                    )
                    if st.button(
                        status_btn_label,
                        icon=":material/block:" if next_status == "disabled" else ":material/check_circle:",
                        key="admin_toggle_status_btn",
                        disabled=is_self and next_status == "disabled",
                        width="stretch",
                    ):
                        try:
                            user_repository.set_user_status(
                                target["ma_nguoi_dung"],
                                next_status,
                                admin_user["ma_nguoi_dung"],
                            )
                        except user_repository.UserRepositoryError as error:
                            st.error(str(error))
                        else:
                            st.session_state["admin_account_notice"] = "Đã cập nhật trạng thái tài khoản."
                            st.rerun()

                with act2:
                    role_choices = list(user_repository.VALID_ROLES)
                    current_role_idx = (
                        role_choices.index(target["vai_tro"])
                        if target["vai_tro"] in role_choices
                        else 0
                    )
                    chosen_role = st.selectbox(
                        "Chọn vai trò mới",
                        options=role_choices,
                        index=current_role_idx,
                        format_func=lambda r: f"{user_repository.ROLE_LABELS.get(r, r)} ({r})",
                        key=f"admin_role_select_{target['ma_nguoi_dung']}",
                    )
                    if st.button(
                        "Cập nhật vai trò",
                        icon=":material/manage_accounts:",
                        key="admin_update_role_btn",
                        disabled=(chosen_role == target["vai_tro"]) or (is_self and chosen_role != "admin"),
                        width="stretch",
                    ):
                        try:
                            user_repository.set_user_role(
                                target["ma_nguoi_dung"],
                                chosen_role,
                                admin_user["ma_nguoi_dung"],
                            )
                        except user_repository.UserRepositoryError as error:
                            st.error(str(error))
                        else:
                            st.session_state["admin_account_notice"] = "Đã cập nhật vai trò tài khoản."
                            st.rerun()

    with tab_checks:
        st.subheader("Nhật ký các lượt kiểm tra toàn hệ thống")
        cf1, cf2, cf3 = st.columns([2.0, 1.0, 1.0])
        with cf1:
            chk_query = st.text_input(
                "Tìm kiếm phiên kiểm tra",
                placeholder="Mã lượt kiểm tra, tên đăng nhập, tên tệp...",
                key="admin_check_search",
            )
        with cf2:
            chk_status = st.selectbox(
                "Trạng thái xử lý",
                options=["Tất cả", "success", "failed", "pending"],
                key="admin_check_status_filter",
            )
        with cf3:
            chk_source = st.selectbox(
                "Nguồn đầu vào",
                options=["Tất cả", "paste", "upload"],
                key="admin_check_source_filter",
            )

        recent_checks = user_repository.list_recent_checks_admin(
            limit=200,
            search_query=chk_query,
            status_filter="all" if chk_status == "Tất cả" else chk_status,
            source_filter="all" if chk_source == "Tất cả" else chk_source,
        )
        if not recent_checks:
            st.info("Không có lượt kiểm tra nào phù hợp với điều kiện lọc.")
        else:
            with st.container(border=True):
                st.markdown("**Lượt kiểm tra theo ngày**")
                show_figure(
                    admin_activity_chart(recent_checks), "admin_check_activity",
                    "Biểu đồ cột số lượt kiểm tra mỗi ngày, chia theo trạng thái xử lý.",
                )
                st.caption("Tính trên tối đa 200 lượt gần nhất phù hợp với bộ lọc bên trên.")
            checks_df = pd.DataFrame([
                {
                    "Mã": c["ma_lan_kiem_tra"],
                    "Người dùng": f"{c['ten_hien_thi']} ({c['ten_dang_nhap']})",
                    "Thời gian": c["thoi_gian"],
                    "Nguồn": format_source(c["loai_nguon_dau_vao"], c["ten_tap_tin_dau_vao"]),
                    "Trạng thái": STATUS_LABELS.get(c["trang_thai"], c["trang_thai"]),
                    "Trùng lặp (%)": c["diem_tong_the"],
                    "Thời gian xử lý (ms)": c["thoi_gian_xu_ly_ms"],
                }
                for c in recent_checks
            ])
            st.dataframe(checks_df, width="stretch", hide_index=True)


if __name__ == "__main__":
    render_admin_dashboard_page()
