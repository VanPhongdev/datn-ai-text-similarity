"""Trang chủ — Tổng quan tối giản cho người dùng cuối."""

import streamlit as st

from plagiarism_checker.history_repository import list_check_history
from plagiarism_checker.semantic_matching import MODEL_NAME
from views.auth_ui import require_standard_user_account
from views.ui_shared import (
    classify_overall_level,
    format_source,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)


def render_home_page() -> None:
    user = require_standard_user_account()
    resources = get_system_resources()
    render_sidebar_summary(resources, active_key="home")

    render_page_header(
        "Trang chủ",
        "Đối chiếu tính nguyên bản của văn bản tiếng Việt bằng TF-IDF và Sentence-BERT.",
        eyebrow="Hệ thống kiểm tra trùng lặp",
    )

    try:
        recent_records = list_check_history(status="all", user_id=user["ma_nguoi_dung"])
    except Exception:
        recent_records = []

    catalog = resources.get("reference_catalog", [])
    total_checks = len(recent_records)
    avg_overlap = (
        sum(float(r["diem_tong_the"]) for r in recent_records) / total_checks
        if total_checks > 0
        else 0.0
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Kho tham chiếu", f"{len(catalog)} văn bản")
    k2.metric("Lượt đã kiểm tra", f"{total_checks}")
    k3.metric("Trùng lặp trung bình", f"{avg_overlap:.2f}%" if total_checks > 0 else "—")
    k4.metric("Mô hình", MODEL_NAME.split("/")[-1])

    st.write("")
    head_col, cta_col = st.columns([3.5, 1.2])
    with head_col:
        st.subheader("Lượt kiểm tra gần đây")
    with cta_col:
        if st.button("Kiểm tra mới", type="primary", width="stretch"):
            navigate_to("submit")

    if not recent_records:
        st.info("Chưa có lượt kiểm tra nào. Nhấn **Kiểm tra mới** để bắt đầu.")
        return

    for record in recent_records[:5]:
        check_id = record["ma_lan_kiem_tra"]
        score_pct = float(record["diem_tong_the"])
        _, level_label, level_color = classify_overall_level(score_pct)
        snippet = " ".join(record["van_ban_goc_dau_vao"].split())
        if len(snippet) > 120:
            snippet = f"{snippet[:120]}..."

        with st.container(border=True):
            col_info, col_score, col_action = st.columns([3.2, 1.1, 0.9])
            with col_info:
                st.markdown(
                    f"**#{check_id}** · {record['ngay_hoan_thanh'] or record['ngay_tao']} · "
                    f"`{format_source(record['loai_nguon_dau_vao'], record['ten_tap_tin_dau_vao'])}`"
                )
                st.caption(snippet)
            with col_score:
                st.markdown(
                    f"<div style='font-size:1.2rem; font-weight:700; color:{level_color};'>"
                    f"{score_pct:.2f}%</div>"
                    f"<div style='font-size:0.76rem; color:#475569;'>{level_label.split(' — ')[0]}</div>",
                    unsafe_allow_html=True,
                )
            with col_action:
                if st.button("Xem kết quả", key=f"home_open_{check_id}", width="stretch"):
                    st.session_state["selected_check_id"] = check_id
                    st.session_state.pop("active_check_result", None)
                    navigate_to("results")


if __name__ == "__main__":
    render_home_page()
