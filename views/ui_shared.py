"""Thành phần dùng chung cho các trang giao diện Streamlit."""

import html
import sys
from pathlib import Path

import numpy as np
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from plagiarism_checker.check_service import build_reference_catalog
from plagiarism_checker.dataset_loader import load_dataset
from plagiarism_checker.lexical_matching import TfidfLexicalMatcher
from plagiarism_checker.semantic_indexing import (
    build_reference_index,
    sync_reference_corpus,
)
from plagiarism_checker.semantic_matching import MODEL_NAME, SentenceBertMatcher
from plagiarism_checker.semantic_storage import get_reference_catalog


CATEGORY_LABELS = {
    "direct_copy": "Sao chép trực tiếp",
    "word_change": "Thay đổi từ ngữ",
    "paraphrase": "Diễn đạt lại",
    "unrelated": "Không liên quan",
}

SOURCE_LABELS = {
    "paste": "Dán văn bản",
    "upload": "Tải tệp lên",
}

STATUS_LABELS = {
    "success": "Hoàn thành",
    "pending": "Đang xử lý",
    "failed": "Thất bại",
}


def format_category(category: str | None) -> str:
    if not category:
        return "N/A"
    return CATEGORY_LABELS.get(category, category)


def format_source(source_type: str | None, file_name: str | None = None) -> str:
    label = SOURCE_LABELS.get(source_type or "", source_type or "Không rõ")
    if source_type == "upload" and file_name:
        return f"{label}: {file_name}"
    return label


