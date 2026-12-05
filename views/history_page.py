"""Màn lịch sử và quản lý các lần kiểm tra đã lưu."""

from __future__ import annotations

import html
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from plagiarism_checker.history_repository import delete_check_record, list_check_history
from views.ui_shared import STATUS_LABELS, format_number, format_source, get_system_resources, navigate_to, render_page_header, render_sidebar_summary


PAGE_SIZE = 10


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(str(value), pattern)
            except ValueError:
                continue
    return None


def _timestamp(record: dict) -> str:
    return str(record.get("ngay_hoan_thanh") or record.get("ngay_tao") or "—")


def _relative_time(value: str | None) -> str:
    moment = _parse_datetime(value)
    if moment is None:
        return "—"
    now = datetime.now()
    if moment.date() == now.date():
        return f"Hôm nay {moment:%H:%M}"
    if moment.date() == (now - timedelta(days=1)).date():
        return f"Hôm qua {moment:%H:%M}"
    if (now - moment).days < 7:
        return f"{(now - moment).days} ngày trước"
    return moment.strftime("%d/%m/%Y")


def _level(score: float) -> tuple[str, str]:
    if score >= 50:
        return "high", "Cao"
    if score >= 20:
        return "medium", "Trung bình"
    return "low", "Thấp"


def _sparkline(records: list[dict]) -> str:
    points = sorted(records, key=lambda row: _parse_datetime(_timestamp(row)) or datetime.min)
    width, height, padding = 900, 100, 12
    scores = [max(0.0, min(100.0, float(row.get("diem_tong_the") or 0))) for row in points]
    if len(scores) == 1:
        xs = [width / 2]
    else:
        xs = [padding + i * (width - 2 * padding) / (len(scores) - 1) for i in range(len(scores))]
    ys = [height - padding - score / 100 * (height - 2 * padding) for score in scores]
    polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    circles = "".join(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='3.5'><title>{html.escape(format_number(score,1,'%'))} · {html.escape(_timestamp(row))}</title></circle>" for x, y, score, row in zip(xs, ys, scores, points))
    return f"<svg class='history-sparkline' viewBox='0 0 {width} {height}' role='img' aria-label='Xu hướng tỷ lệ trùng lặp theo thời gian'><line x1='{padding}' y1='{height-padding}' x2='{width-padding}' y2='{height-padding}'/><polyline points='{polyline}'/>{circles}</svg>"


def _clear_filters() -> None:
    st.session_state["history_search_query"] = ""
    st.session_state["history_source_chip"] = "Tất cả"
    st.session_state["history_level_chip"] = "Tất cả"
    st.session_state["history_period_chip"] = "Tất cả"
    st.session_state["history_status_chip"] = "Tất cả"
    st.session_state["history_sort"] = "Mới nhất"
    st.session_state["history_page_number"] = 0
    st.session_state["history_select_page"] = False


def _select_page(records: list[dict]) -> None:
    checked = bool(st.session_state.get("history_select_page", False))
    for row in records:
        st.session_state[f"history_select_{row['ma_lan_kiem_tra']}"] = checked


def _set_history_page(page_number: int) -> None:
    st.session_state["history_page_number"] = page_number
    st.session_state["history_select_page"] = False


def _reset_page_selection() -> None:
    st.session_state["history_page_number"] = 0
    st.session_state["history_select_page"] = False


def _open_result(check_id: int) -> None:
    st.session_state["selected_check_id"] = check_id
    st.session_state.pop("active_check_result", None)
    navigate_to("results")


def _report_text(record: dict) -> str:
    snippet = record.get("van_ban_goc_dau_vao") or ""
    return "\n".join((
        "BÁO CÁO TÓM TẮT LƯỢT KIỂM TRA",
        f"Mã lần kiểm tra: #{record.get('ma_lan_kiem_tra', '—')}",
        f"Thời gian: {_timestamp(record)}",
        f"Tài liệu: {record.get('ten_tap_tin_dau_vao') or 'Văn bản dán'}",
        f"Nguồn nhập: {format_source(record.get('loai_nguon_dau_vao'), record.get('ten_tap_tin_dau_vao'))}",
        f"Tỷ lệ trùng lặp tổng thể: {format_number(record.get('diem_tong_the'), 2, '%')}",
        f"Câu nghi ngờ: {record.get('so_cau_dang_chu_y', '—')}/{record.get('so_cau_dau_vao', '—')}",
        f"Điểm kết hợp trung bình theo độ dài: {format_number(record.get('diem_trung_binh_ket_hop'), 2, '%')}",
        f"Cấu hình: α {format_number(float(record.get('alpha', 0.5))*100, 0)}% · Ngưỡng {format_number(float(record.get('nguong_danh_dau', 0.5))*100, 0)}% · Top-K {record.get('top_k', '—')}",
        "",
        "Trích đoạn văn bản:",
        snippet,
        "",
        "Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, không phải kết luận tự động về hành vi đạo văn.",
    ))


@st.dialog("Xác nhận xóa lịch sử", width="small")
def _confirm_delete_dialog(check_ids: list[int]) -> None:
    count = len(check_ids)
    st.warning(f"Bạn sắp xóa {count} lượt kiểm tra cùng toàn bộ chi tiết đã lưu. Hành động này không thể hoàn tác.")
    cancel_col, delete_col = st.columns([1, 1])
    with cancel_col:
        if st.button("Hủy", key="history_delete_cancel", width="stretch"):
            st.session_state.pop("history_pending_delete_ids", None)
            st.rerun()
    with delete_col:
        if st.button("Xóa vĩnh viễn", key="history_delete_confirm", type="primary", width="stretch"):
            for check_id in check_ids:
                delete_check_record(check_id)
            if st.session_state.get("selected_check_id") in check_ids:
                st.session_state.pop("selected_check_id", None)
                st.session_state.pop("active_check_result", None)
            st.session_state.pop("history_pending_delete_ids", None)
            st.rerun()


def _inject_history_css() -> None:
    st.markdown("""
    <style>
    .history-summary{font-size:13px;color:#637087;margin:-8px 0 15px}.history-summary strong{color:#182642;font-weight:650}.history-trend{border:1px solid #E6EAF2;background:#fff;border-radius:14px;padding:12px 17px;margin:2px 0 16px;box-shadow:0 5px 18px rgba(15,23,42,.035)}.history-trend-title{font-size:12px;font-weight:650;color:#32415B}.history-sparkline{width:100%;height:76px;margin-top:7px}.history-sparkline line{stroke:#D8DDE6;stroke-width:1}.history-sparkline polyline{fill:none;stroke:#4968CE;stroke-width:2.5;stroke-linecap:round;stroke-linejoin:round}.history-sparkline circle{fill:#fff;stroke:#4968CE;stroke-width:2}
    .history-toolbar{padding:12px 14px;background:#fff;border:1px solid #E6EAF2;border-radius:14px;box-shadow:0 5px 18px rgba(15,23,42,.035);margin-bottom:14px}.history-filter-label{font-size:10px;color:#7B8598;margin-bottom:3px}.history-toolbar [role=radiogroup]{gap:3px}.history-toolbar [role=radiogroup] label{font-size:11px!important}.history-table-head{font-size:10px;font-weight:650;color:#738096;padding:0 0 6px}.history-doc-title{font-size:12px;font-weight:650;color:#17233B;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.history-doc-excerpt{font-size:10px;color:#7C8799;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:3px}.history-source-cell,.history-time-cell,.history-sentence-cell,.history-status-cell{font-size:10px;color:#59667C;white-space:nowrap}.history-score{font-size:15px;font-weight:700;letter-spacing:-.02em;color:#17233B;font-variant-numeric:tabular-nums}.history-progress{height:4px;border-radius:5px;background:#EFF1F5;overflow:hidden;margin:4px 0}.history-progress i{height:100%;display:block;background:var(--score-color);border-radius:5px}.history-level{font-size:9px;font-weight:650;color:#4F5B70}.history-chip{display:inline-flex;padding:4px 7px;border-radius:99px;font-size:9px;font-weight:650;border:1px solid #DFE3EA;background:#F7F8FA;color:#334057;white-space:nowrap}.history-chip.success{background:#F0F8F3;border-color:#CFE7D8;color:#276141}.history-chip.pending{background:#FFF8E9;border-color:#F0DFB4;color:#805A17}.history-chip.failed{background:#FFF1F1;border-color:#EACACA;color:#8B3030}[class*="st-key-history_row_"]{transition:border-color .15s ease,box-shadow .15s ease}[class*="st-key-history_row_"]:hover{border-color:#C9D4ED!important;box-shadow:0 5px 15px rgba(15,23,42,.06)!important}[class*="st-key-history_row_"] [class*="st-key-history_open_title_"] button{justify-content:flex-start!important;text-align:left!important;padding:0!important;min-height:25px!important;border:0!important;background:transparent!important;box-shadow:none!important;color:#17233B!important;font-weight:650!important;font-size:12px!important}[class*="st-key-history_row_"] [class*="st-key-history_action_open_"] button{opacity:.08;transition:opacity .15s ease;border-color:transparent!important;background:transparent!important;padding:0 5px!important;min-height:29px!important;font-size:10px!important;color:#2F5BEA!important}[class*="st-key-history_row_"]:hover [class*="st-key-history_action_open_"] button,[class*="st-key-history_row_"]:focus-within [class*="st-key-history_action_open_"] button{opacity:1}[class*="st-key-history_row_"] [data-testid="stPopover"] button{min-width:30px;padding:0!important}.st-key-history_delete_confirm button[data-testid="stBaseButton-primary"]{background:#DC2626!important;border-color:#DC2626!important;color:#fff!important}.history-empty{padding:34px 22px;background:#fff;border:1px dashed #D5DCE8;border-radius:16px;text-align:center}.history-empty strong{font-size:15px;color:#26344C}.history-empty p{font-size:12px;color:#758096}.history-pagination{display:flex;justify-content:center;align-items:center;gap:10px;padding:16px 0;color:#67738A;font-size:11px}
    @media(max-width:1350px){[data-testid="column"]:has(.history-source-cell),[data-testid="column"]:has(.history-source-head){display:none!important}}
    </style>
    """, unsafe_allow_html=True)


def render_history_page() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources, "history")
    _inject_history_css()
    with st.spinner("Đang tải lịch sử kiểm tra…"):
        try:
            all_records = list_check_history(limit=1000)
        except Exception as error:
            render_page_header("Lịch sử kiểm tra")
            st.error(f"Không thể tải lịch sử kiểm tra: {error}")
            return

    render_page_header("Lịch sử kiểm tra")
    latest = all_records[0] if all_records else None
    average = sum(float(row.get("diem_tong_the") or 0) for row in all_records) / len(all_records) if all_records else None
    latest_relative = _relative_time(_timestamp(latest)) if latest else "—"
    summary_line = f"<div class='history-summary'><strong>{len(all_records)}</strong> lần kiểm tra <span>·</span> trung bình <strong>{format_number(average,1,'%')}</strong> <span>·</span> gần nhất <strong>{html.escape(latest_relative)}</strong></div>"
    top_summary, top_action = st.columns([5, 1.1])
    with top_summary:
        st.markdown(summary_line, unsafe_allow_html=True)
    with top_action:
        if st.button("Kiểm tra mới", type="primary", width="stretch", key="history_new_check"):
            navigate_to("submit")

    if len(all_records) >= 5:
        with st.expander("Xu hướng tỷ lệ trùng lặp", expanded=False):
            st.markdown(f"<div class='history-trend'><div class='history-trend-title'>Tỷ lệ trùng lặp tổng thể · {len(all_records)} lượt gần nhất</div>{_sparkline(all_records)}</div>", unsafe_allow_html=True)

    if not all_records:
        st.markdown("<div class='history-empty'><strong>Bắt đầu từ lần kiểm tra đầu tiên</strong><p>Các tài liệu đã kiểm tra sẽ xuất hiện tại đây để bạn mở lại bất cứ lúc nào.</p></div>", unsafe_allow_html=True)
        if st.button("Kiểm tra mới", type="primary", key="history_empty_new"):
            navigate_to("submit")
        return

    # Khởi tạo giá trị điều khiển trước khi tạo widget, giúp nút xóa lọc an toàn.
    defaults = {
        "history_search_query": "",
        "history_source_chip": "Tất cả",
        "history_level_chip": "Tất cả",
        "history_period_chip": "Tất cả",
        "history_status_chip": "Tất cả",
        "history_sort": "Mới nhất",
        "history_page_number": 0,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    with st.container(border=True):
        search_col, source_col, level_col, period_col, status_col = st.columns([2.1, 1, 1, 1.2, 1])
        with search_col:
            query = st.text_input("Tìm kiếm", placeholder="Tên tài liệu, nội dung hoặc mã…", key="history_search_query", label_visibility="visible", on_change=_reset_page_selection)
        with source_col:
            source_filter = st.segmented_control("Nguồn nhập", ["Tất cả", "Dán", "Tệp"], default="Tất cả", key="history_source_chip", label_visibility="visible", width="stretch", on_change=_reset_page_selection)
        with level_col:
            level_filter = st.segmented_control("Mức trùng lặp", ["Tất cả", "Thấp", "Trung bình", "Cao"], default="Tất cả", key="history_level_chip", label_visibility="visible", width="stretch", on_change=_reset_page_selection)
        with period_col:
            period_filter = st.segmented_control("Thời gian", ["Tất cả", "Hôm nay", "7 ngày", "30 ngày"], default="Tất cả", key="history_period_chip", label_visibility="visible", width="stretch", on_change=_reset_page_selection)
        with status_col:
            status_filter = st.segmented_control("Trạng thái", ["Tất cả", "Hoàn thành", "Đang xử lý", "Thất bại"], default="Tất cả", key="history_status_chip", label_visibility="visible", width="stretch", on_change=_reset_page_selection)

        sort_col, reset_col, download_col, _ = st.columns([1.3, .9, 1.1, 2.5])
        with sort_col:
            sort_order = st.selectbox("Sắp xếp", ["Mới nhất", "Cũ nhất", "Tỷ lệ cao", "Tỷ lệ thấp"], key="history_sort", on_change=_reset_page_selection)
        with reset_col:
            st.button("Xóa lọc", key="history_clear_filters", on_click=_clear_filters, width="stretch")

    filtered = []
    now = datetime.now()
    query_folded = query.casefold().strip()
    source_map = {"Dán": "paste", "Tệp": "upload"}
    status_map = {"Hoàn thành": "success", "Đang xử lý": "pending", "Thất bại": "failed"}
    for record in all_records:
        score = float(record.get("diem_tong_the") or 0)
        level = _level(score)[1]
        moment = _parse_datetime(_timestamp(record))
        searchable = " ".join((str(record.get("ma_lan_kiem_tra", "")), str(record.get("ten_tap_tin_dau_vao") or ""), str(record.get("van_ban_goc_dau_vao") or ""))).casefold()
        if query_folded and query_folded not in searchable:
            continue
        if source_filter in source_map and record.get("loai_nguon_dau_vao") != source_map[source_filter]:
            continue
        if level_filter != "Tất cả" and level != level_filter:
            continue
        if status_filter in status_map and record.get("trang_thai") != status_map[status_filter]:
            continue
        if period_filter != "Tất cả":
            if moment is None:
                continue
            age = now - moment
            if period_filter == "Hôm nay" and moment.date() != now.date():
                continue
            if period_filter == "7 ngày" and (age < timedelta(0) or age > timedelta(days=7)):
                continue
            if period_filter == "30 ngày" and (age < timedelta(0) or age > timedelta(days=30)):
                continue
        filtered.append(record)

    if sort_order == "Cũ nhất":
        filtered.sort(key=lambda row: _parse_datetime(_timestamp(row)) or datetime.min)
    elif sort_order == "Tỷ lệ cao":
        filtered.sort(key=lambda row: float(row.get("diem_tong_the") or 0), reverse=True)
    elif sort_order == "Tỷ lệ thấp":
        filtered.sort(key=lambda row: float(row.get("diem_tong_the") or 0))
    else:
        filtered.sort(key=lambda row: _parse_datetime(_timestamp(row)) or datetime.min, reverse=True)

    if not filtered:
        st.markdown("<div class='history-empty'><strong>Không tìm thấy lượt kiểm tra phù hợp</strong><p>Thử thay đổi từ khóa hoặc bộ lọc đang áp dụng.</p></div>", unsafe_allow_html=True)
        if st.button("Xóa lọc", key="history_empty_clear_filters", on_click=_clear_filters):
            st.rerun()
        return

    max_pages = max(1, (len(filtered) + PAGE_SIZE - 1) // PAGE_SIZE)
    page_number = min(max(0, int(st.session_state.get("history_page_number", 0))), max_pages - 1)
    st.session_state["history_page_number"] = page_number
    start = page_number * PAGE_SIZE
    visible_records = filtered[start:start + PAGE_SIZE]
    visible_ids = [int(record["ma_lan_kiem_tra"]) for record in visible_records]
    selected_ids = [check_id for check_id in (int(record["ma_lan_kiem_tra"]) for record in filtered) if st.session_state.get(f"history_select_{check_id}", False)]

    all_col, selected_col, delete_col = st.columns([1.1, 3.8, 1.2])
    with all_col:
        st.checkbox("Chọn trang này", key="history_select_page", on_change=_select_page, args=(visible_records,))
    with selected_col:
        if selected_ids:
            st.caption(f"Đã chọn {len(selected_ids)} lượt kiểm tra")
    with delete_col:
        if selected_ids and st.button("Xóa đã chọn", key="history_bulk_delete", width="stretch"):
            st.session_state["history_pending_delete_ids"] = selected_ids
            st.rerun()
    csv_frame = pd.DataFrame([{
        "Mã lần kiểm tra": row.get("ma_lan_kiem_tra"),
        "Thời gian": _timestamp(row),
        "Tài liệu": row.get("ten_tap_tin_dau_vao") or "Văn bản dán",
        "Nguồn nhập": format_source(row.get("loai_nguon_dau_vao"), row.get("ten_tap_tin_dau_vao")),
        "Tỷ lệ trùng lặp (%)": row.get("diem_tong_the"),
        "Câu nghi ngờ / tổng số câu": f"{row.get('so_cau_dang_chu_y','—')}/{row.get('so_cau_dau_vao','—')}",
        "Trạng thái": STATUS_LABELS.get(row.get("trang_thai", ""), row.get("trang_thai", "")),
        "Điểm kết hợp trung bình (%)": row.get("diem_trung_binh_ket_hop"),
        "Alpha": row.get("alpha"),
        "Ngưỡng": row.get("nguong_danh_dau"),
    } for row in filtered])
    csv_col, _ = st.columns([1.25, 5])
    with csv_col:
        st.download_button("Tải CSV", data=csv_frame.to_csv(index=False).encode("utf-8-sig"), file_name="lich_su_kiem_tra.csv", mime="text/csv", width="stretch", key="history_download_csv")

    with st.container(key="history_table_header"):
        header_cols = st.columns([.35, 3.15, .95, 1.15, 1.45, .78, .95, .7], vertical_alignment="center")
        labels = ["", "Tài liệu", "Nguồn", "Thời gian", "Tỷ lệ trùng lặp", "Câu", "Trạng thái", ""]
        for col, label in zip(header_cols, labels):
            with col:
                css_class = "history-source-head" if label == "Nguồn" else "history-table-head"
                st.markdown(f"<div class='{css_class}'>{html.escape(label)}</div>", unsafe_allow_html=True)

    for record in visible_records:
        check_id = int(record["ma_lan_kiem_tra"])
        raw_text = str(record.get("van_ban_goc_dau_vao") or "")
        excerpt = " ".join(raw_text.split())
        if len(excerpt) > 105:
            excerpt = excerpt[:102] + "…"
        document_title = str(record.get("ten_tap_tin_dau_vao") or "Văn bản dán")
        score = float(record.get("diem_tong_the") or 0)
        level_key, level_label = _level(score)
        timestamp = _timestamp(record)
        relative = _relative_time(timestamp)
        status_key = str(record.get("trang_thai") or "pending")
        status_label = STATUS_LABELS.get(status_key, status_key)
        sentence_count = f"{record.get('so_cau_dang_chu_y', '—')}/{record.get('so_cau_dau_vao', '—')}"
        with st.container(border=True, key=f"history_row_{check_id}"):
            cols = st.columns([.35, 3.15, .95, 1.15, 1.45, .78, .95, .7], vertical_alignment="center")
            with cols[0]:
                st.checkbox("Chọn", key=f"history_select_{check_id}", label_visibility="collapsed", help=f"Chọn lượt kiểm tra #{check_id}")
            with cols[1]:
                if st.button(document_title, key=f"history_open_title_{check_id}", help=f"Mở kết quả #{check_id}", width="stretch"):
                    _open_result(check_id)
                st.markdown(f"<div class='history-doc-excerpt'>{html.escape(excerpt or 'Không có trích đoạn')}</div>", unsafe_allow_html=True)
            with cols[2]:
                st.markdown(f"<div class='history-source-cell'>{html.escape('Tệp' if record.get('loai_nguon_dau_vao') == 'upload' else 'Dán')}</div>", unsafe_allow_html=True)
            with cols[3]:
                st.markdown(f"<div class='history-time-cell' title='{html.escape(timestamp, quote=True)}'>{html.escape(relative)}</div>", unsafe_allow_html=True)
            with cols[4]:
                st.markdown(f"<div class='history-score'>{format_number(score,1)}%</div><div class='history-progress'><i style='width:{max(0,min(100,score)):.2f}%;--score-color:{'#5B6478' if level_key == 'low' else '#404040' if level_key == 'medium' else '#171717'}'></i></div><div class='history-level'>{level_label}</div>", unsafe_allow_html=True)
            with cols[5]:
                st.markdown(f"<div class='history-sentence-cell'>{html.escape(sentence_count)}</div>", unsafe_allow_html=True)
            with cols[6]:
                st.markdown(f"<span class='history-chip {html.escape(status_key)}'>{html.escape(status_label)}</span>", unsafe_allow_html=True)
            with cols[7]:
                if st.button("Mở", key=f"history_action_open_{check_id}", help="Mở kết quả phân tích"):
                    _open_result(check_id)
                with st.popover("⋯", help="Thao tác"):
                    if st.button("Mở kết quả", key=f"history_menu_open_{check_id}", width="stretch"):
                        _open_result(check_id)
                    st.download_button("Tải báo cáo", data=_report_text(record).encode("utf-8-sig"), file_name=f"bao_cao_kiem_tra_{check_id}.txt", mime="text/plain", key=f"history_report_{check_id}", width="stretch")
                    if st.button("Xóa…", key=f"history_delete_{check_id}", width="stretch"):
                        st.session_state["history_pending_delete_ids"] = [check_id]
                        st.rerun()

    page_cols = st.columns([1, 2, 1])
    with page_cols[1]:
        page_action_cols = st.columns([1, 2, 1])
        with page_action_cols[0]:
            st.button("‹", key="history_page_prev", disabled=page_number == 0, help="Trang trước", on_click=_set_history_page, args=(page_number - 1,))
        with page_action_cols[1]:
            st.markdown(f"<div style='text-align:center;padding:10px;font-size:11px;color:#67738A'>Trang {page_number+1} / {max_pages} · {len(filtered)} lượt</div>", unsafe_allow_html=True)
        with page_action_cols[2]:
            st.button("›", key="history_page_next", disabled=page_number >= max_pages - 1, help="Trang sau", on_click=_set_history_page, args=(page_number + 1,))

    if st.session_state.get("history_pending_delete_ids"):
        _confirm_delete_dialog(st.session_state["history_pending_delete_ids"])


if __name__ == "__main__":
    render_history_page()
