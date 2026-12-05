"""Trang giới thiệu và lối vào chính của sản phẩm."""

from __future__ import annotations

import html
import textwrap
from datetime import datetime, timedelta

import streamlit as st

from plagiarism_checker.check_service import DEFAULT_LEXICAL_WEIGHT
from plagiarism_checker.history_repository import list_check_history
from plagiarism_checker.semantic_matching import MODEL_NAME
from views.ui_shared import format_number, get_system_resources, navigate_to, render_sidebar_summary


def _relative_time(value: str | None) -> str:
    if not value:
        return "—"
    try:
        moment = datetime.fromisoformat(str(value))
    except ValueError:
        try:
            moment = datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return "—"
    now = datetime.now()
    if moment.date() == now.date():
        return f"Hôm nay, {moment:%H:%M}"
    if moment.date() == (now - timedelta(days=1)).date():
        return f"Hôm qua, {moment:%H:%M}"
    days = (now.date() - moment.date()).days
    if 0 < days < 7:
        return f"{days} ngày trước"
    return moment.strftime("%d/%m/%Y")


def _level(score: float) -> tuple[str, str, str]:
    if score >= 50:
        return "high", "Cao", "#EF4444"
    if score >= 20:
        return "medium", "Trung bình", "#F59E0B"
    return "low", "Thấp", "#10B981"


