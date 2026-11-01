import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import streamlit as st
from plagiarism_checker.preprocessing import preprocess_text

st.set_page_config(
    page_title="ĐATN - Hệ thống đánh giá mức độ trùng lặp văn bản",
)

st.title("Hệ thống đánh giá mức độ trùng lặp văn bản")
st.caption("Giai đoạn thử nghiệm tiền xử lý văn bản tiếng Việt")

text = st.text_area(
    "Nhập văn bản cần xử lý",
    height=250,
    placeholder="Dán nội dung văn bản vào đây...",
)

if st.button("Tiền xử lý", type="primary"):
    if not text.strip():
        st.error("Vui lòng nhập văn bản.")
    else:
        result = preprocess_text(text)

        st.subheader("Văn bản chuẩn hóa")
        st.text_area(
            "Nội dung",
            value=result["normalized_text"],
            height=180,
        )

        st.subheader("Các câu")
        for index, sentence in enumerate(
            result["sentences"], start=1
        ):
            st.write(f"{index}. {sentence}")

        st.subheader("Các token")
        st.write(result["tokens"])

        st.info(
            "Đây mới là kết quả tiền xử lý, "
            "chưa phải điểm tương đồng."
        )