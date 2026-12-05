"""Màn phân tích tương đồng cho một lần kiểm tra đã lưu."""

from __future__ import annotations

import html
import streamlit as st

from plagiarism_checker.history_repository import get_check_detail, get_latest_check_id
from views.ui_shared import (
    SOURCE_COLORS,
    STATUS_LABELS,
    empty_state,
    format_number,
    format_source,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
    score_ring,
    status_chip,
)


NOTICE = "Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, không phải kết luận tự động về hành vi đạo văn."


def _load_active_result(metadata_by_key: dict) -> dict | None:
    selected_id = st.session_state.get("selected_check_id")
    cached_result = st.session_state.get("active_check_result")
    if cached_result is not None and selected_id is not None and cached_result.get("ma_lan_kiem_tra") == selected_id:
        return cached_result
    if selected_id is None:
        selected_id = get_latest_check_id()
        if selected_id is None:
            return None
        st.session_state["selected_check_id"] = selected_id
    detail = get_check_detail(selected_id, metadata_by_key=metadata_by_key)
    if detail is not None:
        st.session_state["active_check_result"] = detail
    return detail


def _severity(score: float, threshold: float) -> str:
    high_cutoff = max(threshold + 0.25, 0.75)
    if score >= high_cutoff:
        return "high"
    if score >= threshold:
        return "medium"
    return "low"


def _severity_label(level: str) -> str:
    return {"high": "Cao", "medium": "Trung bình", "low": "Thấp"}.get(level, "—")


def _source_index_map(top_references: list[dict], segments: list[dict] | None = None) -> dict[str, int]:
    source_ids = list(dict.fromkeys(str(ref.get("pair_id")) for ref in top_references if ref.get("pair_id")))
    # Keep a numbered source marker for every flagged sentence, including matches outside the summary's top-source list.
    for segment in segments or []:
        for match in segment.get("matches", []):
            source_id = str(match.get("pair_id") or "")
            if source_id and source_id not in source_ids:
                source_ids.append(source_id)
    return {source_id: index for index, source_id in enumerate(source_ids, start=1)}


def _complete_reference_list(top_references: list[dict], segments: list[dict]) -> list[dict]:
    """Include each stored source used by a flagged sentence in the source panel."""
    by_id = {str(ref.get("pair_id")): dict(ref) for ref in top_references if ref.get("pair_id")}
    counts: dict[str, int] = {}
    for segment in segments:
        if int(segment.get("dang_chu_y", 0)) != 1:
            continue
        for match in segment.get("matches", []):
            source_id = str(match.get("pair_id") or "")
            if not source_id:
                continue
            counts[source_id] = counts.get(source_id, 0) + 1
            if source_id not in by_id:
                by_id[source_id] = {
                    **match,
                    "so_doan_dang_chu_y": 0,
                    "thu_hang": len(by_id) + 1,
                    "diem_tu_vung_cao_nhat": match.get("lexical_score"),
                    "diem_ngu_nghia_cao_nhat": match.get("semantic_score"),
                    "diem_tong_hop_cao_nhat": match.get("similarity_score"),
                }
    for source_id, count in counts.items():
        if source_id in by_id:
            by_id[source_id]["so_doan_dang_chu_y"] = max(
                int(by_id[source_id].get("so_doan_dang_chu_y", 0)), count
            )
    return list(by_id.values())


def _match_for_source(segment: dict, source_id: str | None = None) -> dict | None:
    matches = segment.get("matches", [])
    if source_id:
        return next((match for match in matches if str(match.get("pair_id")) == source_id), None)
    return matches[0] if matches else None


def _format_sentence_label(segment: dict) -> str:
    return f"Câu {int(segment.get('thu_tu_doan', 0)) + 1} · {segment.get('noi_dung_goc', '')[:84]}"


def _set_selected_sentence(order: int) -> None:
    st.session_state["results_selected_sentence"] = order


def _select_source(source_id: str, order: int | None) -> None:
    st.session_state["results_source_filter"] = source_id
    if order is not None:
        st.session_state["results_selected_sentence"] = order


