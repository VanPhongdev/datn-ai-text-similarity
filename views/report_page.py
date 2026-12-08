"""Trang 5: Báo cáo — Trình bày và xuất báo cáo chuẩn hóa cho lượt kiểm tra."""

import html

import pandas as pd
import streamlit as st

from plagiarism_checker.history_service import (
    get_personal_check_detail,
    get_latest_personal_check_id,
    list_personal_check_history,
)
from views.ui_shared import (
    STATUS_LABELS,
    classify_overall_level,
    format_category,
    format_source,
    get_system_resources,
    navigate_to,
    render_page_header,
    render_sidebar_summary,
)
from views.auth_ui import require_standard_user_account


def _build_markdown_report(result: dict) -> str:
    summary = result["summary"]
    config = result["config"]
    segments = result["input_segments"]
    top_refs = result["top_references"]

    overall_pct = float(summary["diem_tong_the"])
    _, level_label, _ = classify_overall_level(overall_pct)
    flagged_segments = [s for s in segments if s.get("dang_chu_y") == 1]

    lines = [
        f"# BÁO CÁO KIỂM TRA TRÙNG LẶP VĂN BẢN (#{summary['ma_lan_kiem_tra']})",
        "",
        "## 1. Thông tin chung",
        f"- **Mã lần kiểm tra:** `#{summary['ma_lan_kiem_tra']}`",
        f"- **Thời gian hoàn thành:** {summary.get('ngay_hoan_thanh') or summary.get('ngay_tao')}",
        f"- **Nguồn đầu vào:** {format_source(summary.get('loai_nguon_dau_vao'), summary.get('ten_tap_tin_dau_vao'))}",
        f"- **Trạng thái:** {STATUS_LABELS.get(summary.get('trang_thai', ''), summary.get('trang_thai', ''))}",
        f"- **Cấu hình trọng số:** {config['alpha']:.0%} TF-IDF + {1.0 - config['alpha']:.0%} Sentence-BERT",
        f"- **Ngưỡng đánh dấu câu:** {config['nguong_danh_dau']:.0%}",
        "",
        "## 2. Kết quả tổng thể",
        f"- **Tỷ lệ trùng lặp tổng thể:** {overall_pct:.2f}% ({level_label})",
        f"- **Điểm Hybrid trung bình theo độ dài:** {summary['diem_trung_binh_ket_hop']:.2f}%",
        f"- **Điểm Hybrid cao nhất:** {summary['diem_ket_hop_cao_nhat']:.2f}%",
        f"- **Số câu vượt ngưỡng / tổng số câu:** {summary['so_cau_dang_chu_y']} / {summary['so_cau_dau_vao']}",
        "",
        "## 3. Các câu vượt ngưỡng đánh dấu",
    ]

    if not flagged_segments:
        lines.append("Không có câu nào vượt ngưỡng đánh dấu.")
    else:
        for seg in flagged_segments:
            sent_no = int(seg["thu_tu_doan"]) + 1
            best_ref = seg["matches"][0]["pair_id"] if seg.get("matches") else "N/A"
            lines.append(
                f"- **Câu #{sent_no}** (Hybrid: {seg['similarity_percentage']:.2f}%, "
                f"TF-IDF: {seg['diem_tu_vung_tot_nhat'] * 100:.2f}%, "
                f"SBERT: {seg['diem_ngu_nghia_sau_cat_tot_nhat'] * 100:.2f}%, "
                f"Nguồn khớp nhất: {best_ref}): {seg['noi_dung_goc']}"
            )

    lines.extend(["", "## 4. Tài liệu tham chiếu khớp nhất"])
    if not top_refs:
        lines.append("Không có tài liệu tham chiếu xếp hạng.")
    else:
        for ref in top_refs:
            lines.append(
                f"- **#{ref['thu_hang']} · {ref['pair_id']}** "
                f"({format_category(ref.get('category'))}) — "
                f"Hybrid cao nhất: {ref['similarity_percentage']:.2f}%, "
                f"Số câu vượt ngưỡng: {ref['so_doan_dang_chu_y']}"
            )

    lines.extend([
        "",
        "---",
        "*Lưu ý học thuật: Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, không phải kết luận tự động về hành vi đạo văn.*",
    ])
    return "\n".join(lines)


