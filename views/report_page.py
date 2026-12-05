"""Báo cáo học thuật có thể đọc trên màn hình và in thành PDF."""

from __future__ import annotations

import html
import re
import textwrap

import streamlit as st

from plagiarism_checker.semantic_matching import MODEL_NAME
from views.results_page import _highlight_shared_words, _load_active_result, _reason_label, _severity, _severity_label
from views.ui_shared import format_number, format_source, get_system_resources, navigate_to, render_sidebar_summary


NOTICE = "Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, không phải kết luận tự động về hành vi đạo văn."


def _overall_level(value: float | None) -> tuple[str, str]:
    if value is None:
        return "low", "Thiếu dữ liệu"
    if value >= 50:
        return "high", "Mức trùng lặp cao"
    if value >= 20:
        return "medium", "Mức trùng lặp trung bình"
    return "low", "Mức trùng lặp thấp"


def _aggregate_sources(references: list[dict], segments: list[dict]) -> list[dict]:
    aggregates: dict[str, dict] = {}
    for rank, ref in enumerate(references, 1):
        source_id = str(ref.get("pair_id") or "—")
        aggregates[source_id] = {
            "rank": int(ref.get("thu_hang") or rank),
            "pair_id": source_id,
            "flagged_count": max(0, int(ref.get("so_doan_dang_chu_y") or 0)),
            "matches": [],
        }
    for segment in segments:
        for match in segment.get("matches", []):
            source_id = str(match.get("pair_id") or "—")
            if source_id in aggregates:
                aggregates[source_id]["matches"].append(match)
    total = sum(row["flagged_count"] for row in aggregates.values())
    rows = []
    for source_id, row in aggregates.items():
        matches = row["matches"]
        row["lexical_avg"] = (sum(float(m.get("lexical_score") or 0) for m in matches) / len(matches)) if matches else None
        row["semantic_avg"] = (sum(float(m.get("semantic_score") or 0) for m in matches) / len(matches)) if matches else None
        row["combined_avg"] = (sum(float(m.get("similarity_score") or 0) for m in matches) / len(matches)) if matches else None
        row["contribution"] = row["flagged_count"] / total if total else 0.0
        rows.append(row)
    return sorted(rows, key=lambda row: (-row["flagged_count"], row["rank"]))


def _stacked_source_bar(rows: list[dict]) -> str:
    if not rows:
        return "<div class='report-empty'>Chưa có dữ liệu nguồn trùng khớp.</div>"
    parts = ["<div class='report-stack'>"]
    for i, row in enumerate(rows):
        width = row["contribution"] * 100
        if width <= 0:
            continue
        parts.append(f"<span class='stack-segment pattern-{i % 8}' style='width:{width:.3f}%' title='Nguồn {i+1}: {format_number(width, 1, '%')}'>{i+1 if width > 7 else ''}</span>")
    parts.append("</div>")
    return "".join(parts)


def _dot(number: int) -> str:
    return f"<span class='report-source-dot'>{number}</span>"