def _document_html(text: str, segments: list[dict], top_references: list[dict], selected_order: int | None, level_filter: str, source_filter: str | None, font_size: int) -> str:
    source_indices = _source_index_map(top_references, segments)
    rows = []
    cursor = 0
    for segment in sorted(segments, key=lambda row: int(row.get("thu_tu_doan", 0))):
        order = int(segment.get("thu_tu_doan", 0))
        start, end = int(segment.get("vi_tri_bat_dau", 0)), int(segment.get("vi_tri_ket_thuc", 0))
        safe_start, safe_end = max(cursor, max(0, start)), max(0, end)
        content = text[cursor:safe_start] + text[safe_start:safe_end]
        cursor = max(cursor, safe_end)
        match = _match_for_source(segment, source_filter)
        if source_filter and match is None:
            match = None
            content = ""
        source_id = str(match.get("pair_id")) if match else ""
        source_no = source_indices.get(source_id, 0)
        level = _severity(float(segment.get("diem_tong_hop_tot_nhat") or 0), float(segment.get("_threshold", 1)))
        flagged = int(segment.get("dang_chu_y", 0)) == 1
        visible_by_level = level_filter == "Tất cả" or _severity_label(level) == level_filter
        if not flagged:
            visible_by_level = level_filter == "Tất cả"
        if not visible_by_level or (source_filter and match is None):
            rows.append(f"<div class='paper-row paper-muted' id='sentence-{order}'><span class='paper-number'>{order + 1:02d}</span><span class='paper-text'>&nbsp;</span></div>")
            continue
        classes = "sentence-mark" if flagged else ""
        if level == "high":
            classes += " mark-high"
        elif level == "medium":
            classes += " mark-medium"
        if selected_order == order:
            classes += " selected"
        tooltip = html.escape(
            f"Nguồn: {source_id or '—'} · Điểm kết hợp: {format_number(segment.get('similarity_percentage'))}% · Mức: {_severity_label(level)}",
            quote=True,
        )
        dot = f"<span class='paper-source-dot' style='--source:{SOURCE_COLORS[(source_no - 1) % len(SOURCE_COLORS)]}'>{source_no}</span>" if flagged and source_no else ""
        rendered = html.escape(content).replace("\n", "<br>")
        rows.append(
            f"<div class='paper-row' id='sentence-{order}'><span class='paper-number'>{order + 1:02d}</span>"
            f"<span class='paper-text'><span class='{classes}' title='{tooltip}'>{rendered}</span>{dot}</span></div>"
        )
    if cursor < len(text):
        tail = html.escape(text[cursor:]).replace("\n", "<br>")
        rows.append(f"<div class='paper-row'><span class='paper-number'></span><span class='paper-text'>{tail}</span></div>")
    return (
        f"<div class='analysis-paper' style='--paper-font:{int(font_size)}px'><div class='paper-title'>Văn bản của bạn</div>"
        f"<div class='paper-body'>{''.join(rows) if rows else '<div class=paper-empty>—</div>'}</div></div>"
    )


def _source_scatter_svg(segments: list[dict], threshold: float, alpha: float) -> str:
    width, height = 480, 290
    left, top, plot_w, plot_h = 54, 18, 380, 220
    bottom = top + plot_h

    def xy(x: float, y: float) -> tuple[float, float]:
        return left + max(0, min(1, x)) * plot_w, bottom - max(0, min(1, y)) * plot_h

    # Vùng ngữ nghĩa cao và từ vựng thấp làm nổi bật các trường hợp diễn đạt lại.
    zone = f"<polygon points='{left},{top} {left + plot_w * .58:.1f},{top} {left + plot_w * .58:.1f},{top + plot_h * .28:.1f} {left},{top + plot_h * .28:.1f}' fill='#14B8A8' opacity='.10'/>"
    grid = []
    for tick in (0, .25, .5, .75, 1):
        x, y = xy(tick, tick)
        grid.append(f"<line x1='{x:.1f}' y1='{top}' x2='{x:.1f}' y2='{bottom}' stroke='#E8ECF4'/><line x1='{left}' y1='{y:.1f}' x2='{left + plot_w}' y2='{y:.1f}' stroke='#E8ECF4'/><text x='{x:.1f}' y='{bottom + 18}' text-anchor='middle'>{format_number(tick, 2)}</text>")
    diagonal_start, diagonal_end = xy(0, 0), xy(1, 1)
    boundary = []
    if alpha <= 0:
        boundary = [xy(0, threshold), xy(1, threshold)] if 0 <= threshold <= 1 else []
    else:
        y0 = threshold / (1 - alpha) if alpha < 1 else 2
        x1 = threshold / alpha
        if 0 <= y0 <= 1:
            boundary.append(xy(0, y0))
        if 0 <= x1 <= 1:
            boundary.append(xy(x1, 0))
        if len(boundary) < 2:
            y_at_one = (threshold - alpha) / (1 - alpha) if alpha < 1 else -1
            x_at_one = (threshold - (1 - alpha)) / alpha if alpha else -1
            if 0 <= y_at_one <= 1:
                boundary.append(xy(1, y_at_one))
            if 0 <= x_at_one <= 1:
                boundary.append(xy(x_at_one, 1))
    threshold_line = ""
    if len(boundary) >= 2:
        threshold_line = f"<line x1='{boundary[0][0]:.1f}' y1='{boundary[0][1]:.1f}' x2='{boundary[1][0]:.1f}' y2='{boundary[1][1]:.1f}' stroke='#2F5BEA' stroke-width='2' stroke-dasharray='5 4'/><text x='{left + plot_w - 3}' y='{top + 13}' text-anchor='end' fill='#2F5BEA'>Ngưỡng kết hợp</text>"
    dots = []
    for segment in segments:
        lexical = float(segment.get("diem_tu_vung_tot_nhat") or 0)
        semantic = float(segment.get("diem_ngu_nghia_sau_cat_tot_nhat") or 0)
        score = float(segment.get("diem_tong_hop_tot_nhat") or 0)
        level = _severity(score, threshold)
        color = {"high": "#EF4444", "medium": "#F59E0B", "low": "#10B981"}[level]
        x, y = xy(lexical, semantic)
        title = html.escape(f"Câu {int(segment.get('thu_tu_doan', 0)) + 1}: từ vựng {format_number(lexical * 100, 2, '%')}, ngữ nghĩa {format_number(semantic * 100, 2, '%')}, kết hợp {format_number(score * 100, 2, '%')}")
        dots.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5.5' fill='{color}' stroke='white' stroke-width='1.5'><title>{title}</title></circle>")
    return (
        f"<svg viewBox='0 0 {width} {height}' role='img' aria-label='Biểu đồ điểm từ vựng và ngữ nghĩa' class='score-scatter'>"
        f"{zone}{''.join(grid)}<line x1='{diagonal_start[0]}' y1='{diagonal_start[1]}' x2='{diagonal_end[0]}' y2='{diagonal_end[1]}' stroke='#AAB3C4' stroke-dasharray='3 4'/>{threshold_line}{''.join(dots)}"
        f"<text x='{left + plot_w/2}' y='{height - 5}' text-anchor='middle'>Điểm từ vựng</text><text transform='translate(15 {top + plot_h/2}) rotate(-90)' text-anchor='middle'>Điểm ngữ nghĩa</text>"
        f"<text x='{left + 8}' y='{top + 18}' fill='#0F766E'>Diễn đạt lại</text></svg>"
    )


