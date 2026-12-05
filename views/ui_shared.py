"""Shell và thành phần giao diện dùng chung cho ứng dụng."""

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
from plagiarism_checker.semantic_indexing import build_reference_index, sync_reference_corpus
from plagiarism_checker.semantic_matching import MODEL_NAME, SentenceBertMatcher
from plagiarism_checker.semantic_storage import get_reference_catalog


CATEGORY_LABELS = {"direct_copy": "Sao chép trực tiếp", "word_change": "Thay đổi từ ngữ", "paraphrase": "Diễn đạt lại", "unrelated": "Không liên quan"}
SOURCE_LABELS = {"paste": "Dán văn bản", "upload": "Tải tệp lên"}
STATUS_LABELS = {"success": "Hoàn thành", "pending": "Đang xử lý", "failed": "Thất bại"}
TOKENS = {
    "canvas": "#F5F7FB", "surface": "#FFFFFF", "ink": "#0F172A", "muted": "#5B6478",
    "line": "#E6EAF2", "primary": "#2F5BEA", "violet": "#6C5CE7", "navy": "#0B1F3F",
    "high": "#EF4444", "medium": "#F59E0B", "low": "#10B981", "lexical": "#7C5CFA", "semantic": "#14B8A6",
}
SOURCE_COLORS = ("#2F5BEA", "#7C5CFA", "#14B8A6", "#F59E0B", "#EF4444", "#0EA5E9", "#EC4899", "#84CC16")


def format_category(category: str | None) -> str:
    return CATEGORY_LABELS.get(category or "", category or "—")


def format_source(source_type: str | None, file_name: str | None = None) -> str:
    label = SOURCE_LABELS.get(source_type or "", source_type or "Không rõ")
    return f"{label}: {file_name}" if source_type == "upload" and file_name else label


def format_number(value, decimals: int = 2, suffix: str = "") -> str:
    """Định dạng số theo quy ước tiếng Việt; dữ liệu thiếu hiển thị dấu gạch dài."""
    if value is None:
        return "—"
    try:
        number = float(value)
        if not np.isfinite(number):
            return "—"
        return f"{number:,.{decimals}f}".replace(",", "\0").replace(".", ",").replace("\0", ".") + suffix
    except (TypeError, ValueError):
        return "—"


def card(content: str, extra_class: str = "") -> str:
    return f"<section class='ui-card {html.escape(extra_class)}'>{content}</section>"


def metric_card(label: str, value: str, detail: str = "") -> str:
    return card(f"<div class='ui-muted'>{html.escape(label)}</div><strong class='ui-metric'>{html.escape(value)}</strong><div class='ui-muted'>{html.escape(detail)}</div>")


def score_ring(value: float | None, level: str = "low", label: str = "") -> str:
    try:
        pct = min(100.0, max(0.0, float(value))) if value is not None else 0.0
    except (TypeError, ValueError):
        pct = 0.0
    safe_level = level if level in {"low", "medium", "high"} else "low"
    shown = format_number(value, 2, "%")
    return (f"<div class='score-ring level-{safe_level}' style='--score:{pct:.2f}%'><div><strong>{shown}</strong>"
            f"<span>{html.escape(label or {'low':'Thấp','medium':'Trung bình','high':'Cao'}[safe_level])}</span></div></div>")


def level_badge(level: str) -> str:
    labels = {"low": "Thấp", "medium": "Trung bình", "high": "Cao"}
    safe = level if level in labels else "low"
    return f"<span class='level-badge level-{safe}'>{labels[safe]}</span>"


def status_chip(status: str) -> str:
    labels = {"success": "Hoàn thành", "pending": "Đang xử lý", "failed": "Thất bại"}
    safe = status if status in labels else "pending"
    return f"<span class='status-chip status-{safe}'>{labels[safe]}</span>"


def source_dot(index: int, label: str | None = None) -> str:
    color = SOURCE_COLORS[(int(index) - 1) % len(SOURCE_COLORS)]
    title = html.escape(label or f"Nguồn {index}")
    return f"<span class='source-dot' title='{title}' style='--source-color:{color}'>{int(index)}</span>"


def contribution_bar(lexical: float, semantic: float) -> str:
    lex, sem = max(0.0, float(lexical)), max(0.0, float(semantic))
    total = lex + sem
    lex_pct = (lex / total * 100) if total else 50
    return (f"<div class='contribution-track' title='Từ vựng {format_number(lexical * 100, 1, '%')} · Ngữ nghĩa {format_number(semantic * 100, 1, '%')}'>"
            f"<span style='width:{lex_pct:.2f}%'></span><span style='width:{100-lex_pct:.2f}%'></span></div>")


