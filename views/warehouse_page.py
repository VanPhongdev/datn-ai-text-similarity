"""Trang Quản lý kho — Quản trị kho tài liệu tham chiếu, phiên bản và trạng thái kích hoạt."""

import html

import pandas as pd
import streamlit as st

from plagiarism_checker.file_parser import extract_text_from_uploaded_file
from plagiarism_checker.reference_service import (
    ReferenceServiceError,
    create_document_version,
    create_reference_document,
    get_reference_document_detail,
    get_warehouse_chart_data,
    get_warehouse_overview_stats,
    list_reference_documents,
    set_document_active_status,
)
from views.analysis_charts import (
    show_figure,
    warehouse_sources_chart,
    warehouse_status_chart,
    warehouse_timeline_chart,
)
from views.auth_ui import require_admin
from views.ui_shared import (
    invalidate_system_resources,
    navigate_to,
    render_page_header,
)
from views.warehouse_operations import render_bulk_import, render_embedding_sync, render_version_history


def _clear_system_resource_cache() -> None:
    if st.session_state.get("_test_resources") is None:
        invalidate_system_resources()


def _render_warehouse_charts(stats: dict, data: dict) -> None:
    if not stats["total_docs"]:
        st.info("Kho chưa có tài liệu. Các biểu đồ sẽ xuất hiện khi có dữ liệu.")
        return

    status, source = st.columns(2)
    with status:
        with st.container(border=True):
            st.markdown("**Trạng thái tài liệu**")
            show_figure(
                warehouse_status_chart(stats["active_docs"], stats["inactive_docs"]),
                "warehouse_status",
                "Tỷ lệ tài liệu đang hoạt động và đã ngừng sử dụng.",
            )
    with source:
        with st.container(border=True):
            st.markdown("**Tài liệu theo loại nguồn**")
            if data["sources"]:
                show_figure(
                    warehouse_sources_chart(data["sources"]), "warehouse_sources",
                    "Số tài liệu theo loại nguồn của phiên bản hiện hành.",
                )
            else:
                st.info("Chưa có phiên bản tài liệu để thống kê nguồn.")

    with st.container(border=True):
        st.markdown("**Biến động kho theo thời gian**")
        if data["timeline"]:
            mode = st.radio(
                "Chỉ số", ["Tài liệu lũy kế", "Thêm và cập nhật theo ngày"],
                horizontal=True, key="warehouse_timeline_mode",
            )
            cumulative = mode == "Tài liệu lũy kế"
            show_figure(
                warehouse_timeline_chart(data["timeline"], cumulative), "warehouse_timeline",
                "Số tài liệu đã ghi nhận lũy kế hoặc số tài liệu được thêm và có phiên bản mới theo ngày.",
            )
            st.caption(
                "Lũy kế theo ngày tạo, gồm cả tài liệu đã ngừng sử dụng."
                if cumulative else "Mỗi tài liệu có phiên bản mới chỉ tính một lần trong ngày."
            )
        else:
            st.info("Chưa có ngày tạo hoặc ngày cập nhật để lập biểu đồ.")


