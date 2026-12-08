"""Trang 2: Hiển thị kết quả kiểm tra, tỷ lệ trùng lặp tổng thể và các đoạn nghi ngờ."""

import pandas as pd
import streamlit as st

from plagiarism_checker.history_service import (
    get_personal_check_detail,
    get_latest_personal_check_id,
)
from views.ui_shared import (
    STATUS_LABELS,
    build_highlighted_html,
    classify_overall_level,
    format_category,
    format_source,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)
from views.auth_ui import require_standard_user_account


def _severity_label(severity: str, flagged: int) -> str:
    if flagged != 1:
        return "Bình thường"
    if severity == "high":
        return "Nghi ngờ cao"
    return "Nghi ngờ trung bình"


def _load_active_result(metadata_by_key: dict, user_id: int) -> dict | None:
    selected_id = st.session_state.get("selected_check_id")
    cached_result = st.session_state.get("active_check_result")

    if (
        cached_result is not None
        and selected_id is not None
        and cached_result.get("ma_lan_kiem_tra") == selected_id
    ):
        return cached_result

    if selected_id is None:
        selected_id = get_latest_personal_check_id(user_id=user_id)
        if selected_id is None:
            return None
        st.session_state["selected_check_id"] = selected_id

    detail = get_personal_check_detail(
        selected_id, user_id=user_id, metadata_by_key=metadata_by_key
    )
    if detail is not None:
        st.session_state["active_check_result"] = detail
    return detail