def _score_meter(label: str, score: float | None, color: str, threshold: float) -> str:
    if score is None:
        return f"<div class='score-meter'><div class='meter-head'><span>{html.escape(label)}</span><b>—</b></div><div class='meter-track'></div></div>"
    value = max(0.0, min(1.0, float(score)))
    return (
        f"<div class='score-meter'><div class='meter-head'><span>{html.escape(label)}</span><b>{format_number(value * 100, 2)}%</b></div>"
        f"<div class='meter-track'><i style='width:{value*100:.2f}%;--meter:{color}'></i><em style='left:{max(0,min(1,threshold))*100:.2f}%' title='Ngưỡng {format_number(threshold*100, 0)}%'></em></div></div>"
    )


def _reason_label(segment: dict, threshold: float) -> str:
    lexical = float(segment.get("diem_tu_vung_tot_nhat") or 0)
    semantic = float(segment.get("diem_ngu_nghia_sau_cat_tot_nhat") or 0)
    lex_high, sem_high = lexical >= threshold, semantic >= threshold
    if lex_high and sem_high:
        return "Trùng cả từ vựng và ngữ nghĩa"
    if sem_high:
        return "Trùng ngữ nghĩa cao, cách diễn đạt khác"
    if lex_high:
        return "Trùng từ vựng cao"
    return "Điểm kết hợp vượt ngưỡng"


def _highlight_shared_words(text: str, other: str) -> str:
    import re

    tokens = {token.casefold() for token in re.findall(r"\w+", other, flags=re.UNICODE) if len(token) > 2}
    parts = []
    for part in re.split(r"(\w+)", text, flags=re.UNICODE):
        escaped = html.escape(part)
        if part.casefold() in tokens and len(part) > 2:
            escaped = f"<u class='shared-word'>{escaped}</u>"
        parts.append(escaped)
    return "".join(parts)


@st.dialog("Đối chiếu song song", width="large")
def _show_comparison(input_text: str, reference_text: str, input_context: str, reference_context: str, source_title: str) -> None:
    st.caption(f"Nguồn tham chiếu: {source_title}")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Văn bản của bạn**")
        st.markdown(f"<div class='compare-paper'>{input_context}</div>", unsafe_allow_html=True)
    with right:
        st.markdown("**Đoạn nguồn**")
        st.markdown(f"<div class='compare-paper'>{reference_context}</div>", unsafe_allow_html=True)
    st.caption("Các từ trùng nguyên dạng được gạch chân để hỗ trợ đối chiếu; cách diễn đạt tương đương về ngữ nghĩa có thể không dùng chung từ.")