def _scatter_report(segments: list[dict], threshold: float, alpha: float, label_paraphrase: bool) -> str:
    width, height = 690, 335
    left, top, plot_w, plot_h = 66, 22, 570, 258
    bottom = top + plot_h

    def point(x: float, y: float) -> tuple[float, float]:
        return left + max(0.0, min(1.0, x)) * plot_w, bottom - max(0.0, min(1.0, y)) * plot_h

    grid = []
    for tick in (0, .25, .5, .75, 1):
        x, y = point(tick, tick)
        grid.append(f"<line x1='{x:.1f}' y1='{top}' x2='{x:.1f}' y2='{bottom}' stroke='#D7DCE5'/><line x1='{left}' y1='{y:.1f}' x2='{left+plot_w}' y2='{y:.1f}' stroke='#D7DCE5'/><text x='{x:.1f}' y='{bottom+20}' text-anchor='middle'>{format_number(tick,2)}</text>")
    zone = f"<polygon points='{left},{top} {left+plot_w*.56:.1f},{top} {left+plot_w*.56:.1f},{top+plot_h*.25:.1f} {left},{top+plot_h*.25:.1f}' fill='#DCEFEB' stroke='#6D8A84' stroke-dasharray='5 4'/>"
    crossings = []
    if alpha <= 0:
        crossings = [point(0, threshold), point(1, threshold)] if 0 <= threshold <= 1 else []
    else:
        y0 = threshold / (1 - alpha) if alpha < 1 else 2
        x1 = threshold / alpha
        if 0 <= y0 <= 1:
            crossings.append(point(0, y0))
        if 0 <= x1 <= 1:
            crossings.append(point(x1, 0))
        if len(crossings) < 2:
            y1 = (threshold - alpha) / (1 - alpha) if alpha < 1 else -1
            x0 = (threshold - (1 - alpha)) / alpha
            if 0 <= y1 <= 1:
                crossings.append(point(1, y1))
            if 0 <= x0 <= 1:
                crossings.append(point(x0, 1))
    threshold_svg = ""
    if len(crossings) >= 2:
        threshold_svg = f"<line x1='{crossings[0][0]:.1f}' y1='{crossings[0][1]:.1f}' x2='{crossings[1][0]:.1f}' y2='{crossings[1][1]:.1f}' stroke='#202020' stroke-width='2' stroke-dasharray='7 5'/><text x='{left+plot_w-2}' y='{top+14}' text-anchor='end'>Ngưỡng kết hợp</text>"
    diagonal_a, diagonal_b = point(0, 0), point(1, 1)
    circles = []
    for segment in segments:
        lexical = float(segment.get("diem_tu_vung_tot_nhat") or 0)
        semantic = float(segment.get("diem_ngu_nghia_sau_cat_tot_nhat") or 0)
        combined = float(segment.get("diem_tong_hop_tot_nhat") or 0)
        level = _severity(combined, threshold)
        color = {"high": "#454545", "medium": "#858585", "low": "#C4C4C4"}[level]
        x, y = point(lexical, semantic)
        sentence = int(segment.get("thu_tu_doan", 0)) + 1
        title = html.escape(f"Câu {sentence} · Từ vựng {format_number(lexical*100,2,'%')} · Ngữ nghĩa {format_number(semantic*100,2,'%')} · Kết hợp {format_number(combined*100,2,'%')}")
        circles.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5.5' fill='{color}' stroke='#111' stroke-width='.8'><title>{title}</title></circle>")
    label = f"<text x='{left+8}' y='{top+20}' fill='#111' font-weight='700'>Diễn đạt lại</text>" if label_paraphrase else ""
    return (
        f"<svg viewBox='0 0 {width} {height}' class='report-scatter' role='img' aria-label='Biểu đồ điểm từ vựng và ngữ nghĩa'>"
        f"{zone}{''.join(grid)}<line x1='{diagonal_a[0]}' y1='{diagonal_a[1]}' x2='{diagonal_b[0]}' y2='{diagonal_b[1]}' stroke='#555' stroke-dasharray='3 4'/>"
        f"{threshold_svg}{''.join(circles)}{label}<text x='{left+plot_w/2}' y='{height-5}' text-anchor='middle'>Từ vựng (TF-IDF)</text>"
        f"<text transform='translate(16 {top+plot_h/2}) rotate(-90)' text-anchor='middle'>Ngữ nghĩa (SBERT)</text></svg>"
    )


def _paragraph_number(text: str, start: int) -> int:
    return max(1, len(re.findall(r"\n\s*\n", text[:max(0, start)])) + 1)