def mini_score_bar(value: float, label: str = "Điểm") -> str:
    pct = min(100.0, max(0.0, float(value)))
    return f"<div class='mini-score'><span>{html.escape(label)}</span><div><i style='width:{pct:.2f}%'></i></div><b>{format_number(value, 1, '%')}</b></div>"


def empty_state(title: str, detail: str = "") -> str:
    return card(f"<div class='empty-mark'>—</div><strong>{html.escape(title)}</strong><p>{html.escape(detail)}</p>", "empty-state")


def plotly_theme() -> dict:
    return {"paper_bgcolor": TOKENS["surface"], "plot_bgcolor": TOKENS["surface"], "font": {"family": "Inter, sans-serif", "color": TOKENS["ink"]}, "colorway": [TOKENS["primary"], TOKENS["lexical"], TOKENS["semantic"], TOKENS["medium"], TOKENS["high"], "#0EA5E9", "#EC4899", "#84CC16"], "margin": {"t": 28, "r": 16, "b": 40, "l": 44}, "hoverlabel": {"bgcolor": "#FFFFFF", "bordercolor": TOKENS["line"], "font": {"color": TOKENS["ink"]}}}


def inject_custom_styles() -> None:
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)


_GLOBAL_CSS = """
<style>
@font-face{font-family:Inter;src:url('/app/static/fonts/inter-vietnamese.woff2') format('woff2');font-style:normal;font-weight:100 900;font-display:swap;unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:Inter;src:url('/app/static/fonts/inter-latin-ext.woff2') format('woff2');font-style:normal;font-weight:100 900;font-display:swap;unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:Inter;src:url('/app/static/fonts/inter-latin.woff2') format('woff2');font-style:normal;font-weight:100 900;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Source Serif 4';src:url('/app/static/fonts/source-serif-4-vietnamese.woff2') format('woff2');font-style:normal;font-weight:200 900;font-display:swap;unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'Source Serif 4';src:url('/app/static/fonts/source-serif-4-latin-ext.woff2') format('woff2');font-style:normal;font-weight:200 900;font-display:swap;unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C4,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'Source Serif 4';src:url('/app/static/fonts/source-serif-4-latin.woff2') format('woff2');font-style:normal;font-weight:200 900;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-vietnamese-400.woff2') format('woff2');font-style:normal;font-weight:400;font-display:swap;unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-latin-ext-400.woff2') format('woff2');font-style:normal;font-weight:400;font-display:swap;unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-latin-400.woff2') format('woff2');font-style:normal;font-weight:400;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-vietnamese-500.woff2') format('woff2');font-style:normal;font-weight:500;font-display:swap;unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-latin-ext-500.woff2') format('woff2');font-style:normal;font-weight:500;font-display:swap;unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-latin-500.woff2') format('woff2');font-style:normal;font-weight:500;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-vietnamese-600.woff2') format('woff2');font-style:normal;font-weight:600;font-display:swap;unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-latin-ext-600.woff2') format('woff2');font-style:normal;font-weight:600;font-display:swap;unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'JetBrains Mono';src:url('/app/static/fonts/jetbrains-mono-latin-600.woff2') format('woff2');font-style:normal;font-weight:600;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
:root{--canvas:#F5F7FB;--surface:#fff;--ink:#0F172A;--muted:#5B6478;--line:#E6EAF2;--primary:#2F5BEA;--violet:#6C5CE7;--navy:#0B1F3F;--high:#EF4444;--medium:#F59E0B;--low:#10B981;--lexical:#7C5CFA;--semantic:#14B8A6;--radius:16px;--shadow:0 8px 24px rgba(15,23,42,.06)}
html,body{font-family:Inter,ui-sans-serif,system-ui,sans-serif}body{background:var(--canvas);color:var(--ink);font-variant-numeric:tabular-nums}
#MainMenu,[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"]{visibility:hidden;height:0;min-height:0}
/* Keep Streamlit's sidebar toggle reachable; hiding stHeader also hides the
   only control that can reopen a collapsed sidebar. */
header[data-testid="stHeader"]{visibility:visible;height:0;min-height:0;background:transparent;overflow:visible}
header[data-testid="stHeader"] [data-testid="stSidebarCollapsedControl"]{visibility:visible;position:fixed;top:10px;left:10px;z-index:1001;background:#fff;border:1px solid var(--line);border-radius:9px;box-shadow:0 3px 12px rgba(15,23,42,.12)}
header[data-testid="stHeader"] [data-testid="stAppDeployButton"],header[data-testid="stHeader"] [data-testid="stMainMenu"]{display:none!important}footer{display:none!important}
.block-container{padding:0 2.25rem 3rem!important;max-width:1600px}
[data-testid="stSidebar"]{background:var(--navy);min-width:264px!important;width:264px!important}
[data-testid="stSidebar"]:not([aria-expanded="false"]){visibility:visible}
[data-testid="stSidebar"]>div:first-child{background:var(--navy);padding:1.1rem .85rem}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"]{color:#E8EEFA}
[data-testid="stSidebar"] [data-testid="stButton"] button{border:0!important;color:#EEF3FF;background:transparent;text-align:left;justify-content:flex-start;padding:.62rem .75rem;border-radius:10px;font-weight:500}
[data-testid="stSidebar"] [data-testid="stButton"] button:hover{background:rgba(255,255,255,.09)}
[data-testid="stSidebar"] a[aria-current="page"]{background:rgba(255,255,255,.1)!important;color:#fff!important;border-radius:10px;position:relative}[data-testid="stSidebar"] a[aria-current="page"]:before{content:'';position:absolute;inset:7px auto 7px 0;width:3px;border-radius:4px;background:linear-gradient(#2F5BEA,#9B72FF)}
[data-testid="stSidebar"] .sidebar-brand{display:flex;align-items:center;gap:11px;color:#fff;font-size:14px;font-weight:650;line-height:1.3;padding:.35rem .3rem 1.6rem}
.brand-mark{width:36px;height:36px;border-radius:11px;background:linear-gradient(135deg,#2F5BEA,#6C5CE7);display:grid;place-items:center;color:white;font-size:14px;font-weight:800;box-shadow:0 5px 16px #2f5bea55}
.sidebar-primary button{background:linear-gradient(110deg,#2F5BEA,#6559E8)!important;box-shadow:0 7px 18px #2447b94d;margin-bottom:1.05rem}
.sidebar-items{display:grid;gap:4px}.nav-entry{color:#D5DDF0;padding:.65rem .75rem;border-radius:10px;position:relative;font-size:14px}.nav-entry.active{background:rgba(255,255,255,.1);color:#fff}.nav-entry.active:before{content:'';position:absolute;inset:7px auto 7px 0;width:3px;border-radius:4px;background:linear-gradient(#2F5BEA,#9B72FF)}.nav-icon{display:inline-block;width:27px;color:#9EAFD0;font-size:16px}.sidebar-footer{position:fixed;bottom:16px;width:224px;box-sizing:border-box;padding:12px;background:rgba(255,255,255,.075);border:1px solid rgba(255,255,255,.12);border-radius:12px;color:#DCE5F6;font-size:12px;line-height:1.7}.sidebar-footer code{color:#BFCBEB;font:11px 'JetBrains Mono',monospace;display:block;overflow-wrap:anywhere}
.page-header{height:62px;position:sticky;top:0;z-index:99;background:rgba(255,255,255,.94);backdrop-filter:blur(12px);border-bottom:1px solid var(--line);margin:0 -2.25rem 1.5rem;padding:0 2.25rem;display:flex;align-items:center;justify-content:space-between}.page-header h1{font-size:20px;font-weight:650;letter-spacing:-.025em;margin:0;color:var(--ink)}.page-header-actions{display:flex;align-items:center;gap:10px;color:var(--muted)}.page-header-spacer{height:0}
h1{font-size:20px!important;letter-spacing:-.03em}h2{font-size:1.35rem!important}h3{font-size:1.12rem!important}p,[data-testid="stCaptionContainer"]{color:var(--muted)}
[data-testid="stVerticalBlockBorderWrapper"],.ui-card{border:1px solid var(--line);background:var(--surface);border-radius:var(--radius);box-shadow:var(--shadow);transition:transform .18s ease,box-shadow .18s ease}.ui-card{padding:1.1rem 1.2rem}.ui-card:hover{transform:translateY(-2px);box-shadow:0 12px 28px rgba(15,23,42,.09)}
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button{border-radius:10px!important;font-weight:600;transition:all .16s ease;border:1px solid var(--line)!important;min-height:40px}[data-testid="stButton"] button[kind="primary"],[data-testid="stButton"] button[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primary"]{color:#fff!important;border:0!important;background:linear-gradient(110deg,#2F5BEA,#6C5CE7)!important;box-shadow:0 5px 14px #2f5bea35}[data-testid="stButton"] button[kind="secondary"]{background:#fff!important;color:#34405A!important}[data-testid="stButton"] button:hover{transform:translateY(-1px);border-color:#B9C6E2!important}.button-ghost{background:transparent!important;border-color:transparent!important}.button-danger{color:#DC2626!important;border-color:#FECACA!important}
input,textarea,[data-baseweb="select"]>div{border-color:#D9DFEB!important;border-radius:10px!important;background:#fff!important}input:focus,textarea:focus{border-color:var(--primary)!important;box-shadow:0 0 0 3px #2f5bea1c!important}textarea{font-family:'Source Serif 4',Georgia,serif!important;line-height:1.75!important}
[data-testid="stSlider"] [role="slider"]{background:var(--primary);border-color:white;box-shadow:0 0 0 3px #2f5bea25}[data-testid="stSlider"] [data-testid="stTickBar"]{color:var(--muted)}
[data-testid="stTabs"] [role="tab"]{font-weight:550;color:var(--muted);padding:12px 16px}[data-testid="stTabs"] [role="tab"][aria-selected="true"]{color:var(--primary)}[data-testid="stTabs"] [data-baseweb="tab-highlight"]{background:linear-gradient(90deg,#2F5BEA,#6C5CE7);height:3px}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:white}[data-testid="stDataFrame"] th{background:#F7F8FC!important;color:#34405A!important;font-weight:600!important}
.thesis-header{padding:0!important;border:0!important;background:transparent!important;margin:0 0 1.35rem!important}.thesis-header h1{font-size:20px!important}.thesis-header p{display:none}.overall-banner{border-radius:14px!important;box-shadow:var(--shadow)}.highlight-box{border-radius:14px!important;font-family:'Source Serif 4',Georgia,serif!important}
.ui-muted{color:var(--muted);font-size:13px}.ui-metric{display:block;font-size:28px;letter-spacing:-.04em;margin:.3rem 0}.score-ring{width:154px;height:154px;border-radius:50%;display:grid;place-items:center;background:conic-gradient(from -90deg,#2F5BEA 0%,#6C5CE7 var(--score),#E8ECF4 var(--score),#E8ECF4 100%);position:relative}.score-ring:before{content:'';position:absolute;inset:9px;border-radius:50%;background:white}.score-ring>div{position:relative;display:grid;justify-items:center;gap:3px}.score-ring strong{font-size:25px;letter-spacing:-.04em}.score-ring span{font-size:12px;color:var(--muted)}
.level-badge,.status-chip{display:inline-flex;align-items:center;border-radius:999px;padding:4px 9px;font-size:12px;font-weight:600}.level-badge.level-low{color:#047857;background:#D1FAE5}.level-badge.level-medium{color:#B45309;background:#FEF3C7}.level-badge.level-high{color:#B91C1C;background:#FEE2E2}.status-success{color:#047857;background:#D1FAE5}.status-pending{color:#B45309;background:#FEF3C7}.status-failed{color:#B91C1C;background:#FEE2E2}
.source-dot{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;background:var(--source-color);color:white;font:600 11px Inter,sans-serif}.contribution-track{height:8px;display:flex;border-radius:9px;overflow:hidden;background:#EDF0F6}.contribution-track span:first-child{background:var(--lexical)}.contribution-track span:last-child{background:var(--semantic)}.mini-score{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:9px;font-size:12px;color:var(--muted)}.mini-score>div{height:6px;border-radius:6px;background:#EDF0F6;overflow:hidden}.mini-score i{display:block;height:100%;border-radius:6px;background:linear-gradient(90deg,#2F5BEA,#6C5CE7)}.mini-score b{font:500 11px 'JetBrains Mono',monospace;color:var(--ink)}.empty-state{text-align:center;padding:2.8rem 1.2rem}.empty-state p{margin:.35rem 0 0}.empty-mark{font-size:26px;color:#9AA6BC;margin-bottom:8px}
.stProgress>div>div>div{background:linear-gradient(90deg,#2F5BEA,#6C5CE7)!important}.legend-row{gap:1rem}.legend-chip{border-radius:99px}
@media(max-width:800px){.block-container{padding-left:1rem!important;padding-right:1rem!important}.page-header{margin-left:-1rem;margin-right:-1rem;padding:0 1rem}.page-header h1{font-size:17px}}
</style>
"""


