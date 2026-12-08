"""Thành phần dùng chung và hệ thống giao diện Modern Academic Editorial."""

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


PALETTE = {
    "bg": "#F8FAFC",
    "surface": "#FFFFFF",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "text": "#0F172A",
    "text_muted": "#475569",
    "accent": "#1E3A8A",
    "accent_soft": "#EFF6FF",
    "low": "#0F766E",
    "low_bg": "#F0FDFA",
    "low_border": "#99F6E4",
    "medium": "#B45309",
    "medium_bg": "#FFFBEB",
    "medium_border": "#FDE68A",
    "high": "#B91C1C",
    "high_bg": "#FEF2F2",
    "high_border": "#FECACA",
}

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

NAV_ITEMS = [
    ("home", "Trang chủ", "🏠"),
    ("submit", "Kiểm tra mới", "📝"),
    ("results", "Kết quả", "📊"),
    ("history", "Lịch sử", "🕘"),
    ("report", "Báo cáo", "📑"),
    ("methodology", "Phương pháp & đánh giá", "🔬"),
    ("profile", "Tài khoản", "👤"),
]

ADMIN_NAV_ITEMS = [
    ("admin", "Dashboard Admin", "🛡️"),
    ("warehouse", "Quản lý kho tài liệu", "🗄️"),
    ("methodology", "Phương pháp & đánh giá", "🔬"),
    ("profile", "Hồ sơ quản trị", "👤"),
]


def format_category(category: str | None) -> str:
    if not category:
        return "N/A"
    return CATEGORY_LABELS.get(category, category)


def format_source(source_type: str | None, file_name: str | None = None) -> str:
    label = SOURCE_LABELS.get(source_type or "", source_type or "Không rõ")
    if source_type == "upload" and file_name:
        return f"{label}: {file_name}"
    return label


def classify_overall_level(score_pct: float) -> tuple[str, str, str]:
    """Trả về (css_class, nhãn_mức_độ, mã_màu) theo các mốc 20% và 50%."""
    if score_pct >= 50.0:
        return "level-high", "Mức độ trùng lặp cao — Đáng chú ý", PALETTE["high"]
    if score_pct >= 20.0:
        return "level-medium", "Mức độ trùng lặp trung bình — Cần rà soát", PALETTE["medium"]
    return "level-low", "Mức độ trùng lặp thấp — An toàn", PALETTE["low"]


def init_session_state() -> None:
    """Đảm bảo các khóa trạng thái dùng chung luôn được khởi tạo nhất quán."""
    defaults = {
        "selected_check_id": None,
        "active_check_result": None,
        "submit_text_input": "",
    }
    for key, default_val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default_val