def _render_report(result: dict, reference_count: int) -> tuple[str, list[dict]]:
    summary, config = result["summary"], result["config"]
    segments = result.get("input_segments", [])
    references = result.get("top_references", [])
    sources = _aggregate_sources(references, segments)
    text = summary.get("van_ban_chuan_hoa_dau_vao") or ""
    document_name = summary.get("ten_tap_tin_dau_vao") or ("Văn bản dán" if summary.get("loai_nguon_dau_vao") == "paste" else "Tài liệu đã tải lên")
    timestamp = summary.get("ngay_hoan_thanh") or summary.get("ngay_tao") or "—"
    source_name = format_source(summary.get("loai_nguon_dau_vao"), summary.get("ten_tap_tin_dau_vao"))
    model_name = config.get("ten_mo_hinh_ngu_nghia") or MODEL_NAME
    model_name = str(model_name).split("/")[-1]
    threshold = float(config.get("nguong_danh_dau", .5) or .5)
    alpha = float(config.get("alpha", .5) if config.get("alpha") is not None else .5)
    total = summary.get("diem_tong_the")
    level, level_text = _overall_level(total)
    explanation = f"{summary.get('tong_do_dai_danh_dau', '—')}/{summary.get('tong_do_dai_dau_vao', '—')} đơn vị nằm trong các câu vượt ngưỡng {format_number(threshold*100,0)}%."
    flagged = [segment for segment in segments if int(segment.get("dang_chu_y", 0)) == 1]
    avg, maximum = summary.get("diem_trung_binh_ket_hop"), summary.get("diem_ket_hop_cao_nhat")

    source_table_rows = []
    for i, source in enumerate(sources, 1):
        source_table_rows.append(
            f"<tr><td class='num-cell'>{source['rank']}</td><td>{_dot(i)}<span class='mono'>{html.escape(source['pair_id'])}</span></td>"
            f"<td class='num-cell'>{format_number(source['contribution']*100,1,'%')}</td><td class='num-cell'>{source['flagged_count']}</td>"
            f"<td class='num-cell'>{format_number(source['lexical_avg']*100,2,'%') if source['lexical_avg'] is not None else '—'}</td>"
            f"<td class='num-cell'>{format_number(source['semantic_avg']*100,2,'%') if source['semantic_avg'] is not None else '—'}</td>"
            f"<td class='num-cell'>{format_number(source['combined_avg']*100,2,'%') if source['combined_avg'] is not None else '—'}</td></tr>"
        )

    source_groups: dict[str, list[tuple[dict, dict | None]]] = {source["pair_id"]: [] for source in sources}
    for segment in flagged:
        matches = segment.get("matches", [])
        best_match = matches[0] if matches else None
        source_id = str(best_match.get("pair_id") or "—") if best_match else "—"
        source_groups.setdefault(source_id, []).append((segment, best_match))
    details = []
    for source_number, source in enumerate(sources, 1):
        items = []
        for segment, match in source_groups.get(source["pair_id"], []):
            order = int(segment.get("thu_tu_doan", 0))
            start = int(segment.get("vi_tri_bat_dau", 0) or 0)
            paragraph = _paragraph_number(text, start)
            score = float(segment.get("diem_tong_hop_tot_nhat") or 0)
            severity = _severity(score, threshold)
            label = _severity_label(severity)
            input_sentence = str(segment.get("noi_dung_goc") or segment.get("noi_dung_chuan_hoa") or "")
            source_sentence = str(match.get("reference_text") or "") if match else ""
            lexical = float((match or {}).get("lexical_score", segment.get("diem_tu_vung_tot_nhat", 0)) or 0)
            semantic = float((match or {}).get("semantic_score", segment.get("diem_ngu_nghia_sau_cat_tot_nhat", 0)) or 0)
            combined = float((match or {}).get("similarity_score", segment.get("diem_tong_hop_tot_nhat", 0)) or 0)
            dot = _dot(source_number)
            items.append(
                f"<article class='detail-item'><div class='detail-heading'><strong>Đoạn {paragraph}, câu {order+1}</strong>"
                f"<span class='severity severity-{severity}'>{label}</span></div>"
                f"<div class='detail-scores'><span>Từ vựng <b>{format_number(lexical*100,2,'%')}</b></span><span>Ngữ nghĩa <b>{format_number(semantic*100,2,'%')}</b></span><span>Kết hợp <b>{format_number(combined*100,2,'%')}</b></span></div>"
                f"<div class='report-text'><b>Đoạn của bạn</b><p>{_highlight_shared_words(input_sentence, source_sentence)}</p></div>"
                f"<div class='report-text source-text'><b>{dot} Đoạn nguồn · {html.escape(source['pair_id'])}</b><p>{_highlight_shared_words(source_sentence, input_sentence) if source_sentence else '—'}</p></div>"
                f"<div class='reason-label'>Lý do: {html.escape(_reason_label(segment, threshold))}</div></article>"
            )
        details.append(f"<section class='source-detail'><h3>{_dot(source_number)} Nguồn {source_number} · {html.escape(source['pair_id'])}</h3>{''.join(items) if items else '<p class=report-empty>Không có câu nghi ngờ được gán cho nguồn này.</p>'}</section>")
    if not flagged:
        details_html = "<p class='report-empty'>Không có câu nào vượt ngưỡng đánh dấu trong lượt kiểm tra này.</p>"
    else:
        details_html = "".join(details) or "<p class='report-empty'>Chưa có đoạn nguồn để đối chiếu.</p>"

    table_segment_rows = []
    for segment in segments:
        match = (segment.get("matches") or [None])[0]
        table_segment_rows.append(
            f"<tr><td>{int(segment.get('thu_tu_doan',0))+1}</td><td>{html.escape(str(segment.get('noi_dung_goc') or '—'))}</td>"
            f"<td class='num-cell'>{format_number(float(segment.get('diem_tu_vung_tot_nhat') or 0)*100,2,'%')}</td>"
            f"<td class='num-cell'>{format_number(float(segment.get('diem_ngu_nghia_sau_cat_tot_nhat') or 0)*100,2,'%')}</td>"
            f"<td class='num-cell'>{format_number(float(segment.get('diem_tong_hop_tot_nhat') or 0)*100,2,'%')}</td>"
            f"<td>{html.escape(str(match.get('pair_id') if match else '—'))}</td></tr>"
        )

    report_html = f"""
    <article class="report-sheet">
      <header class="report-cover">
        <div class="product-name">HỆ THỐNG ĐÁNH GIÁ MỨC ĐỘ TRÙNG LẶP VĂN BẢN TIẾNG VIỆT</div>
        <h1>Báo cáo kiểm tra trùng lặp</h1>
        <h2>{html.escape(str(document_name))}</h2>
        <table class="meta-table"><tbody>
          <tr><th>Mã lần kiểm tra</th><td class="mono">#{html.escape(str(summary.get('ma_lan_kiem_tra') or '—'))}</td><th>Thời gian</th><td>{html.escape(str(timestamp))}</td></tr>
          <tr><th>Nguồn nhập</th><td>{html.escape(source_name)}</td><th>Thời gian xử lý</th><td>{format_number(summary.get('thoi_gian_xu_ly_ms'),0)} ms</td></tr>
          <tr><th>Cấu hình</th><td colspan="3">α = {format_number(alpha,2)} · Ngưỡng = {format_number(threshold*100,0)}% · Top-K = {config.get('top_k','—')}</td></tr>
          <tr><th>Kho tham chiếu</th><td>{format_number(reference_count,0)} văn bản</td><th>Mô hình ngữ nghĩa</th><td class="mono">{html.escape(model_name)}</td></tr>
        </tbody></table>
      </header>
      <section class="report-section" id="report-overview"><h2>2. Tổng quan</h2>
        <div class="overview-score"><div class="score-number">{format_number(total,2,'%')}</div><div><strong>{level_text}</strong><p>{html.escape(explanation)}</p></div></div>
        <div class="stat-grid">
          <div><b>{format_number(avg,2,'%')}</b><strong>Điểm kết hợp trung bình</strong><p>Trung bình gia quyền theo độ dài câu trên toàn văn bản.</p></div>
          <div><b>{format_number(maximum,2,'%')}</b><strong>Điểm kết hợp cao nhất</strong><p>Giá trị lớn nhất trong các điểm kết hợp theo câu.</p></div>
          <div><b>{summary.get('so_cau_dang_chu_y','—')} / {summary.get('so_cau_dau_vao','—')}</b><strong>Câu nghi ngờ</strong><p>Số câu có điểm kết hợp đạt ngưỡng đánh dấu trên tổng số câu.</p></div>
        </div>
      </section>
      <section class="report-section" id="report-sources"><h2>3. Phân bổ nguồn trùng khớp</h2>
        <p class="section-intro">Tỷ trọng được phân bổ theo số câu nghi ngờ gắn với từng nguồn trong danh sách kết quả.</p>
        {_stacked_source_bar(sources)}
        <div class="stack-legend">{''.join(f"<span>{_dot(i)} {html.escape(row['pair_id'])}</span>" for i,row in enumerate(sources,1))}</div>
        <div class="table-wrap"><table class="report-table"><thead><tr><th>Hạng</th><th>Nguồn</th><th>Đóng góp</th><th>Số câu khớp</th><th>TB từ vựng</th><th>TB ngữ nghĩa</th><th>TB kết hợp</th></tr></thead><tbody>{''.join(source_table_rows) if source_table_rows else '<tr><td colspan=7 class=report-empty>—</td></tr>'}</tbody></table></div>
      </section>
      <section class="report-section" id="report-details"><h2>4. Chi tiết các đoạn nghi ngờ</h2>{details_html}</section>
      <section class="report-section" id="report-analysis"><h2>5. Phân tích điểm</h2>
        {_scatter_report(segments, threshold, alpha, len(flagged) >= 6)}
        <p class="chart-note">Mỗi điểm tương ứng một câu; trục ngang là điểm từ vựng, trục dọc là điểm ngữ nghĩa. Đường chéo biểu thị hai điểm bằng nhau; đường nét đứt biểu thị ngưỡng kết hợp. Vùng gạch chéo phía trên-trái nhấn mạnh các câu có tín hiệu ngữ nghĩa cao hơn từ vựng.</p>
        <div class="legend-line"><span>● Cao</span><span>◉ Trung bình</span><span>○ Thấp</span></div>
        <div class="table-toggle"><span class="table-label">Dữ liệu theo câu</span></div>
        <table class="report-table analysis-table"><thead><tr><th>Câu</th><th>Nội dung</th><th>Từ vựng</th><th>Ngữ nghĩa</th><th>Kết hợp</th><th>Nguồn gần nhất</th></tr></thead><tbody>{''.join(table_segment_rows) if table_segment_rows else '<tr><td colspan=6 class=report-empty>—</td></tr>'}</tbody></table>
      </section>
      <section class="report-section" id="report-method"><h2>6. Phương pháp</h2>
        <p>Điểm kết hợp theo câu được tính theo công thức <span class="formula">Hybrid = α × TF-IDF + (1 − α) × max(0, Sentence-BERT cosine)</span>. α là trọng số từ vựng; phần trọng số còn lại dành cho độ tương đồng ngữ nghĩa. Câu được đánh dấu khi điểm kết hợp đạt hoặc vượt ngưỡng đã cấu hình.</p>
        <p>Tỷ lệ tổng thể được tính bằng tổng số đơn vị thuộc các câu vượt ngưỡng chia cho tổng số đơn vị trong văn bản. Đơn vị được tính theo bộ tách từ tiếng Việt và có thể bao gồm dấu câu; tỷ lệ này không phải tỷ lệ số câu.</p>
      </section>
      <section class="report-notice" id="report-notice"><h2>7. Lưu ý</h2><p>{NOTICE}</p></section>
      <footer class="report-footer">Báo cáo tạo từ dữ liệu của lần kiểm tra #{html.escape(str(summary.get('ma_lan_kiem_tra') or '—'))}.</footer>
    </article>
    """
    return textwrap.dedent(report_html).strip(), sources


