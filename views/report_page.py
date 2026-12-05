"""Trang tổng hợp báo cáo của một lần kiểm tra đã lưu."""

import streamlit as st

from plagiarism_checker.history_repository import get_check_detail
from views.ui_shared import (
    STATUS_LABELS,
    format_datetime,
    format_missing,
    format_percent,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)


def _load_selected_report(check_id, metadata_by_key: dict) -> dict | None:
    if check_id is None:
        return None

    report = get_check_detail(check_id, metadata_by_key=metadata_by_key)
    if report is None or report.get("ma_lan_kiem_tra") != check_id:
        return None
    return report


def _render_reference_passage(match: dict, key: str) -> None:
    st.text(f"Mã nguồn: {format_missing(match.get('pair_id'))}")
    st.text(f"Mã đoạn: {format_missing(match.get('ma_doan'))}")
    st.text(
        "Điểm tương đồng: "
        f"{format_percent(match.get('similarity_percentage'))}"
    )

    reference_text = match.get("reference_text")
    if isinstance(reference_text, str) and reference_text.strip():
        st.text_area(
            "Đoạn trích tham chiếu",
            value=reference_text,
            height=150,
            disabled=True,
            key=key,
        )
    else:
        st.text("Đoạn trích tham chiếu: —")


def render_report_page() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources)

    render_page_header(
        "Báo cáo",
        "Tóm tắt kết quả đã lưu để xem lại các câu nghi ngờ và nguồn đối chiếu.",
    )

    check_id = st.session_state.get("selected_check_id")
    if check_id is None:
        st.info("Chưa chọn lần kiểm tra. Mở một kết quả từ Lịch sử để xem báo cáo.")
        if st.button("Mở lịch sử"):
            navigate_to("history")
        return

    try:
        report = _load_selected_report(
            check_id,
            resources.get("metadata_by_key", {}),
        )
    except Exception:
        st.error("Không tải được báo cáo. Hãy thử lại hoặc mở Lịch sử.")
        if st.button("Mở lịch sử"):
            navigate_to("history")
        return

    if report is None:
        st.info(
            "Không tìm thấy lần kiểm tra đã chọn. Lượt này có thể đã bị xóa; "
            "hãy chọn một lượt khác trong Lịch sử."
        )
        if st.button("Mở lịch sử"):
            navigate_to("history")
        return

    summary = report.get("summary") or {}
    report_id = summary.get("ma_lan_kiem_tra", check_id)
    status = summary.get("trang_thai")
    file_name = summary.get("ten_tap_tin_dau_vao")
    source_type = summary.get("loai_nguon_dau_vao")
    completed_at = summary.get("ngay_hoan_thanh") or summary.get("ngay_tao")

    st.text(f"Mã lần kiểm tra: #{format_missing(report_id)}")
    st.text(f"Thời gian: {format_datetime(completed_at)}")
    if source_type == "paste":
        st.text("Đầu vào: Dán văn bản")
    elif source_type == "upload":
        st.text(f"Tệp đầu vào: {format_missing(file_name)}")
    else:
        st.text("Đầu vào: —")
    st.text(f"Trạng thái: {STATUS_LABELS.get(status, format_missing(status))}")

    overall_score = summary.get("diem_tong_the") if status in (None, "success") else None
    st.metric("Tỷ lệ trùng lặp", format_percent(overall_score))
    st.text(
        "Câu nghi ngờ / tổng số câu: "
        f"{format_missing(summary.get('so_cau_dang_chu_y'))} / "
        f"{format_missing(summary.get('so_cau_dau_vao'))}"
    )
    st.caption(
        "Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, "
        "không phải kết luận tự động về hành vi đạo văn."
    )

    if status not in (None, "success"):
        st.info("Lần kiểm tra chưa hoàn tất; một số dữ liệu báo cáo có thể chưa có.")

    segments = report.get("input_segments") or []
    flagged_segments = [
        segment for segment in segments if segment.get("dang_chu_y") == 1
    ]
    st.subheader("Câu nghi ngờ và đoạn tham chiếu")
    if not flagged_segments:
        if status == "success":
            st.info("Không có câu nào được đánh dấu nghi ngờ trong lần kiểm tra này.")
        else:
            st.info("Chưa có câu nghi ngờ được lưu cho lần kiểm tra này.")
    else:
        for index, segment in enumerate(flagged_segments):
            sentence_number = segment.get("thu_tu_doan")
            if isinstance(sentence_number, int):
                sentence_label = f"Câu nghi ngờ #{sentence_number + 1}"
            else:
                sentence_label = "Câu nghi ngờ"

            with st.expander(sentence_label, expanded=False):
                sentence_text = (
                    segment.get("noi_dung_goc")
                    or segment.get("noi_dung_chuan_hoa")
                )
                if isinstance(sentence_text, str) and sentence_text.strip():
                    st.text_area(
                        "Nội dung câu",
                        value=sentence_text,
                        height=110,
                        disabled=True,
                        key=f"report_sentence_{check_id}_{index}",
                    )
                else:
                    st.text("Nội dung câu: —")

                st.text(
                    "Điểm tương đồng: "
                    f"{format_percent(segment.get('similarity_percentage'))}"
                )
                matches = segment.get("matches")
                if not isinstance(matches, list) or not matches:
                    st.text("Nguồn và đoạn tham chiếu: —")
                    continue

                st.markdown("**Nguồn liên quan**")
                for match_index, match in enumerate(matches):
                    if match_index:
                        st.divider()
                    _render_reference_passage(
                        match,
                        key=(
                            f"report_reference_{check_id}_{index}_{match_index}"
                        ),
                    )

    st.subheader("Nguồn trùng khớp")
    top_references = report.get("top_references") or []
    if not top_references:
        has_passage_matches = any(
            isinstance(segment.get("matches"), list) and segment["matches"]
            for segment in flagged_segments
        )
        if has_passage_matches:
            st.info("Các nguồn trùng khớp được liệt kê trong phần từng câu ở trên.")
        else:
            st.info("Chưa có danh sách nguồn trùng khớp được lưu.")
    else:
        for source in top_references:
            st.divider()
            st.text(f"Mã nguồn: {format_missing(source.get('pair_id'))}")
            st.text(
                "Tỷ lệ cao nhất: "
                f"{format_percent(source.get('similarity_percentage'))}"
            )
            st.text(
                "Số câu nghi ngờ: "
                f"{format_missing(source.get('so_doan_dang_chu_y'))}"
            )

    if st.button("Mở kết quả tương đồng", type="primary"):
        st.session_state["selected_check_id"] = check_id
        st.session_state.pop("active_check_result", None)
        navigate_to("results")


if __name__ == "__main__":
    render_report_page()