def inject_custom_styles() -> None:
    """Áp dụng hệ thống CSS Modern Academic Editorial tương thích Streamlit."""
    st.markdown(
        """
        <style>
        /* Khai báo font cục bộ hỗ trợ đầy đủ tiếng Việt */
        @font-face {
            font-family: 'Inter Variable';
            font-style: normal;
            font-display: swap;
            font-weight: 100 900;
            src: url('/app/static/fonts/inter-vietnamese-wght-normal.woff2') format('woff2-variations');
            unicode-range: U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB;
        }
        @font-face {
            font-family: 'Inter Variable';
            font-style: normal;
            font-display: swap;
            font-weight: 100 900;
            src: url('/app/static/fonts/inter-latin-ext-wght-normal.woff2') format('woff2-variations');
            unicode-range: U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF;
        }
        @font-face {
            font-family: 'Inter Variable';
            font-style: normal;
            font-display: swap;
            font-weight: 100 900;
            src: url('/app/static/fonts/inter-latin-wght-normal.woff2') format('woff2-variations');
            unicode-range: U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD;
        }
        @font-face {
            font-family: 'Source Serif 4 Variable';
            font-style: normal;
            font-display: swap;
            font-weight: 200 900;
            src: url('/app/static/fonts/source-serif-4-vietnamese-wght-normal.woff2') format('woff2-variations');
            unicode-range: U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB;
        }
        @font-face {
            font-family: 'Source Serif 4 Variable';
            font-style: normal;
            font-display: swap;
            font-weight: 200 900;
            src: url('/app/static/fonts/source-serif-4-latin-ext-wght-normal.woff2') format('woff2-variations');
            unicode-range: U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C4,U+2113,U+2C60-2C7F,U+A720-A7FF;
        }
        @font-face {
            font-family: 'Source Serif 4 Variable';
            font-style: normal;
            font-display: swap;
            font-weight: 200 900;
            src: url('/app/static/fonts/source-serif-4-latin-wght-normal.woff2') format('woff2-variations');
            unicode-range: U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD;
        }
        @font-face {
            font-family: 'JetBrains Mono';
            font-style: normal;
            font-display: swap;
            font-weight: 400;
            src: url('/app/static/fonts/jetbrains-mono-vietnamese-400-normal.woff2') format('woff2');
            unicode-range: U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB;
        }
        @font-face {
            font-family: 'JetBrains Mono';
            font-style: normal;
            font-display: swap;
            font-weight: 400;
            src: url('/app/static/fonts/jetbrains-mono-latin-ext-400-normal.woff2') format('woff2');
            unicode-range: U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF;
        }
        @font-face {
            font-family: 'JetBrains Mono';
            font-style: normal;
            font-display: swap;
            font-weight: 400;
            src: url('/app/static/fonts/jetbrains-mono-latin-400-normal.woff2') format('woff2');
            unicode-range: U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD;
        }
        @font-face {
            font-family: 'JetBrains Mono';
            font-style: normal;
            font-display: swap;
            font-weight: 600;
            src: url('/app/static/fonts/jetbrains-mono-vietnamese-600-normal.woff2') format('woff2');
            unicode-range: U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB;
        }
        @font-face {
            font-family: 'JetBrains Mono';
            font-style: normal;
            font-display: swap;
            font-weight: 600;
            src: url('/app/static/fonts/jetbrains-mono-latin-ext-600-normal.woff2') format('woff2');
            unicode-range: U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF;
        }
        @font-face {
            font-family: 'JetBrains Mono';
            font-style: normal;
            font-display: swap;
            font-weight: 600;
            src: url('/app/static/fonts/jetbrains-mono-latin-600-normal.woff2') format('woff2');
            unicode-range: U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD;
        }

        /* Đồng bộ font chữ toàn hệ thống (không đè lên icon font của Streamlit) */
        .stApp,
        html,
        body,
        [data-testid="stAppViewContainer"],
        [data-testid="stSidebar"],
        .stMarkdown p,
        .stMarkdown li,
        .stTextInput input,
        .stTextArea textarea,
        .stSelectbox,
        .stRadio,
        .stButton button,
        .stDownloadButton button,
        div[data-testid="stMetricLabel"],
        div[data-testid="stMetricValue"],
        .stTabs [data-baseweb="tab"] {
            font-family: "Inter Variable", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }
        h1, h2, h3,
        .stMarkdown h1,
        .stMarkdown h2,
        .stMarkdown h3,
        [data-testid="stHeadingWithActionElements"] h1,
        [data-testid="stHeadingWithActionElements"] h2,
        [data-testid="stHeadingWithActionElements"] h3 {
            font-family: "Source Serif 4 Variable", "Source Serif 4", Georgia, "Times New Roman", serif !important;
            color: #0F172A;
            letter-spacing: -0.01em;
        }
        code, pre, kbd, .stCode, .stCodeBlock code {
            font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace !important;
        }

        /* Nền chính và nhịp khoảng trắng học thuật */
        .stApp {
            background-color: #F8FAFC;
            color: #0F172A;
        }
        .block-container {
            max-width: 1200px;
            padding-top: 2rem;
            padding-bottom: 3rem;
        }

        /* Sidebar trái gọn gàng, phân tách bằng viền mỏng */
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.5rem;
            padding-bottom: 1.5rem;
        }
        .sidebar-brand {
            padding-bottom: 0.9rem;
            margin-bottom: 0.9rem;
            border-bottom: 1px solid #E2E8F0;
        }
        .sidebar-eyebrow {
            font-size: 0.7rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #1E3A8A;
            margin-bottom: 0.2rem;
        }
        .sidebar-title {
            font-family: "Source Serif 4 Variable", "Source Serif 4", Georgia, "Times New Roman", serif;
            font-size: 1.12rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.3;
            margin: 0;
        }
        .sidebar-sub {
            font-size: 0.8rem;
            color: #475569;
            margin-top: 0.2rem;
        }
        .sidebar-section-label {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: #475569;
            margin: 0.75rem 0 0.35rem 0;
        }
        .sidebar-meta-card {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 0.75rem 0.85rem;
            font-size: 0.82rem;
            color: #475569;
            line-height: 1.55;
        }
        .sidebar-meta-card strong {
            color: #0F172A;
        }

        /* Liên kết điều hướng trong sidebar */
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {
            border-radius: 6px;
            padding: 0.42rem 0.65rem;
            margin-bottom: 0.15rem;
            border: 1px solid transparent;
            transition: background-color 0.15s ease, border-color 0.15s ease;
        }
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {
            background-color: #F8FAFC;
            border-color: #E2E8F0;
        }

        /* Tiêu đề trang kiểu Editorial */
        .editorial-header {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 3px solid #1E3A8A;
            border-radius: 10px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1.5rem;
        }
        .editorial-eyebrow {
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #1E3A8A;
            margin-bottom: 0.35rem;
        }
        .editorial-header h1 {
            font-family: "Source Serif 4 Variable", "Source Serif 4", Georgia, "Times New Roman", serif;
            font-size: 1.75rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0 0 0.35rem 0;
            line-height: 1.25;
        }
        .editorial-header p {
            margin: 0;
            color: #475569;
            font-size: 0.95rem;
            line-height: 1.55;
        }

        /* Thẻ nội dung & KPI phẳng, viền mỏng */
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.85rem 1rem;
        }
        div[data-testid="stMetricLabel"] {
            color: #475569;
            font-size: 0.82rem;
            font-weight: 600;
        }
        div[data-testid="stMetricValue"] {
            color: #0F172A;
            font-size: 1.45rem;
            font-weight: 700;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] > div {
            background-color: #FFFFFF;
            border-color: #E2E8F0 !important;
            border-radius: 10px;
        }

        /* Thẻ học thuật tùy chỉnh */
        .academic-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 1.15rem 1.3rem;
            height: 100%;
        }
        .academic-card-kicker {
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #1E3A8A;
            margin-bottom: 0.35rem;
        }
        .academic-card h3 {
            font-family: "Source Serif 4 Variable", "Source Serif 4", Georgia, "Times New Roman", serif;
            font-size: 1.08rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0 0 0.45rem 0;
        }
        .academic-card p {
            color: #475569;
            font-size: 0.9rem;
            line-height: 1.55;
            margin: 0;
        }

        /* Banner đánh giá tổng thể phân tầng theo 3 màu chuẩn */
        .overall-banner {
            padding: 1.15rem 1.35rem;
            border-radius: 10px;
            border: 1px solid #E2E8F0;
            background-color: #FFFFFF;
            margin-bottom: 1rem;
        }
        .overall-banner.level-low {
            border-left: 5px solid #0F766E;
            background-color: #F0FDFA;
        }
        .overall-banner.level-medium {
            border-left: 5px solid #B45309;
            background-color: #FFFBEB;
        }
        .overall-banner.level-high {
            border-left: 5px solid #B91C1C;
            background-color: #FEF2F2;
        }

        /* Huy hiệu phân tầng mức độ trùng lặp */
        .severity-pill {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 600;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
            border: 1px solid transparent;
        }
        .severity-pill.low {
            color: #0F766E;
            background-color: #F0FDFA;
            border-color: #99F6E4;
        }
        .severity-pill.medium {
            color: #B45309;
            background-color: #FFFBEB;
            border-color: #FDE68A;
        }
        .severity-pill.high {
            color: #B91C1C;
            background-color: #FEF2F2;
            border-color: #FECACA;
        }

        /* Vùng hiển thị văn bản được tô màu nghi ngờ */
        .highlight-box {
            padding: 1.2rem 1.35rem;
            border-radius: 10px;
            border: 1px solid #E2E8F0;
            background-color: #FFFFFF;
            line-height: 1.9;
            font-size: 0.98rem;
            color: #0F172A;
        }
        .hl-high {
            background-color: #FEE2E2;
            color: #7F1D1D;
            border-bottom: 2px solid #B91C1C;
            padding: 2px 5px;
            border-radius: 4px;
            font-weight: 500;
        }
        .hl-medium {
            background-color: #FEF3C7;
            color: #78350F;
            border-bottom: 2px solid #B45309;
            padding: 2px 5px;
            border-radius: 4px;
            font-weight: 500;
        }
        .hl-low {
            padding: 1px 2px;
        }
        .hl-badge {
            font-size: 0.74rem;
            font-weight: 700;
            opacity: 0.88;
            margin-left: 3px;
        }
        .legend-row {
            display: flex;
            flex-wrap: wrap;
            gap: 1.1rem;
            margin-bottom: 0.75rem;
            font-size: 0.86rem;
            color: #475569;
        }
        .legend-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
        }
        .legend-dot {
            width: 12px;
            height: 12px;
            border-radius: 3px;
            display: inline-block;
        }

        /* Bảng & Tabs tinh gọn */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.4rem;
            border-bottom: 1px solid #E2E8F0;
        }
        .stTabs [data-baseweb="tab"] {
            padding: 0.55rem 0.95rem;
            font-weight: 600;
            color: #475569;
        }
        .stTabs [aria-selected="true"] {
            color: #1E3A8A !important;
        }

        /* Nút chính nhấn màu xanh hải quân trầm */
        .stButton > button[kind="primary"] {
            background-color: #1E3A8A;
            border-color: #1E3A8A;
            color: #FFFFFF;
            font-weight: 600;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #172554;
            border-color: #172554;
        }
        .stButton > button[kind="secondary"],
        .stDownloadButton > button {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            color: #0F172A;
            font-weight: 500;
        }
        .stButton > button[kind="secondary"]:hover,
        .stDownloadButton > button:hover {
            border-color: #1E3A8A;
            color: #1E3A8A;
        }

        /* Thanh điều hướng phía trên (Top Navigation Bar) */
        .top-nav-brand {
            font-family: "Source Serif 4 Variable", "Source Serif 4", Georgia, "Times New Roman", serif;
            font-size: 0.98rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.25;
        }
        .top-nav-role {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #1E3A8A;
            background-color: #EFF6FF;
            border: 1px solid #BFDBFE;
            padding: 0.1rem 0.45rem;
            border-radius: 999px;
            margin-left: 0.35rem;
        }
        .top-nav-role.admin {
            color: #B91C1C;
            background-color: #FEF2F2;
            border-color: #FECACA;
        }
        .top-nav-role.warehouse {
            color: #0F766E;
            background-color: #F0FDFA;
            border-color: #99F6E4;
        }

        /* Expander & DataFrame viền mỏng */
        div[data-testid="stExpander"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
        }
        hr {
            border-color: #E2E8F0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str,
    subtitle: str,
    eyebrow: str = "Hệ thống đối chiếu trùng lặp văn bản tiếng Việt",
) -> None:
    st.markdown(
        f"""
        <div class="editorial-header">
            <div class="editorial-eyebrow">{html.escape(eyebrow)}</div>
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

    if not reference_catalog:
        return {
            "lexical_matcher": None,
            "semantic_matcher": None,
            "dataset": dataset,
            "reference_catalog": [],
            "metadata_by_key": {},
        }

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
    init_session_state()
    test_resources = st.session_state.get("_test_resources")
    if test_resources is not None:
        return test_resources
    try:
        return initialize_system_resources()
    except Exception as error:
        st.error(f"Không thể khởi tạo hệ thống: {error}")
        st.info(
            "Nếu model chưa có trong Hugging Face cache, hãy kết nối Internet để "
            "tải model/revision đã cấu hình. Sau khi tải thành công, ứng dụng có "
            "thể dùng snapshot trong cache ở lần chạy tiếp theo. Kiểm tra thêm "
            "HF_HOME/HF_HUB_CACHE và thư viện sentence-transformers nếu lỗi còn tiếp diễn."
        )
        st.stop()


def navigate_to(page_key: str) -> None:
    pages = st.session_state.get("_nav_pages", {})
    target = pages.get(page_key)
    if target is not None:
        st.switch_page(target)


def render_top_navbar(active_key: str | None = None) -> None:
    """Thanh điều hướng phía trên hiển thị theo trạng thái đăng nhập và vai trò."""
    init_session_state()
    from views.auth_ui import current_user, logout

    account = current_user()
    pages = st.session_state.get("_nav_pages", {})

    with st.container(border=True):
        if account is None:
            brand_col, _, login_col, reg_col = st.columns([2.6, 2.0, 1.1, 1.1])
            with brand_col:
                st.markdown(
                    "<div class='top-nav-brand'>ĐATN · Hệ thống kiểm tra trùng lặp văn bản</div>"
                    "<div style='font-size:0.78rem; color:#475569;'>Modern Academic Editorial</div>",
                    unsafe_allow_html=True,
                )
            with login_col:
                if "login" in pages and st.button(
                    "Đăng nhập",
                    key="topnav_login",
                    type="primary" if active_key == "login" else "secondary",
                    width="stretch",
                ):
                    navigate_to("login")
            with reg_col:
                if "register" in pages and st.button(
                    "Đăng ký",
                    key="topnav_register",
                    type="primary" if active_key == "register" else "secondary",
                    width="stretch",
                ):
                    navigate_to("register")
            return

        role = account.get("vai_tro")
        if role == "admin":
            nav_items = [item for item in ADMIN_NAV_ITEMS if item[0] in pages]
        else:
            nav_items = [item for item in NAV_ITEMS if item[0] in pages]

        cols = st.columns([1.0 for _ in nav_items] + [1.65, 0.9])
        short_labels = {
            "methodology": "Phương pháp",
            "warehouse": "Quản lý kho",
            "admin": "Quản trị",
            "profile": "Hồ sơ" if role == "admin" else "Profile",
        }
        for idx, (key, label, _) in enumerate(nav_items):
            with cols[idx]:
                if st.button(
                    short_labels.get(key, label),
                    key=f"topnav_{key}",
                    type="primary" if active_key == key else "secondary",
                    width="stretch",
                ):
                    navigate_to(key)

        with cols[-2]:
            role_labels = {
                "admin": ("Admin", "admin"),
                "user": ("User", ""),
            }
            role_label, role_cls = role_labels.get(role, ("User", ""))
            st.markdown(
                f"<div style='text-align:right; font-size:0.84rem; padding-top:0.35rem; color:#0F172A;'>"
                f"<strong>{html.escape(account['ten_hien_thi'])}</strong>"
                f"<span class='top-nav-role {role_cls}'>{role_label}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with cols[-1]:
            if st.button("Đăng xuất", key="topnav_logout", width="stretch"):
                logout()


def render_sidebar_summary(resources: dict, active_key: str | None = None) -> None:
    init_session_state()
    render_top_navbar(active_key=active_key)
    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="sidebar-eyebrow">ĐATN · Academic Editorial</div>
                <div class="sidebar-title">Kiểm tra trùng lặp văn bản</div>
                <div class="sidebar-sub">TF-IDF · Sentence-BERT · Hybrid Cosine</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        from views.auth_ui import current_user, logout
        account = current_user()
        pages = st.session_state.get("_nav_pages", {})
        if account:
            role_names = {
                "admin": "Quản trị viên",
                "user": "Người dùng",
            }
            role_vn = role_names.get(account.get("vai_tro"), "Người dùng")
            st.caption(f"Đang đăng nhập: **{html.escape(account['ten_hien_thi'])}** ({role_vn})")
            if st.button("Đăng xuất", key="sidebar_logout", width="stretch"):
                logout()

        if pages:
            st.markdown("<div class='sidebar-section-label'>Điều hướng</div>", unsafe_allow_html=True)
            if account is None:
                if "login" in pages:
                    st.page_link(pages["login"], label="Đăng nhập", icon="🔐")
                if "register" in pages:
                    st.page_link(pages["register"], label="Đăng ký", icon="✍️")
            elif account.get("vai_tro") == "admin":
                for key, label, icon in ADMIN_NAV_ITEMS:
                    if key in pages:
                        st.page_link(pages[key], label=label, icon=icon)
            else:
                for key, label, icon in NAV_ITEMS:
                    if key in pages:
                        st.page_link(pages[key], label=label, icon=icon)

        st.markdown("<div class='sidebar-section-label'>Thông số hệ thống</div>", unsafe_allow_html=True)
        catalog = resources.get("reference_catalog", [])
        selected_id = st.session_state.get("selected_check_id")
        active_line = (
            f"<div><strong>Phiên đang xem:</strong> #{selected_id}</div>"
            if selected_id is not None
            else "<div><strong>Phiên đang xem:</strong> Chưa chọn</div>"
        )
        st.markdown(
            f"""
            <div class="sidebar-meta-card">
                <div><strong>Kho tham chiếu:</strong> {len(catalog)} văn bản</div>
                <div><strong>Mô hình:</strong> <code>{html.escape(MODEL_NAME.split('/')[-1])}</code></div>
                {active_line}
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()
        st.caption(
            "Chỉ số tương đồng hỗ trợ rà soát học thuật thử nghiệm, "
            "không thay thế kết luận chuyên môn về đạo văn."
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