def _inject_home_css() -> None:
    st.markdown(textwrap.dedent("""
    <style>
    .st-key-home_hero{background:radial-gradient(ellipse at 5% 0%,#2B4778 0%,transparent 42%),linear-gradient(112deg,#0B1F3F,#152E58 74%,#292A62);border:1px solid #203A67;border-radius:18px;padding:25px 29px 21px;box-shadow:0 12px 28px rgba(11,31,63,.16);margin:0 0 25px;color:#F8FAFF}.st-key-home_hero [data-testid="stMarkdownContainer"] p{color:#D3DDF0}.st-key-home_hero h1{font-size:28px!important;line-height:1.18;letter-spacing:-.035em;color:#fff!important;margin:0 0 9px}.st-key-home_hero .stButton button{min-height:41px}.st-key-home_hero [data-testid="stButton"] button[kind="secondary"]{background:rgba(255,255,255,.08)!important;color:#F3F6FC!important;border:1px solid #8191AF!important}.home-hero-copy{font-size:14px;line-height:1.65;color:#D5DFF1!important;max-width:620px;margin:0 0 17px}.home-mark-visual{padding:11px 3px 5px 25px}.home-model-row{display:flex;align-items:center;gap:10px;color:#F4F6FC;font-size:12px;margin:12px 0}.home-model-icon{display:grid;place-items:center;width:29px;height:29px;border:1px solid #ffffff35;border-radius:9px;background:#ffffff0c;color:#DDE7FB;font-size:14px}.home-model-label{flex:1}.home-model-track{display:flex;width:100%;height:7px;overflow:hidden;border-radius:8px;background:#ffffff20;margin-top:13px}.home-model-track i:first-child{background:#A18AFF}.home-model-track i:last-child{background:#3DCEC0}.home-model-caption{display:flex;justify-content:space-between;font-size:10px;color:#C7D3E9;margin-top:6px}
    .home-section-head{display:flex;justify-content:space-between;align-items:center;margin:2px 0 12px}.home-section-title{font-size:17px;font-weight:650;color:#14213A;letter-spacing:-.02em}.home-section-subtitle{font-size:11px;color:#7A8598;margin-top:2px}.home-step{height:100%;padding:16px 17px;border:1px solid #E6EAF2;background:#fff;border-radius:14px;box-shadow:0 5px 17px rgba(15,23,42,.035)}.home-step-head{display:flex;align-items:center;gap:10px;font-size:12px;font-weight:650;color:#25344F}.home-step-icon{width:29px;height:29px;border-radius:9px;background:#F0F3FA;color:#455C94;display:grid;place-items:center;font-size:15px}.home-step p{font-size:10px;line-height:1.55;color:#738097;margin:9px 0 0}.home-flow-arrow{display:flex;align-items:center;justify-content:center;height:100%;font-size:14px;color:#9AA5B7}.formula-strip{display:flex;align-items:center;gap:18px;background:#F8F9FC;border:1px solid #E7EAF1;border-radius:12px;padding:13px 16px;margin:13px 0 25px}.formula-label{font-size:10px;color:#707C91;white-space:nowrap}.formula-value{font:600 12px 'JetBrains Mono',monospace;color:#24324C;white-space:nowrap}.formula-models{flex:1}.home-weight-track{height:7px;border-radius:8px;overflow:hidden;background:#E7EAF1;display:flex}.home-weight-track i:first-child{background:#7C5CFA}.home-weight-track i:last-child{background:#14B8A6}.home-weight-legend{display:flex;justify-content:space-between;color:#69758A;font-size:9px;margin-top:5px}
    .home-info-band{display:grid;grid-template-columns:1fr 1.7fr 1.3fr;align-items:center;border-top:1px solid #E5E9F0;border-bottom:1px solid #E5E9F0;padding:13px 3px;margin:0 0 25px}.home-info-item{padding:0 15px;border-right:1px solid #E5E9F0}.home-info-item:first-child{padding-left:2px}.home-info-item:last-child{border:0}.home-info-label{font-size:10px;color:#7A8598;margin-bottom:3px}.home-info-value{font-size:12px;color:#26354E;font-weight:650}.home-info-value code{font:11px 'JetBrains Mono',monospace;color:#394A69;background:transparent;padding:0}
    .home-recent-row{display:grid;grid-template-columns:minmax(0,1fr) 145px 92px;gap:16px;align-items:center;padding:12px 4px;border-bottom:1px solid #EBEEF3}.home-recent-title{font-size:12px;color:#23324B;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.home-recent-excerpt{font-size:10px;color:#818B9C;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:3px}.home-recent-score{font-size:13px;color:#17233B;font-weight:700;font-variant-numeric:tabular-nums}.home-recent-track{height:4px;background:#EDF0F5;border-radius:5px;overflow:hidden;margin-top:4px}.home-recent-track i{height:100%;display:block;background:var(--home-score);border-radius:5px}.home-recent-level{font-size:9px;color:#6C778B;margin-top:3px}.home-recent-time{text-align:right;font-size:10px;color:#758096;white-space:nowrap}.home-recent-row .stButton button{font-size:0!important;min-height:20px!important;min-width:20px!important;border:0!important;background:transparent!important;padding:0!important;box-shadow:none!important}.home-recent-row .stButton button:after{content:'Mở';font-size:10px;color:#3159C9}.home-empty{padding:25px 8px;color:#718097;font-size:12px}.home-empty strong{color:#25344D;font-size:13px}
    @media(max-width:850px){.st-key-home_hero{padding:20px}.st-key-home_hero h1{font-size:23px!important}.home-mark-visual{padding:12px 0 0}.formula-strip{align-items:flex-start;flex-direction:column;gap:8px}.formula-models{width:100%}.home-info-band{grid-template-columns:1fr;gap:12px}.home-info-item{border:0;padding:0 2px}.home-recent-row{grid-template-columns:minmax(0,1fr) 115px 72px;gap:8px}}
    </style>
    """), unsafe_allow_html=True)