def _inject_report_css() -> None:
    st.markdown(textwrap.dedent("""
    <style>
    .block-container{max-width:1500px!important;padding:0 1.5rem 3rem!important}.report-toc{position:sticky;top:92px;padding:9px 0 0 4px;font-size:11px;line-height:1.9;color:#59647A}.report-toc b{display:block;font-size:12px;color:#27354E;margin-bottom:7px}.report-toc a{display:block;color:#657188;text-decoration:none}.report-toc a:hover{color:#2F5BEA}.report-sheet{box-sizing:border-box;width:min(880px,100%);margin:0 auto;background:#fff;padding:58px 66px;color:#202A3A;font:14px/1.7 Inter,Arial,sans-serif;box-shadow:0 8px 30px rgba(15,23,42,.08);border:1px solid #E6EAF2}.report-cover{border-bottom:1px solid #CBD2DE;padding-bottom:23px}.product-name{font-size:10px;letter-spacing:.11em;color:#485876;font-weight:700}.report-cover h1{font-size:29px!important;line-height:1.2;letter-spacing:-.035em;margin:15px 0 8px;color:#101B30}.report-cover h2{font-size:17px!important;font-weight:500;margin:0 0 22px;color:#38445A}.meta-table,.report-table{width:100%;border-collapse:collapse;font-size:11px}.meta-table th{width:17%;text-align:left;font-weight:600;color:#69748A;padding:6px 8px 6px 0;vertical-align:top}.meta-table td{width:33%;padding:6px 12px 6px 0;color:#243047;vertical-align:top}.mono{font-family:'JetBrains Mono',monospace;font-size:10px}.report-section{padding-top:22px;break-inside:auto}.report-section>h2,.report-notice h2{font-size:16px!important;color:#14213A;margin:0 0 12px;padding-bottom:7px;border-bottom:1px solid #E5E8EE;letter-spacing:-.01em}.section-intro{color:#5F6B80;font-size:11px;margin:0 0 12px}.overview-score{display:flex;align-items:center;gap:17px;background:#F6F8FC;border:1px solid #E2E7EF;border-radius:12px;padding:15px 18px}.score-number{font-size:34px;line-height:1;font-weight:750;letter-spacing:-.04em;color:#172A4A;min-width:140px}.overview-score strong{font-size:13px}.overview-score p{font-size:11px;color:#58647A;margin:3px 0 0}.stat-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:10px}.stat-grid>div{padding:12px;border:1px solid #E5E8EF;border-radius:10px;break-inside:avoid}.stat-grid b{display:block;font-size:19px;font-variant-numeric:tabular-nums;color:#17233B}.stat-grid strong{display:block;font-size:10px;margin-top:4px}.stat-grid p{font-size:10px;line-height:1.55;color:#68748A;margin:4px 0 0}.report-stack{display:flex;width:100%;height:20px;border:1px solid #7C8594;border-radius:3px;overflow:hidden}.stack-segment{display:grid;place-items:center;border-right:1px solid #fff;color:#111;font-size:9px;font-weight:700;background:#D4D9E1}.pattern-1{background:repeating-linear-gradient(45deg,#bbb 0 2px,#eee 2px 5px)}.pattern-2{background:repeating-linear-gradient(90deg,#bbb 0 1px,#eee 1px 5px)}.pattern-3{background:repeating-linear-gradient(135deg,#bbb 0 2px,#eee 2px 5px)}.pattern-4{background:repeating-linear-gradient(0deg,#bbb 0 1px,#eee 1px 5px)}.pattern-5{background:repeating-linear-gradient(45deg,#999 0 1px,#f1f1f1 1px 4px)}.pattern-6{background:repeating-linear-gradient(90deg,#999 0 2px,#f1f1f1 2px 6px)}.pattern-7{background:repeating-linear-gradient(135deg,#999 0 1px,#f1f1f1 1px 4px)}.stack-legend{display:flex;flex-wrap:wrap;gap:5px 13px;margin:9px 0 12px;font-size:10px}.stack-legend>span{display:inline-flex;align-items:center;gap:4px}.report-source-dot{display:inline-grid;vertical-align:middle;place-items:center;width:19px;height:19px;border:1px solid #505866;border-radius:50%;background:#EDF0F4;color:#1E293B;font:600 9px 'JetBrains Mono',monospace;margin-right:5px}.table-wrap{overflow-x:auto}.report-table th,.report-table td{padding:7px 6px;border-bottom:1px solid #E2E5EB;vertical-align:top}.report-table th{background:#F5F6F8;text-align:left;font-size:9px;color:#4F5A6D;font-weight:700}.report-table td{font-size:10px}.report-table .num-cell{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.report-empty{font-size:11px;color:#7B8493;padding:11px 0}.source-detail{margin:15px 0 20px;break-inside:auto}.source-detail>h3{font-size:13px!important;display:flex;align-items:center;margin:0 0 8px;color:#25324A}.detail-item{border:1px solid #E1E5EB;border-radius:10px;padding:12px 14px;margin:8px 0;break-inside:avoid}.detail-heading{display:flex;align-items:center;gap:9px;font-size:11px}.severity{font-size:9px;font-weight:700;padding:2px 7px;border:1px solid #828A96;border-radius:99px}.severity-high{border-bottom:2px solid #333}.severity-medium{border-bottom:2px dashed #333}.detail-scores{display:flex;gap:18px;margin:7px 0;color:#616C7E;font-size:9px}.detail-scores b{color:#18243A;font-family:'JetBrains Mono',monospace;font-size:9px}.report-text{font-size:10px;margin:6px 0}.report-text>b{display:block;font:650 9px Inter,sans-serif;color:#59647A;margin-bottom:3px}.report-text p{margin:0;padding:7px 9px;background:#F8F9FB;border-left:2px solid #AEB6C3;font:13px/1.7 'Source Serif 4',Georgia,serif;white-space:pre-wrap;color:#202A3A}.source-text p{border-left-style:dashed;background:#FAFAFC}.reason-label{font-size:9px;font-weight:650;margin-top:6px;color:#35435A}.shared-word{text-decoration:underline;text-decoration-style:double;text-decoration-thickness:1px;text-underline-offset:2px}.report-scatter{display:block;width:100%;height:auto;max-height:360px}.report-scatter text{font:11px Inter,Arial,sans-serif;fill:#202A3A}.chart-note{font-size:10px;color:#5E697B;line-height:1.6}.legend-line{font-size:10px;display:flex;gap:14px;margin:7px 0}.table-toggle{margin:10px 0 5px}.table-label{font-size:11px;font-weight:650}.analysis-table{display:none}.analysis-table.visible{display:table}.formula{font-family:'JetBrains Mono',monospace;font-size:11px;background:#F1F3F6;padding:2px 5px}.report-section p{font-size:11px;line-height:1.75}.report-notice{margin-top:23px;padding:15px 17px;border:1px solid #BFC5CE;border-left:4px solid #3F4650;background:#FAFAFA;break-inside:avoid}.report-notice h2{font-size:13px!important;border:0;margin-bottom:4px}.report-notice p{font-size:11px;margin:0;font-weight:600}.report-footer{border-top:1px solid #D6DAE1;margin-top:20px;padding-top:9px;font-size:9px;color:#657084}.report-controls{display:flex;justify-content:flex-end;align-items:center;gap:10px;margin:0 auto 10px;max-width:880px}
    @page{size:A4;margin:14mm}@media print{html,body,.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"],[data-testid="stMainBlockContainer"]{background:#fff!important;color:#000!important}.stApp{overflow:visible!important}[data-testid="stSidebar"],[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"],#MainMenu,.report-toc,.report-controls,iframe,[data-testid="stButton"],.stDeployButton{display:none!important}[data-testid="stHorizontalBlock"]:has(.report-sheet){display:block!important}[data-testid="column"]:has(.report-toc){display:none!important}[data-testid="column"]:has(.report-sheet){width:100%!important;max-width:none!important;flex:1 1 100%!important}.block-container{max-width:none!important;padding:0!important;margin:0!important}.report-sheet{width:auto!important;max-width:none!important;margin:0!important;padding:0!important;border:0!important;box-shadow:none!important;color:#000!important;font-size:10pt}.report-section{break-inside:auto}.report-cover,.overview-score,.stat-grid>div,.detail-item,.report-notice{break-inside:avoid}.report-cover h1,.report-cover h2,.report-section h2,.report-section h3,.report-notice h2,.product-name,.overview-score strong,.score-number,.stat-grid b,.stat-grid strong,.report-table,.meta-table,.report-text,.reason-label,.report-footer{color:#000!important}.overview-score,.stat-grid>div,.report-text p,.report-notice{background:#fff!important}.report-source-dot{background:#fff!important;color:#000!important;border:1px solid #000!important}.report-stack{border-color:#000}.stack-segment{color:#000!important;border-color:#000;background-color:#fff!important}.report-table th{background:#eee!important;color:#000!important}.report-table td,.meta-table td,.meta-table th{color:#000!important}.severity{color:#000!important;border-color:#000!important}.severity-high{border-bottom:2px solid #000}.severity-medium{border-bottom:2px dashed #000}.mark-high,.mark-medium{text-decoration-color:#000!important}.analysis-table{display:table!important}.report-scatter{max-height:none;break-inside:avoid}.report-notice{border-color:#444!important;border-left-color:#000!important}.report-footer{border-color:#888!important}}
    </style>
    """), unsafe_allow_html=True)


