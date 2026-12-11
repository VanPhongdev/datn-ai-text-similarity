"""Existing report formats shared by HTTP downloads."""

import csv
import html
from io import StringIO
from pathlib import Path
from typing import Literal

import pandas as pd


def load_evaluation_table(path: Path) -> pd.DataFrame | None:
    """The evaluation page treats missing or unreadable CSVs as unavailable."""
    try:
        return pd.read_csv(path)
    except (OSError, UnicodeError, ValueError):
        return None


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

SOURCE_LABELS = {
    "paste": "Dán văn bản",
    "upload": "Tải tệp lên",
}

STATUS_LABELS = {
    "success": "Hoàn thành",
    "pending": "Đang xử lý",
    "failed": "Thất bại",
}

def format_source(source_type: str | None, file_name: str | None = None) -> str:
    label = SOURCE_LABELS.get(source_type or "", source_type or "Không rõ")
    if source_type == "upload" and file_name:
        return f"{label}: {file_name}"
    return label


def overall_level(score_pct: float) -> Literal["low", "medium", "high"]:
    if score_pct >= 50.0:
        return "high"
    if score_pct >= 20.0:
        return "medium"
    return "low"


def classify_overall_level(score_pct: float) -> tuple[str, str, str]:
    level = overall_level(score_pct)
    labels = {
        "high": "Mức độ trùng lặp cao — Đáng chú ý",
        "medium": "Mức độ trùng lặp trung bình — Cần rà soát",
        "low": "Mức độ trùng lặp thấp",
    }
    return f"level-{level}", labels[level], PALETTE[level]


def _build_markdown_report(result: dict) -> str:
    summary = result["summary"]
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
        "",
        "## 2. Kết quả tổng thể",
        f"- **Tỷ lệ trùng lặp tổng thể:** {overall_pct:.2f}% ({level_label})",
        f"- **Số câu cần đối chiếu / tổng số câu:** {summary['so_cau_dang_chu_y']} / {summary['so_cau_dau_vao']}",
        "",
        "## 3. Các câu cần đối chiếu",
    ]

    if not flagged_segments:
        lines.append("Không có câu nào cần đối chiếu.")
    else:
        for seg in flagged_segments:
            sent_no = int(seg["thu_tu_doan"]) + 1
            best_ref = seg["matches"][0]["pair_id"] if seg.get("matches") else "N/A"
            lines.append(
                f"- **Câu #{sent_no}** (Điểm tương đồng: {seg['similarity_percentage']:.2f}%, "
                f"Nguồn khớp nhất: {best_ref}): {seg['noi_dung_goc']}"
            )

    lines.extend(["", "## 4. Tài liệu tham chiếu khớp nhất"])
    if not top_refs:
        lines.append("Không có tài liệu tham chiếu xếp hạng.")
    else:
        for ref in top_refs:
            lines.append(
                f"- **#{ref['thu_hang']} · {ref['pair_id']}** "
                f"Điểm tương đồng cao nhất: {ref['similarity_percentage']:.2f}%, "
                f"Số câu cần đối chiếu: {ref['so_doan_dang_chu_y']}"
            )

    lines.extend([
        "",
        "---",
        "*Lưu ý học thuật: Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, không phải kết luận tự động về hành vi đạo văn.*",
    ])
    return "\n".join(lines)


def _build_html_report(result: dict) -> str:
    summary = result["summary"]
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
        else "<tr><td colspan='4'>Không có câu nào cần đối chiếu.</td></tr>"
    )

    ref_rows = []
    for ref in top_refs:
        ref_rows.append(
            f"<tr><td>#{ref['thu_hang']}</td>"
            f"<td>{html.escape(str(ref['pair_id']))}</td>"
            f"<td>{ref['so_doan_dang_chu_y']}</td>"
            f"<td>{ref['similarity_percentage']:.2f}%</td></tr>"
        )
    refs_html = (
        "".join(ref_rows)
        if ref_rows
        else "<tr><td colspan='4'>Chưa có tài liệu tham chiếu xếp hạng.</td></tr>"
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
       <strong>Nguồn:</strong> {html.escape(format_source(summary.get('loai_nguon_dau_vao'), summary.get('ten_tap_tin_dau_vao')))}</p>
    <div class="score">{overall_pct:.2f}%</div>
    <div><strong>{html.escape(level_label)}</strong> · Số câu cần đối chiếu: {summary['so_cau_dang_chu_y']} / {summary['so_cau_dau_vao']}</div>
  </div>
  <div class="card">
    <h2>Các câu cần đối chiếu</h2>
    <table>
      <thead><tr><th>Câu</th><th>Nội dung</th><th>Điểm tương đồng</th><th>Nguồn khớp nhất</th></tr></thead>
      <tbody>{flagged_html}</tbody>
    </table>
  </div>
  <div class="card">
    <h2>Tài liệu tham chiếu khớp nhất</h2>
    <table>
      <thead><tr><th>Hạng</th><th>Mã tài liệu</th><th>Số câu cần đối chiếu</th><th>Điểm tương đồng cao nhất</th></tr></thead>
      <tbody>{refs_html}</tbody>
    </table>
  </div>
  <p class="note">Điểm tương đồng chỉ mang tính hỗ trợ rà soát học thuật thử nghiệm, không phải kết luận tự động về hành vi đạo văn.</p>
</body>
</html>"""


def segment_table(segments):
    return pd.DataFrame([
        {
            "Câu": int(seg["thu_tu_doan"]) + 1,
            "Nội dung": seg["noi_dung_goc"],
            "Điểm tương đồng (%)": seg["similarity_percentage"],
            "Cần đối chiếu": "Có" if seg["dang_chu_y"] == 1 else "Không",
            "Nguồn khớp nhất": (
                seg["matches"][0]["pair_id"] if seg.get("matches") else "N/A"
            ),
        }
        for seg in segments
    ])


def history_csv(records):
    if not records:
        return b""
    export_rows = [
        {
            "Mã": r["ma_lan_kiem_tra"],
            "Thời gian": r["ngay_hoan_thanh"] or r["ngay_tao"],
            "Nguồn": format_source(r["loai_nguon_dau_vao"], r["ten_tap_tin_dau_vao"]),
            "Trạng thái": STATUS_LABELS.get(r["trang_thai"], r["trang_thai"]),
            "Số câu cần đối chiếu / tổng số câu": f"{r['so_cau_dang_chu_y']}/{r['so_cau_dau_vao']}",
            "Tỷ lệ trùng lặp tổng thể (%)": r["diem_tong_the"],
            "Trích đoạn văn bản": (
                f"{r['van_ban_goc_dau_vao'][:90]}..."
                if len(r["van_ban_goc_dau_vao"]) > 90
                else r["van_ban_goc_dau_vao"]
            ),
        }
        for r in records
    ]
    export_csv = StringIO()
    writer = csv.DictWriter(export_csv, fieldnames=list(export_rows[0]))
    writer.writeheader()
    writer.writerows(export_rows)

    return export_csv.getvalue().encode("utf-8-sig")
