"""Trang nhập tài liệu và bắt đầu một lần kiểm tra."""

import hashlib

import streamlit as st

from plagiarism_checker.check_service import (
    CheckResultPersistenceError,
    DEFAULT_FLAG_THRESHOLD,
    DEFAULT_LEXICAL_WEIGHT,
    DEFAULT_TOP_K,
    run_plagiarism_check,
)
from plagiarism_checker.file_parser import extract_text_from_uploaded_file
from views.ui_shared import (
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)


def _clear_input_text() -> None:
    st.session_state["submit_text_input"] = ""


def _choose_another_file() -> None:
    version = int(st.session_state.get("submit_upload_version", 0))
    st.session_state.pop(f"submit_upload_{version}", None)
    st.session_state["submit_upload_version"] = version + 1


def _format_count(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def render_submit_page() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources)

    render_page_header(
        "Tạo lần kiểm tra",
        "Dán văn bản hoặc tải tài liệu lên để bắt đầu kiểm tra tương đồng.",
    )

    reference_catalog = resources.get("reference_catalog", [])
    lexical_matcher = resources.get("lexical_matcher")
    semantic_matcher = resources.get("semantic_matcher")
    if not reference_catalog or lexical_matcher is None or semantic_matcher is None:
        st.warning("Kho tài liệu tham chiếu hiện chưa sẵn sàng. Hãy thử lại sau.")
        return

    input_mode = st.radio(
        "Cách cung cấp nội dung",
        options=["Dán văn bản", "Tải tệp"],
        horizontal=True,
        key="submit_input_method",
    )

    input_text = ""
    source_type = "paste"
    file_name = None

    if input_mode == "Dán văn bản":
        st.caption("Dán nội dung cần kiểm tra vào ô bên dưới.")
        if "submit_text_input" not in st.session_state:
            st.session_state["submit_text_input"] = ""

        input_text = st.text_area(
            "Nội dung văn bản",
            height=320,
            key="submit_text_input",
            placeholder="Dán văn bản cần kiểm tra tại đây...",
        )
        st.button(
            "Xóa nội dung",
            on_click=_clear_input_text,
        )
    else:
        source_type = "upload"
        st.caption(
            "Hỗ trợ tệp .txt và .docx. Với tệp Word, hệ thống đọc nội dung đoạn "
            "văn bản và bảng."
        )
        upload_version = int(st.session_state.setdefault("submit_upload_version", 0))
        uploaded_file = st.file_uploader(
            "Chọn tệp cần kiểm tra",
            type=["txt", "docx"],
            key=f"submit_upload_{upload_version}",
            help="Chọn một tệp văn bản .txt hoặc tài liệu Word .docx.",
        )

        if uploaded_file is None:
            st.info("Chưa có tệp được chọn.")
        else:
            file_name = uploaded_file.name
            file_bytes = uploaded_file.getvalue()
            st.text(f"Tệp đã chọn: {file_name}")

            if not file_bytes:
                st.error("Tệp đang rỗng. Hãy chọn một tệp khác có nội dung.")
            else:
                try:
                    input_text = extract_text_from_uploaded_file(file_name, file_bytes)
                except Exception:
                    st.error(
                        "Tệp rỗng hoặc không đọc được văn bản. Hãy chọn tệp "
                        ".txt hoặc .docx hợp lệ có nội dung rồi thử lại."
                    )
                else:
                    st.subheader("Xem trước nội dung")
                    preview_key = hashlib.sha256(file_bytes).hexdigest()[:16]
                    st.text_area(
                        "Nội dung trích xuất từ tệp",
                        value=input_text,
                        height=280,
                        disabled=True,
                        key=f"submit_preview_{preview_key}",
                    )
                    st.success("Đã đọc nội dung tệp.")

            st.button(
                "Chọn tệp khác",
                on_click=_choose_another_file,
            )

    if input_text:
        character_count = len(input_text)
        word_count = len(input_text.split())
        st.caption(
            f"{_format_count(character_count)} ký tự · "
            f"{_format_count(word_count)} từ (ước tính)"
        )
    elif input_mode == "Dán văn bản":
        st.info("Chưa có nội dung. Nhập hoặc dán văn bản để tiếp tục.")

    with st.expander("Tùy chọn nâng cao", expanded=False):
        lexical_weight = st.slider(
            "Trọng số từ vựng (α)",
            min_value=0.0,
            max_value=1.0,
            value=DEFAULT_LEXICAL_WEIGHT,
            step=0.05,
            help="Điều chỉnh tỷ trọng so khớp từ vựng trong điểm kết hợp.",
        )
        flag_threshold = st.slider(
            "Ngưỡng đánh dấu câu nghi ngờ",
            min_value=0.10,
            max_value=0.90,
            value=DEFAULT_FLAG_THRESHOLD,
            step=0.05,
            help="Câu được đánh dấu khi điểm kết hợp đạt ngưỡng này.",
        )
        max_refs = min(10, len(reference_catalog))
        top_k = st.slider(
            "Số nguồn đối chiếu (Top-K)",
            min_value=1,
            max_value=max_refs,
            value=min(DEFAULT_TOP_K, max_refs),
            help="Số nguồn được lưu và hiển thị cho mỗi câu.",
        )

    input_is_empty = not input_text or not input_text.strip()
    check_in_progress = bool(
        st.session_state.get("submit_check_in_progress", False)
    )
    action_col, back_col = st.columns([1, 1])
    with action_col:
        submit_clicked = st.button(
            "Bắt đầu kiểm tra",
            type="primary",
            disabled=input_is_empty or check_in_progress,
            width="stretch",
        )
    with back_col:
        if st.button("Quay lại lịch sử", width="stretch"):
            navigate_to("history")

    if submit_clicked:
        if input_is_empty:
            st.warning("Hãy nhập nội dung hoặc chọn tệp có văn bản trước khi kiểm tra.")
            return

        if st.session_state.get("submit_check_in_progress", False):
            return

        st.session_state["submit_check_in_progress"] = True
        try:
            with st.spinner("Đang kiểm tra văn bản..."):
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
                )
        except CheckResultPersistenceError:
            st.error(
                "Không lưu được kết quả kiểm tra. Nội dung vẫn còn trên trang; "
                "hãy thử lại."
            )
            return
        except Exception:
            st.error(
                "Không thể hoàn tất lần kiểm tra. Nội dung vẫn còn trên trang; "
                "hãy thử lại sau."
            )
            return
        finally:
            st.session_state["submit_check_in_progress"] = False

        st.session_state["selected_check_id"] = result["ma_lan_kiem_tra"]
        st.session_state["active_check_result"] = result
        navigate_to("results")


if __name__ == "__main__":
    render_submit_page()