def _inject_results_css() -> None:
    st.markdown("""
    <style>
    .result-meta{display:flex;align-items:center;gap:9px;flex-wrap:wrap;padding:0 0 16px;color:#5B6478;font-size:12px}.meta-chip{padding:5px 9px;border:1px solid #E6EAF2;background:white;border-radius:99px}.meta-title{font-weight:650;color:#0F172A;font-size:14px;margin-right:4px}.meta-dot{color:#B4BDCD}
    .result-hero{display:grid;grid-template-columns:1.05fr 1.5fr 1.12fr;align-items:center;gap:24px;padding:22px 26px;margin:0 0 20px;border-radius:18px;background:radial-gradient(ellipse at 8% 0%,#28477D 0%,transparent 44%),linear-gradient(120deg,#0B1F3F,#132D57 70%,#202A62);color:#F7F9FF;box-shadow:0 12px 30px #0B1F3F25}.hero-score{display:flex;align-items:center;gap:18px}.hero-score .score-ring{width:128px;height:128px;flex:0 0 128px;background:conic-gradient(from -90deg,#72A2FF 0%,#9B83FF var(--score),#ffffff2b var(--score),#ffffff2b 100%)}.hero-score .score-ring:before{background:#11294D;inset:8px}.hero-score .score-ring strong{color:white;font-size:23px}.hero-score .score-ring span{color:#CAD5EC}.hero-level{font-weight:650;font-size:15px}.hero-copy{font-size:12px;color:#C8D4EA;line-height:1.6;margin-top:6px}.hero-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.hero-stat{border-left:1px solid #ffffff24;padding:4px 0 4px 13px}.hero-stat label{display:block;color:#C3D0E6;font-size:11px;line-height:1.45;min-height:34px}.hero-stat strong{font-size:22px;letter-spacing:-.03em;color:#fff}.hero-config{border-left:1px solid #ffffff24;padding-left:20px}.hero-config-title{font-size:12px;color:#C3D0E6;margin-bottom:8px}.hero-config-values{display:flex;gap:12px;font-size:12px;margin-bottom:12px}.hero-config-values b{font:600 12px 'JetBrains Mono',monospace;color:#fff}.hero-weights{height:8px;background:#ffffff24;border-radius:9px;overflow:hidden;display:flex}.hero-weights i:first-child{background:#9C83FF}.hero-weights i:last-child{background:#32C7B4}.hero-legend{display:flex;justify-content:space-between;color:#C3D0E6;font-size:10px;margin-top:5px}
    .workspace-grid{display:grid;grid-template-columns:minmax(0,1.62fr) minmax(350px,1fr);gap:18px;align-items:start}.paper-toolbar,.analysis-panel,.analysis-paper{border:1px solid #E6EAF2;background:#fff;border-radius:16px;box-shadow:0 8px 24px rgba(15,23,42,.05)}.paper-toolbar{padding:10px 12px;margin-bottom:10px}.analysis-paper{overflow:hidden}.paper-title{font:650 14px Inter,sans-serif;padding:16px 20px;border-bottom:1px solid #EEF0F5}.paper-body{padding:18px 20px 24px 8px}.paper-row{display:grid;grid-template-columns:40px minmax(0,1fr);gap:8px;align-items:start;scroll-margin-top:82px}.paper-number{font:11px 'JetBrains Mono',monospace;color:#A6AFBF;text-align:right;padding-top:4px;border-right:1px solid #EDF0F5;padding-right:9px}.paper-text{font:400 var(--paper-font,16px)/1.75 'Source Serif 4',Georgia,serif;color:#243047;white-space:pre-wrap;padding:0 0 9px}.sentence-mark{border-radius:4px;padding:1px 1px 0}.mark-high{background:#FEF2F2;text-decoration:underline;text-decoration-color:#EF4444;text-decoration-thickness:2px;text-underline-offset:3px}.mark-medium{background:#FFFBEB;text-decoration:underline;text-decoration-color:#F59E0B;text-decoration-style:dashed;text-decoration-thickness:1.5px;text-underline-offset:3px}.sentence-mark.selected{box-shadow:0 0 0 2px #2F5BEA55}.paper-source-dot{display:inline-grid;vertical-align:middle;place-items:center;width:18px;height:18px;margin-left:5px;border-radius:50%;background:var(--source);color:#fff;font:600 10px Inter,sans-serif}.paper-muted{opacity:.28}.paper-empty{text-align:center;color:#98A3B7;padding:50px}.analysis-panel{padding:10px;min-height:400px}.panel-tabs{display:flex;border-bottom:1px solid #E8ECF2;gap:4px;margin-bottom:12px}.panel-tabs button{border:0;background:transparent;color:#5B6478;padding:10px 8px;font-size:12px;border-bottom:2px solid transparent;cursor:pointer}.panel-tabs button[aria-selected=true]{color:#2F5BEA;border-color:#6C5CE7;font-weight:650}.source-row{display:grid;grid-template-columns:25px minmax(0,1fr) auto;gap:9px;align-items:center;padding:10px 6px;border-bottom:1px solid #F0F2F6}.source-number{display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:var(--source);color:#fff;font:600 11px Inter,sans-serif}.source-row button{border:0;background:transparent;text-align:left;padding:0;cursor:pointer;color:#0F172A;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.source-row small{color:#758099;font-size:11px}.source-contribution{grid-column:2/4;height:5px;background:#EEF1F6;border-radius:5px;overflow:hidden}.source-contribution i{height:100%;display:block;background:linear-gradient(90deg,#2F5BEA,#6C5CE7);border-radius:5px}.segment-pick{width:100%;border:0;background:white;text-align:left;padding:10px 7px;border-bottom:1px solid #F0F2F6;cursor:pointer;color:#26334B;border-radius:8px}.segment-pick:hover{background:#F7F8FC}.segment-pick.selected{background:#EFF4FF}.segment-pick-top{display:flex;align-items:center;justify-content:space-between;gap:8px}.segment-pick-text{display:block;color:#68748A;font-size:11px;line-height:1.5;margin-top:6px;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}.level-pill{font-size:10px;font-weight:650;padding:3px 7px;border-radius:99px}.level-pill.high{color:#B91C1C;background:#FEE2E2}.level-pill.medium{color:#B45309;background:#FEF3C7}.level-pill.low{color:#047857;background:#D1FAE5}.segment-score{font:600 11px 'JetBrains Mono',monospace;color:#39465E}.score-scatter{width:100%;font:10px Inter,sans-serif;color:#68748A}.score-scatter text{font-size:10px;fill:#68748A}.chart-guide{font-size:12px;line-height:1.6;color:#657188;margin:8px 2px}.chart-legend{display:flex;gap:12px;flex-wrap:wrap;font-size:10px;color:#68748A}.chart-legend span{display:inline-flex;align-items:center;gap:5px}.chart-legend i{width:8px;height:8px;border-radius:50%;display:inline-block}
    .detail-panel{border-top:1px solid #E9EDF4;margin-top:12px;padding:14px 3px 4px}.detail-title{font-size:13px;font-weight:700;color:#15233D;margin:4px 0 7px}.detail-text{font:14px/1.7 'Source Serif 4',Georgia,serif;white-space:pre-wrap;background:#F8F9FC;border:1px solid #E9EDF4;border-radius:10px;padding:11px;margin-bottom:11px;color:#243047}.detail-text.source{background:#FBFAFF}.shared-word{text-decoration-color:#2F5BEA;text-decoration-thickness:2px;text-underline-offset:2px}.reason-chip{display:inline-block;padding:5px 9px;border-radius:99px;background:#EEF2FF;color:#334CA0;font-size:11px;font-weight:650;margin:4px 0 10px}.score-meter{margin:9px 0}.meter-head{display:flex;justify-content:space-between;font-size:11px;color:#647089;margin-bottom:5px}.meter-head b{font:600 11px 'JetBrains Mono',monospace;color:#17233B}.meter-track{height:7px;border-radius:7px;background:#EDF0F5;position:relative;overflow:visible}.meter-track i{height:100%;display:block;background:var(--meter);border-radius:7px}.meter-track em{position:absolute;top:-3px;height:13px;width:2px;background:#3C465A;opacity:.7}.compare-paper{background:#F8F9FC;border:1px solid #E8ECF2;border-radius:12px;padding:18px;min-height:250px;white-space:pre-wrap;font:16px/1.8 'Source Serif 4',Georgia,serif;color:#243047}.clean-state{border:1px solid #D1FAE5;background:linear-gradient(135deg,#F0FDF4,#fff);border-radius:18px;padding:28px;display:flex;align-items:center;gap:20px}.clean-state .score-ring{width:100px;height:100px;flex:0 0 100px;background:conic-gradient(#10B981 100%,#D1FAE5 100%)}.clean-state .score-ring:before{inset:8px}.clean-state .score-ring strong{color:#047857}.empty-message{padding:30px;text-align:center;border:1px dashed #D8DFEA;border-radius:14px;color:#68748A;background:#fff}
    @media(max-width:1000px){.result-hero{grid-template-columns:1fr 1.5fr}.hero-config{grid-column:1/-1;border-left:0;border-top:1px solid #ffffff24;padding:14px 0 0}.workspace-grid{grid-template-columns:1fr}.analysis-panel{min-height:unset}}@media(max-width:650px){.result-hero{grid-template-columns:1fr;padding:18px}.hero-stats{gap:5px}.hero-stat{padding-left:8px}.hero-stat strong{font-size:18px}.hero-score{gap:12px}.hero-score .score-ring{width:108px;height:108px;flex-basis:108px}}
    </style>
    """, unsafe_allow_html=True)