def inject_custom_styles() -> None:
    """Áp dụng bộ style thống nhất giữa các trang."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 2.5rem;
        }
        .thesis-header {
            padding: 1rem 1.25rem;
            border-radius: 12px;
            background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 100%);
            border: 1px solid #dbeafe;
            margin-bottom: 1.25rem;
        }
        .thesis-header h1 {
            margin: 0 0 0.25rem 0;
            font-size: 1.65rem;
            color: #0f172a;
        }
        .thesis-header p {
            margin: 0;
            color: #475569;
            font-size: 0.95rem;
        }
        .overall-banner {
            padding: 1.1rem 1.25rem;
            border-radius: 12px;
            border: 1px solid #e2e8f0;
            background-color: #ffffff;
            margin-bottom: 1rem;
        }
        .overall-banner.level-low {
            border-left: 6px solid #16a34a;
            background-color: #f0fdf4;
        }
        .overall-banner.level-medium {
            border-left: 6px solid #d97706;
            background-color: #fffbeb;
        }
        .overall-banner.level-high {
            border-left: 6px solid #dc2626;
            background-color: #fef2f2;
        }
        .highlight-box {
            padding: 1rem 1.2rem;
            border-radius: 10px;
            border: 1px solid #e2e8f0;
            background-color: #ffffff;
            line-height: 1.85;
            font-size: 1rem;
            color: #1e293b;
        }
        .hl-high {
            background-color: #fee2e2;
            color: #7f1d1d;
            border-bottom: 2px solid #dc2626;
            padding: 2px 5px;
            border-radius: 4px;
            font-weight: 500;
        }
        .hl-medium {
            background-color: #fef3c7;
            color: #78350f;
            border-bottom: 2px solid #d97706;
            padding: 2px 5px;
            border-radius: 4px;
            font-weight: 500;
        }
        .hl-low {
            padding: 1px 2px;
        }
        .hl-badge {
            font-size: 0.75rem;
            font-weight: 600;
            opacity: 0.85;
            margin-left: 3px;
        }
        .legend-row {
            display: flex;
            flex-wrap: wrap;
            gap: 1rem;
            margin-bottom: 0.65rem;
            font-size: 0.88rem;
            color: #334155;
        }
        .legend-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
        }
        .legend-dot {
            width: 12px;
            height: 12px;
            border-radius: 3px;
            display: inline-block;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="thesis-header">
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource
def initialize_system_resources() -> dict:
    """Khởi tạo dataset, TF-IDF, Sentence-BERT và đồng bộ kho vector SQLite."""
    dataset = load_dataset()
    if not dataset:
        return {
            "lexical_matcher": None,
            "semantic_matcher": None,
            "dataset": [],
            "reference_catalog": [],
            "metadata_by_key": {},
        }

    sync_reference_corpus(dataset)
    build_reference_index()

    stored_catalog = get_reference_catalog()
    reference_catalog = build_reference_catalog(dataset, stored_catalog)

    if len(reference_catalog) != len(
        [row for row in dataset if row.get("reference_text", "").strip()]
    ):
        raise RuntimeError(
            "Embedding trong SQLite không khớp với tập văn bản tham chiếu."
        )

    reference_texts = [item["reference_text"] for item in reference_catalog]
    lexical_matcher = TfidfLexicalMatcher().fit(reference_texts)

    semantic_matcher = SentenceBertMatcher().fit_from_embeddings(
        list(range(len(reference_catalog))),
        np.stack([item["embedding"] for item in reference_catalog]),
    )

    metadata_by_key = {
        item["reference_key"]: {
            "pair_id": item["pair_id"],
            "category": item["category"],
        }
        for item in reference_catalog
    }

    return {
        "lexical_matcher": lexical_matcher,
        "semantic_matcher": semantic_matcher,
        "dataset": dataset,
        "reference_catalog": reference_catalog,
        "metadata_by_key": metadata_by_key,
    }


def get_system_resources() -> dict:
    test_resources = st.session_state.get("_test_resources")
    if test_resources is not None:
        return test_resources
    return initialize_system_resources()


def navigate_to(page_key: str) -> None:
    pages = st.session_state.get("_nav_pages", {})
    target = pages.get(page_key)
    if target is not None:
        st.switch_page(target)


def render_sidebar_summary(resources: dict) -> None:
    with st.sidebar:
        st.markdown("### Hệ thống kiểm tra trùng lặp")
        st.caption("ĐATN · TF-IDF + Sentence-BERT + Cosine Similarity")

        catalog = resources.get("reference_catalog", [])
        st.markdown(f"**Kho tham chiếu:** {len(catalog)} văn bản")
        st.markdown(f"**Mô hình ngữ nghĩa:** `{MODEL_NAME.split('/')[-1]}`")

        pages = st.session_state.get("_nav_pages", {})
        if pages:
            st.divider()
            st.markdown("**Điều hướng nhanh**")
            if "submit" in pages:
                st.page_link(pages["submit"], label="Nộp văn bản", icon="📝")
            if "results" in pages:
                st.page_link(pages["results"], label="Kết quả kiểm tra", icon="📊")
            if "history" in pages:
                st.page_link(pages["history"], label="Lịch sử kiểm tra", icon="🕘")

        st.divider()
        st.caption(
            "Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, "
            "không phải kết luận tự động về hành vi đạo văn."
        )


def build_highlighted_html(
    normalized_text: str,
    input_segments: list[dict],
) -> str:
    """Dựng HTML tô màu các đoạn nghi ngờ trùng lặp ngay trong văn bản đầu vào."""
    if not normalized_text:
        return "<div class='highlight-box'>Không có nội dung văn bản.</div>"

    if not input_segments:
        return f"<div class='highlight-box'>{html.escape(normalized_text)}</div>"

    ordered = sorted(input_segments, key=lambda item: item["vi_tri_bat_dau"])
    parts = ["<div class='highlight-box'>"]
    cursor = 0

    for seg in ordered:
        start = max(cursor, int(seg["vi_tri_bat_dau"]))
        end = min(len(normalized_text), int(seg["vi_tri_ket_thuc"]))
        if start > cursor:
            parts.append(html.escape(normalized_text[cursor:start]))

        slice_text = (
            normalized_text[start:end]
            if end > start
            else seg["noi_dung_chuan_hoa"]
        )
        score_pct = float(seg["similarity_percentage"])
        severity = seg.get("severity", "low")
        sentence_no = int(seg["thu_tu_doan"]) + 1
        tooltip = html.escape(
            f"Câu #{sentence_no} | Kết hợp: {score_pct:.2f}% "
            f"(TF-IDF: {seg['diem_tu_vung_tot_nhat'] * 100:.1f}%, "
            f"SBERT: {seg['diem_ngu_nghia_sau_cat_tot_nhat'] * 100:.1f}%)"
        )

        if seg.get("dang_chu_y") == 1:
            css_class = "hl-high" if severity == "high" else "hl-medium"
            parts.append(
                f"<span class='{css_class}' title='{tooltip}'>"
                f"{html.escape(slice_text)}"
                f"<span class='hl-badge'>[{score_pct:.0f}%]</span>"
                f"</span>"
            )
        else:
            parts.append(
                f"<span class='hl-low' title='{tooltip}'>"
                f"{html.escape(slice_text)}"
                f"</span>"
            )

        cursor = max(cursor, end)

    if cursor < len(normalized_text):
        parts.append(html.escape(normalized_text[cursor:]))

    parts.append("</div>")
    return "".join(parts)
