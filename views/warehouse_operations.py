"""Bulk import, embedding synchronization, and version history for administrators."""

import streamlit as st

from plagiarism_checker.reference_service import (
    ReferenceServiceError,
    import_reference_batch,
    list_pending_embeddings,
    list_warehouse_versions,
    prepare_reference_import,
    sync_pending_embeddings,
)
from views.ui_shared import invalidate_system_resources


def _import_table(entries: list[dict]) -> None:
    st.dataframe(
        [
            {"Tệp": item["filename"], "Tiêu đề": item["title"],
             "Trạng thái": item["status"], "Chi tiết": item["message"]}
            for item in entries
        ],
        width="stretch", hide_index=True,
    )


def _reset_import_preview() -> None:
    st.session_state.pop("warehouse_import_preview", None)


def render_bulk_import(admin_id: int) -> None:
    st.caption("Mỗi tệp hợp lệ tạo một tài liệu mới với phiên bản v1.")
    uploads = st.file_uploader(
        "Chọn các tệp TXT hoặc DOCX", type=["txt", "docx"],
        accept_multiple_files=True, key="warehouse_bulk_upload",
        on_change=_reset_import_preview,
    )
    active = st.checkbox("Đưa các tệp đã nhập vào kho đối chiếu", value=True, key="warehouse_bulk_activate")
    if st.button("Kiểm tra danh sách tệp", icon=":material/fact_check:", disabled=not uploads):
        with st.spinner("Đang đọc tệp và kiểm tra trùng nội dung..."):
            files = ((upload.name, upload.getvalue()) for upload in uploads)
            st.session_state["warehouse_import_preview"] = prepare_reference_import(files, admin_id)
        st.session_state.pop("warehouse_import_report", None)

    preview = st.session_state.get("warehouse_import_preview", []) if uploads else []
    if preview:
        _import_table(preview)
        ready = sum(item["content"] is not None for item in preview)
        if st.button(
            f"Nhập {ready} tệp hợp lệ", icon=":material/upload_file:", type="primary",
            disabled=ready == 0, key="warehouse_commit_bulk_import",
        ):
            progress = st.progress(0, text="Đang nhập tài liệu...")
            try:
                st.session_state["warehouse_import_report"] = import_reference_batch(
                    preview, admin_id, active=active,
                    progress=lambda done, total: progress.progress(done / total, text=f"Đã xử lý {done}/{total} tệp"),
                )
            except Exception as error:
                st.error(f"Không thể hoàn tất lô nhập: {error}")
            else:
                _reset_import_preview()
                st.rerun()
            finally:
                invalidate_system_resources()

    report = st.session_state.get("warehouse_import_report")
    if report:
        st.markdown("**Kết quả lô import gần nhất**")
        _import_table(report)


def render_embedding_sync(admin_id: int) -> None:
    st.subheader("Đồng bộ embedding còn thiếu")
    pending = list_pending_embeddings(admin_id)
    report = st.session_state.get("warehouse_sync_report")
    if pending:
        st.dataframe(
            [
                {"Mã tài liệu": row["ma_tai_lieu"], "Tiêu đề": row["tieu_de"].removeprefix("manual:"),
                 "Thứ tự đoạn": row["thu_tu_doan"] + 1, "Mã đoạn": row["ma_doan"]}
                for row in pending
            ],
            width="stretch", hide_index=True,
        )
        ids = {row["ma_doan"] for row in pending}
        failed_ids = {row["ma_doan"] for row in report or [] if row["status"] == "Lỗi đồng bộ"} & ids
        sync_all = st.button(f"Đồng bộ {len(pending)} đoạn", icon=":material/sync:", type="primary")
        retry_failed = bool(failed_ids) and st.button(
            f"Thử lại {len(failed_ids)} đoạn bị lỗi", icon=":material/replay:",
        )
        if sync_all or retry_failed:
            progress = st.progress(0, text="Đang chuẩn bị mô hình...")
            try:
                results = sync_pending_embeddings(
                    admin_id, failed_ids if retry_failed else ids,
                    progress=lambda done, total: progress.progress(done / total, text=f"Đã xử lý {done}/{total} đoạn"),
                )
            except Exception as error:
                st.error(f"Không thể chạy đồng bộ: {error}")
            else:
                st.session_state["warehouse_sync_report"] = results
                st.rerun()
            finally:
                invalidate_system_resources()
    else:
        st.info("Các đoạn đang hoạt động đều đã có embedding tương thích hoặc kho chưa có đoạn cần lập chỉ mục.")

    if report is not None:
        st.markdown("**Kết quả đồng bộ gần nhất**")
        if not report:
            st.info("Các đoạn đã được đồng bộ hoặc phiên bản đã thay đổi trước khi bắt đầu.")
        else:
            st.dataframe(
                [
                    {"Mã đoạn": item["ma_doan"], "Tài liệu": item["tieu_de"].removeprefix("manual:"),
                     "Trạng thái": item["status"], "Chi tiết": item["message"]}
                    for item in report
                ],
                width="stretch", hide_index=True,
            )


def render_version_history(admin_id: int) -> None:
    st.subheader("Lịch sử phiên bản trong kho")
    by_source, by_author = st.columns(2)
    with by_source:
        source = st.selectbox("Loại nguồn phiên bản", ["all", "csv", "manual", "upload"],
                              format_func=lambda value: "Tất cả" if value == "all" else value)
    with by_author:
        creator = st.text_input("Người tạo phiên bản", placeholder="Tên hiển thị hoặc tên đăng nhập")
    after, before = st.columns(2)
    with after:
        start_date = st.date_input("Từ ngày", value=None)
    with before:
        end_date = st.date_input("Đến ngày", value=None)
    try:
        history = list_warehouse_versions(admin_id, source, creator, start_date, end_date)
    except ReferenceServiceError as error:
        st.warning(str(error))
        return
    if not history:
        st.info("Chưa có phiên bản tài liệu phù hợp với bộ lọc.")
        return
    st.dataframe(
        [
            {"Mã tài liệu": row["ma_tai_lieu"], "Tiêu đề": row["tieu_de"].removeprefix("manual:"),
             "Phiên bản": row["so_phien_ban"], "Nguồn": row["loai_nguon"],
             "Tệp nguồn": row["ten_tap_tin_nguon"], "Người tạo": row["nguoi_tao"],
             "Ngày tạo": row["ngay_tao"], "Ghi chú": row["ghi_chu_thay_doi"]}
            for row in history
        ],
        width="stretch", hide_index=True,
    )
    if len(history) == 100:
        st.caption("Hiển thị tối đa 100 phiên bản gần nhất. Thu hẹp bộ lọc để tìm phiên bản cũ hơn.")