def _build_html_report(result: dict) -> str:
    summary = result["summary"]
    config = result["config"]
    segments = result["input_segments"]
    top_refs = result["top_references"]
    overall_pct = float(summary["diem_tong_the"])
    _, level_label, level_color = classify_overall_level(overall_pct)

    flagged_rows = []
    for seg in segments:
        if seg.get("dang_chu_y") != 1:
            continue
        sent_no = int(seg["thu_tu_doan"]) + 1
        best_ref = seg["matches"][0]["pair_id"] if seg.get("matches") else "N/A"
        flagged_rows.append(
            f"<tr><td>#{sent_no}</td>"
            f"<td>{html.escape(seg['noi_dung_goc'])}</td>"
            f"<td>{seg['similarity_percentage']:.2f}%</td>"
            f"<td>{html.escape(str(best_ref))}</td></tr>"
        )
    flagged_html = (
        "".join(flagged_rows)
        if flagged_rows
        else "<tr><td colspan='4'>Không có câu nào vượt ngưỡng đánh dấu.</td></tr>"
    )

    ref_rows = []
    for ref in top_refs:
        ref_rows.append(
            f"<tr><td>#{ref['thu_hang']}</td>"
            f"<td>{html.escape(str(ref['pair_id']))}</td>"
            f"<td>{html.escape(format_category(ref.get('category')))}</td>"
            f"<td>{ref['so_doan_dang_chu_y']}</td>"
            f"<td>{ref['similarity_percentage']:.2f}%</td></tr>"
        )
    refs_html = (
        "".join(ref_rows)
        if ref_rows
        else "<tr><td colspan='5'>Chưa có tài liệu tham chiếu xếp hạng.</td></tr>"
    )

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<title>Báo cáo kiểm tra #{summary['ma_lan_kiem_tra']}</title>
<style>
  body {{ font-family: "Inter", "Segoe UI", Arial, sans-serif; background: #F8FAFC; color: #0F172A; margin: 2rem auto; max-width: 920px; line-height: 1.6; }}
  .card {{ background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px; padding: 1.5rem; margin-bottom: 1.25rem; }}
  h1, h2 {{ font-family: "Source Serif 4", Georgia, "Times New Roman", serif; color: #0F172A; }}
  h1 {{ border-top: 4px solid #1E3A8A; padding-top: 0.75rem; margin-top: 0; }}
  .score {{ font-size: 2rem; font-weight: 700; color: {level_color}; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 0.75rem; font-size: 0.92rem; }}
  th, td {{ border: 1px solid #E2E8F0; padding: 0.55rem 0.7rem; text-align: left; vertical-align: top; }}
  th {{ background: #F8FAFC; color: #475569; font-weight: 600; }}
  .note {{ font-size: 0.85rem; color: #475569; }}
</style>
</head>
<body>
  <div class="card">
    <div style="color:#1E3A8A; font-size:0.78rem; font-weight:700; text-transform:uppercase; letter-spacing:0.06em;">
      Báo cáo đối chiếu trùng lặp văn bản
    </div>
    <h1>Lần kiểm tra #{summary['ma_lan_kiem_tra']}</h1>
    <p><strong>Thời gian:</strong> {html.escape(str(summary.get('ngay_hoan_thanh') or summary.get('ngay_tao')))}<br/>
       <strong>Nguồn:</strong> {html.escape(format_source(summary.get('loai_nguon_dau_vao'), summary.get('ten_tap_tin_dau_vao')))}<br/>
       <strong>Cấu hình:</strong> {config['alpha']:.0%} TF-IDF + {1.0 - config['alpha']:.0%} Sentence-BERT · Ngưỡng {config['nguong_danh_dau']:.0%}</p>
    <div class="score">{overall_pct:.2f}%</div>
    <div><strong>{html.escape(level_label)}</strong> · Số câu vượt ngưỡng: {summary['so_cau_dang_chu_y']} / {summary['so_cau_dau_vao']}</div>
  </div>
  <div class="card">
    <h2>Các câu vượt ngưỡng đánh dấu</h2>
    <table>
      <thead><tr><th>Câu</th><th>Nội dung</th><th>Hybrid</th><th>Nguồn khớp nhất</th></tr></thead>
      <tbody>{flagged_html}</tbody>
    </table>
  </div>
  <div class="card">
    <h2>Tài liệu tham chiếu khớp nhất</h2>
    <table>
      <thead><tr><th>Hạng</th><th>Mã tài liệu</th><th>Phân loại</th><th>Số câu vượt ngưỡng</th><th>Hybrid cao nhất</th></tr></thead>
      <tbody>{refs_html}</tbody>
    </table>
  </div>
  <p class="note">Điểm tương đồng chỉ mang tính hỗ trợ rà soát học thuật thử nghiệm, không phải kết luận tự động về hành vi đạo văn.</p>
</body>
</html>"""


def render_report_page() -> None:
    user = require_standard_user_account()
    resources = get_system_resources()
    render_sidebar_summary(resources, active_key="report")

    render_page_header(
        "Báo cáo đối chiếu văn bản",
        "Tổng hợp định dạng chuẩn học thuật cho lượt kiểm tra đang chọn và hỗ trợ tải xuống "
        "báo cáo Markdown, HTML (in PDF) hoặc dữ liệu bảng CSV.",
        eyebrow="Báo cáo · Export & Academic Summary",
    )

    try:
        records = list_personal_check_history(user_id=user["ma_nguoi_dung"], status="all")
    except Exception as error:
        st.error(f"Không thể tải danh sách lịch sử kiểm tra: {error}")
        return

    if not records:
        st.info("Chưa có lượt kiểm tra nào được lưu để tạo báo cáo.")
        if st.button("Thực hiện kiểm tra mới", type="primary"):
            navigate_to("submit")
        return

    record_ids = [r["ma_lan_kiem_tra"] for r in records]
    selected_id = st.session_state.get("selected_check_id")
    if selected_id not in record_ids:
        selected_id = get_latest_personal_check_id(user_id=user["ma_nguoi_dung"])
        if selected_id not in record_ids:
            selected_id = record_ids[0]
        st.session_state["selected_check_id"] = selected_id

    labels_by_id = {
        r["ma_lan_kiem_tra"]: (
            f"#{r['ma_lan_kiem_tra']} · {r['ngay_hoan_thanh'] or r['ngay_tao']} · "
            f"{r['diem_tong_the']:.2f}% · "
            f"{format_source(r['loai_nguon_dau_vao'], r['ten_tap_tin_dau_vao'])}"
        )
        for r in records
    }

    chosen_id = st.selectbox(
        "Chọn lượt kiểm tra để xuất báo cáo",
        options=record_ids,
        index=record_ids.index(selected_id),
        format_func=lambda cid: labels_by_id[cid],
        key="report_selected_check_selector",
    )

    if chosen_id != st.session_state.get("selected_check_id"):
        st.session_state["selected_check_id"] = chosen_id
        st.session_state.pop("active_check_result", None)

    detail = get_personal_check_detail(
        chosen_id,
        user_id=user["ma_nguoi_dung"],
        metadata_by_key=resources.get("metadata_by_key", {}),
    )
    if detail is None:
        st.warning("Không tìm thấy dữ liệu chi tiết cho lượt kiểm tra đã chọn.")
        return

    st.session_state["active_check_result"] = detail
    summary = detail["summary"]
    config = detail["config"]
    segments = detail["input_segments"]
    top_refs = detail["top_references"]

    overall_pct = float(summary["diem_tong_the"])
    level_class, level_label, _ = classify_overall_level(overall_pct)

    st.markdown(
        f"""
        <div class="overall-banner {level_class}">
            <div style="font-size:0.85rem; color:#475569; font-weight:600;">Tóm tắt báo cáo #{summary['ma_lan_kiem_tra']}</div>
            <div style="font-size:1.45rem; font-weight:700; color:#0F172A; margin:0.15rem 0;">
                {overall_pct:.2f}% — {level_label}
            </div>
            <div style="font-size:0.88rem; color:#475569;">
                Nguồn: {html.escape(format_source(summary.get('loai_nguon_dau_vao'), summary.get('ten_tap_tin_dau_vao')))} ·
                Cấu hình: {config['alpha']:.0%} TF-IDF / {1.0 - config['alpha']:.0%} SBERT ·
                Ngưỡng câu: {config['nguong_danh_dau']:.0%}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Tải xuống báo cáo
    md_report = _build_markdown_report(detail)
    html_report = _build_html_report(detail)
    segments_df = pd.DataFrame([
        {
            "Câu": int(seg["thu_tu_doan"]) + 1,
            "Nội dung": seg["noi_dung_goc"],
            "TF-IDF (%)": round(seg["diem_tu_vung_tot_nhat"] * 100, 2),
            "SBERT (%)": round(seg["diem_ngu_nghia_sau_cat_tot_nhat"] * 100, 2),
            "Hybrid (%)": seg["similarity_percentage"],
            "Vượt ngưỡng": "Có" if seg["dang_chu_y"] == 1 else "Không",
            "Nguồn khớp nhất": (
                seg["matches"][0]["pair_id"] if seg.get("matches") else "N/A"
            ),
        }
        for seg in segments
    ])

    dl1, dl2, dl3, dl4 = st.columns(4)
    with dl1:
        st.download_button(
            "Tải báo cáo Markdown (.md)",
            data=md_report.encode("utf-8"),
            file_name=f"bao_cao_kiem_tra_{chosen_id}.md",
            mime="text/markdown",
            width="stretch",
        )
    with dl2:
        st.download_button(
            "Tải báo cáo HTML (.html)",
            data=html_report.encode("utf-8"),
            file_name=f"bao_cao_kiem_tra_{chosen_id}.html",
            mime="text/html",
            width="stretch",
        )
    with dl3:
        st.download_button(
            "Tải bảng câu CSV (.csv)",
            data=segments_df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"chi_tiet_cau_{chosen_id}.csv",
            mime="text/csv",
            width="stretch",
        )
    with dl4:
        if st.button("Mở trang Kết quả", width="stretch"):
            navigate_to("results")

    st.divider()

    st.subheader("1. Bảng phân tích chi tiết theo câu")
    st.dataframe(segments_df, width="stretch", hide_index=True)

    st.subheader("2. Bảng tổng hợp tài liệu tham chiếu khớp nhất")
    if top_refs:
        refs_df = pd.DataFrame([
            {
                "Hạng": ref["thu_hang"],
                "Mã tài liệu": ref["pair_id"],
                "Phân loại": format_category(ref.get("category")),
                "Số câu vượt ngưỡng": ref["so_doan_dang_chu_y"],
                "TF-IDF cao nhất (%)": round(ref["diem_tu_vung_cao_nhat"] * 100, 2),
                "SBERT cao nhất (%)": round(ref["diem_ngu_nghia_cao_nhat"] * 100, 2),
                "Hybrid cao nhất (%)": ref["similarity_percentage"],
            }
            for ref in top_refs
        ])
        st.dataframe(refs_df, width="stretch", hide_index=True)
    else:
        st.info("Không có tài liệu tham chiếu nào được xếp hạng trong lượt kiểm tra này.")

    with st.expander("Xem trước nội dung báo cáo Markdown"):
        st.code(md_report, language="markdown")


if __name__ == "__main__":
    render_report_page()