def render_results_page() -> None:
    user = require_standard_user_account()
    resources = get_system_resources()
    render_sidebar_summary(resources, active_key="results")

    render_page_header(
        "Kết quả kiểm tra trùng lặp",
        "Tổng quan tỷ lệ trùng lặp của văn bản đầu vào, vị trí các đoạn nghi ngờ "
        "và đối chiếu chi tiết với kho văn bản tham chiếu.",
        eyebrow="Kết quả · Phân tích & đối chiếu câu",
    )

    try:
        result = _load_active_result(resources.get("metadata_by_key", {}), user["ma_nguoi_dung"])
    except Exception as error:
        st.error(f"Không thể đọc chi tiết lịch sử kiểm tra: {error}")
        return
    if result is None:
        st.info("Chưa có kết quả kiểm tra nào được chọn hoặc lưu trong hệ thống.")
        if st.button("Đi tới trang Nộp văn bản", type="primary"):
            navigate_to("submit")
        return

    summary = result["summary"]
    config = result["config"]
    segments = result["input_segments"]
    top_references = result["top_references"]
    preprocessing = result["preprocessing"]

    check_id = summary.get("ma_lan_kiem_tra")
    header_col, btn_col1, btn_col2, btn_col3 = st.columns([2.3, 0.9, 0.9, 0.9])
    with header_col:
        st.markdown(
            f"**Lần kiểm tra:** `#{check_id}` · "
            f"**Thời gian:** {summary.get('ngay_hoan_thanh') or summary.get('ngay_tao')} · "
            f"**Nguồn:** {format_source(summary.get('loai_nguon_dau_vao'), summary.get('ten_tap_tin_dau_vao'))} · "
            f"**Trạng thái:** {STATUS_LABELS.get(summary.get('trang_thai', ''), summary.get('trang_thai', ''))} "
            f"({summary.get('thoi_gian_xu_ly_ms', 0)} ms)"
        )
    with btn_col1:
        if st.button("Kiểm tra văn bản mới", width="stretch"):
            navigate_to("submit")
    with btn_col2:
        if st.button("Xuất báo cáo", width="stretch"):
            navigate_to("report")
    with btn_col3:
        if st.button("Tra cứu lịch sử", width="stretch"):
            navigate_to("history")

    st.divider()

    # 1. Tỷ lệ trùng lặp tổng thể
    st.subheader("1. Tỷ lệ trùng lặp tổng thể")
    overall_pct = float(summary["diem_tong_the"])
    level_class, level_label, level_color = classify_overall_level(overall_pct)

    st.markdown(
        f"""
        <div class="overall-banner {level_class}">
            <div style="font-size:0.86rem; color:#475569; font-weight:600;">Đánh giá tổng thể</div>
            <div style="font-size:1.55rem; font-weight:700; color:{level_color};">
                {overall_pct:.2f}% — {level_label}
            </div>
            <div style="font-size:0.9rem; color:#475569; margin-top:0.25rem;">
                Tỷ lệ đơn vị/token nằm trong các câu vượt ngưỡng ({summary['tong_do_dai_danh_dau']} / {summary['tong_do_dai_dau_vao']} đơn vị).
                Đơn vị được đếm theo bộ tách từ tiếng Việt và có thể bao gồm dấu câu. Ngưỡng câu: {config['nguong_danh_dau']:.0%}; phân loại tổng thể dùng các mốc cố định 20% và 50%.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.progress(min(max(overall_pct / 100.0, 0.0), 1.0))
    st.caption(
        "Mức thấp/trung bình/cao được phân loại theo các mốc cố định 20% và 50%; "
        "ngưỡng người dùng chọn chỉ quyết định câu nào được đánh dấu."
    )

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    kpi1.metric("Tỷ lệ trùng lặp tổng thể", f"{overall_pct:.2f}%")
    kpi2.metric(
        "Điểm Hybrid trung bình theo độ dài",
        f"{summary['diem_trung_binh_ket_hop']:.2f}%",
    )
    kpi3.metric(
        "Điểm Hybrid cao nhất",
        f"{summary['diem_ket_hop_cao_nhat']:.2f}%",
    )
    kpi4.metric(
        "Số câu vượt ngưỡng / tổng số câu",
        f"{summary['so_cau_dang_chu_y']} / {summary['so_cau_dau_vao']}",
    )

    st.divider()

    # 2. Văn bản đầu vào được tô màu các đoạn nghi ngờ
    st.subheader("2. Văn bản đầu vào và vùng nghi ngờ trùng lặp")
    st.markdown(
        """
        <div class="legend-row">
            <span class="legend-chip"><span class="legend-dot" style="background:#FEE2E2; border:1px solid #B91C1C;"></span>Nghi ngờ cao (≥ 75%)</span>
            <span class="legend-chip"><span class="legend-dot" style="background:#FEF3C7; border:1px solid #B45309;"></span>Nghi ngờ trung bình (vượt ngưỡng)</span>
            <span class="legend-chip"><span class="legend-dot" style="background:#F0FDFA; border:1px solid #0F766E;"></span>Dưới ngưỡng đánh dấu (An toàn)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        build_highlighted_html(
            summary["van_ban_chuan_hoa_dau_vao"] or "",
            segments,
        ),
        unsafe_allow_html=True,
    )

    st.write("")

    # 3. Chi tiết phân tích theo Tab
    tab_segments, tab_refs, tab_preprocess = st.tabs([
        "Đoạn văn bản nghi ngờ trùng lặp",
        "Tài liệu tham chiếu khớp nhất",
        "Kết quả tiền xử lý",
    ])

    with tab_segments:
        filter_col, sort_col = st.columns(2)
        with filter_col:
            show_mode = st.radio(
                "Phạm vi câu hiển thị",
                options=["Chỉ hiển thị câu nghi ngờ", "Hiển thị tất cả các câu"],
                horizontal=True,
                key="results_segment_filter",
            )
        with sort_col:
            sort_mode = st.radio(
                "Thứ tự sắp xếp",
                options=["Điểm kết hợp giảm dần", "Theo thứ tự trong văn bản"],
                horizontal=True,
                key="results_segment_sort",
            )

        filtered_segments = (
            [seg for seg in segments if seg["dang_chu_y"] == 1]
            if show_mode == "Chỉ hiển thị câu nghi ngờ"
            else list(segments)
        )

        if sort_mode == "Điểm kết hợp giảm dần":
            filtered_segments.sort(
                key=lambda item: item["diem_tong_hop_tot_nhat"],
                reverse=True,
            )
        else:
            filtered_segments.sort(key=lambda item: item["thu_tu_doan"])

        if not filtered_segments:
            st.success(
                "Không có câu nào vượt ngưỡng đánh dấu "
                f"{config['nguong_danh_dau']:.0%}. Bạn có thể chuyển sang "
                "chế độ 'Hiển thị tất cả các câu' để xem điểm đối chiếu chi tiết."
            )
        else:
            for seg in filtered_segments:
                sentence_num = int(seg["thu_tu_doan"]) + 1
                badge = _severity_label(seg["severity"], seg["dang_chu_y"])
                preview = seg["noi_dung_chuan_hoa"]
                short_preview = (
                    f"{preview[:85]}..." if len(preview) > 85 else preview
                )
                with st.expander(
                    f"Câu #{sentence_num} · {badge} · Hybrid: {seg['similarity_percentage']:.2f}% — {short_preview}",
                    expanded=(seg["dang_chu_y"] == 1),
                ):
                    st.markdown(f"**Nội dung câu đầu vào:** {seg['noi_dung_goc']}")
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("TF-IDF / Cosine", f"{seg['diem_tu_vung_tot_nhat'] * 100:.2f}%")
                    m2.metric(
                        "SBERT / Cosine gốc",
                        f"{seg['diem_ngu_nghia_cosine_tot_nhat'] * 100:.2f}%",
                    )
                    m3.metric(
                        "SBERT sau cắt về 0",
                        f"{seg['diem_ngu_nghia_sau_cat_tot_nhat'] * 100:.2f}%",
                    )
                    m4.metric("Điểm Hybrid", f"{seg['similarity_percentage']:.2f}%")

                    matches = seg.get("matches", [])
                    if not matches:
                        st.info("Không tìm thấy đoạn tham chiếu tương ứng.")
                    else:
                        st.markdown("**Top đoạn tham chiếu đối chiếu:**")
                        for rank, match in enumerate(matches, start=1):
                            flag_text = "⚠️ Vượt ngưỡng" if match["dang_chu_y"] == 1 else "Dưới ngưỡng"
                            st.markdown(
                                f"- **#{rank} · {match['pair_id']}** ({format_category(match.get('category'))}) · "
                                f"Hybrid: **{match['similarity_percentage']:.2f}%** · "
                                f"TF-IDF: {match['lexical_score'] * 100:.2f}% · "
                                f"SBERT: {match['raw_semantic_score'] * 100:.2f}% · {flag_text}"
                            )
                            st.progress(min(max(match["similarity_score"], 0.0), 1.0))
                            st.caption(match["reference_text"])

    with tab_refs:
        if not top_references:
            st.info("Chưa có tài liệu tham chiếu nào được xếp hạng cho lần kiểm tra này.")
        else:
            ref_table = pd.DataFrame([
                {
                    "Hạng": ref["thu_hang"],
                    "Mã tài liệu": ref["pair_id"],
                    "Phân loại": format_category(ref.get("category")),
                    "Số câu vượt ngưỡng": ref["so_doan_dang_chu_y"],
                    "TF-IDF cao nhất (%)": round(ref["diem_tu_vung_cao_nhat"] * 100, 2),
                    "SBERT cao nhất (%)": round(ref["diem_ngu_nghia_cao_nhat"] * 100, 2),
                    "Hybrid cao nhất (%)": ref["similarity_percentage"],
                }
                for ref in top_references
            ])
            st.dataframe(ref_table, width="stretch", hide_index=True)

            for ref in top_references:
                with st.expander(
                    f"#{ref['thu_hang']} · {ref['pair_id']} · "
                    f"Kết hợp cao nhất: {ref['similarity_percentage']:.2f}%"
                ):
                    st.write(f"**Phân loại:** {format_category(ref.get('category'))}")
                    st.write(f"**Số câu đầu vào vượt ngưỡng với nguồn này:** {ref['so_doan_dang_chu_y']}")
                    st.write("**Nội dung tham chiếu:**")
                    st.write(ref["reference_text"])

    with tab_preprocess:
        st.markdown("**Văn bản sau chuẩn hóa Unicode NFC:**")
        st.info(preprocessing.get("normalized_text", ""))

        st.markdown("**Danh sách câu đã tách và vị trí ký tự:**")
        span_rows = [
            {
                "Thứ tự": seg["thu_tu_doan"] + 1,
                "Vị trí": f"[{seg['vi_tri_bat_dau']}:{seg['vi_tri_ket_thuc']}]",
                "Số đơn vị/token": seg["do_dai_tinh_overall"],
                "Nội dung câu": seg["noi_dung_chuan_hoa"],
                "Token tiếng Việt": " | ".join(
                    preprocessing["tokenized_sentences"][seg["thu_tu_doan"]]
                    if seg["thu_tu_doan"] < len(preprocessing.get("tokenized_sentences", []))
                    else []
                ),
            }
            for seg in segments
        ]
        if span_rows:
            st.dataframe(
                pd.DataFrame(span_rows),
                width="stretch",
                hide_index=True,
            )

    st.divider()
    st.caption(
        f"TF-IDF/Cosine đo tương đồng từ vựng; Sentence-BERT/Cosine đo tương đồng ngữ nghĩa. "
        f"Điểm Hybrid = {config['alpha']:.0%} × TF-IDF + {1.0 - config['alpha']:.0%} × max(0, Sentence-BERT cosine). "
        f"Câu được đánh dấu khi điểm Hybrid cao nhất đạt ngưỡng {config['nguong_danh_dau']:.0%}. "
        "Tỷ lệ tổng thể là tỷ lệ đơn vị/token của các câu được đánh dấu trên toàn văn bản; số câu hiển thị là số đếm, "
        "không phải tỷ lệ phần trăm câu. Điểm và tỷ lệ chỉ hỗ trợ rà soát, không phải xác suất hay kết luận đạo văn."
    )


if __name__ == "__main__":
    render_results_page()