def render_warehouse_page() -> None:
    manager = require_admin()

    render_page_header(
        "Quản lý kho tài liệu tham chiếu",
        "Theo dõi tổng quan kho dữ liệu đối chiếu, quản lý danh mục tài liệu, "
        "tạo phiên bản mới và kích hoạt/ngừng sử dụng tài liệu trong kho so khớp.",
        eyebrow="Quản trị kho · Admin Reference Corpus",
    )

    actor_id = manager["ma_nguoi_dung"]
    stats = get_warehouse_overview_stats(actor_id)
    chart_data = get_warehouse_chart_data(actor_id)
    notice = st.session_state.pop("warehouse_status_notice", None)
    if notice:
        st.success(notice)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Tổng tài liệu", stats["total_docs"])
    k2.metric("Đang hoạt động", stats["active_docs"])
    k3.metric("Loại nguồn", len(chart_data["sources"]))
    k4.metric(
        "Đoạn có embedding", f"{chart_data['ready']}/{chart_data['required']}",
        help="Số đoạn phiên bản hiện hành có vector tương thích trên tổng số đoạn của tài liệu đang hoạt động.",
    )

    st.write("")

    tab_overview, tab_catalog, tab_add, tab_version, tab_sync, tab_history = st.tabs([
        ":material/dashboard: Tổng quan kho",
        ":material/library_books: Danh sách & Chi tiết tài liệu",
        ":material/note_add: Thêm tài liệu tham chiếu",
        ":material/add: Tạo phiên bản mới",
        ":material/sync: Đồng bộ embedding",
        ":material/history: Lịch sử phiên bản",
    ], key="warehouse_tabs", on_change="rerun")

    # 1. Tổng quan Quản lý kho
    with tab_overview:
        _render_warehouse_charts(stats, chart_data)
        c1, c2 = st.columns([1.4, 1.6], gap="large")
        with c1:
            st.subheader("Tình trạng chỉ mục so khớp")
            with st.container(border=True):
                st.markdown(f"- **Tài liệu đang đưa vào kho so khớp:** `{stats['active_docs']}`")
                st.markdown(f"- **Tài liệu đang ngừng sử dụng:** `{stats['inactive_docs']}`")
                st.markdown(f"- **Tổng số đoạn tham chiếu:** `{stats['total_segments']}`")
                remaining = chart_data["required"] - chart_data["ready"]
                if not chart_data["required"]:
                    st.info("Chưa có đoạn đang hoạt động cần lập chỉ mục.")
                elif remaining:
                    st.warning(f"Còn {remaining} đoạn chưa có embedding tương thích.")
                else:
                    st.success("Đủ embedding cho các đoạn đang hoạt động.")
                st.caption(
                    "Khi thêm tài liệu, tạo phiên bản mới hoặc kích hoạt/ngừng sử dụng, "
                    "hệ thống tự động đồng bộ lại bộ so khớp TF-IDF và Sentence-BERT."
                )
        with c2:
            st.subheader("Tài liệu cập nhật gần đây")
            recent_docs = list_reference_documents(actor_id, limit=5)
            if not recent_docs:
                st.info("Kho tài liệu tham chiếu hiện đang trống.")
            else:
                for doc in recent_docs:
                    is_active = doc["dang_hoat_dong"] == 1
                    badge_cls = "low" if is_active else "high"
                    badge_text = "Đang kích hoạt" if is_active else "Ngừng sử dụng"
                    with st.container(border=True):
                        r1, r2 = st.columns([2.5, 1.2])
                        with r1:
                            st.markdown(
                                f"**#{doc['ma_tai_lieu']} · {html.escape(doc['tieu_de'])}**"
                            )
                            st.caption(
                                f"Phiên bản v{doc['so_phien_ban_hien_tai']} ({doc['so_phien_ban_hien_co']} bản) · "
                                f"Nguồn: `{doc['loai_nguon']}` · Cập nhật: {doc['ngay_cap_nhat']}"
                            )
                        with r2:
                            st.markdown(
                                f"<div style='text-align:right; padding-top:0.2rem;'>"
                                f"<span class='severity-pill {badge_cls}'>{badge_text}</span>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

    # 2. Danh sách & Chi tiết tài liệu tham chiếu + Kích hoạt / Ngừng sử dụng
    with tab_catalog:
        f1, f2, f3 = st.columns([2.0, 1.0, 1.0])
        with f1:
            search_query = st.text_input(
                "Tìm kiếm tài liệu",
                placeholder="Nhập mã ID, tiêu đề, mô tả hoặc tên tệp nguồn...",
                key="warehouse_search_query",
            )
        with f2:
            status_opt = st.selectbox(
                "Trạng thái hoạt động",
                options=["Tất cả", "Đang kích hoạt", "Ngừng sử dụng"],
                key="warehouse_status_filter",
            )
        with f3:
            source_opt = st.selectbox(
                "Loại nguồn",
                options=["Tất cả", "csv", "manual", "upload"],
                key="warehouse_source_filter",
            )

        status_map = {
            "Tất cả": "all",
            "Đang kích hoạt": "active",
            "Ngừng sử dụng": "inactive",
        }
        docs = list_reference_documents(
            actor_id,
            search=search_query,
            status=status_map[status_opt],
            source_filter="all" if source_opt == "Tất cả" else source_opt,
        )

        if not docs:
            st.info("Không tìm thấy tài liệu tham chiếu nào phù hợp với điều kiện lọc.")
        else:
            docs_df = pd.DataFrame([
                {
                    "Mã": d["ma_tai_lieu"],
                    "Tiêu đề": d["tieu_de"],
                    "Trạng thái": "Đang kích hoạt" if d["dang_hoat_dong"] == 1 else "Ngừng sử dụng",
                    "Số phiên bản": d["so_phien_ban_hien_co"],
                    "Phiên bản hiện tại": f"v{d['so_phien_ban_hien_tai']}",
                    "Nguồn": d["loai_nguon"],
                    "Người cập nhật": d["nguoi_tao_moi_nhat"],
                    "Cập nhật lúc": d["ngay_cap_nhat"],
                }
                for d in docs
            ])
            st.dataframe(docs_df, width="stretch", hide_index=True)

            st.divider()
            st.subheader("Chi tiết tài liệu & Trạng thái kích hoạt")

            doc_ids = [d["ma_tai_lieu"] for d in docs]
            default_doc_id = st.session_state.get("warehouse_selected_doc_id")
            default_idx = doc_ids.index(default_doc_id) if default_doc_id in doc_ids else 0
            labels_by_id = {
                d["ma_tai_lieu"]: (
                    f"#{d['ma_tai_lieu']} · {d['tieu_de']} "
                    f"({'Đang kích hoạt' if d['dang_hoat_dong'] == 1 else 'Ngừng sử dụng'})"
                )
                for d in docs
            }

            selected_doc_id = st.selectbox(
                "Chọn tài liệu để xem chi tiết và thao tác",
                options=doc_ids,
                index=default_idx,
                format_func=lambda did: labels_by_id[did],
                key="warehouse_doc_selector",
            )
            st.session_state["warehouse_selected_doc_id"] = selected_doc_id

            detail = get_reference_document_detail(selected_doc_id, actor_id)
            if detail is None:
                st.warning("Không tìm thấy thông tin chi tiết của tài liệu đã chọn.")
            else:
                is_active = detail["dang_hoat_dong"] == 1
                meta_col, action_col = st.columns([2.2, 1.2], gap="large")

                with meta_col:
                    with st.container(border=True):
                        pill_cls = "low" if is_active else "high"
                        pill_lbl = "Đang kích hoạt trong kho so khớp" if is_active else "Đã ngừng sử dụng"
                        st.markdown(
                            f"<span class='severity-pill {pill_cls}'>{pill_lbl}</span>",
                            unsafe_allow_html=True,
                        )
                        st.markdown(f"### #{detail['ma_tai_lieu']} · {html.escape(detail['tieu_de'])}")
                        if detail["mo_ta"]:
                            st.write(detail["mo_ta"])
                        st.caption(
                            f"Ngày tạo: {detail['ngay_tao']} · "
                            f"Cập nhật gần nhất: {detail['ngay_cap_nhat']} · "
                            f"Tổng số phiên bản: {len(detail['versions'])}"
                        )

                with action_col:
                    with st.container(border=True):
                        st.markdown("**Điều khiển trạng thái kho**")
                        if not is_active:
                            st.caption("Tài liệu này hiện chưa được đưa vào kho đối chiếu.")
                            confirm_enable = st.checkbox(
                                "Tôi xác nhận muốn đưa tài liệu này vào kho đối chiếu",
                                key=f"confirm_enable_doc_{selected_doc_id}",
                            )
                            if st.button(
                                "Kích hoạt tài liệu",
                                icon=":material/check_circle:",
                                key=f"activate_doc_{selected_doc_id}",
                                disabled=not confirm_enable,
                                type="primary",
                                width="stretch",
                            ):
                                try:
                                    with st.spinner("Đang kích hoạt và đồng bộ vector tham chiếu..."):
                                        set_document_active_status(selected_doc_id, 1, actor_id)
                                        _clear_system_resource_cache()
                                except Exception as error:
                                    st.error(f"Không thể kích hoạt tài liệu: {error}")
                                else:
                                    st.session_state["warehouse_status_notice"] = (
                                        "Đã kích hoạt tài liệu và đưa vào kho so khớp."
                                    )
                                    st.rerun()
                        else:
                            st.caption(
                                "Ngừng sử dụng sẽ loại tài liệu khỏi danh sách đối chiếu. "
                                "Dữ liệu lịch sử và phiên bản vẫn được giữ nguyên."
                            )
                            confirm_disable = st.checkbox(
                                "Tôi xác nhận muốn ngừng sử dụng tài liệu này",
                                key=f"confirm_disable_doc_{selected_doc_id}",
                            )
                            if st.button(
                                "Ngừng sử dụng tài liệu",
                                icon=":material/block:",
                                key=f"disable_doc_{selected_doc_id}",
                                disabled=not confirm_disable,
                                width="stretch",
                            ):
                                try:
                                    set_document_active_status(selected_doc_id, 0, actor_id)
                                    _clear_system_resource_cache()
                                except Exception as error:
                                    st.error(f"Không thể ngừng sử dụng tài liệu: {error}")
                                else:
                                    st.session_state["warehouse_status_notice"] = (
                                        "Đã ngừng sử dụng tài liệu khỏi kho so khớp."
                                    )
                                    st.rerun()

                st.markdown("**Các đoạn tham chiếu của phiên bản hiện tại**")
                segments = detail.get("current_segments", [])
                if not segments:
                    st.info("Phiên bản hiện tại chưa có đoạn tham chiếu nào.")
                else:
                    for seg in segments:
                        vec_status = "Đã có vector" if seg["has_vector"] else "Chưa tạo vector"
                        with st.expander(
                            f"Đoạn #{seg['thu_tu_doan'] + 1} ({seg['loai_phan_doan']}) · {vec_status}",
                            expanded=True,
                        ):
                            st.write(seg["noi_dung_goc"])
                            st.caption(
                                f"Vị trí: [{seg['vi_tri_bat_dau']}:{seg['vi_tri_ket_thuc']}] · "
                                f"Chuẩn hóa: {len(seg['noi_dung_chuan_hoa'])} ký tự"
                            )

                st.markdown("**Lịch sử các phiên bản của tài liệu**")
                versions = detail.get("versions", [])
                if not versions:
                    st.info("Chưa có phiên bản nào được ghi nhận.")
                else:
                    for ver in versions:
                        note_preview = ver["ghi_chu_thay_doi"] or "Không có ghi chú"
                        src_file = f" ({ver['ten_tap_tin_nguon']})" if ver["ten_tap_tin_nguon"] else ""
                        with st.expander(
                            f"Phiên bản v{ver['so_phien_ban']} · {ver['ngay_tao']} · "
                            f"Người tạo: {ver['nguoi_tao']} · Nguồn: {ver['loai_nguon']}{src_file} — {note_preview}"
                        ):
                            st.caption(f"SHA-256: `{ver['hash_noi_dung']}`")
                            st.text_area(
                                f"Nội dung v{ver['so_phien_ban']}",
                                value=ver["van_ban_goc"],
                                height=160,
                                disabled=True,
                                key=f"ver_content_{ver['ma_phien_ban_tai_lieu']}",
                                label_visibility="collapsed",
                            )

    # 3. Thêm tài liệu tham chiếu mới
    if tab_add.open:
        with tab_add:
            st.subheader("Thêm tài liệu tham chiếu mới vào kho")
            add_scope = st.radio(
                "Cách thêm tài liệu",
                ["Thêm một tài liệu", "Nhập nhiều tệp"],
                horizontal=True,
                key="warehouse_add_scope",
            )
            if add_scope == "Nhập nhiều tệp":
                render_bulk_import(actor_id)
            else:
                with st.container(border=True):
                    add_title = st.text_input(
                        "Tiêu đề / Mã tài liệu *",
                        placeholder="vd: TLTK_2026_01 hoặc Luận văn Trí tuệ nhân tạo...",
                        key="warehouse_add_title",
                    )
                    add_desc = st.text_area(
                        "Mô tả / Ghi chú nguồn gốc",
                        height=75,
                        placeholder="Thông tin tác giả, năm xuất bản, lĩnh vực hoặc nguồn gốc tài liệu...",
                        key="warehouse_add_desc",
                    )
                    add_note = st.text_input(
                        "Ghi chú khởi tạo phiên bản v1",
                        value="Khởi tạo tài liệu tham chiếu",
                        key="warehouse_add_note",
                    )
                    add_active = st.checkbox(
                        "Kích hoạt đưa vào kho so khớp ngay sau khi lưu",
                        value=True,
                        key="warehouse_add_active",
                    )

                    add_mode = st.radio(
                        "Nguồn nội dung tài liệu",
                        options=["Nhập văn bản trực tiếp", "Tải tệp (.txt, .docx)"],
                        horizontal=True,
                        key="warehouse_add_mode",
                    )

                    add_raw_text = ""
                    add_source_type = "manual"
                    add_file_name = None

                    if add_mode == "Nhập văn bản trực tiếp":
                        add_raw_text = st.text_area(
                            "Nội dung văn bản tham chiếu *",
                            height=220,
                            placeholder="Nhập hoặc dán nội dung tài liệu tham chiếu tiếng Việt...",
                            key="warehouse_add_text",
                        )
                    else:
                        add_source_type = "upload"
                        uploaded = st.file_uploader(
                            "Chọn tệp tài liệu (.txt hoặc .docx)",
                            type=["txt", "docx"],
                            key="warehouse_add_file",
                        )
                        if uploaded is not None:
                            add_file_name = uploaded.name
                            try:
                                add_raw_text = extract_text_from_uploaded_file(
                                    uploaded.name,
                                    uploaded.getvalue(),
                                )
                                st.success(f"Đã trích xuất nội dung từ tệp `{add_file_name}` ({len(add_raw_text)} ký tự).")
                            except ValueError as error:
                                st.error(str(error))
                                add_raw_text = ""

                    if st.button("Lưu tài liệu tham chiếu", icon=":material/save:", type="primary", key="warehouse_add_submit"):
                        try:
                            with st.spinner("Đang lưu tài liệu và cập nhật chỉ mục vector..."):
                                new_doc_id = create_reference_document(
                                    tieu_de=add_title,
                                    raw_text=add_raw_text,
                                    acting_user_id=actor_id,
                                    mo_ta=add_desc,
                                    loai_nguon=add_source_type,
                                    ten_tap_tin_nguon=add_file_name,
                                    ghi_chu_thay_doi=add_note,
                                    dang_hoat_dong=1 if add_active else 0,
                                )
                                _clear_system_resource_cache()
                                st.session_state["warehouse_selected_doc_id"] = new_doc_id
                        except ReferenceServiceError as error:
                            st.error(str(error))
                        except Exception as error:
                            st.error(f"Không thể lưu tài liệu mới: {error}")
                        else:
                            st.session_state["warehouse_status_notice"] = (
                                f"Đã thêm tài liệu #{new_doc_id} thành công."
                            )
                            st.rerun()

    # 4. Tạo phiên bản mới cho tài liệu hiện có
    with tab_version:
        st.subheader("Tạo phiên bản mới cho tài liệu hiện có")
        all_docs = list_reference_documents(actor_id, limit=500)
        if not all_docs:
            st.info("Chưa có tài liệu nào trong kho để tạo phiên bản mới.")
        else:
            with st.container(border=True):
                all_ids = [d["ma_tai_lieu"] for d in all_docs]
                ver_labels = {
                    d["ma_tai_lieu"]: f"#{d['ma_tai_lieu']} · {d['tieu_de']} (hiện tại: v{d['so_phien_ban_hien_tai']})"
                    for d in all_docs
                }
                target_doc_id = st.selectbox(
                    "Chọn tài liệu cần cập nhật phiên bản",
                    options=all_ids,
                    format_func=lambda did: ver_labels[did],
                    key="warehouse_ver_doc_selector",
                )
                ver_note = st.text_input(
                    "Ghi chú thay đổi (bắt buộc) *",
                    placeholder="vd: Bổ sung chương 2, cập nhật trích dẫn mới...",
                    key="warehouse_ver_note",
                )
                ver_mode = st.radio(
                    "Nguồn nội dung phiên bản mới",
                    options=["Nhập văn bản trực tiếp", "Tải tệp (.txt, .docx)"],
                    horizontal=True,
                    key="warehouse_ver_mode",
                )

                ver_raw_text = ""
                ver_source_type = "manual"
                ver_file_name = None

                if ver_mode == "Nhập văn bản trực tiếp":
                    ver_raw_text = st.text_area(
                        "Nội dung phiên bản mới *",
                        height=220,
                        placeholder="Nhập nội dung mới của tài liệu...",
                        key="warehouse_ver_text",
                    )
                else:
                    ver_source_type = "upload"
                    ver_uploaded = st.file_uploader(
                        "Chọn tệp cho phiên bản mới (.txt hoặc .docx)",
                        type=["txt", "docx"],
                        key="warehouse_ver_file",
                    )
                    if ver_uploaded is not None:
                        ver_file_name = ver_uploaded.name
                        try:
                            ver_raw_text = extract_text_from_uploaded_file(
                                ver_uploaded.name,
                                ver_uploaded.getvalue(),
                            )
                            st.success(f"Đã đọc tệp `{ver_file_name}` ({len(ver_raw_text)} ký tự).")
                        except ValueError as error:
                            st.error(str(error))
                            ver_raw_text = ""

                if st.button("Tạo phiên bản mới", icon=":material/add:", type="primary", key="warehouse_ver_submit"):
                    try:
                        with st.spinner("Đang lưu phiên bản mới và đồng bộ kho vector..."):
                            new_ver_no = create_document_version(
                                ma_tai_lieu=target_doc_id,
                                raw_text=ver_raw_text,
                                acting_user_id=actor_id,
                                loai_nguon=ver_source_type,
                                ten_tap_tin_nguon=ver_file_name,
                                ghi_chu_thay_doi=ver_note,
                            )
                            _clear_system_resource_cache()
                            st.session_state["warehouse_selected_doc_id"] = target_doc_id
                    except ReferenceServiceError as error:
                        st.error(str(error))
                    except Exception as error:
                        st.error(f"Không thể tạo phiên bản mới: {error}")
                    else:
                        st.session_state["warehouse_status_notice"] = (
                            f"Đã tạo phiên bản v{new_ver_no} cho tài liệu #{target_doc_id} thành công."
                        )
                        st.rerun()


    if tab_sync.open:
        with tab_sync:
            render_embedding_sync(actor_id)
    if tab_history.open:
        with tab_history:
            render_version_history(actor_id)


if __name__ == "__main__":
    render_warehouse_page()
