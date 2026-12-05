"""Màn phương pháp và đánh giá dựa trên các kết quả thực nghiệm đã lưu."""

from __future__ import annotations

import csv
import html
from pathlib import Path

import streamlit as st

from plagiarism_checker.semantic_matching import MODEL_NAME
from views.ui_shared import format_number, get_system_resources, render_page_header, render_sidebar_summary


DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "experimental"
NOTICE = "Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, không phải kết luận tự động về hành vi đạo văn."


def _rows(name: str) -> list[dict[str, str]]:
    path = DATA_DIR / name
    if not path.is_file():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            return list(csv.DictReader(source))
    except (OSError, csv.Error):
        return []


def _number(value, decimals: int = 1, suffix: str = "") -> str:
    try:
        return format_number(float(value) * (100 if suffix == "%" else 1), decimals, suffix)
    except (TypeError, ValueError):
        return "—"


def _workflow() -> str:
    return """
    <div class="method-flow">
      <div class="flow-node"><span>01</span><b>Văn bản đầu vào</b><small>Câu cần kiểm tra</small></div><i>→</i>
      <div class="flow-node"><span>02</span><b>Tiền xử lý</b><small>Chuẩn hóa tiếng Việt</small></div><i>→</i>
      <div class="flow-branches"><div class="flow-branch lexical"><b>TF-IDF + Cosine</b><small>Độ gần từ vựng</small></div><div class="flow-branch semantic"><b>Sentence-BERT + Cosine</b><small>Độ gần ngữ nghĩa</small></div></div><i>→</i>
      <div class="flow-node combined"><span>03</span><b>Tổng hợp điểm</b><small>Điểm kết hợp</small></div><i>→</i>
      <div class="flow-node"><span>04</span><b>Đánh dấu</b><small>Câu nghi ngờ</small></div>
    </div>
    """


def _category_summary(rows: list[dict[str, str]]) -> list[dict]:
    labels = {
        "direct_copy": "Sao chép trực tiếp", "word_change": "Thay đổi từ ngữ",
        "paraphrase": "Diễn đạt lại", "unrelated": "Không liên quan",
    }
    summary = {}
    for row in rows:
        category = row.get("category", "")
        item = summary.setdefault(category, {"n": 0, "correct": 0})
        item["n"] += 1
        item["correct"] += row.get("correct", "").lower() in {"true", "1"}
    return [{"key": key, "label": labels.get(key, key), "n": v["n"], "rate": v["correct"] / v["n"] if v["n"] else 0}
            for key, v in summary.items() if key in labels]


def _category_chart(summary: list[dict]) -> str:
    if not summary:
        return ""
    x0, width, row_h = 205, 330, 43
    pieces = [f"<svg class='category-chart' viewBox='0 0 590 {len(summary)*row_h+18}' role='img' aria-label='Độ chính xác TF-IDF theo nhóm dữ liệu'>"]
    for index, row in enumerate(summary):
        y = 12 + index * row_h
        pct = row["rate"] * 100
        pieces.append(f"<text x='0' y='{y+17}'>{html.escape(row['label'])}</text><rect x='{x0}' y='{y}' width='{width}' height='14' rx='7' fill='#EEF1F7'/><rect x='{x0}' y='{y}' width='{width*row['rate']:.1f}' height='14' rx='7' fill='#7C5CFA'/><text class='chart-value' x='{x0+width+12}' y='{y+12}'>{pct:.0f}% · {row['n']} cặp</text>")
    pieces.append("</svg>")
    return "".join(pieces)


