"""Màn bắt đầu lượt kiểm tra tương đồng."""

import html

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
    format_number,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)


SAMPLE_MIXED_TEXT = (
    "Trí tuệ nhân tạo đang phát triển nhanh chóng. "
    "Các kỹ thuật học sâu dùng mạng nơ-ron nhân tạo giúp phân tích dữ liệu hiệu quả hơn. "
    "Chiều nay sinh viên khoa Công nghệ thông tin tham gia buổi bảo vệ đồ án tốt nghiệp tại hội trường."
)


def _load_sample_text() -> None:
    st.session_state["submit_text_input"] = SAMPLE_MIXED_TEXT


def _clear_input_text() -> None:
    st.session_state["submit_text_input"] = ""


def _clear_uploaded_file() -> None:
    st.session_state["submit_upload_generation"] = int(st.session_state.get("submit_upload_generation", 0)) + 1


def _reset_parameters() -> None:
    st.session_state["submit_alpha"] = DEFAULT_LEXICAL_WEIGHT
    st.session_state["submit_threshold"] = DEFAULT_FLAG_THRESHOLD
    st.session_state["submit_top_k"] = DEFAULT_TOP_K


def _inject_submit_css() -> None:
    st.markdown("""
    <style>
    .submit-grid{display:grid;grid-template-columns:minmax(0,1.85fr) minmax(310px,1fr);gap:20px;align-items:start}
    .how-card{background:#fff;border:1px solid #E6EAF2;border-radius:16px;box-shadow:0 8px 24px rgba(15,23,42,.05)}
.input-card-title{font-size:16px;font-weight:650;color:#0F172A;margin-bottom:4px}.input-card-subtitle{font-size:13px;color:#6B7488;margin-bottom:18px}
.mode-title{font-size:12px;color:#6B7488;margin-bottom:5px}[data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-submit_input_mode_v2) [role=radiogroup]{background:#F1F3F8;border:1px solid #E6EAF2;border-radius:11px;padding:4px;gap:4px;width:max-content;margin-bottom:16px}[data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-submit_input_mode_v2) [role=radiogroup] label{padding:6px 16px;border-radius:8px!important;color:#59647A;font-size:13px}[data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-submit_input_mode_v2) [role=radiogroup] label:has(input:checked){background:#fff;box-shadow:0 2px 7px #0f172a12;color:#243B79}
    .upload-prompt{padding:25px 14px 8px;text-align:center;color:#182642}.upload-icon{font-size:25px;color:#2F5BEA;margin-bottom:7px}.upload-title{font-size:14px;font-weight:600}.upload-help{font-size:12px;color:#758099;margin-top:5px}
    [data-testid="stFileUploader"]{border:1px dashed #B8C7EA;border-radius:14px;background:linear-gradient(135deg,#F7F9FF,#FAF8FF);padding:8px 12px 12px}[data-testid="stFileUploaderDropzone"]{border:0!important;background:transparent!important}[data-testid="stFileUploaderDropzoneInstructions"]>div:first-child{display:none}[data-testid="stFileUploaderDropzoneInstructions"]>div:nth-child(2){display:none}[data-testid="stFileUploaderDropzone"] button{font-size:0!important;min-width:100px}[data-testid="stFileUploaderDropzone"] button:after{content:'Chọn tệp';font-size:13px}
    .file-card{display:flex;align-items:center;gap:12px;border:1px solid #E6EAF2;background:#FBFCFF;border-radius:12px;padding:12px 14px;margin-top:10px}.file-mark{width:38px;height:42px;display:grid;place-items:center;border-radius:9px;background:#EEF2FF;color:#395BC1;font-size:19px;flex:0 0 38px}.file-info{min-width:0;flex:1}.file-name{font-size:13px;font-weight:650;color:#182642;overflow-wrap:anywhere}.file-size{font-size:11px;color:#778197;margin-top:3px}.file-type{font-size:10px;font-weight:650;color:#53627E;background:#EEF1F6;border-radius:99px;padding:4px 8px}.stats-chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:13px}.stats-chip{background:#F4F6FA;color:#59647A;padding:6px 10px;border-radius:99px;font-size:11px}.stats-chip b{color:#17233B;font-weight:650}.st-key-submit_sample_link button,.st-key-submit_clear_text button{border:0!important;background:transparent!important;color:#3159C9!important;min-height:28px;padding:0!important;font-size:12px;font-weight:550}.st-key-submit_sample_link button:hover,.st-key-submit_clear_text button:hover{text-decoration:underline;transform:none}
    .model-title{font-size:15px;font-weight:650;color:#0F172A;margin-bottom:15px}.model-control-label{font-size:12px;font-weight:600;color:#26344E;margin:12px 0 2px}.model-control-help{font-size:11px;line-height:1.5;color:#7A8498;margin-bottom:2px}.weight-labels{display:flex;justify-content:space-between;font-size:10px;color:#647089;margin-top:6px}.st-key-submit_reset_parameters button{border:0!important;background:transparent!important;color:#3159C9!important;padding:0!important;min-height:30px;font-size:12px}.st-key-submit_start_check button{min-height:48px!important;font-size:14px!important;border-radius:11px!important}.how-card{padding:17px 18px;margin-top:14px;border:1px solid #E8ECF2;border-radius:13px;background:#FBFCFF}.how-title{font-size:13px;font-weight:650;color:#182642;margin-bottom:11px}.how-step{display:flex;gap:10px;align-items:center;font-size:11px;color:#59647A;margin:9px 0}.how-num{width:23px;height:23px;border-radius:8px;background:#F0F3FA;color:#435A91;display:grid;place-items:center;font:600 11px 'JetBrains Mono',monospace;flex:0 0 23px}.how-arrow{color:#A0A9B8;margin-left:32px;font-size:10px}.progress-steps{display:grid;gap:8px}.progress-step{padding:8px 10px;border:1px solid #E7EAF1;border-radius:9px;background:#fff;font-size:12px;color:#47546B}
    @media(max-width:850px){.submit-grid{grid-template-columns:1fr}}
    </style>
    """, unsafe_allow_html=True)