@st.cache_resource
def initialize_system_resources() -> dict:
    dataset = load_dataset()
    if not dataset:
        return {"lexical_matcher": None, "semantic_matcher": None, "dataset": [], "reference_catalog": [], "metadata_by_key": {}}
    sync_reference_corpus(dataset)
    build_reference_index()
    stored_catalog = get_reference_catalog()
    reference_catalog = build_reference_catalog(dataset, stored_catalog)
    if len(reference_catalog) != len([row for row in dataset if row.get("reference_text", "").strip()]):
        raise RuntimeError("Embedding trong SQLite không khớp với tập văn bản tham chiếu.")
    reference_texts = [item["reference_text"] for item in reference_catalog]
    lexical_matcher = TfidfLexicalMatcher().fit(reference_texts)
    semantic_matcher = SentenceBertMatcher().fit_from_embeddings(list(range(len(reference_catalog))), np.stack([item["embedding"] for item in reference_catalog]))
    metadata_by_key = {item["reference_key"]: {"pair_id": item["pair_id"], "category": item["category"]} for item in reference_catalog}
    return {"lexical_matcher": lexical_matcher, "semantic_matcher": semantic_matcher, "dataset": dataset, "reference_catalog": reference_catalog, "metadata_by_key": metadata_by_key}


def get_system_resources() -> dict:
    return st.session_state.get("_test_resources") or initialize_system_resources()


