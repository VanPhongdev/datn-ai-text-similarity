"""Trang đọc kết quả tương đồng và đối chiếu nguồn."""

import html

import streamlit as st

from plagiarism_checker.history_repository import (
    get_check_detail,
    get_latest_check_id,
)
from views.ui_shared import (
    STATUS_LABELS,
    format_datetime,
    format_missing,
    format_percent,
    format_source,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)


def _load_active_result(metadata_by_key: dict) -> tuple[dict | None, str | None]:
    selected_id = st.session_state.get("selected_check_id")
    cached_result = st.session_state.get("active_check_result")

    if (
        cached_result is not None
        and selected_id is not None
        and cached_result.get("ma_lan_kiem_tra") == selected_id
    ):
        return cached_result, None

    if selected_id is None:
        selected_id = get_latest_check_id()
        if selected_id is None:
            return None, "empty"
        st.session_state["selected_check_id"] = selected_id

    detail = get_check_detail(selected_id, metadata_by_key=metadata_by_key)
    if detail is None:
        return None, "missing"

    st.session_state["active_check_result"] = detail
    return detail, None


def _build_safe_highlighted_document(
    original_text: str,
    normalized_text: str,
    flagged_segments: list[dict],
) -> str | None:
    """Tạo HTML tô sáng chỉ khi span khớp chính xác với văn bản gốc."""
    if not original_text or original_text != normalized_text or not flagged_segments:
        return None

    spans = []
    for segment in flagged_segments:
        try:
            start = int(segment["vi_tri_bat_dau"])
            end = int(segment["vi_tri_ket_thuc"])
            sentence_order = int(segment["thu_tu_doan"])
        except (KeyError, TypeError, ValueError):
            return None

        if start < 0 or end <= start or end > len(original_text):
            return None
        if original_text[start:end] != segment.get("noi_dung_chuan_hoa"):
            return None
        spans.append((start, end, sentence_order))

    spans.sort(key=lambda item: item[0])
    cursor = 0
    parts = [
        "<div class='highlight-box' style='white-space: pre-wrap;'>"
    ]
    for start, end, sentence_order in spans:
        if start < cursor:
            return None
        parts.append(html.escape(original_text[cursor:start]))
        label = f"Câu nghi ngờ #{sentence_order + 1}"
        safe_label = html.escape(label, quote=True)
        parts.append(
            f"<mark class='hl-medium' title='{safe_label}' "
            f"aria-label='{safe_label}'>"
            f"{html.escape(original_text[start:end])}</mark>"
        )
        cursor = end

    parts.append(html.escape(original_text[cursor:]))
    parts.append("</div>")
    return "".join(parts)


def _sentence_label(segment: dict) -> str:
    try:
        sentence_number = int(segment.get("thu_tu_doan")) + 1
    except (TypeError, ValueError):
        sentence_number = None
    label = format_missing(segment.get("noi_dung_goc"))
    return f"Câu #{format_missing(sentence_number)}: {label}"


def _render_reference_matches(check_id, sentence_order, matches: list[dict]) -> None:
    if not matches:
        st.info("Chưa có nguồn trùng khớp được lưu cho câu này.")
        return

    for index, match in enumerate(matches):
        if index:
            st.divider()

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
                height=180,
                disabled=True,
                key=f"reference_text_{check_id}_{sentence_order}_{index}",
            )
        else:
            st.text("Đoạn trích tham chiếu: —")


