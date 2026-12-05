"""Trang chủ và lịch sử các lần kiểm tra đã lưu."""

import html

import pandas as pd
import streamlit as st

from plagiarism_checker.history_repository import (
    delete_check_record,
    list_check_history,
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


def _history_csv(records: list[dict]) -> bytes:
    """Giữ nội dung CSV lịch sử đang được ứng dụng hỗ trợ."""
    rows = []
    for record in records:
        source_text = record.get("van_ban_goc_dau_vao") or ""
        preview = f"{source_text[:90]}..." if len(source_text) > 90 else source_text
        rows.append({
            "Mã": record.get("ma_lan_kiem_tra"),
            "Thời gian": record.get("ngay_hoan_thanh") or record.get("ngay_tao"),
            "Nguồn": format_source(
                record.get("loai_nguon_dau_vao"),
                record.get("ten_tap_tin_dau_vao"),
            ),
            "Trạng thái": STATUS_LABELS.get(
                record.get("trang_thai"), format_missing(record.get("trang_thai"))
            ),
            "Số câu vượt ngưỡng / tổng số câu": (
                f"{record.get('so_cau_dang_chu_y', 0)}/"
                f"{record.get('so_cau_dau_vao', 0)}"
            ),
            "Tỷ lệ trùng lặp tổng thể (%)": record.get("diem_tong_the"),
            "Điểm Hybrid TB theo độ dài (%)": record.get(
                "diem_trung_binh_ket_hop"
            ),
            "Alpha (TF-IDF)": record.get("alpha"),
            "Ngưỡng": record.get("nguong_danh_dau"),
            "Thời gian xử lý (ms)": record.get("thoi_gian_xu_ly_ms"),
            "Trích đoạn văn bản": preview,
        })
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")


def _clear_selected_check(check_id: int) -> None:
    if st.session_state.get("selected_check_id") == check_id:
        st.session_state.pop("selected_check_id", None)
        st.session_state.pop("active_check_result", None)


def _render_history_record(record: dict) -> None:
    check_id = record.get("ma_lan_kiem_tra")
    title = record.get("ten_tap_tin_dau_vao") or f"Lần kiểm tra #{check_id}"
    created_at = record.get("ngay_hoan_thanh") or record.get("ngay_tao")
    source = format_source(
        record.get("loai_nguon_dau_vao"),
    )
    status = STATUS_LABELS.get(
        record.get("trang_thai"), format_missing(record.get("trang_thai"))
    )
    score = format_percent(record.get("diem_tong_the"))
    if record.get("trang_thai") == "success":
        sentence_count = (
            f"{format_missing(record.get('so_cau_dang_chu_y'))} / "
            f"{format_missing(record.get('so_cau_dau_vao'))} câu vượt ngưỡng"
        )
    else:
        sentence_count = "Số câu: —"

    st.markdown(
        "<div class='history-record'>"
        f"<div class='history-record-title'>{html.escape(str(title))}</div>"
        "<div class='history-record-meta'>"
        f"#{html.escape(format_missing(check_id))}"
        f" &nbsp;·&nbsp; {html.escape(format_datetime(created_at))}"
        f" &nbsp;·&nbsp; {html.escape(source)}"
        f" &nbsp;·&nbsp; {html.escape(status)}"
        f" &nbsp;·&nbsp; {html.escape(sentence_count)}"
        f" &nbsp;·&nbsp; Tỷ lệ trùng lặp: {html.escape(score)}"
        "</div></div>",
        unsafe_allow_html=True,
    )

    pending_id = st.session_state.get("pending_delete_check_id")
    if pending_id == check_id:
        st.warning(
            f"Xóa lần kiểm tra #{check_id}? Thao tác này không thể hoàn tác."
        )
        confirm_col, cancel_col, _ = st.columns([1, 1, 4])
        with confirm_col:
            if st.button(
                "Xác nhận xóa",
                key=f"confirm_delete_{check_id}",
                type="primary",
                width="stretch",
            ):
                try:
                    deleted = delete_check_record(check_id)
                except Exception:
                    st.session_state["history_notice"] = (
                        "error",
                        "Không thể xóa lần kiểm tra. Hãy thử lại.",
                    )
                else:
                    if deleted:
                        st.session_state["history_notice"] = (
                            "success",
                            f"Đã xóa lần kiểm tra #{check_id}.",
                        )
                        _clear_selected_check(check_id)
                    else:
                        st.session_state["history_notice"] = (
                            "info",
                            "Lần kiểm tra không còn tồn tại trong lịch sử.",
                        )
                st.session_state.pop("pending_delete_check_id", None)
                st.rerun()
        with cancel_col:
            if st.button(
                "Hủy",
                key=f"cancel_delete_{check_id}",
                width="stretch",
            ):
                st.session_state.pop("pending_delete_check_id", None)
                st.rerun()
        return

    open_col, delete_col, _ = st.columns([1, 1, 4])
    with open_col:
        if st.button(
            "Mở kết quả",
            key=f"open_check_{check_id}",
            type="primary",
            width="stretch",
        ):
            st.session_state["selected_check_id"] = check_id
            st.session_state.pop("active_check_result", None)
            st.session_state.pop("pending_delete_check_id", None)
            navigate_to("results")
    with delete_col:
        if st.button(
            "Xóa",
            key=f"request_delete_{check_id}",
            width="stretch",
        ):
            st.session_state["pending_delete_check_id"] = check_id
            st.rerun()


def render_history_page() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources)

    render_page_header(
        "Trang chủ / Lịch sử",
        "Bắt đầu lần kiểm tra mới hoặc mở lại kết quả đã lưu.",
    )

    action_col, _ = st.columns([1, 4])
    with action_col:
        if st.button("Kiểm tra mới", type="primary", width="stretch"):
            navigate_to("submit")

    notice = st.session_state.pop("history_notice", None)
    if notice:
        kind, message = notice
        getattr(st, kind)(message)

    filter_col1, filter_col2, filter_col3 = st.columns([2.0, 1.0, 1.3])
    with filter_col1:
        search_query = st.text_input(
            "Tìm kiếm lịch sử",
            placeholder="Mã lần kiểm tra, nội dung hoặc tên tệp",
            key="history_search_query",
        )
    with filter_col2:
        source_option = st.selectbox(
            "Nguồn đầu vào",
            options=["Tất cả", "Dán văn bản", "Tải tệp lên"],
            key="history_source_filter",
        )
    with filter_col3:
        score_range = st.slider(
            "Tỷ lệ trùng lặp (%)",
            min_value=0,
            max_value=100,
            value=(0, 100),
            step=5,
            key="history_score_range",
        )

    source_map = {
        "Tất cả": "all",
        "Dán văn bản": "paste",
        "Tải tệp lên": "upload",
    }

    try:
        records = list_check_history(
            search_query=search_query,
            source_type=source_map[source_option],
            status="all",
            min_score=score_range[0],
            max_score=score_range[1],
        )
    except Exception:
        st.error("Không tải được lịch sử kiểm tra. Hãy thử tải lại trang.")
        return

    if not records:
        has_filters = (
            bool(search_query.strip())
            or source_option != "Tất cả"
            or score_range != (0, 100)
        )
        if has_filters:
            st.info(
                "Không có lần kiểm tra nào phù hợp. "
                "Hãy điều chỉnh điều kiện tìm kiếm hoặc lọc."
            )
        else:
            st.info(
                "Chưa có lần kiểm tra nào được lưu. "
                "Bắt đầu kiểm tra mới để xem kết quả tại đây."
            )
        return

    st.subheader("Các lần kiểm tra đã lưu")
    st.caption(f"Đang hiển thị {len(records)} lần kiểm tra phù hợp.")
    st.download_button(
        "Tải CSV lịch sử",
        data=_history_csv(records),
        file_name="lich_su_kiem_tra.csv",
        mime="text/csv",
    )

    for record in records:
        _render_history_record(record)


if __name__ == "__main__":
    render_history_page()