def navigate_to(page_key: str) -> None:
    page = st.session_state.get("_nav_pages", {}).get(page_key)
    if page is not None:
        st.switch_page(page)


NAV_ITEMS = [("home", ":material/home:", "Trang chủ"), ("submit", ":material/add_circle:", "Kiểm tra mới"), ("results", ":material/fact_check:", "Kết quả"), ("history", ":material/history:", "Lịch sử"), ("methods", ":material/science:", "Phương pháp & đánh giá"), ("settings", ":material/settings:", "Cài đặt")]


def render_sidebar_summary(resources: dict, active: str | None = None) -> None:
    active = active or st.session_state.get("_active_nav")
    count = len(resources.get("reference_catalog", []))
    model = MODEL_NAME.split("/")[-1]
    with st.sidebar:
        st.markdown(f"<div class='sidebar-brand'><span class='brand-mark'>KT</span><span>Kiểm tra<br>trùng lặp</span></div>", unsafe_allow_html=True)
        pages = st.session_state.get("_nav_pages", {})
        if "submit" in pages:
            st.page_link(pages["submit"], label="Kiểm tra mới", icon=":material/add_circle:", width="stretch")
        for key, icon, label in NAV_ITEMS:
            if key == "submit":
                continue
            page = pages.get(key)
            if page is not None:
                st.page_link(page, label=label, icon=icon, width="stretch")
            else:
                st.markdown(f"<div class='nav-entry disabled {'active' if key == active else ''}'><span class='nav-icon'>{icon}</span>{label}</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='sidebar-footer'>Kho tham chiếu: <b>{count}</b> văn bản<code>{html.escape(model)}</code></div>", unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str = "", actions: str = "") -> None:
    st.markdown(f"<div class='page-header'><h1>{html.escape(title)}</h1><div class='page-header-actions'>{actions}</div></div><div class='page-header-spacer'></div>", unsafe_allow_html=True)


