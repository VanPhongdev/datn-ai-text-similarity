"""Trang 6: Phương pháp & đánh giá — Trình bày mô hình, công thức và kết quả thực nghiệm."""

from pathlib import Path

import pandas as pd
import streamlit as st

from views.analysis_charts import benchmark_chart, show_figure

from views.auth_ui import require_admin
from views.ui_shared import render_page_header

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = ROOT / "data" / "experimental"


def _load_csv_if_exists(filename: str) -> pd.DataFrame | None:
    path = EXP_DIR / filename
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except Exception:
        return None


def render_methodology_page() -> None:
    require_admin()

    render_page_header(
        "Phương pháp & đánh giá thực nghiệm",
        "Mô tả kiến trúc đối chiếu lai giữa TF-IDF và Sentence-BERT, công thức tính điểm, "
        "quy tắc phân tầng mức độ trùng lặp và kết quả đánh giá định lượng trên các tập dữ liệu.",
        eyebrow="Phương pháp & đánh giá · Methodology & Benchmarks",
    )

    tab_method, tab_thresh, tab_bench = st.tabs([
        ":material/account_tree: Kiến trúc & công thức",
        ":material/tune: Khảo sát ngưỡng (Threshold)",
        ":material/bar_chart: Đánh giá trên ViePAWS & tập độc lập",
    ])

    with tab_method:
        st.subheader("1. Quy trình xử lý 4 bước")
        col1, col2 = st.columns(2, gap="medium")
        with col1:
            st.markdown(
                """
                <div class="academic-card">
                    <div class="academic-card-kicker">Bước 1 · Tiền xử lý</div>
                    <h3>Chuẩn hóa & tách câu tiếng Việt</h3>
                    <p>
                        Văn bản đầu vào được chuẩn hóa về dạng Unicode NFC, tách câu giữ nguyên
                        vị trí ký tự <code>[start:end]</code> và tách từ tiếng Việt bằng thư viện
                        <code>underthesea</code> để bảo toàn các cụm từ ghép học thuật.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col2:
            st.markdown(
                """
                <div class="academic-card">
                    <div class="academic-card-kicker">Bước 2 · Biểu diễn đặc trưng</div>
                    <h3>TF-IDF & Sentence-BERT</h3>
                    <p>
                        Nhánh từ vựng dùng <code>TfidfVectorizer</code> trên các từ tiếng Việt đã tách;
                        nhánh ngữ nghĩa dùng mô hình đa ngữ <code>paraphrase-multilingual-MiniLM-L12-v2</code>
                        (384 chiều) lưu trữ vector sẵn trong SQLite.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.write("")

        st.subheader("2. Công thức điểm lai (Hybrid Similarity)")
        with st.container(border=True):
            st.latex(
                r"\text{Score}_{\text{hybrid}}(s, r) = \alpha \cdot \text{Cosine}_{\text{TF-IDF}}(s, r) + (1 - \alpha) \cdot \max\bigl(0,\; \text{Cosine}_{\text{SBERT}}(s, r)\bigr)"
            )
            st.markdown(
                """
                - **$\\alpha \\in [0, 1]$**: Trọng số ưu tiên so khớp từ vựng (mặc định `0.50`).
                - **Chặn dưới ở 0** cho cosine Sentence-BERT nhằm đưa hai thành phần về cùng miền giá trị `[0, 1]`.
                - **Tỷ lệ trùng lặp tổng thể (%)**: Tỷ lệ tổng số đơn vị/token thuộc các câu có điểm Hybrid đạt ngưỡng đánh dấu trên tổng số đơn vị của toàn văn bản đầu vào.
                """
            )

        st.subheader("3. Phân tầng mức độ trùng lặp")
        t1, t2, t3 = st.columns(3, gap="medium")
        with t1:
            st.markdown(
                """
                <div class="academic-card" style="border-top: 3px solid #0F766E;">
                    <div class="academic-card-kicker" style="color:#0F766E;">Mức 1 · &lt; 20%</div>
                    <h3>Thấp / An toàn</h3>
                    <p>Mức độ trùng lặp thấp, nằm trong giới hạn thông thường của trích dẫn hoặc thuật ngữ phổ biến.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with t2:
            st.markdown(
                """
                <div class="academic-card" style="border-top: 3px solid #B45309;">
                    <div class="academic-card-kicker" style="color:#B45309;">Mức 2 · 20% – 50%</div>
                    <h3>Trung bình / Cần rà soát</h3>
                    <p>Xuất hiện các đoạn tương đồng đáng kể về từ vựng hoặc ngữ nghĩa, cần kiểm tra nguồn trích dẫn.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with t3:
            st.markdown(
                """
                <div class="academic-card" style="border-top: 3px solid #B91C1C;">
                    <div class="academic-card-kicker" style="color:#B91C1C;">Mức 3 · ≥ 50%</div>
                    <h3>Cao / Đáng chú ý</h3>
                    <p>Tỷ lệ trùng lặp cao trên nhiều câu liên tiếp hoặc tương đồng sâu về cấu trúc diễn đạt.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with tab_thresh:
        st.subheader("Khảo sát ngưỡng phân loại (Threshold Sweep)")
        thresh_df = _load_csv_if_exists("threshold_results.csv")
        if thresh_df is None or thresh_df.empty:
            st.info("Không tìm thấy tệp dữ liệu `data/experimental/threshold_results.csv`.")
        else:
            display_df = thresh_df.copy()
            for col in ["accuracy", "precision", "recall", "f1_score"]:
                if col in display_df.columns:
                    display_df[col] = (display_df[col] * 100).round(2)
            display_df = display_df.rename(columns={
                "threshold": "Ngưỡng",
                "accuracy": "Accuracy (%)",
                "precision": "Precision (%)",
                "recall": "Recall (%)",
                "f1_score": "F1-Score (%)",
            })

            metrics = ["Accuracy (%)", "Precision (%)", "Recall (%)", "F1-Score (%)"]
            show_figure(benchmark_chart(display_df, "Ngưỡng", metrics), "method_thresholds",
                        "Các chỉ số đánh giá thay đổi theo ngưỡng đánh dấu.")
            st.dataframe(display_df, width="stretch", hide_index=True)

    with tab_bench:
        st.subheader("Kết quả trên tập dữ liệu ViePAWS (1.096 cặp kiểm thử)")
        viepaws_df = _load_csv_if_exists("viepaws_results.csv")
        if viepaws_df is None or viepaws_df.empty:
            st.info("Không tìm thấy tệp dữ liệu `data/experimental/viepaws_results.csv`.")
        else:
            vp_view = viepaws_df[[
                "model", "lexical_weight", "threshold",
                "accuracy", "precision", "recall", "f1_score",
            ]].copy()
            for col in ["accuracy", "precision", "recall", "f1_score"]:
                vp_view[col] = (vp_view[col] * 100).round(2)
            vp_view = vp_view.rename(columns={
                "model": "Mô hình",
                "lexical_weight": "Trọng số α (TF-IDF)",
                "threshold": "Ngưỡng tối ưu (dev)",
                "accuracy": "Accuracy (%)",
                "precision": "Precision (%)",
                "recall": "Recall (%)",
                "f1_score": "F1-Score (%)",
            })
            st.dataframe(vp_view, width="stretch", hide_index=True)

            metrics = ["Accuracy (%)", "Precision (%)", "Recall (%)", "F1-Score (%)"]
            show_figure(benchmark_chart(vp_view, "Mô hình", metrics, bars=True), "method_viepaws",
                        "So sánh các chỉ số đánh giá trên ViePAWS theo mô hình.")

        st.subheader("Kết quả trên tập kiểm thử độc lập")
        indep_df = _load_csv_if_exists("independent_test_results.csv")
        if indep_df is not None and not indep_df.empty:
            ind_view = indep_df.copy()
            for col in ["accuracy", "precision", "recall", "f1_score"]:
                if col in ind_view.columns:
                    ind_view[col] = (ind_view[col] * 100).round(2)
            ind_view = ind_view.rename(columns={
                "threshold": "Ngưỡng",
                "accuracy": "Accuracy (%)",
                "precision": "Precision (%)",
                "recall": "Recall (%)",
                "f1_score": "F1-Score (%)",
            })
            st.dataframe(ind_view, width="stretch", hide_index=True)
        else:
            st.info("Không tìm thấy tệp dữ liệu `data/experimental/independent_test_results.csv`.")

if __name__ == "__main__":
    render_methodology_page()
