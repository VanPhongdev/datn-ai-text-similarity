"""Thành phần dùng chung cho các trang giao diện Streamlit."""

import html
import sys
from datetime import datetime
from math import isfinite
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
from plagiarism_checker.semantic_matching import SentenceBertMatcher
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


def format_missing(value, fallback: str = "—") -> str:
    if value is None or value == "":
        return fallback
    return str(value)


def format_percent(value, decimal_places: int = 2) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not isfinite(number):
        return "—"
    return f"{number:.{decimal_places}f}".replace(".", ",") + "%"


def format_datetime(value: str | None) -> str:
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return str(value)
    return parsed.strftime("%d/%m/%Y, %H:%M")


def inject_custom_styles() -> None:
    """Áp dụng style trung tính dùng chung cho các trang Streamlit."""
    st.markdown(
        """
        <style>
        :root {
            --ui-text: #202a35;
            --ui-muted: #5d6874;
            --ui-border: #d7dde3;
            --ui-surface: #ffffff;
            --ui-page: #f6f7f8;
            --ui-accent: #245c70;
            --ui-highlight: #fff1b8;
        }
        .stApp {
            color: var(--ui-text);
            background: var(--ui-page);
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1280px;
        }
        .thesis-header {
            padding: 0 0 1rem 0;
            border-bottom: 1px solid var(--ui-border);
            margin-bottom: 1.25rem;
        }
        .thesis-header h1 {
            margin: 0 0 0.35rem 0;
            font-size: 1.75rem;
            line-height: 1.25;
            color: var(--ui-text);
        }
        .thesis-header p {
            margin: 0;
            color: var(--ui-muted);
            font-size: 1rem;
            line-height: 1.5;
        }
        .overall-banner {
            padding: 1rem 1.1rem;
            border: 1px solid var(--ui-border);
            background: var(--ui-surface);
            margin-bottom: 0.75rem;
        }
        .overall-banner.level-low {
            border-left: 4px solid #567b68;
        }
        .overall-banner.level-medium {
            border-left: 4px solid #8a7446;
        }
        .overall-banner.level-high {
            border-left: 4px solid #765d67;
        }
        .highlight-box {
            padding: 1.1rem 1.25rem;
            border: 1px solid var(--ui-border);
            background: var(--ui-surface);
            line-height: 1.8;
            font-size: 1.02rem;
            color: var(--ui-text);
            overflow-wrap: anywhere;
        }
        .hl-high {
            background: #dcecf0;
            color: #173b49;
            border-bottom: 2px solid #47788a;
            padding: 1px 3px;
            font-weight: 500;
        }
        .hl-medium {
            background: var(--ui-highlight);
            color: #463b1d;
            border-bottom: 2px solid #a18a4d;
            padding: 1px 3px;
            font-weight: 500;
        }
        .hl-low {
            padding: 0;
        }
        .hl-badge {
            font-size: 0.8rem;
            font-weight: 600;
            margin-left: 0.25rem;
        }
        .legend-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.8rem 1.25rem;
            margin-bottom: 0.75rem;
            font-size: 0.9rem;
            color: var(--ui-muted);
        }
        .legend-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
        }
        .legend-dot {
            width: 12px;
            height: 12px;
            border: 1px solid var(--ui-border);
            display: inline-block;
        }
        .history-record {
            padding: 0.9rem 0;
            border-bottom: 1px solid var(--ui-border);
        }
        .history-record-title {
            margin: 0 0 0.3rem 0;
            color: var(--ui-text);
            font-size: 1.05rem;
            font-weight: 600;
        }
        .history-record-meta {
            color: var(--ui-muted);
            font-size: 0.92rem;
            line-height: 1.5;
        }
        button:focus-visible, a:focus-visible, input:focus-visible {
            outline: 2px solid var(--ui-accent);
            outline-offset: 2px;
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


def render_sidebar_summary(_resources: dict) -> None:
    with st.sidebar:
        st.caption(
            "Điểm tương đồng là chỉ số hỗ trợ rà soát, "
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
