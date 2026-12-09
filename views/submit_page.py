"""Trang 1: Nộp văn bản đầu vào để kiểm tra trùng lặp."""

import streamlit as st

from plagiarism_checker.check_service import (
    CheckResultPersistenceError,
    DEFAULT_TOP_K,
    run_plagiarism_check,
)
from plagiarism_checker.file_parser import extract_text_from_uploaded_file
from plagiarism_checker.preprocessing import normalize_text
from views.ui_shared import (
    get_system_resources,
    navigate_to,
    render_page_header,
    warm_system_resources,
)
from views.auth_ui import require_standard_user_account


SAMPLE_MIXED_TEXT = (
    "Trí tuệ nhân tạo đang phát triển nhanh chóng. "
    "Các kỹ thuật học sâu dùng mạng nơ-ron nhân tạo giúp phân tích dữ liệu hiệu quả hơn. "
    "Chiều nay sinh viên khoa Công nghệ thông tin tham gia buổi bảo vệ đồ án tốt nghiệp tại hội trường."
)


def _load_sample_text() -> None:
    st.session_state["submit_text_input"] = SAMPLE_MIXED_TEXT


def _clear_input_text() -> None:
    st.session_state["submit_text_input"] = ""


def render_submit_page() -> None:
    user = require_standard_user_account()

    render_page_header(
        "Kiểm tra văn bản mới",
        "Dán văn bản hoặc tải tệp TXT, DOCX lên để kiểm tra độ tương đồng.",
        eyebrow="",
    )

    warm_system_resources()

    input_text = ""
    source_type = "paste"
    file_name = None

    input_mode = st.radio(
        "Chọn hình thức nộp văn bản",
        options=["Nhập / dán văn bản", "Tải tệp (.txt, .docx)"],
        horizontal=True,
        key="submit_input_mode",
    )

    if input_mode == "Nhập / dán văn bản":
        source_type = "paste"
        if "submit_text_input" not in st.session_state:
            st.session_state["submit_text_input"] = ""

        action_col1, action_col2, _ = st.columns([1.2, 1.0, 2.0])
        with action_col1:
            st.button(
                "Nạp văn bản mẫu",
                icon=":material/description:",
                on_click=_load_sample_text,
                width="stretch",
            )
        with action_col2:
            st.button(
                "Xóa nội dung",
                icon=":material/close:",
                on_click=_clear_input_text,
                width="stretch",
            )

        input_text = st.text_area(
            "Nội dung văn bản cần kiểm tra",
            height=260,
            key="submit_text_input",
            placeholder="Dán hoặc nhập đoạn văn bản tiếng Việt cần kiểm tra trùng lặp...",
        )
    else:
        source_type = "upload"
        uploaded_file = st.file_uploader(
            "Chọn tệp văn bản (.txt hoặc .docx)",
            type=["txt", "docx"],
            help="Hệ thống hỗ trợ trích xuất văn bản từ tệp TXT (UTF-8/CP1258) và Microsoft Word (.docx).",
        )
        if uploaded_file is not None:
            file_name = uploaded_file.name
            try:
                input_text = extract_text_from_uploaded_file(
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                )
                st.success(f"Đã đọc tệp `{file_name}` thành công.")
                with st.expander("Xem trước nội dung trích xuất từ tệp", expanded=True):
                    st.text_area(
                        "Nội dung trích xuất",
                        value=input_text,
                        height=210,
                        disabled=True,
                        label_visibility="collapsed",
                    )
            except ValueError as error:
                st.error(str(error))
                input_text = ""

    normalized_preview = normalize_text(input_text) if input_text else ""
    word_count = len(normalized_preview.split()) if normalized_preview else 0

    st.caption(
        f"Ước lượng đầu vào: **{len(normalized_preview):,}** ký tự · "
        f"**{word_count:,}** từ"
    )

    submit_clicked = st.button(
        "Kiểm tra trùng lặp", icon=":material/search:", type="primary",
    )

    if submit_clicked:
        if not input_text or not input_text.strip():
            st.warning("Vui lòng nhập nội dung hoặc tải lên tệp hợp lệ trước khi kiểm tra.")
            return

        try:
            resources = get_system_resources()
        except Exception:
            st.error("Chưa thể bắt đầu kiểm tra. Vui lòng thử lại sau.")
            return

        reference_catalog = resources["reference_catalog"]
        if not reference_catalog:
            st.warning("Kho văn bản tham chiếu hiện đang trống, chưa thể thực hiện kiểm tra.")
            return

        with st.spinner("Đang phân tích văn bản và lưu kết quả kiểm tra..."):
            try:
                result = run_plagiarism_check(
                    input_text=input_text,
                    lexical_matcher=resources["lexical_matcher"],
                    semantic_matcher=resources["semantic_matcher"],
                    reference_catalog=reference_catalog,
                    source_type=source_type,
                    file_name=file_name,
                    top_k=min(DEFAULT_TOP_K, len(reference_catalog)),
                    persist=True,
                    user_id=user["ma_nguoi_dung"],
                )
            except CheckResultPersistenceError as error:
                st.error(f"{error} Vui lòng thử lại; kết quả chưa được lưu.")
                return
            except Exception:
                st.error("Không thể hoàn tất kiểm tra. Vui lòng thử lại.")
                return

        st.session_state["selected_check_id"] = result["ma_lan_kiem_tra"]
        st.session_state["active_check_result"] = result
        navigate_to("results")


if __name__ == "__main__":
    render_submit_page()
