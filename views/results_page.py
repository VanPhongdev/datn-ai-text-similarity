"""Trang 2: Hiển thị kết quả kiểm tra, tỷ lệ trùng lặp tổng thể và các đoạn nghi ngờ."""

import pandas as pd
import streamlit as st

from views.analysis_charts import (
    heatmap_scores,
    sentence_severity_chart,
    show_figure,
    similarity_histogram,
    similarity_heatmap,
    top_sources_chart,
)
from plagiarism_checker.history_service import (
    get_personal_check_detail,
    get_latest_personal_check_id,
)
from views.ui_shared import (
    STATUS_LABELS,
    build_highlighted_html,
    classify_overall_level,
    format_source,
    get_history_metadata,
    navigate_to,
    render_page_header,
)
from views.auth_ui import require_standard_user_account


def _severity_label(severity: str, flagged: int) -> str:
    if flagged != 1:
        return "Không được đánh dấu"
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


def _render_score_analysis(segments: list[dict], sources: list[dict]) -> None:
    st.markdown("**Điểm tương đồng theo câu và nguồn tham chiếu**")
    if not segments or not sources:
        st.info("Chưa có cặp câu và nguồn tham chiếu để lập ma trận.")
    else:
        page_size = 20
        start = 0
        if len(segments) > page_size:
            starts = range(0, len(segments), page_size)
            start = st.selectbox(
                "Nhóm câu", starts,
                format_func=lambda i: f"Câu {segments[i]['thu_tu_doan'] + 1}–"
                f"{segments[min(i + page_size, len(segments)) - 1]['thu_tu_doan'] + 1}",
                key="results_heatmap_window",
            )
        visible_segments = segments[start:start + page_size]
        scores = heatmap_scores(visible_segments, sources)
        if any(score is not None for row in scores for score in row):
            show_figure(
                similarity_heatmap(visible_segments, sources, scores), "results_heatmap",
                "Ma trận điểm tương đồng theo câu và hạng nguồn. Ô trống là cặp chưa lưu điểm.",
            )
            st.caption("Ô trống là cặp chưa lưu điểm. Chạm hoặc rê chuột lên ô để xem nguồn và điểm tương đồng.")
        else:
            st.info("Chưa lưu điểm giữa nhóm câu này và các nguồn đã xếp hạng.")

    st.markdown("**Phân bố điểm tương đồng**")
    if segments:
        scores = [seg["diem_tong_hop_tot_nhat"] for seg in segments]
        show_figure(similarity_histogram(scores), "results_score_histogram",
                    "Số câu theo từng khoảng điểm tương đồng.")
    else:
        st.info("Chưa có câu nào để thống kê điểm tương đồng.")



