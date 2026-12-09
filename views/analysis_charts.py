"""Plotly figures for the analysis, history, and reference warehouse."""

from collections import Counter
from itertools import accumulate

import plotly.graph_objects as go
import streamlit as st

from views.ui_shared import PALETTE, STATUS_LABELS


def show_figure(figure: go.Figure, key: str, alt: str) -> None:
    st.plotly_chart(
        figure, key=key, alt=alt, width="stretch", theme=None,
        config={"displayModeBar": False, "scrollZoom": False, "responsive": True},
    )


def _layout(figure: go.Figure, height: int = 235) -> go.Figure:
    figure.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=12, t=14, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Arial, sans-serif", color=PALETTE["text"], size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        hoverlabel=dict(bgcolor=PALETTE["text"], font_color="white"),
    )
    figure.update_xaxes(automargin=True, gridcolor=PALETTE["border"])
    figure.update_yaxes(automargin=True, gridcolor=PALETTE["border"])
    return figure


def _donut(labels, values, colors, unit: str) -> go.Figure:
    figure = go.Figure(go.Pie(
        labels=labels, values=values, hole=0.70, sort=False,
        marker=dict(colors=colors, line=dict(color="white", width=2)),
        textinfo="percent", textposition="inside", insidetextorientation="horizontal",
        hovertemplate=f"%{{label}}<br>%{{value}} {unit} · %{{percent}}<extra></extra>",
    ))
    figure.add_annotation(
        text=f"<b>{sum(values)}</b><br>{unit}", showarrow=False, font=dict(size=18),
    )
    return _layout(figure, 205)


def sentence_severity_chart(segments: list[dict]) -> go.Figure:
    counts = Counter(seg["severity"] if seg["dang_chu_y"] else "low" for seg in segments)
    return _donut(
        ["Không được đánh dấu", "Nghi ngờ trung bình", "Nghi ngờ cao"],
        [counts[level] for level in ("low", "medium", "high")],
        [PALETTE["text_muted"], PALETTE["medium"], PALETTE["high"]],
        "câu",
    )


def top_sources_chart(references: list[dict]) -> go.Figure:
    figure = go.Figure(go.Bar(
        orientation="h", marker_color=PALETTE["accent"],
        y=[
            f"#{ref['thu_hang']} · {str(ref['pair_id'])[:16]}{'…' if len(str(ref['pair_id'])) > 16 else ''}"
            for ref in references
        ],
        x=[ref["diem_tong_hop_cao_nhat"] for ref in references],
        customdata=[ref["pair_id"] for ref in references],
        hovertemplate="%{customdata}<br>Điểm tương đồng: %{x:.2%}<extra></extra>",
    ))
    figure.update_yaxes(autorange="reversed", showgrid=False)
    figure.update_xaxes(title="Điểm tương đồng cao nhất", tickformat=".0%", range=[0, 1])
    return _layout(figure, max(165, 29 * len(references) + 44))


def _source_key(reference: dict):
    version_id = reference.get("ma_phien_ban_tai_lieu")
    return ("version", version_id) if version_id is not None else ("source", reference["reference_key"])


def heatmap_scores(segments: list[dict], references: list[dict]) -> list[list[float | None]]:
    keys = [_source_key(reference) for reference in references]
    matrix = []
    for segment in segments:
        scores = {}
        for match in segment.get("matches", []):
            key = _source_key(match)
            score = match["similarity_score"]
            scores[key] = max(score, scores.get(key, score))
        matrix.append([scores.get(key) for key in keys])
    return matrix


def similarity_heatmap(segments: list[dict], references: list[dict], scores: list[list]) -> go.Figure:
    ranks = [f"#{ref['thu_hang']}" for ref in references]
    names = [ref["pair_id"] for ref in references]
    figure = go.Figure(go.Heatmap(
        z=scores, x=ranks, y=[f"Câu {seg['thu_tu_doan'] + 1}" for seg in segments],
        customdata=[names for _ in segments], hoverongaps=False,
        xgap=2, ygap=2, zmin=0, zmax=1,
        colorscale=[[0, "#E2E8F0"], [0.50, "#768CC2"], [1, PALETTE["accent"]]],
        colorbar=dict(tickformat=".0%", thickness=10, len=0.84),
        hovertemplate="%{y} · %{x} %{customdata}<br>Điểm tương đồng: %{z:.2%}<extra></extra>",
    ))
    figure.update_yaxes(autorange="reversed", showgrid=False, type="category", dtick=1)
    figure.update_xaxes(title="Hạng nguồn", showgrid=False, type="category", dtick=1)
    return _layout(figure, max(205, 21 * len(segments) + 60))


