
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import streamlit as st

from plagiarism_checker.preprocessing import preprocess_text
from plagiarism_checker.dataset_loader import load_dataset
from plagiarism_checker.lexical_matching import TfidfLexicalMatcher


# ==============================
# CẤU HÌNH GIAO DIỆN
# ==============================

st.set_page_config(
    page_title="ĐATN - Hệ thống đánh giá mức độ trùng lặp văn bản",
    page_icon="📄",
    layout="wide",
)

st.title("Hệ thống đánh giá mức độ trùng lặp văn bản")
st.caption(
    "Phương pháp thử nghiệm: TF-IDF kết hợp Cosine Similarity"
)

THRESHOLD = 0.10


# ==============================
# KHỞI TẠO MÔ HÌNH SO KHỚP
# ==============================

@st.cache_resource
def initialize_matcher():
    dataset = load_dataset()

    reference_texts = [
        row["reference_text"] for row in dataset
    ]

    matcher = TfidfLexicalMatcher()
    matcher.fit(reference_texts)

    return matcher, dataset


try:
    matcher, dataset = initialize_matcher()
except Exception as error:
    st.error(f"Không thể khởi tạo hệ thống: {error}")
    st.stop()


# ==============================
# NHẬP VĂN BẢN
# ==============================

st.subheader("1. Nhập văn bản cần kiểm tra")

text = st.text_area(
    "Nội dung văn bản",
    height=250,
    placeholder="Dán nội dung văn bản vào đây...",
)

top_k = st.slider(
    "Số lượng văn bản tham chiếu hiển thị",
    min_value=1,
    max_value=min(10, len(dataset)),
    value=min(5, len(dataset)),
)

if st.button("Kiểm tra trùng lặp", type="primary"):

    if not text.strip():
        st.warning("Vui lòng nhập văn bản cần kiểm tra.")

    else:
        # ==============================
        # TIỀN XỬ LÝ
        # ==============================

        with st.spinner("Đang xử lý văn bản..."):

            processed = preprocess_text(text)

            # ==============================
            # SO KHỚP TF-IDF
            # ==============================

            results = matcher.match(
                text,
                top_k=top_k,
            )

        st.divider()

        st.subheader("2. Kết quả tiền xử lý")

        with st.expander("Xem văn bản đã chuẩn hóa"):
            st.write(processed["normalized_text"])

        with st.expander("Xem kết quả tách câu và tách từ"):
            st.write("**Danh sách câu:**")
            for index, sentence in enumerate(
                processed["sentences"], start=1
            ):
                st.write(f"{index}. {sentence}")

            st.write("**Các token:**")
            st.write(processed["tokenized_sentences"])

        # ==============================
        # HIỂN THỊ KẾT QUẢ SO KHỚP
        # ==============================

        st.subheader("3. Kết quả so khớp")

        if not results:
            st.info("Không tìm thấy kết quả so khớp phù hợp.")

        else:
            best_result = results[0]

            best_score = best_result["similarity_score"]
            best_percentage = best_result["similarity_percentage"]

            col1, col2 = st.columns(2)

            with col1:
                st.metric(
                    "Độ tương đồng cao nhất",
                    f"{best_percentage:.2f}%"
                )

            with col2:
                if best_score >= THRESHOLD:
                    st.success(
                        "Có dấu hiệu tương đồng với văn bản tham chiếu."
                    )
                else:
                    st.info(
                        "Chưa phát hiện mức tương đồng đạt ngưỡng."
                    )

            st.caption(
                f"Ngưỡng phân loại hiện tại: {THRESHOLD:.2f} "
                f"({THRESHOLD * 100:.0f}%)"
            )

            st.write("**Danh sách văn bản tham chiếu gần nhất:**")

            for rank, item in enumerate(results, start=1):

                reference_index = item["reference_index"]
                reference = dataset[reference_index]

                score = item["similarity_score"]
                percentage = item["similarity_percentage"]

                with st.expander(
                    f"#{rank} - {reference.get('pair_id', reference_index)} "
                    f" | Tương đồng: {percentage:.2f}%"
                ):

                    st.write(
                        f"**Phân loại:** {reference.get('category', 'N/A')}"
                    )

                    st.progress(min(max(score, 0.0), 1.0))

                    st.write("**Văn bản tham chiếu:**")
                    st.write(reference["reference_text"])

                    if score >= THRESHOLD:
                        st.success("Đạt ngưỡng tương đồng.")
                    else:
                        st.info("Chưa đạt ngưỡng tương đồng.")

        st.divider()

        st.caption(
            "Lưu ý: Đây là kết quả so khớp từ vựng bằng TF-IDF "
            "và Cosine Similarity. Điểm tương đồng không đồng nghĩa "
            "với kết luận đạo văn. Hệ thống chưa đánh giá đầy đủ "
            "sự tương đồng về ngữ nghĩa."
        )
