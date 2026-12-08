"""Trang 1: Trang chủ — Tổng quan hệ thống kiểm tra trùng lặp văn bản học thuật."""

import streamlit as st

from plagiarism_checker.history_service import list_personal_check_history
from plagiarism_checker.semantic_matching import MODEL_NAME
from views.ui_shared import (
    classify_overall_level,
    format_source,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)
from views.auth_ui import require_standard_user_account


def render_home_page() -> None:
    user = require_standard_user_account()
    resources = get_system_resources()
    render_sidebar_summary(resources, active_key="home")

    render_page_header(
        "Hệ thống kiểm tra trùng lặp văn bản",
        "Nền tảng hỗ trợ rà soát tính nguyên bản cho văn bản tiếng Việt bằng phương pháp lai "
        "giữa so khớp từ vựng (TF-IDF) và đối chiếu ngữ nghĩa sâu (Sentence-BERT).",
        eyebrow="Trang chủ · Modern Academic Editorial",
    )

    try:
        recent_records = list_personal_check_history(user_id=user["ma_nguoi_dung"], status="all")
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
    k1.metric("Kho tài liệu tham chiếu", f"{len(catalog)} văn bản")
    k2.metric("Số lượt đã kiểm tra", f"{total_checks}")
    k3.metric(
        "Tỷ lệ trùng lặp TB",
        f"{avg_overlap:.2f}%" if total_checks > 0 else "Chưa có dữ liệu",
    )
    k4.metric("Mô hình ngữ nghĩa", MODEL_NAME.split("/")[-1])

    st.write("")

    cta1, cta2, cta3, cta4 = st.columns(4)
    with cta1:
        if st.button("Kiểm tra mới", type="primary", width="stretch"):
            navigate_to("submit")
    with cta2:
        if st.button("Xem kết quả", width="stretch"):
            navigate_to("results")
    with cta3:
        if st.button("Xuất báo cáo", width="stretch"):
            navigate_to("report")
    with cta4:
        if st.button("Phương pháp & đánh giá", width="stretch"):
            navigate_to("methodology")

    st.divider()

    st.subheader("Kiến trúc xử lý và chuẩn mực phân tầng")
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        st.markdown(
            """
            <div class="academic-card">
                <div class="academic-card-kicker">Giai đoạn 01</div>
                <h3>Tiền xử lý & tách câu</h3>
                <p>
                    Chuẩn hóa văn bản về Unicode NFC, tách câu giữ nguyên vị trí ký tự gốc
                    và phân tách từ tiếng Việt bằng <code>underthesea</code> để bảo toàn cụm từ ghép.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="academic-card">
                <div class="academic-card-kicker">Giai đoạn 02</div>
                <h3>So khớp lai TF-IDF & SBERT</h3>
                <p>
                    Kết hợp độ tương đồng bề mặt (TF-IDF Cosine) với độ tương đồng ngữ nghĩa
                    (Sentence-BERT Cosine) theo trọng số cấu hình <code>α</code> nhằm phát hiện cả sao chép trực tiếp lẫn diễn đạt lại.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div class="academic-card">
                <div class="academic-card-kicker">Giai đoạn 03</div>
                <h3>Phân tầng & lưu vết</h3>
                <p>
                    Phân tầng 3 mức độ: <strong style="color:#0F766E;">Thấp (&lt; 20%)</strong>,
                    <strong style="color:#B45309;">Trung bình (20%–50%)</strong> và
                    <strong style="color:#B91C1C;">Cao (≥ 50%)</strong>; lưu trữ SQLite và xuất báo cáo chuẩn hóa.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()
    st.subheader("Các lượt kiểm tra gần đây")

    if not recent_records:
        with st.container(border=True):
            st.info(
                "Chưa có lượt kiểm tra nào được lưu trong cơ sở dữ liệu. "
                "Hãy chọn **Kiểm tra mới** để bắt đầu phân tích văn bản đầu tiên."
            )
    else:
        for record in recent_records[:5]:
            check_id = record["ma_lan_kiem_tra"]
            score_pct = float(record["diem_tong_the"])
            _, level_label, level_color = classify_overall_level(score_pct)
            snippet = " ".join(record["van_ban_goc_dau_vao"].split())
            if len(snippet) > 120:
                snippet = f"{snippet[:120]}..."

            with st.container(border=True):
                col_info, col_score, col_action = st.columns([3.0, 1.2, 1.0])
                with col_info:
                    st.markdown(
                        f"**Lần kiểm tra #{check_id}** · "
                        f"{record['ngay_hoan_thanh'] or record['ngay_tao']} · "
                        f"`{format_source(record['loai_nguon_dau_vao'], record['ten_tap_tin_dau_vao'])}`"
                    )
                    st.caption(snippet)
                with col_score:
                    st.markdown(
                        f"<div style='font-size:1.25rem; font-weight:700; color:{level_color};'>"
                        f"{score_pct:.2f}%</div>"
                        f"<div style='font-size:0.78rem; color:#475569;'>{level_label.split(' — ')[0]}</div>",
                        unsafe_allow_html=True,
                    )
                with col_action:
                    if st.button("Mở kết quả", key=f"home_open_{check_id}", width="stretch"):
                        st.session_state["selected_check_id"] = check_id
                        st.session_state.pop("active_check_result", None)
                        navigate_to("results")


if __name__ == "__main__":
    render_home_page()