def render() -> None:
    resources = get_system_resources()
    render_sidebar_summary(resources)
    render_page_header("Phương pháp & đánh giá", "Cách hệ thống kết hợp tín hiệu và những kết quả đã được lưu.")
    st.markdown("""<style>
    .method-section{margin:22px 0 10px;color:#0F172A;font-size:20px;font-weight:680;letter-spacing:-.025em}
    .method-lead{color:#5B6478;font-size:14px;margin:-3px 0 16px;line-height:1.65}
    .method-flow{display:flex;align-items:center;justify-content:space-between;gap:10px;background:white;border:1px solid #E6EAF2;border-radius:16px;padding:20px 18px;box-shadow:0 8px 24px #0f172a0a;overflow-x:auto}
    .flow-node{min-width:110px;display:grid;gap:5px}.flow-node>span{font:11px 'JetBrains Mono',monospace;color:#2F5BEA}.flow-node b,.flow-branch b{font-size:13px;color:#0F172A;white-space:nowrap}.flow-node small,.flow-branch small{font-size:11px;color:#68738A;white-space:nowrap}.method-flow>i{color:#9AA6BC;font-style:normal}.flow-branches{display:grid;gap:7px}.flow-branch{border-left:3px solid #7C5CFA;background:#F6F3FF;padding:7px 10px;border-radius:0 8px 8px 0;display:grid;gap:3px}.flow-branch.semantic{border-color:#14B8A6;background:#EFFBFA}.flow-node.combined>span{color:#14B8A6}
    .formula-card{padding:20px 22px;background:linear-gradient(110deg,#F7F8FF,#F2FBFA);border:1px solid #E6EAF2;border-radius:14px;margin:14px 0}.formula{font:600 22px 'JetBrains Mono',monospace;color:#263B72;letter-spacing:-.04em}.formula-card p{margin:9px 0 0;color:#5B6478;font-size:13px;line-height:1.7}.method-two{display:grid;grid-template-columns:1.1fr .9fr;gap:18px}.method-panel{padding:20px;background:white;border:1px solid #E6EAF2;border-radius:14px}.method-panel h3{font-size:15px;margin:0 0 12px}.method-panel p{font-size:13px;line-height:1.7;color:#5B6478;margin:8px 0}.category-chart{display:block;width:100%;max-width:680px;font:12px Inter,sans-serif;fill:#59647A}.category-chart .chart-value{font:11px 'JetBrains Mono',monospace;fill:#263248}.placeholder-data{border:1px dashed #C8D0DF;background:#F9FAFC;color:#59647A;border-radius:12px;padding:17px;font-size:13px;line-height:1.6}.method-note{border-top:1px solid #E6EAF2;padding:15px 2px 5px;color:#667085;font-size:12px;margin-top:26px}
    @media(max-width:900px){.method-two{grid-template-columns:1fr}.method-flow{justify-content:flex-start}.method-flow>i{flex:none}}
    </style>""", unsafe_allow_html=True)

    st.markdown("<div class='method-section'>Quy trình phân tích</div><p class='method-lead'>Hai tín hiệu bổ sung cho nhau để nhận biết cả câu dùng lại từ ngữ lẫn câu diễn đạt theo cách khác.</p>" + _workflow(), unsafe_allow_html=True)
    st.markdown("""<div class='formula-card'><div class='formula'>S = α · S<sub>từ vựng</sub> + (1 − α) · S<sub>ngữ nghĩa</sub></div>
    <p><b>α</b> điều chỉnh trọng số TF-IDF; phần còn lại dành cho Sentence-BERT. <b>Ngưỡng τ</b> quyết định câu có được đánh dấu hay không: S ≥ τ. <b>Top-K</b> giới hạn số nguồn tham chiếu có điểm cao nhất được xét cho mỗi câu.</p></div>""", unsafe_allow_html=True)

    st.markdown("<div class='method-section'>Vì sao cần kết hợp?</div>", unsafe_allow_html=True)
    st.markdown("""<div class='method-two'><div class='method-panel'><h3>Ví dụ thật từ tập cặp lưu trong dự án</h3>
    <p><b>Câu gốc / chép nguyên văn (P001):</b> “Trí tuệ nhân tạo đang phát triển nhanh chóng.”</p>
    <p>Điểm TF-IDF đã lưu của cặp P001 là <b>100%</b>; điểm SBERT theo từng cặp không có trong CSV này.</p>
    <p><b>Câu gốc (P051):</b> “Trí tuệ nhân tạo đang góp phần thay đổi phương thức giảng dạy truyền thống.”</p><p><b>Diễn đạt lại:</b> “Nhờ sự phát triển của AI, hoạt động dạy và học hiện nay đang có nhiều chuyển biến so với trước đây.”</p>
    <p>P051 có điểm TF-IDF <b>6,38%</b> và bị phân loại sai trong tệp đã lưu. Không có điểm SBERT theo cặp để đối chiếu số học; Sentence-BERT bổ sung tín hiệu ngữ nghĩa khi cách dùng từ khác nhau.</p></div>
    <div class='method-panel'><h3>Hai góc nhìn bổ trợ</h3><p><b style='color:#7C5CFA'>TF-IDF</b> nhấn mạnh từ và cụm từ chung; thường mạnh với sao chép trực tiếp.</p><p><b style='color:#14B8A6'>Sentence-BERT</b> so sánh biểu diễn ngữ nghĩa; hữu ích khi câu được diễn đạt lại.</p><p>Điểm kết hợp đưa cả hai tín hiệu về một quyết định có thể điều chỉnh bằng α.</p></div></div>""", unsafe_allow_html=True)

    benchmark = _rows("viepaws_results.csv")
    lexical = _rows("lexical_results.csv")
    st.markdown("<div class='method-section'>Kết quả thực nghiệm đã lưu</div><p class='method-lead'>Các chỉ số dưới đây được đọc trực tiếp từ tệp kết quả ViePAWS trong dự án; đây là bài toán nhận diện cặp diễn đạt tương đương, không đồng nhất với phán định đạo văn.</p>", unsafe_allow_html=True)
    selected = [row for row in benchmark if row.get("model") in {"TF-IDF", "Sentence-BERT", "Hybrid"}]
    if selected:
        best = {key: max(float(row[key]) for row in selected) for key in ("accuracy", "precision", "recall", "f1_score")}
        table_rows = []
        for row in selected:
            cells = [html.escape(row["model"] + (f" (α={row['lexical_weight']})" if row["model"] == "Hybrid" else "")), html.escape(row["test_pairs"]), _number(row["threshold"], 3)]
            for key in ("accuracy", "precision", "recall", "f1_score"):
                cell = _number(float(row[key])*100, 2, "%")
                cells.append(f"<b>{cell}</b>" if float(row[key]) == best[key] else cell)
            table_rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
        headers = "".join(f"<th>{label}</th>" for label in ("Cấu hình", "Số cặp", "Ngưỡng", "Accuracy", "Precision", "Recall", "F1"))
        st.markdown("<style>.eval-table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #E6EAF2;border-radius:12px;overflow:hidden;font-size:13px}.eval-table th,.eval-table td{padding:11px 13px;border-bottom:1px solid #E6EAF2;text-align:right;font-variant-numeric:tabular-nums}.eval-table th{background:#F7F8FC;color:#5B6478;font-weight:600}.eval-table th:first-child,.eval-table td:first-child{text-align:left}.eval-table b{color:#203C9A}</style><table class='eval-table'><thead><tr>" + headers + "</tr></thead><tbody>" + "".join(table_rows) + "</tbody></table>", unsafe_allow_html=True)
        best_labels = ["Accuracy", "Precision", "Recall", "F1"]
        best_vals = [_number(best[key]*100, 2, "%") for key in ("accuracy", "precision", "recall", "f1_score")]
        st.caption("Giá trị cao nhất trong bảng: " + " · ".join(f"{label} {value}" for label, value in zip(best_labels, best_vals)) + ".")
    else:
        st.markdown("<div class='placeholder-data'>Chưa có dữ liệu thực nghiệm cho bảng so sánh cấu hình.</div>", unsafe_allow_html=True)

    st.markdown("<div class='method-two'><div class='method-panel'><h3>Theo loại dữ liệu · TF-IDF</h3><p>Tỷ lệ dự đoán đúng được tổng hợp từ các dòng đã lưu trong lexical_results.csv; mỗi nhóm có số cặp ghi bên cạnh.</p>" + (_category_chart(_category_summary(lexical)) or "<div class='placeholder-data'>Chưa có dữ liệu phân nhóm.</div>") + "<p>Trong tập cặp thủ công này, TF-IDF nhận diện tốt sao chép trực tiếp; nhóm diễn đạt lại còn khó hơn với tín hiệu từ vựng đơn lẻ.</p></div><div class='method-panel'><h3>Lưới F1 theo α và ngưỡng</h3><div class='placeholder-data'>Chưa có dữ liệu thực nghiệm dạng lưới F1 theo α và ngưỡng. Tệp hiện có chỉ lưu đường khảo sát ngưỡng một chiều cho một cấu hình, không đủ để lập heatmap hoặc xác định ô tối ưu hai tham số.</div><p>Kết quả theo loại dữ liệu cho Sentence-BERT và Hybrid cũng chưa được lưu.</p></div></div>", unsafe_allow_html=True)

    model = html.escape(MODEL_NAME)
    ref_count = len(resources.get("reference_catalog", []))
    st.markdown(f"<div class='method-section'>Kho tham chiếu và mô hình</div><div class='method-panel'><p><b>Kho tham chiếu đang nạp:</b> {format_number(ref_count, 0)} văn bản.</p><p><b>Mô hình ngữ nghĩa:</b> <code>{model}</code></p><p><b>Biểu diễn:</b> Sentence-BERT đa ngôn ngữ; cosine similarity được kết hợp với cosine TF-IDF theo trọng số α.</p></div><div class='method-note'>{html.escape(NOTICE)}</div>", unsafe_allow_html=True)


render()