def render_results_page() -> None:
    _inject_results_css()
    resources = get_system_resources()
    render_sidebar_summary(resources, "results")

    try:
        result = _load_active_result(resources.get("metadata_by_key", {}))
    except Exception as error:
        render_page_header("Kết quả phân tích tương đồng")
        st.error(f"Không thể đọc kết quả phân tích: {error}")
        if st.button("Thử lại", type="primary"):
            st.rerun()
        st.caption(NOTICE)
        return

    if result is None:
        render_page_header("Kết quả phân tích tương đồng")
        st.markdown(empty_state("Chưa có kết quả", "Thực hiện một lượt kiểm tra để xem phân tích tại đây."), unsafe_allow_html=True)
        if st.button("Kiểm tra mới", type="primary"):
            navigate_to("submit")
        st.caption(NOTICE)
        return

    summary, config = result["summary"], result["config"]
    segments, references = result.get("input_segments", []), result.get("top_references", [])
    current_result_id = summary.get("ma_lan_kiem_tra")
    if st.session_state.get("_results_for_check_id") != current_result_id:
        st.session_state["_results_for_check_id"] = current_result_id
        st.session_state.pop("results_selected_sentence", None)
        st.session_state.pop("results_source_filter", None)
    status = summary.get("trang_thai", "success")
    title = summary.get("ten_tap_tin_dau_vao") or ("Văn bản dán" if summary.get("loai_nguon_dau_vao") == "paste" else "Tài liệu đã tải lên")
    render_page_header("Kết quả phân tích tương đồng")

    if status == "failed":
        st.error(summary.get("thong_bao_loi") or "Lượt kiểm tra chưa hoàn tất do có lỗi.")
        if st.button("Thử lại", type="primary"):
            navigate_to("submit")
        st.caption(NOTICE)
        return
    if status == "pending":
        st.markdown("""<div class='ui-card'><strong>Đang xử lý văn bản</strong><p>Đang chuẩn bị dữ liệu tham chiếu</p><p>Đang tính điểm từ vựng và ngữ nghĩa</p><p>Đang tổng hợp kết quả</p></div>""", unsafe_allow_html=True)
        st.caption(NOTICE)
        return

    timestamp = summary.get("ngay_hoan_thanh") or summary.get("ngay_tao")
    source_label = format_source(summary.get("loai_nguon_dau_vao"), summary.get("ten_tap_tin_dau_vao"))
    meta_html = (
        f"<div class='result-meta'><span class='meta-title'>{html.escape(str(title))}</span>"
        f"<span class='meta-chip'>{html.escape(source_label)}</span><span class='meta-dot'>·</span>"
        f"<span>{html.escape(str(timestamp or '—'))}</span>{status_chip(status)}"
        f"<span class='meta-chip'>Xử lý {format_number(summary.get('thoi_gian_xu_ly_ms'), 0)} ms</span></div>"
    )
    st.markdown(meta_html, unsafe_allow_html=True)
    action_cols = st.columns([1, 1, 5])
    with action_cols[0]:
        if st.button("Kiểm tra mới", type="primary", width="stretch"):
            navigate_to("submit")
    with action_cols[1]:
        if st.button("Xem báo cáo", width="stretch"):
            navigate_to("report")

    threshold = float(config.get("nguong_danh_dau", 0.5) or 0.5)
    alpha = float(config.get("alpha", 0.5) if config.get("alpha") is not None else 0.5)
    total_pct = summary.get("diem_tong_the")
    total_value = float(total_pct) if total_pct is not None else 0.0
    total_level = "high" if total_value >= 50 else "medium" if total_value >= 20 else "low"
    flagged_count = int(summary.get("so_cau_dang_chu_y") or 0)
    total_sentences = int(summary.get("so_cau_dau_vao") or len(segments))
    count_total = summary.get("tong_do_dai_dau_vao")
    count_flagged = summary.get("tong_do_dai_danh_dau")
    explain = f"{count_flagged if count_flagged is not None else '—'}/{count_total if count_total is not None else '—'} đơn vị nằm trong các câu vượt ngưỡng {format_number(threshold * 100, 0)}%."
    avg_score = summary.get("diem_trung_binh_ket_hop")
    max_score = summary.get("diem_ket_hop_cao_nhat")
    hero = (
        f"<section class='result-hero'><div class='hero-score'>{score_ring(total_pct, total_level)}<div><div class='hero-level'>{'Thiếu dữ liệu tổng thể' if total_pct is None else 'Mức trùng lặp ' + _severity_label(total_level).lower()}</div><div class='hero-copy'>{html.escape(explain)} Mức tổng thể dùng các mốc cố định 20% và 50%.</div></div></div>"
        f"<div class='hero-stats'><div class='hero-stat' title='Trung bình gia quyền theo độ dài các câu trong văn bản.'><label>Điểm kết hợp TB<br>theo độ dài ⓘ</label><strong>{format_number(avg_score, 2, '%')}</strong></div>"
        f"<div class='hero-stat' title='Điểm kết hợp cao nhất trên các câu đầu vào.'><label>Điểm kết hợp<br>cao nhất ⓘ</label><strong>{format_number(max_score, 2, '%')}</strong></div>"
        f"<div class='hero-stat' title='Số câu có điểm kết hợp đạt ngưỡng đánh dấu chia cho tổng số câu.'><label>Câu nghi ngờ ⓘ</label><strong>{flagged_count}/{total_sentences}</strong></div></div>"
        f"<div class='hero-config'><div class='hero-config-title'>Cấu hình đã dùng</div><div class='hero-config-values'><span>α <b>{format_number(alpha * 100, 0)}%</b></span><span>Ngưỡng <b>{format_number(threshold * 100, 0)}%</b></span><span>Top-K <b>{config.get('top_k', '—')}</b></span></div>"
        f"<div class='hero-weights'><i style='width:{max(0,min(1,alpha))*100:.2f}%'></i><i style='width:{max(0,min(1,1-alpha))*100:.2f}%'></i></div><div class='hero-legend'><span>Từ vựng · {format_number(alpha*100,0)}%</span><span>Ngữ nghĩa · {format_number((1-alpha)*100,0)}%</span></div></div></section>"
    )
    st.markdown(hero, unsafe_allow_html=True)

    suspicious = [seg for seg in segments if int(seg.get("dang_chu_y", 0)) == 1]
    if not segments:
        st.markdown(empty_state("Chưa có dữ liệu câu", "Các trường điểm chưa có dữ liệu được hiển thị bằng dấu gạch ngang."), unsafe_allow_html=True)
        st.caption(NOTICE)
        return

    if not suspicious:
        clean_ring = score_ring(total_pct, "low", "Mức thấp")
        st.markdown(f"<div class='clean-state'>{clean_ring}<div><strong>Không có nguồn nào vượt ngưỡng đánh dấu</strong><p>Không tìm thấy câu có điểm kết hợp đạt ngưỡng {format_number(threshold*100,0)}%.</p></div></div>", unsafe_allow_html=True)
        st.caption(NOTICE)
        return

    references = _complete_reference_list(references, segments)

    orders = [int(seg.get("thu_tu_doan", 0)) for seg in suspicious]
    selected_order = st.session_state.get("results_selected_sentence", orders[0])
    if selected_order not in orders:
        selected_order = orders[0]
        st.session_state["results_selected_sentence"] = selected_order
    selected_segment = next(seg for seg in suspicious if int(seg.get("thu_tu_doan", 0)) == selected_order)
    source_filter_value = st.session_state.get("results_source_filter", "Tất cả")
    source_filter = None if source_filter_value == "Tất cả" else str(source_filter_value)

    toolbar_cols = st.columns([1, 1.25, 1.1, .65, .65, .7])
    with toolbar_cols[0]:
        level_filter = st.selectbox("Mức", ["Tất cả", "Cao", "Trung bình", "Thấp"], key="results_level_filter", label_visibility="collapsed")
    with toolbar_cols[1]:
        source_options = ["Tất cả"] + list(dict.fromkeys(str(ref.get("pair_id")) for ref in references))
        if source_filter_value not in source_options:
            source_filter_value = "Tất cả"
            st.session_state["results_source_filter"] = "Tất cả"
        source_filter_value = st.selectbox("Nguồn", source_options, key="results_source_filter", format_func=lambda value: "Tất cả nguồn" if value == "Tất cả" else value, label_visibility="collapsed")
        source_filter = None if source_filter_value == "Tất cả" else str(source_filter_value)
    selected_idx = orders.index(selected_order)
    with toolbar_cols[2]:
        st.markdown(f"<div style='text-align:center;padding-top:8px;font:600 12px Inter;color:#5B6478'>{selected_idx + 1} / {len(orders)}</div>", unsafe_allow_html=True)
    with toolbar_cols[3]:
        if st.button("‹", key="results_prev", help="Câu nghi ngờ trước", disabled=selected_idx == 0):
            _set_selected_sentence(orders[selected_idx - 1])
            st.rerun()
    with toolbar_cols[4]:
        if st.button("›", key="results_next", help="Câu nghi ngờ sau", disabled=selected_idx >= len(orders) - 1):
            _set_selected_sentence(orders[selected_idx + 1])
            st.rerun()
    with toolbar_cols[5]:
        font_size = st.select_slider("Cỡ chữ", options=[14, 16, 18, 20], value=16, format_func=lambda size: f"A {size}", key="results_font_size", label_visibility="collapsed")

    for segment in segments:
        segment["_threshold"] = threshold
    text = summary.get("van_ban_chuan_hoa_dau_vao") or ""

    left, right = st.columns([1.62, 1], gap="medium")
    with left:
        st.markdown(_document_html(text, segments, references, selected_order, level_filter, source_filter, font_size), unsafe_allow_html=True)
    with right:
        tab_sources, tab_segments, tab_scores = st.tabs(["Nguồn trùng khớp", "Đoạn nghi ngờ", "Phân tích điểm"])
        source_indices = _source_index_map(references)
        with tab_sources:
            if not references:
                st.markdown("<div class='empty-message'>Chưa có nguồn tham chiếu được xếp hạng.</div>", unsafe_allow_html=True)
            else:
                ordered_refs = sorted(references, key=lambda ref: (-int(ref.get("so_doan_dang_chu_y", 0)), int(ref.get("thu_hang", 9999))))
                contribution_total = sum(max(0, int(ref.get("so_doan_dang_chu_y", 0))) for ref in ordered_refs)
                for ref in ordered_refs:
                    source_id = str(ref.get("pair_id", "—"))
                    source_no = source_indices.get(source_id, 1)
                    count = max(0, int(ref.get("so_doan_dang_chu_y", 0)))
                    contribution = count / contribution_total * 100 if contribution_total else 0
                    st.markdown(f"<div class='source-row'><span class='source-number' style='--source:{SOURCE_COLORS[(source_no-1)%len(SOURCE_COLORS)]}'>{source_no}</span><span title='Lọc văn bản theo nguồn này' style='font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap'>{html.escape(source_id)}</span><small>{count} câu</small><div class='source-contribution'><i style='width:{contribution:.2f}%'></i></div></div>", unsafe_allow_html=True)
                    matching = next((seg for seg in suspicious if _match_for_source(seg, source_id)), None)
                    matching_order = int(matching["thu_tu_doan"]) if matching else None
                    st.button(
                        f"Lọc theo nguồn {source_no}",
                        key=f"source_filter_{source_no}",
                        width="stretch",
                        on_click=_select_source,
                        args=(source_id, matching_order),
                    )
        with tab_segments:
            for segment in suspicious:
                order = int(segment.get("thu_tu_doan", 0))
                match = _match_for_source(segment)
                source_id = str(match.get("pair_id")) if match else ""
                source_no = source_indices.get(source_id, 0)
                level = _severity(float(segment.get("diem_tong_hop_tot_nhat") or 0), threshold)
                selected_class = "selected" if order == selected_order else ""
                pick_html = f"<div class='segment-pick-top'><span>Câu {order+1} · <span class='level-pill {level}'>{_severity_label(level)}</span></span><span class='segment-score'>{format_number(segment.get('similarity_percentage'),2)}%</span></div><span class='segment-pick-text'>{html.escape(str(segment.get('noi_dung_goc') or '—'))}</span>"
                if source_no:
                    pick_html += f"<span class='source-number' style='--source:{SOURCE_COLORS[(source_no-1)%len(SOURCE_COLORS)]};margin-top:6px'>{source_no}</span>"
                preview = str(segment.get("noi_dung_goc") or "")
                if st.button(f"Chọn câu {order+1} · {_severity_label(level)} · {format_number(segment.get('similarity_percentage'),2)}%", key=f"pick_sentence_{order}", width="stretch", help=preview[:180]):
                    st.session_state["results_selected_sentence"] = order
                    st.rerun()
                st.markdown(f"<div class='segment-pick {selected_class}'>{pick_html}</div>", unsafe_allow_html=True)
        with tab_scores:
            st.markdown(_source_scatter_svg(segments, threshold, alpha), unsafe_allow_html=True)
            st.markdown("<div class='chart-legend'><span><i style='background:#EF4444'></i>Cao</span><span><i style='background:#F59E0B'></i>Trung bình</span><span><i style='background:#10B981'></i>Thấp</span></div>", unsafe_allow_html=True)
            st.markdown("<p class='chart-guide'>Trục ngang thể hiện trùng từ vựng, trục dọc thể hiện tương đồng ngữ nghĩa. Điểm nằm phía trên-trái có thể cho thấy nội dung được diễn đạt khác nhưng giữ nghĩa gần; đường nét đứt là ngưỡng kết hợp đã dùng.</p>", unsafe_allow_html=True)

        match = _match_for_source(selected_segment)
        if match:
            input_sentence = str(selected_segment.get("noi_dung_goc") or selected_segment.get("noi_dung_chuan_hoa") or "")
            source_sentence = str(match.get("reference_text") or "")
            all_orders = [int(seg.get("thu_tu_doan", 0)) for seg in segments]
            pos = all_orders.index(selected_order)
            nearby = segments[max(0, pos-1):min(len(segments), pos+2)]
            input_context_plain = "\n".join(str(row.get("noi_dung_goc") or "") for row in nearby)
            input_html = _highlight_shared_words(input_context_plain, source_sentence)
            source_html = _highlight_shared_words(source_sentence, input_context_plain)
            level = _severity(float(selected_segment.get("diem_tong_hop_tot_nhat") or 0), threshold)
            lexical = float(selected_segment.get("diem_tu_vung_tot_nhat") or 0)
            semantic = float(selected_segment.get("diem_ngu_nghia_sau_cat_tot_nhat") or 0)
            combined = float(selected_segment.get("diem_tong_hop_tot_nhat") or 0)
            st.markdown(f"<div class='detail-panel'><div class='detail-title'>Câu của bạn · #{selected_order+1}</div><div class='detail-text'>{_highlight_shared_words(input_sentence,source_sentence)}</div><div class='detail-title'>Đoạn nguồn · {html.escape(str(match.get('pair_id') or '—'))}</div><div class='detail-text source'>{_highlight_shared_words(source_sentence,input_sentence)}</div><span class='reason-chip'>{_reason_label(selected_segment, threshold)}</span>{_score_meter('Từ vựng · TF-IDF',lexical,'#7C5CFA',threshold)}{_score_meter('Ngữ nghĩa · SBERT',semantic,'#14B8A6',threshold)}{_score_meter('Kết hợp',combined,'#2F5BEA',threshold)}</div>", unsafe_allow_html=True)
            if st.button("Đối chiếu song song", key="open_parallel_comparison", width="stretch"):
                _show_comparison(input_html, source_html, input_html, source_html, str(match.get("pair_id") or "—"))

    # Cuộn vùng nội dung tới câu đang chọn sau thao tác điều hướng trong panel.
    st.components.v1.html(
        f"<script>try{{window.parent.document.getElementById('sentence-{int(selected_order)}')?.scrollIntoView({{behavior:'smooth',block:'center'}})}}catch(e){{}}</script>",
        height=0,
    )
    st.caption(NOTICE)


if __name__ == "__main__":
    render_results_page()