def render_results_page() -> None:
    user = require_standard_user_account()

    render_page_header(
        "Kết quả kiểm tra trùng lặp",
        "Tổng quan tỷ lệ trùng lặp của văn bản đầu vào, vị trí các đoạn nghi ngờ "
        "và đối chiếu chi tiết với kho văn bản tham chiếu.",
        eyebrow="",
    )

    try:
        result = _load_active_result(get_history_metadata(), user["ma_nguoi_dung"])
    except Exception:
        st.error("Không thể đọc chi tiết lịch sử kiểm tra. Vui lòng thử lại.")
        return
    if result is None:
        st.info("Chưa có kết quả kiểm tra nào được chọn hoặc lưu trong hệ thống.")
        if st.button("Đi tới trang Nộp văn bản", icon=":material/edit_document:", type="primary"):
            navigate_to("submit")
        return

    summary = result["summary"]
    segments = result["input_segments"]
    top_references = result["top_references"]

    check_id = summary.get("ma_lan_kiem_tra")
    header_col, btn_col1, btn_col2, btn_col3 = st.columns([2.3, 0.9, 0.9, 0.9])
    with header_col:
        st.markdown(
            f"**Lần kiểm tra:** `#{check_id}` · "
            f"**Thời gian:** {summary.get('ngay_hoan_thanh') or summary.get('ngay_tao')} · "
            f"**Nguồn:** {format_source(summary.get('loai_nguon_dau_vao'), summary.get('ten_tap_tin_dau_vao'))} · "
            f"**Trạng thái:** {STATUS_LABELS.get(summary.get('trang_thai', ''), summary.get('trang_thai', ''))}"
        )
    with btn_col1:
        if st.button("Kiểm tra mới", icon=":material/edit_document:", width="stretch"):
            navigate_to("submit")
    with btn_col2:
        if st.button("Xuất báo cáo", icon=":material/assignment:", width="stretch"):
            navigate_to("report")
    with btn_col3:
        if st.button("Tra cứu lịch sử", icon=":material/history:", width="stretch"):
            navigate_to("history")

    overall_pct = float(summary["diem_tong_the"])
    level_class, level_label, level_color = classify_overall_level(overall_pct)

    st.markdown(
        f"""
        <div class="overall-banner {level_class}">
            <div style="font-size:0.84rem; color:#475569; font-weight:600;">Tỷ lệ trùng lặp tổng thể</div>
            <div style="font-size:1.5rem; font-weight:700; color:{level_color};">
                <span class="overall-score">{overall_pct:.2f}%</span> — {level_label}
            </div>
            <div style="font-size:0.88rem; color:#475569; margin-top:0.2rem;">
                {summary['so_cau_dang_chu_y']}/{summary['so_cau_dau_vao']} câu cần đối chiếu.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    st.subheader("Văn bản đầu vào và các câu nghi ngờ")
    st.markdown(
        f"""
        <div class="legend-row">
            <span class="legend-chip"><span class="legend-dot" style="background:#FEE2E2; border:1px solid #B91C1C;"></span>Nghi ngờ cao</span>
            <span class="legend-chip"><span class="legend-dot" style="background:#FEF3C7; border:1px solid #B45309;"></span>Nghi ngờ trung bình</span>
            <span class="legend-chip"><span class="legend-dot" style="background:#F8FAFC; border:1px solid #64748B;"></span>Không được đánh dấu</span>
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
    tab_segments, tab_refs, tab_analysis = st.tabs([
        ":material/flag: Đoạn văn bản nghi ngờ trùng lặp",
        ":material/library_books: Tài liệu tham chiếu khớp nhất",
        ":material/analytics: Phân tích điểm",
    ], key="results_tabs", on_change="rerun")

    with tab_segments:
        if segments:
            with st.container(border=True):
                st.markdown("**Phân bố mức độ tương đồng theo câu**")
                show_figure(
                    sentence_severity_chart(segments), "results_severity",
                    "Tỷ lệ câu không được đánh dấu, nghi ngờ trung bình và nghi ngờ cao.",
                )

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
                options=["Điểm cao đến thấp", "Theo thứ tự trong văn bản"],
                horizontal=True,
                key="results_segment_sort",
            )

        filtered_segments = (
            [seg for seg in segments if seg["dang_chu_y"] == 1]
            if show_mode == "Chỉ hiển thị câu nghi ngờ"
            else list(segments)
        )

        if sort_mode == "Điểm cao đến thấp":
            filtered_segments.sort(
                key=lambda item: item["diem_tong_hop_tot_nhat"],
                reverse=True,
            )
        else:
            filtered_segments.sort(key=lambda item: item["thu_tu_doan"])

        if not filtered_segments:
            st.success(
                "Không có câu nào cần đối chiếu. "
                "Bạn có thể chuyển sang "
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
                    f"Câu #{sentence_num} · {badge} · Điểm tương đồng: {seg['similarity_percentage']:.2f}% — {short_preview}",
                    expanded=(seg["dang_chu_y"] == 1),
                ):
                    st.markdown(f"**Nội dung câu đầu vào:** {seg['noi_dung_goc']}")
                    matches = seg.get("matches", [])
                    if not matches:
                        st.info("Không tìm thấy đoạn tham chiếu tương ứng.")
                    else:
                        st.markdown("**Nguồn tham chiếu:**")
                        for rank, match in enumerate(matches, start=1):
                            flag_text = ":material/flag: Cần đối chiếu" if match["dang_chu_y"] == 1 else "Không được đánh dấu"
                            st.markdown(
                                f"- **#{rank} · {match['pair_id']}** · "
                                f"**{match['similarity_percentage']:.2f}%** · {flag_text}"
                            )
                            st.caption(match["reference_text"])

    with tab_refs:
        if not top_references:
            st.info("Chưa có tài liệu tham chiếu nào được xếp hạng cho lần kiểm tra này.")
        else:
            if tab_refs.open:
                with st.container(border=True):
                    st.markdown("**Nguồn có điểm tương đồng cao nhất**")
                    max_sources = min(10, len(top_references))
                    shown = min(5, max_sources)
                    if max_sources > 5:
                        shown = st.select_slider(
                            "Số nguồn hiển thị", range(5, max_sources + 1),
                            key="results_ranked_chart_count",
                        )
                    show_figure(
                        top_sources_chart(top_references[:shown]), "results_top_sources",
                        "Biểu đồ thanh xếp các nguồn theo điểm tương đồng cao nhất.",
                    )
            ref_table = pd.DataFrame([
                {
                    "Hạng": ref["thu_hang"],
                    "Mã tài liệu": ref["pair_id"],
                    "Số câu cần đối chiếu": ref["so_doan_dang_chu_y"],
                    "Điểm cao nhất (%)": ref["similarity_percentage"],
                }
                for ref in top_references
            ])
            st.dataframe(ref_table, width="stretch", hide_index=True)

            for ref in top_references:
                with st.expander(
                    f"#{ref['thu_hang']} · {ref['pair_id']} · "
                    f"Điểm cao nhất: {ref['similarity_percentage']:.2f}%"
                ):
                    st.write(f"**Số câu cần đối chiếu với nguồn này:** {ref['so_doan_dang_chu_y']}")
                    st.write("**Nội dung tham chiếu:**")
                    st.write(ref["reference_text"])

    if tab_analysis.open:
        with tab_analysis:
            _render_score_analysis(segments, top_references[:10])

    st.caption("Tỷ lệ tổng thể cho biết phần văn bản cần đối chiếu. "
               "Hãy xem nguồn tham chiếu trước khi kết luận về một đoạn văn.")


if __name__ == "__main__":
    render_results_page()
