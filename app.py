import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import streamlit as st

from plagiarism_checker.preprocessing import preprocess_text
from plagiarism_checker.dataset_loader import load_dataset
from plagiarism_checker.lexical_matching import TfidfLexicalMatcher
from plagiarism_checker.semantic_matching import SentenceBertMatcher
from plagiarism_checker.hybrid_matching import combine_similarity_results
from plagiarism_checker.semantic_indexing import (
    build_reference_index,
    sync_reference_corpus,
)
from plagiarism_checker.semantic_storage import get_reference_embeddings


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
    "Phương pháp thử nghiệm: TF-IDF và Sentence-BERT "
    "kết hợp Cosine Similarity"
)

# Ngưỡng này hiện chỉ áp dụng cho TF-IDF.
# Chưa sử dụng ngưỡng này để kết luận từ điểm Sentence-BERT.
THRESHOLD = 0.10


# ==============================
# KHỞI TẠO CÁC MÔ HÌNH SO KHỚP
# ==============================

@st.cache_resource
def initialize_matchers():
    """
    Tải dataset và khởi tạo hai bộ so khớp.
    Streamlit cache kết quả để tránh fit/mã hóa lại
    toàn bộ tập tham chiếu ở mỗi lần tương tác.
    """
    dataset = load_dataset()

    reference_texts = [
        row["reference_text"] for row in dataset
    ]

    lexical_matcher = TfidfLexicalMatcher()
    lexical_matcher.fit(reference_texts)

    sync_reference_corpus(dataset)
    build_reference_index()

    stored_embeddings = get_reference_embeddings()
    embeddings_by_key = {
        row["reference_key"]: row["embedding"]
        for row in stored_embeddings
    }
    reference_indices = []
    reference_vectors = []
    for index, row in enumerate(dataset):
        pair_id = row.get("pair_id", index)
        reference_key = f"dataset:{pair_id}"
        embedding = embeddings_by_key.get(reference_key)
        if embedding is not None:
            reference_indices.append(index)
            reference_vectors.append(embedding)

    expected_indices = [
        index for index, text in enumerate(reference_texts) if text.strip()
    ]
    if reference_indices != expected_indices:
        raise RuntimeError(
            "Embedding trong SQLite không khớp với tập văn bản tham chiếu."
        )

    semantic_matcher = SentenceBertMatcher()
    semantic_matcher.fit_from_embeddings(
        reference_indices,
        np.stack(reference_vectors),
    )

    return lexical_matcher, semantic_matcher, dataset


try:
    matcher, semantic_matcher, dataset = initialize_matchers()

except Exception as error:
    st.error(f"Không thể khởi tạo hệ thống: {error}")
    st.info(
        "Nếu lỗi liên quan đến Sentence-BERT, hãy kiểm tra đã cài "
        "`sentence-transformers` trong môi trường .venv và có kết nối "
        "Internet ở lần tải mô hình đầu tiên."
    )
    st.stop()


# ==============================
# KIỂM TRA DATASET
# ==============================

if not dataset:
    st.warning("Dataset hiện không có văn bản tham chiếu.")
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

lexical_weight = st.slider(
    "Trọng số TF-IDF trong điểm kết hợp",
    min_value=0.0,
    max_value=1.0,
    value=0.5,
    step=0.05,
    help="Phần trọng số còn lại được dành cho Sentence-BERT.",
)