def render_report_page() -> None:
    _inject_report_css()
    resources = get_system_resources()
    render_sidebar_summary(resources, "results")
    try:
        result = _load_active_result(resources.get("metadata_by_key", {}))
    except Exception as error:
        st.error(f"Không thể tải báo cáo: {error}")
        if st.button("Quay lại kết quả"):
            navigate_to("results")
        return
    if result is None:
        st.info("Chưa có lượt kiểm tra để lập báo cáo.")
        if st.button("Kiểm tra mới", type="primary"):
            navigate_to("submit")
        return

    current_id = result.get("summary", {}).get("ma_lan_kiem_tra")
    if st.session_state.get("_report_for_check") != current_id:
        st.session_state["_report_for_check"] = current_id
        st.session_state["report_table_visible"] = False
    report_html, _ = _render_report(result, len(resources.get("reference_catalog", [])))

    toc, sheet = st.columns([1.05, 5.5], gap="large")
    with toc:
        st.markdown("<nav class='report-toc'><b>Mục lục</b><a href='#report-overview'>2. Tổng quan</a><a href='#report-sources'>3. Phân bổ nguồn</a><a href='#report-details'>4. Đoạn nghi ngờ</a><a href='#report-analysis'>5. Phân tích điểm</a><a href='#report-method'>6. Phương pháp</a><a href='#report-notice'>7. Lưu ý</a></nav>", unsafe_allow_html=True)
    with sheet:
        col_back, col_table, col_print = st.columns([1.25, 1.5, 1.4])
        with col_back:
            if st.button("← Kết quả", key="report_back_to_result", width="stretch"):
                navigate_to("results")
        with col_table:
            if st.button("Xem dạng bảng" if not st.session_state.get("report_table_visible") else "Ẩn dạng bảng", key="report_toggle_table", width="stretch"):
                st.session_state["report_table_visible"] = not st.session_state.get("report_table_visible", False)
        with col_print:
            st.components.v1.html("""<style>body{margin:0;background:transparent;font-family:Inter,Arial,sans-serif}.print-btn{width:100%;height:40px;border:0;border-radius:9px;background:linear-gradient(110deg,#2F5BEA,#6C5CE7);color:white;font-weight:650;font-size:13px;cursor:pointer}.print-btn:hover{filter:brightness(1.05)}</style><button class="print-btn" onclick="try{window.parent.print()}catch(e){window.print()}">In / Lưu PDF</button>""", height=44)
        if st.session_state.get("report_table_visible"):
            report_html = report_html.replace("class=\"report-table analysis-table\"", "class=\"report-table analysis-table visible\"")
        st.markdown(report_html, unsafe_allow_html=True)


if __name__ == "__main__":
    render_report_page()
