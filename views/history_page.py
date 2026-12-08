"""Trang 3: Tra cứu và quản lý lịch sử các lần kiểm tra đã thực hiện."""

import pandas as pd
import streamlit as st

from plagiarism_checker.history_service import (
    delete_personal_check_record,
    list_personal_check_history,
)
from views.ui_shared import (
    STATUS_LABELS,
    classify_overall_level,
    format_source,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)
from views.auth_ui import require_standard_user_account


def render_history_page() -> None:
    user = require_standard_user_account()
    resources = get_system_resources()
    render_sidebar_summary(resources, active_key="history")

    render_page_header(
        "Tra cứu lịch sử kiểm tra",
        "Xem lại danh sách các lần kiểm tra đã thực hiện, lọc theo nguồn nộp "
        "hoặc tỷ lệ trùng lặp tổng thể và mở lại báo cáo chi tiết bất kỳ lúc nào.",
        eyebrow="Lịch sử · Lưu vết & quản lý phiên",
    )

    filter_col1, filter_col2, filter_col3 = st.columns([2.0, 1.0, 1.3])
    with filter_col1:
        search_query = st.text_input(
            "Tìm kiếm",
            placeholder="Nhập mã lần kiểm tra, từ khóa nội dung hoặc tên tệp...",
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
            "Khoảng tỷ lệ trùng lặp tổng thể (%)",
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

    records = list_personal_check_history(
        search_query=search_query,
        source_type=source_map[source_option],
        status="all",
        min_score=score_range[0],
        max_score=score_range[1],
        user_id=user["ma_nguoi_dung"],
    )

    if not records:
        st.info("Chưa tìm thấy lần kiểm tra nào phù hợp với điều kiện lọc.")
        if st.button("Thực hiện kiểm tra mới", type="primary"):
            navigate_to("submit")
        return

    avg_overlap = sum(r["diem_tong_the"] for r in records) / len(records)
    latest_time = records[0].get("ngay_hoan_thanh") or records[0].get("ngay_tao") or "N/A"

    stat1, stat2, stat3 = st.columns(3)
    stat1.metric("Số lần kiểm tra", f"{len(records)}")
    stat2.metric("Tỷ lệ trùng lặp tổng thể trung bình", f"{avg_overlap:.2f}%")
    st.caption("Trung bình cộng các tỷ lệ trùng lặp tổng thể của những lần kiểm tra đang hiển thị.")
    st.caption(
        "Tỷ lệ tổng thể trong mỗi lượt là tỷ lệ đơn vị/token thuộc câu vượt ngưỡng trên toàn văn bản; "
        "ngưỡng đánh dấu câu do người dùng chọn, còn các mốc phân loại tổng thể là quy tắc riêng."
    )
    stat3.metric("Lần kiểm tra gần nhất", str(latest_time))

    st.divider()

    export_df = pd.DataFrame([
        {
            "Mã": r["ma_lan_kiem_tra"],
            "Thời gian": r["ngay_hoan_thanh"] or r["ngay_tao"],
            "Nguồn": format_source(r["loai_nguon_dau_vao"], r["ten_tap_tin_dau_vao"]),
            "Trạng thái": STATUS_LABELS.get(r["trang_thai"], r["trang_thai"]),
            "Số câu vượt ngưỡng / tổng số câu": f"{r['so_cau_dang_chu_y']}/{r['so_cau_dau_vao']}",
            "Tỷ lệ trùng lặp tổng thể (%)": r["diem_tong_the"],
            "Điểm Hybrid TB theo độ dài (%)": r["diem_trung_binh_ket_hop"],
            "Alpha (TF-IDF)": r["alpha"],
            "Ngưỡng": r["nguong_danh_dau"],
            "Thời gian xử lý (ms)": r["thoi_gian_xu_ly_ms"] or 0,
            "Trích đoạn văn bản": (
                f"{r['van_ban_goc_dau_vao'][:90]}..."
                if len(r["van_ban_goc_dau_vao"]) > 90
                else r["van_ban_goc_dau_vao"]
            ),
        }
        for r in records
    ])

    table_header_col, export_col = st.columns([3.0, 1.0])
    with table_header_col:
        st.subheader("Danh sách các lần kiểm tra đã thực hiện")
    with export_col:
        st.download_button(
            "Tải CSV lịch sử",
            data=export_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="lich_su_kiem_tra.csv",
            mime="text/csv",
            width="stretch",
        )

    st.dataframe(export_df, width="stretch", hide_index=True)

    st.subheader("Mở chi tiết hoặc quản lý từng lần kiểm tra")
    for record in records:
        check_id = record["ma_lan_kiem_tra"]
        snippet = " ".join(record["van_ban_goc_dau_vao"].split())
        if len(snippet) > 130:
            snippet = f"{snippet[:130]}..."

        with st.container(border=True):
            info_col, metric_col, action_col = st.columns([2.7, 1.1, 1.2])
            _, level_label, level_color = classify_overall_level(float(record["diem_tong_the"]))
            with info_col:
                st.markdown(
                    f"**Lần kiểm tra #{check_id}** · "
                    f"{record['ngay_hoan_thanh'] or record['ngay_tao']} · "
                    f"`{format_source(record['loai_nguon_dau_vao'], record['ten_tap_tin_dau_vao'])}`"
                )
                st.caption(snippet)
                st.caption(
                    f"Cấu hình: {record['alpha']:.0%} TF-IDF / {1.0 - record['alpha']:.0%} SBERT · "
                    f"Ngưỡng: {record['nguong_danh_dau']:.0%} · "
                    f"Số câu vượt ngưỡng / tổng số câu: {record['so_cau_dang_chu_y']}/{record['so_cau_dau_vao']}"
                )
            with metric_col:
                st.markdown(
                    f"<div style='font-size:0.78rem; color:#475569; font-weight:600;'>Tỷ lệ trùng lặp tổng thể</div>"
                    f"<div style='font-size:1.35rem; font-weight:700; color:{level_color};'>"
                    f"{record['diem_tong_the']:.2f}%</div>"
                    f"<div style='font-size:0.75rem; color:#475569;'>{level_label.split(' — ')[0]}</div>",
                    unsafe_allow_html=True,
                )
            with action_col:
                if st.button(
                    "Xem kết quả",
                    key=f"view_check_{check_id}",
                    type="primary",
                    width="stretch",
                ):
                    st.session_state["selected_check_id"] = check_id
                    st.session_state.pop("active_check_result", None)
                    navigate_to("results")
                if st.button(
                    "Báo cáo",
                    key=f"report_check_{check_id}",
                    width="stretch",
                ):
                    st.session_state["selected_check_id"] = check_id
                    st.session_state.pop("active_check_result", None)
                    navigate_to("report")
                if st.button(
                    "Xóa",
                    key=f"delete_check_{check_id}",
                    width="stretch",
                ):
                    delete_personal_check_record(check_id, user_id=user["ma_nguoi_dung"])
                    if st.session_state.get("selected_check_id") == check_id:
                        st.session_state.pop("selected_check_id", None)
                        st.session_state.pop("active_check_result", None)
                    st.rerun()


if __name__ == "__main__":
    render_history_page()
