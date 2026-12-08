"""Trang 1: Nộp văn bản đầu vào để kiểm tra trùng lặp."""

import streamlit as st

from plagiarism_checker.check_service import (
    CheckResultPersistenceError,
    DEFAULT_FLAG_THRESHOLD,
    DEFAULT_LEXICAL_WEIGHT,
    DEFAULT_TOP_K,
    run_plagiarism_check,
)
from plagiarism_checker.file_parser import extract_text_from_uploaded_file
from plagiarism_checker.preprocessing import normalize_text, split_sentences
from views.ui_shared import (
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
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
    resources = get_system_resources()
    render_sidebar_summary(resources, active_key="submit")

    render_page_header(
        "Kiểm tra văn bản mới",
        "Nhập trực tiếp nội dung hoặc tải lên tệp .txt / .docx để đối chiếu "
        "với kho văn bản tham chiếu bằng TF-IDF và Sentence-BERT.",
        eyebrow="Kiểm tra mới · Nộp & cấu hình tham số",
    )

    reference_catalog = resources.get("reference_catalog", [])
    lexical_matcher = resources.get("lexical_matcher")
    semantic_matcher = resources.get("semantic_matcher")

    if not reference_catalog or lexical_matcher is None or semantic_matcher is None:
        st.warning("Kho văn bản tham chiếu hiện đang trống, chưa thể thực hiện kiểm tra.")
        return

    left_col, right_col = st.columns([2.1, 1.0], gap="large")

    input_text = ""
    source_type = "paste"
    file_name = None

    with left_col:
        st.subheader("1. Nguồn văn bản đầu vào")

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
                    on_click=_load_sample_text,
                    width="stretch",
                )
            with action_col2:
                st.button(
                    "Xóa nội dung",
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
        sentence_count = (
            len(split_sentences(normalized_preview)) if normalized_preview else 0
        )
        word_count = len(normalized_preview.split()) if normalized_preview else 0

        stat1, stat2, stat3 = st.columns(3)
        stat1.metric("Số ký tự", f"{len(normalized_preview):,}")
        stat2.metric("Số từ ước lượng", f"{word_count:,}")
        stat3.metric("Số câu dự kiến", f"{sentence_count}")

    with right_col:
        st.subheader("2. Tham số kiểm tra")
        with st.container(border=True):
            lexical_weight = st.slider(
                "Trọng số TF-IDF (alpha)",
                min_value=0.0,
                max_value=1.0,
                value=DEFAULT_LEXICAL_WEIGHT,
                step=0.05,
                key="submit_lexical_weight",
                help="Trọng số 1 - alpha được phân bổ cho Sentence-BERT.",
            )
            st.caption(
                f"Tỷ lệ kết hợp: **{lexical_weight:.0%} TF-IDF** + "
                f"**{1.0 - lexical_weight:.0%} Sentence-BERT**"
            )

            flag_threshold = st.slider(
                "Ngưỡng đánh dấu đoạn nghi ngờ",
                min_value=0.10,
                max_value=0.90,
                value=DEFAULT_FLAG_THRESHOLD,
                step=0.05,
                key="submit_flag_threshold",
                help="Các câu có điểm kết hợp >= ngưỡng này sẽ được đánh dấu nghi ngờ trùng lặp.",
            )
            st.caption(f"Ngưỡng hiện tại: **{flag_threshold:.0%}**")

            max_refs = min(10, len(reference_catalog))
            top_k = st.slider(
                "Số nguồn đối chiếu Top-K",
                min_value=1,
                max_value=max_refs,
                value=min(DEFAULT_TOP_K, max_refs),
                key="submit_top_k",
                help="Số tài liệu tham chiếu có điểm cao nhất được lưu và hiển thị cho mỗi câu.",
            )

        st.write("")
        submit_clicked = st.button(
            "Kiểm tra trùng lặp",
            type="primary",
            width="stretch",
        )

    if submit_clicked:
        if not input_text or not input_text.strip():
            st.warning("Vui lòng nhập nội dung hoặc tải lên tệp hợp lệ trước khi kiểm tra.")
            return

        with st.spinner("Đang phân tích văn bản và lưu kết quả kiểm tra..."):
            try:
                result = run_plagiarism_check(
                    input_text=input_text,
                    lexical_matcher=lexical_matcher,
                    semantic_matcher=semantic_matcher,
                    reference_catalog=reference_catalog,
                    source_type=source_type,
                    file_name=file_name,
                    lexical_weight=lexical_weight,
                    flag_threshold=flag_threshold,
                    top_k=top_k,
                    persist=True,
                    user_id=user["ma_nguoi_dung"],
                )
            except CheckResultPersistenceError as error:
                st.error(f"{error} Vui lòng thử lại; kết quả chưa được lưu.")
                return
            except Exception as error:
                st.error(f"Không thể hoàn tất kiểm tra: {error}")
                return

        st.session_state["selected_check_id"] = result["ma_lan_kiem_tra"]
        st.session_state["active_check_result"] = result
        navigate_to("results")


if __name__ == "__main__":
    render_submit_page()