def render_results_page() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources)

    render_page_header(
        "Kết quả tương đồng",
        "Xem văn bản đã nộp, các câu nghi ngờ và những đoạn tham chiếu liên quan.",
    )

    try:
        result, result_state = _load_active_result(
            resources.get("metadata_by_key", {})
        )
    except Exception:
        st.error("Không tải được kết quả kiểm tra. Hãy thử lại hoặc mở lịch sử.")
        if st.button("Mở lịch sử"):
            navigate_to("history")
        return

    if result is None:
        if result_state == "missing":
            st.info(
                "Không tìm thấy lần kiểm tra đã chọn. Lượt này có thể đã bị xóa; "
                "hãy mở lịch sử để chọn một lượt khác."
            )
            if st.button("Mở lịch sử"):
                navigate_to("history")
        else:
            st.info("Chưa có kết quả kiểm tra được lưu.")
            if st.button("Tạo lần kiểm tra"):
                navigate_to("submit")
        return

    summary = result.get("summary") or {}
    check_id = summary.get("ma_lan_kiem_tra", result.get("ma_lan_kiem_tra"))
    input_name = summary.get("ten_tap_tin_dau_vao")
    source_label = format_source(
        summary.get("loai_nguon_dau_vao"),
        input_name,
    )
    completed_at = summary.get("ngay_hoan_thanh") or summary.get("ngay_tao")

    st.text(f"Lần kiểm tra #{format_missing(check_id)}")
    st.text(f"Tài liệu: {format_missing(input_name, 'Văn bản đã nộp')}")
    st.text(f"Nguồn đầu vào: {source_label}")
    st.text(f"Thời điểm: {format_datetime(completed_at)}")
    check_status = summary.get("trang_thai")
    st.text(
        "Trạng thái: "
        f"{STATUS_LABELS.get(check_status, format_missing(check_status))}"
    )
    overall_score = (
        summary.get("diem_tong_the") if check_status in (None, "success") else None
    )
    st.metric("Tỷ lệ trùng lặp", format_percent(overall_score))
    st.caption(
        "Điểm tương đồng là chỉ số hỗ trợ rà soát, "
        "không phải kết luận tự động về hành vi đạo văn."
    )

    action_col, history_col, _ = st.columns([1, 1, 3])
    with action_col:
        if st.button("Tạo lần kiểm tra mới", width="stretch"):
            navigate_to("submit")
    with history_col:
        if st.button("Mở lịch sử", width="stretch"):
            navigate_to("history")

    segments = result.get("input_segments") or []
    flagged_segments = [
        segment
        for segment in segments
        if segment.get("dang_chu_y") == 1
    ]
    original_text = summary.get("van_ban_goc_dau_vao")
    normalized_text = summary.get("van_ban_chuan_hoa_dau_vao")
    if not isinstance(original_text, str) or not original_text:
        original_text = "—"
    if not isinstance(normalized_text, str):
        normalized_text = ""

    highlighted_document = _build_safe_highlighted_document(
        original_text,
        normalized_text,
        flagged_segments,
    )

    document_col, source_col = st.columns([2, 1], gap="large")
    with document_col:
        st.subheader("Văn bản đã nộp")
        if highlighted_document is not None:
            st.caption("Đường gạch dưới đánh dấu câu nghi ngờ.")
            st.markdown(highlighted_document, unsafe_allow_html=True)
        else:
            st.text_area(
                "Văn bản gốc",
                value=original_text,
                height=520,
                disabled=True,
            )
            if flagged_segments:
                st.info(
                    "Văn bản gốc được giữ nguyên. Vị trí câu được lưu trên bản "
                    "chuẩn hóa nên không thể tô trực tiếp một cách chắc chắn; "
                    "các câu nghi ngờ được liệt kê riêng bên dưới."
                )

        if not flagged_segments:
            if check_status == "success":
                st.info(
                    "Không có câu nào được đánh dấu nghi ngờ trong lần kiểm tra này."
                )
            else:
                st.info("Lần kiểm tra chưa hoàn tất; chưa có dữ liệu tương đồng.")
            selected_segment = None
        else:
            segment_by_order = {
                index: segment for index, segment in enumerate(flagged_segments)
            }
            selected_index = st.selectbox(
                "Chọn câu nghi ngờ để xem nguồn tương ứng",
                options=list(segment_by_order),
                format_func=lambda index: _sentence_label(
                    segment_by_order[index]
                ),
                key=f"selected_suspected_sentence_{check_id}",
            )
            selected_segment = segment_by_order[selected_index]
            sentence_order = selected_segment.get("thu_tu_doan")
            sentence_text = (
                selected_segment.get("noi_dung_goc")
                or selected_segment.get("noi_dung_chuan_hoa")
                or "—"
            )
            st.text_area(
                "Câu đang chọn",
                value=sentence_text,
                height=120,
                disabled=True,
                key=f"selected_sentence_text_{check_id}_{selected_index}",
            )

    with source_col:
        st.subheader("Nguồn trùng khớp")
        if selected_segment is None:
            if check_status == "success":
                st.info("Chưa có câu nghi ngờ để đối chiếu nguồn.")
            else:
                st.info("Chưa có dữ liệu nguồn đối chiếu cho lần kiểm tra này.")
        else:
            st.caption(
                "Nguồn tương ứng với câu "
                f"#{format_missing(selected_segment.get('thu_tu_doan') + 1 if isinstance(selected_segment.get('thu_tu_doan'), int) else None)}"
            )
            st.caption(
                "Điểm của câu: "
                f"{format_percent(selected_segment.get('similarity_percentage'))}"
            )
            matches = selected_segment.get("matches")
            if isinstance(matches, list):
                _render_reference_matches(
                    check_id,
                    selected_segment.get("thu_tu_doan"),
                    matches,
                )
            else:
                st.info("Chưa có nguồn trùng khớp được lưu cho câu này.")


if __name__ == "__main__":
    render_results_page()