def similarity_histogram(scores: list[float]) -> go.Figure:
    counts = [0] * 10
    for score in scores:
        counts[min(9, max(0, int(score * 10)))] += 1

    figure = go.Figure(go.Bar(
        x=[f"{start}–{start + 10}%" for start in range(0, 100, 10)],
        y=counts,
        marker_color=PALETTE["accent"],
        hovertemplate="%{x}<br>Số câu: %{y}<extra></extra>",
    ))
    figure.update_layout(bargap=0.12)
    figure.update_xaxes(title="Điểm tương đồng")
    figure.update_yaxes(title="Số câu", rangemode="tozero", tickformat="d", nticks=5)
    return _layout(figure)


def history_scores_chart(records: list[dict]) -> go.Figure:
    figure = go.Figure(go.Scatter(
        x=[row["ngay_hoan_thanh"] or row["ngay_tao"] for row in records],
        y=[row["diem_tong_the"] / 100 for row in records],
        mode="markers", marker=dict(color=PALETTE["accent"], size=9, opacity=0.8),
        customdata=[row["ma_lan_kiem_tra"] for row in records],
        hovertemplate="Lượt #%{customdata} · %{x|%d/%m/%Y %H:%M}<br>Tỷ lệ: %{y:.2%}<extra></extra>",
    ))
    figure.update_xaxes(title="Thời điểm kiểm tra", type="date", tickformat="%d/%m %H:%M", nticks=5)
    figure.update_yaxes(title="Tỷ lệ trùng lặp", range=[0, 1.02], tickformat=".0%")
    return _layout(figure, 215)


def admin_activity_chart(records: list[dict]) -> go.Figure:
    counts = Counter((row["thoi_gian"][:10], row["trang_thai"]) for row in records)
    days = sorted({day for day, _ in counts})
    figure = go.Figure()
    for status, color in zip(("success", "pending", "failed"), ("accent", "medium", "high")):
        values = [counts[day, status] for day in days]
        if any(values):
            figure.add_bar(name=STATUS_LABELS[status], x=days, y=values, marker_color=PALETTE[color])
    figure.update_layout(barmode="stack", hovermode="x unified")
    figure.update_xaxes(type="date", tickformat="%d/%m", nticks=6)
    figure.update_yaxes(title="Số lượt", rangemode="tozero", tickformat="d")
    return _layout(figure)


def warehouse_status_chart(active: int, inactive: int) -> go.Figure:
    return _donut(
        ["Đang hoạt động", "Ngừng sử dụng"], [active, inactive],
        [PALETTE["accent"], "#94A3B8"], "tài liệu",
    )


def warehouse_sources_chart(sources: list[tuple[str, int]]) -> go.Figure:
    names = {"csv": "Dữ liệu CSV", "manual": "Nhập trực tiếp", "upload": "Tệp tải lên"}
    figure = go.Figure(go.Bar(
        x=[names.get(source, source) for source, _ in sources],
        y=[count for _, count in sources],
        marker_color=PALETTE["accent"], hovertemplate="%{x}<br>%{y} tài liệu<extra></extra>",
    ))
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(title="Số tài liệu", rangemode="tozero", tickformat="d")
    return _layout(figure, 205)


def warehouse_timeline_chart(timeline: list[tuple[str, int, int]], cumulative: bool) -> go.Figure:
    days, added, updated = zip(*timeline)
    figure = go.Figure()
    if cumulative:
        figure.add_scatter(
            x=list(days), y=list(accumulate(added)), mode="lines+markers",
            line=dict(color=PALETTE["accent"], width=2, shape="hv"), name="Tài liệu lũy kế",
        )
    else:
        figure.add_bar(x=list(days), y=list(added), name="Tài liệu thêm", marker_color=PALETTE["accent"])
        figure.add_bar(x=list(days), y=list(updated), name="Tài liệu có phiên bản mới",
                       marker_color="#4B7287")
        figure.update_layout(barmode="group")
    figure.update_layout(hovermode="x unified")
    figure.update_xaxes(type="date", tickformat="%d/%m/%Y", nticks=5)
    figure.update_yaxes(title="Số tài liệu", rangemode="tozero", tickformat="d")
    return _layout(figure, 235)


def benchmark_chart(frame, x: str, metrics: list[str], bars: bool = False) -> go.Figure:
    figure = go.Figure()
    colors = (PALETTE["accent"], "#18827C", "#B45309", "#7C59A4")
    for metric, color in zip(metrics, colors):
        if bars:
            figure.add_bar(x=frame[x].tolist(), y=frame[metric].tolist(), name=metric, marker_color=color)
        else:
            figure.add_scatter(x=frame[x].tolist(), y=frame[metric].tolist(), name=metric,
                               mode="lines+markers", line=dict(color=color))
    figure.update_layout(barmode="group", hovermode="x unified")
    figure.update_xaxes(title=x)
    figure.update_yaxes(range=[0, 100], ticksuffix="%")
    return _layout(figure, 280)