if st.button("Kiểm tra trùng lặp", type="primary"):

    if not text.strip():
        st.warning("Vui lòng nhập văn bản cần kiểm tra.")

    else:
        with st.spinner("Đang xử lý văn bản..."):

            processed = preprocess_text(text)

            # So khớp từ vựng bằng TF-IDF
            lexical_all_results = matcher.match(text)

            # So khớp ngữ nghĩa bằng Sentence-BERT
            semantic_all_results = semantic_matcher.match(text)

            hybrid_results = combine_similarity_results(
                lexical_all_results,
                semantic_all_results,
                top_k=top_k,
                lexical_weight=lexical_weight,
            )
            lexical_results = lexical_all_results[:top_k]
            semantic_results = semantic_all_results[:top_k]

        st.divider()

        # ==============================
        # KẾT QUẢ TIỀN XỬ LÝ
        # ==============================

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
        # ĐỐI CHIẾU HAI KẾT QUẢ SONG SONG
        # ==============================

        st.subheader("3. Đối chiếu kết quả TF-IDF và Sentence-BERT")
        lexical_column, semantic_column = st.columns(2)

        with lexical_column:
            st.markdown("#### TF-IDF · Tương đồng từ vựng")
            if not lexical_results:
                st.info("Không tìm thấy kết quả TF-IDF.")
            else:
                best_lexical = lexical_results[0]
                best_score = best_lexical["similarity_score"]
                st.metric(
                    "Điểm cao nhất",
                    f"{best_lexical['similarity_percentage']:.2f}%",
                )
                if best_score >= THRESHOLD:
                    st.success("Đạt ngưỡng TF-IDF.")
                else:
                    st.info("Chưa đạt ngưỡng TF-IDF.")
                st.caption(f"Ngưỡng TF-IDF: {THRESHOLD:.0%}")

                for rank, item in enumerate(lexical_results, start=1):
                    reference_index = item["reference_index"]
                    reference = dataset[reference_index]
                    with st.expander(
                        f"#{rank} · {reference.get('pair_id', reference_index)} · "
                        f"{item['similarity_percentage']:.2f}%"
                    ):
                        st.write(
                            f"**Phân loại:** {reference.get('category', 'N/A')}"
                        )
                        st.progress(
                            min(max(item["similarity_score"], 0.0), 1.0)
                        )
                        st.write(reference["reference_text"])

        with semantic_column:
            st.markdown("#### Sentence-BERT · Tương đồng ngữ nghĩa")
            if not semantic_results:
                st.info("Không tìm thấy kết quả Sentence-BERT.")
            else:
                best_semantic = semantic_results[0]
                st.metric(
                    "Cosine similarity cao nhất",
                    f"{best_semantic['similarity_percentage']:.2f}%",
                )
                st.caption(
                    f"Đang hiển thị {len(semantic_results)} kết quả; "
                    "điểm không phải xác suất đạo văn."
                )

                for rank, item in enumerate(semantic_results, start=1):
                    reference_index = item["reference_index"]
                    reference = dataset[reference_index]
                    with st.expander(
                        f"#{rank} · {reference.get('pair_id', reference_index)} · "
                        f"{item['similarity_percentage']:.2f}%"
                    ):
                        st.write(
                            f"**Phân loại:** {reference.get('category', 'N/A')}"
                        )
                        st.progress(
                            min(max(item["similarity_score"], 0.0), 1.0)
                        )
                        st.write(reference["reference_text"])

        # ==============================
        # KẾT QUẢ KẾT HỢP HAI PHƯƠNG PHÁP
        # ==============================

        st.divider()
        st.subheader("4. Kết quả kết hợp TF-IDF và Sentence-BERT")

        if not hybrid_results:
            st.info("Không có kết quả để tính điểm kết hợp.")
        else:
            best_hybrid = hybrid_results[0]
            st.metric(
                "Điểm kết hợp cao nhất",
                f"{best_hybrid['similarity_percentage']:.2f}%",
            )
            st.caption(
                f"Công thức: {lexical_weight:.0%} TF-IDF + "
                f"{1.0 - lexical_weight:.0%} Sentence-BERT. "
                "Điểm Sentence-BERT âm được tính là 0 trong điểm kết hợp. "
                "Đây là điểm xếp hạng thử nghiệm, không phải xác suất đạo văn."
            )

            st.write("**Top văn bản tham chiếu theo điểm kết hợp:**")
            for rank, item in enumerate(hybrid_results, start=1):
                reference = dataset[item["reference_index"]]
                with st.expander(
                    f"#{rank} - {reference.get('pair_id', item['reference_index'])} "
                    f"| Kết hợp: {item['similarity_percentage']:.2f}%"
                ):
                    st.write(
                        f"TF-IDF: {item['lexical_score'] * 100:.2f}% · "
                        f"Sentence-BERT: {item['semantic_score'] * 100:.2f}%"
                    )
                    st.write(f"**Phân loại:** {reference.get('category', 'N/A')}")
                    st.write("**Văn bản tham chiếu:**")
                    st.write(reference["reference_text"])

        # ==============================
        # LƯU Ý KẾT QUẢ
        # ==============================

        st.divider()

        st.caption(
            "Lưu ý: TF-IDF đánh giá mức độ tương đồng từ vựng; "
            "Sentence-BERT đánh giá mức độ tương đồng ngữ nghĩa bằng "
            "embedding và Cosine Similarity. Điểm tương đồng của hai "
            "phương pháp không đồng nghĩa với xác suất hoặc tỷ lệ đạo văn. "
            "Ngưỡng 10% hiện chỉ áp dụng cho TF-IDF; ngưỡng Sentence-BERT "
            "cần được đánh giá riêng bằng dữ liệu thực nghiệm."
        )