def build_highlighted_html(normalized_text: str, input_segments: list[dict]) -> str:
    if not normalized_text:
        return "<div class='highlight-box'>Không có nội dung văn bản.</div>"
    if not input_segments:
        return f"<div class='highlight-box'>{html.escape(normalized_text)}</div>"
    parts, cursor = ["<div class='highlight-box'>"], 0
    for seg in sorted(input_segments, key=lambda item: item["vi_tri_bat_dau"]):
        start = max(cursor, int(seg["vi_tri_bat_dau"]))
        end = min(len(normalized_text), int(seg["vi_tri_ket_thuc"]))
        if start > cursor:
            parts.append(html.escape(normalized_text[cursor:start]))
        slice_text = normalized_text[start:end] if end > start else seg["noi_dung_chuan_hoa"]
        score_pct = float(seg["similarity_percentage"])
        severity = seg.get("severity", "low")
        tooltip = html.escape(f"Câu #{int(seg['thu_tu_doan']) + 1} | Kết hợp: {score_pct:.2f}% (TF-IDF: {seg['diem_tu_vung_tot_nhat'] * 100:.1f}%, SBERT: {seg['diem_ngu_nghia_sau_cat_tot_nhat'] * 100:.1f}%)")
        css_class = "hl-high" if severity == "high" else "hl-medium"
        if seg.get("dang_chu_y") == 1:
            parts.append(f"<span class='{css_class}' title='{tooltip}'>{html.escape(slice_text)}<span class='hl-badge'>[{score_pct:.0f}%]</span></span>")
        else:
            parts.append(f"<span class='hl-low' title='{tooltip}'>{html.escape(slice_text)}</span>")
        cursor = max(cursor, end)
    if cursor < len(normalized_text):
        parts.append(html.escape(normalized_text[cursor:]))
    parts.append("</div>")
    return "".join(parts)