def render_home_page() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources, "home")
    _inject_home_css()
    try:
        recent = list_check_history(limit=6)
    except Exception as error:
        recent = []
        history_error = str(error)
    else:
        history_error = None

    latest = recent[0] if recent else None
    alpha = float(latest.get("alpha", DEFAULT_LEXICAL_WEIGHT)) if latest and latest.get("alpha") is not None else DEFAULT_LEXICAL_WEIGHT
    model_name = MODEL_NAME.split("/")[-1]

    with st.container(key="home_hero"):
        hero_left, hero_right = st.columns([1.75, 1])
        with hero_left:
            st.markdown("<h1>Phát hiện trùng lặp văn bản tiếng Việt</h1><p class='home-hero-copy'>Kết hợp so khớp từ vựng (TF-IDF) và ngữ nghĩa (Sentence-BERT) để nhận ra cả văn bản bị diễn đạt lại.</p>", unsafe_allow_html=True)
            action_primary, action_secondary, _ = st.columns([1.5, 1.15, 2.0])
            with action_primary:
                if st.button("Kiểm tra văn bản mới", key="home_new_check", type="primary", width="stretch"):
                    navigate_to("submit")
            with action_secondary:
                if st.button("Xem lịch sử", key="home_history", width="stretch"):
                    navigate_to("history")
        with hero_right:
            st.markdown(
                f"<div class='home-mark-visual'><div class='home-model-row'><span class='home-model-icon'>T</span><span class='home-model-label'>So khớp từ vựng</span><span>TF-IDF</span></div>"
                f"<div class='home-model-row'><span class='home-model-icon'>S</span><span class='home-model-label'>So khớp ngữ nghĩa</span><span>SBERT</span></div>"
                f"<div class='home-model-track'><i style='width:{max(0,min(1,alpha))*100:.2f}%'></i><i style='width:{max(0,min(1,1-alpha))*100:.2f}%'></i></div>"
                f"<div class='home-model-caption'><span>Từ vựng · {format_number(alpha*100,0)}%</span><span>Ngữ nghĩa · {format_number((1-alpha)*100,0)}%</span></div></div>",
                unsafe_allow_html=True,
            )

    st.markdown("<div class='home-section-head'><div><div class='home-section-title'>Cách hệ thống hoạt động</div><div class='home-section-subtitle'>Kết hợp tín hiệu bề mặt và ý nghĩa để hỗ trợ rà soát theo từng câu.</div></div></div>", unsafe_allow_html=True)
    step_a, arrow_a, step_b, arrow_b, step_c = st.columns([1, .14, 1, .14, 1])
    steps = [
        (step_a, "01", "Tiền xử lý tiếng Việt", "Chuẩn hóa văn bản và tách nội dung thành các câu để đối chiếu."),
        (step_b, "02", "So khớp từ vựng và ngữ nghĩa", "TF-IDF tìm tín hiệu từ ngữ; Sentence-BERT nhận ra câu gần nghĩa dù cách viết khác."),
        (step_c, "03", "Tổng hợp và đánh dấu", "Kết hợp điểm theo cấu hình, rồi đánh dấu các câu đạt ngưỡng."),
    ]
    icons = ("✧", "↔", "✓")
    for (column, number, title, description), icon in zip(steps, icons):
        with column:
            st.markdown(f"<div class='home-step'><div class='home-step-head'><span class='home-step-icon'>{icon}</span><span>{number} · {html.escape(title)}</span></div><p>{html.escape(description)}</p></div>", unsafe_allow_html=True)
    with arrow_a:
        st.markdown("<div class='home-flow-arrow'>→</div>", unsafe_allow_html=True)
    with arrow_b:
        st.markdown("<div class='home-flow-arrow'>→</div>", unsafe_allow_html=True)

    st.markdown(
        f"<div class='formula-strip'><span class='formula-label'>CÔNG THỨC KẾT HỢP</span><span class='formula-value'>α × TF-IDF + (1 − α) × max(0, SBERT cosine)</span>"
        f"<div class='formula-models'><div class='home-weight-track'><i style='width:{max(0,min(1,alpha))*100:.2f}%'></i><i style='width:{max(0,min(1,1-alpha))*100:.2f}%'></i></div>"
        f"<div class='home-weight-legend'><span>Từ vựng · {format_number(alpha*100,0)}%</span><span>Ngữ nghĩa · {format_number((1-alpha)*100,0)}%</span></div></div></div>",
        unsafe_allow_html=True,
    )

    latest_alpha = format_number(float(latest["alpha"])*100, 0, "%") if latest and latest.get("alpha") is not None else "—"
    latest_threshold = format_number(float(latest["nguong_danh_dau"])*100, 0, "%") if latest and latest.get("nguong_danh_dau") is not None else "—"
    latest_top_k = format_number(latest.get("top_k"), 0) if latest and latest.get("top_k") is not None else "—"
    st.markdown(
        f"<div class='home-info-band'><div class='home-info-item'><div class='home-info-label'>Kho tham chiếu</div><div class='home-info-value'>{format_number(len(resources.get('reference_catalog',[])),0)} văn bản</div></div>"
        f"<div class='home-info-item'><div class='home-info-label'>Mô hình ngữ nghĩa</div><div class='home-info-value'><code>{html.escape(model_name)}</code></div></div>"
        f"<div class='home-info-item'><div class='home-info-label'>Tham số dùng gần nhất · α / ngưỡng / Top-K</div><div class='home-info-value'>{latest_alpha} / {latest_threshold} / {latest_top_k}</div></div></div>",
        unsafe_allow_html=True,
    )

    recent_head, recent_all = st.columns([4, 1])
    with recent_head:
        st.markdown("<div class='home-section-head'><div><div class='home-section-title'>Gần đây</div><div class='home-section-subtitle'>Mở nhanh một trong các lượt kiểm tra gần nhất.</div></div></div>", unsafe_allow_html=True)
    with recent_all:
        if st.button("Xem tất cả", key="home_view_all_history", width="stretch"):
            navigate_to("history")

    if history_error:
        st.caption(f"Chưa tải được lịch sử gần đây: {html.escape(history_error)}")
    elif not recent:
        st.markdown("<div class='home-empty'><strong>Chưa có lần kiểm tra nào</strong><br>Văn bản bạn kiểm tra sẽ xuất hiện ở đây.</div>", unsafe_allow_html=True)
        if st.button("Bắt đầu kiểm tra", key="home_empty_start", type="primary"):
            navigate_to("submit")
    else:
        for record in recent[:6]:
            check_id = int(record["ma_lan_kiem_tra"])
            title = str(record.get("ten_tap_tin_dau_vao") or "Văn bản dán")
            excerpt = " ".join(str(record.get("van_ban_goc_dau_vao") or "").split())
            if len(excerpt) > 110:
                excerpt = excerpt[:107] + "…"
            score = float(record.get("diem_tong_the") or 0)
            level, level_label, color = _level(score)
            row_title, row_score, row_time = st.columns([4, 1.5, 1])
            with row_title:
                if st.button(title, key=f"home_open_{check_id}", help=f"Mở kết quả #{check_id}", width="stretch"):
                    st.session_state["selected_check_id"] = check_id
                    st.session_state.pop("active_check_result", None)
                    navigate_to("results")
                st.markdown(f"<div class='home-recent-excerpt'>{html.escape(excerpt or 'Không có trích đoạn')}</div>", unsafe_allow_html=True)
            with row_score:
                st.markdown(f"<div class='home-recent-score'>{format_number(score,1)}% <span class='home-recent-level'>{level_label}</span></div><div class='home-recent-track'><i style='width:{max(0,min(100,score)):.2f}%;--home-score:{color}'></i></div>", unsafe_allow_html=True)
            with row_time:
                st.markdown(f"<div class='home-recent-time' title='{html.escape(str(record.get('ngay_hoan_thanh') or record.get('ngay_tao') or '—'), quote=True)}'>{html.escape(_relative_time(record.get('ngay_hoan_thanh') or record.get('ngay_tao')))}</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    render_home_page()