def _render_stats(text: str) -> None:
    normalized = normalize_text(text) if text else ""
    char_count = len(normalized)
    word_count = len(normalized.split()) if normalized else 0
    sentence_count = len(split_sentences(normalized)) if normalized else 0
    st.markdown(
        f"<div class='stats-chips'><span class='stats-chip'><b>{format_number(char_count, 0)}</b> ký tự</span>"
        f"<span class='stats-chip'><b>{format_number(word_count, 0)}</b> từ ước lượng</span>"
        f"<span class='stats-chip'><b>{format_number(sentence_count, 0)}</b> câu dự kiến</span></div>",
        unsafe_allow_html=True,
    )


def render_submit_page() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources, "submit")
    _inject_submit_css()
    render_page_header("Kiểm tra mới", "Tải lên tài liệu hoặc dán nội dung để bắt đầu phân tích tương đồng.")

    reference_catalog = resources.get("reference_catalog", [])
    lexical_matcher = resources.get("lexical_matcher")
    semantic_matcher = resources.get("semantic_matcher")
    has_system = bool(reference_catalog and lexical_matcher is not None and semantic_matcher is not None)
    if not has_system:
        st.warning("Kho tham chiếu hiện chưa sẵn sàng, nên chưa thể bắt đầu kiểm tra.")

    left_col, right_col = st.columns([1.85, 1.0], gap="large")
    input_text = ""
    source_type = "paste"
    file_name = None
    parse_error = None

    with left_col, st.container(border=True):
        st.markdown("<div class='input-card-title'>Văn bản cần kiểm tra</div><div class='input-card-subtitle'>Chọn một cách nhập. Nội dung của bạn được đối chiếu với kho tham chiếu.</div>", unsafe_allow_html=True)
        input_mode = st.radio(
            "Hình thức nhập",
            options=["Tải tệp", "Dán văn bản"],
            index=1,
            horizontal=True,
            key="submit_input_mode_v2",
            label_visibility="collapsed",
        )

        if input_mode == "Dán văn bản":
            source_type = "paste"
            if "submit_text_input" not in st.session_state:
                st.session_state["submit_text_input"] = ""
            input_text = st.text_area(
                "Nội dung văn bản",
                height=330,
                key="submit_text_input",
                placeholder="Dán nội dung tiếng Việt tại đây…",
                label_visibility="collapsed",
            )
            links_col, _ = st.columns([1.3, 5])
            with links_col:
                link_a, link_b = st.columns(2)
                with link_a:
                    st.button("Dùng văn bản mẫu", key="submit_sample_link", on_click=_load_sample_text)
                with link_b:
                    st.button("Xóa nội dung", key="submit_clear_text", on_click=_clear_input_text)
            _render_stats(input_text)
        else:
            source_type = "upload"
            st.markdown("<div class='upload-prompt'><div class='upload-icon'>⇧</div><div class='upload-title'>Kéo thả tệp vào đây hoặc chọn tệp</div><div class='upload-help'>Hỗ trợ .txt và .docx</div></div>", unsafe_allow_html=True)
            uploaded_file = st.file_uploader(
                "Tệp đầu vào",
                type=["txt", "docx"],
                key=f"submit_uploaded_file_{st.session_state.get('submit_upload_generation', 0)}",
                label_visibility="collapsed",
                help="Hỗ trợ trích xuất TXT (UTF-8/CP1258) và Microsoft Word (.docx).",
            )
            if uploaded_file is not None:
                file_name = uploaded_file.name
                try:
                    input_text = extract_text_from_uploaded_file(uploaded_file.name, uploaded_file.getvalue())
                    suffix = uploaded_file.name.rsplit(".", 1)[-1].upper() if "." in uploaded_file.name else "TỆP"
                    size_kb = uploaded_file.size / 1024
                    file_html = (
                        f"<div class='file-card'><span class='file-mark'>▤</span><div class='file-info'>"
                        f"<div class='file-name'>{html.escape(uploaded_file.name)}</div><div class='file-size'>{format_number(size_kb, 1)} KB</div>"
                        f"</div><span class='file-type'>.{html.escape(suffix)}</span></div>"
                    )
                    st.markdown(file_html, unsafe_allow_html=True)
                    _, clear_col = st.columns([4, 1])
                    with clear_col:
                        st.button("Xóa tệp", key="submit_clear_upload", on_click=_clear_uploaded_file, width="stretch")
                    with st.expander("Xem trước nội dung đã trích xuất"):
                        st.text_area("Nội dung trích xuất", value=input_text, height=180, disabled=True, label_visibility="collapsed")
                    _render_stats(input_text)
                except ValueError as error:
                    parse_error = str(error)
                    st.error(f"Không thể đọc tệp: {parse_error}")
                    st.caption("Kiểm tra lại định dạng .txt hoặc .docx; với tệp Word, hãy lưu lại dưới dạng .docx rồi thử lại.")
                    input_text = ""

    with right_col, st.container(border=True):
        st.markdown("<div class='model-title'>Tinh chỉnh mô hình</div>", unsafe_allow_html=True)
        lexical_weight = st.slider(
            "Trọng số từ vựng α",
            min_value=0.0,
            max_value=1.0,
            value=DEFAULT_LEXICAL_WEIGHT,
            step=0.05,
            key="submit_alpha",
            help="α điều chỉnh mức ảnh hưởng của TF-IDF trong điểm kết hợp.",
        )
        semantic_weight = 1.0 - lexical_weight
        st.markdown(
            f"<div class='contribution-track'><span style='width:{lexical_weight*100:.2f}%'></span><span style='width:{semantic_weight*100:.2f}%'></span></div>"
            f"<div class='weight-labels'><span>Từ vựng (TF-IDF) {format_number(lexical_weight*100,0)}%</span><span>Ngữ nghĩa (SBERT) {format_number(semantic_weight*100,0)}%</span></div>",
            unsafe_allow_html=True,
        )
        st.markdown("<div class='model-control-help'>Cân bằng tín hiệu trùng từ ngữ và tương đồng về nghĩa.</div>", unsafe_allow_html=True)

        flag_threshold = st.slider(
            "Ngưỡng đánh dấu",
            min_value=0.10,
            max_value=0.90,
            value=DEFAULT_FLAG_THRESHOLD,
            step=0.05,
            key="submit_threshold",
            help="Câu có điểm kết hợp từ ngưỡng này trở lên sẽ được đánh dấu để bạn rà soát.",
        )
        st.markdown("<div class='model-control-help'>Điểm càng gần ngưỡng càng cần được xem cùng ngữ cảnh.</div>", unsafe_allow_html=True)

        max_refs = max(1, min(10, len(reference_catalog)))
        default_top_k = min(DEFAULT_TOP_K, max_refs)
        if "submit_top_k" not in st.session_state:
            st.session_state["submit_top_k"] = default_top_k
        if st.session_state["submit_top_k"] > max_refs:
            st.session_state["submit_top_k"] = max_refs
        top_k = st.slider(
            "Số nguồn đối chiếu · Top-K",
            min_value=1,
            max_value=max_refs,
            value=default_top_k,
            key="submit_top_k",
            help="Số tài liệu có điểm cao nhất được lưu và hiển thị cho mỗi câu.",
        )
        st.markdown("<div class='model-control-help'>Số lượng nguồn tham chiếu được giữ lại cho mỗi câu.</div>", unsafe_allow_html=True)

        st.button("Đặt lại mặc định", key="submit_reset_parameters", on_click=_reset_parameters)

        valid_input = bool(input_text and input_text.strip()) and parse_error is None
        system_ready = has_system
        if not valid_input:
            st.caption("Nhập văn bản hoặc chọn tệp hợp lệ để bắt đầu.")
        submit_clicked = st.button(
            "Bắt đầu kiểm tra",
            type="primary",
            width="stretch",
            disabled=not (valid_input and system_ready),
            key="submit_start_check",
        )
        st.markdown("""
        <div class='how-card'><div class='how-title'>Hệ thống hoạt động thế nào</div>
        <div class='how-step'><span class='how-num'>✧</span><span>Tiền xử lý văn bản</span></div>
        <div class='how-arrow'>↓</div>
        <div class='how-step'><span class='how-num'>↔</span><span>So khớp từ vựng + ngữ nghĩa</span></div>
        <div class='how-arrow'>↓</div>
        <div class='how-step'><span class='how-num'>Σ</span><span>Tổng hợp điểm</span></div></div>
        """, unsafe_allow_html=True)

    if submit_clicked:
        with st.status("Đang kiểm tra văn bản…", expanded=True) as progress:
            st.markdown("<div class='progress-steps'><div class='progress-step'>1 · Tiền xử lý</div><div class='progress-step'>2 · Đối chiếu từ vựng</div><div class='progress-step'>3 · Đối chiếu ngữ nghĩa</div><div class='progress-step'>4 · Tổng hợp điểm</div></div>", unsafe_allow_html=True)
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
                )
            except CheckResultPersistenceError as error:
                progress.update(label="Phân tích xong nhưng chưa lưu được kết quả", state="error", expanded=True)
                st.error(f"{error} Vui lòng thử lại; kết quả chưa được lưu.")
                return
            except Exception as error:
                progress.update(label="Không thể hoàn tất kiểm tra", state="error", expanded=True)
                st.error(f"Không thể hoàn tất kiểm tra: {error}")
                return
            progress.update(label="Phân tích hoàn tất", state="complete", expanded=False)

        st.session_state["selected_check_id"] = result["ma_lan_kiem_tra"]
        st.session_state["active_check_result"] = result
        navigate_to("results")


if __name__ == "__main__":
    render_submit_page()
