# ĐỒ ÁN TỐT NGHIỆP
## Đề tài: Xây dựng hệ thống dựa trên AI phục vụ đánh giá mức độ trùng lặp văn bản

### 1. Tiền xử lý văn bản

Module `preprocessing.py` thực hiện chuẩn hóa Unicode theo NFC, chuẩn hóa khoảng trắng, tách câu và tách từ tiếng Việt bằng thư viện Underthesea. Kết quả tiền xử lý bao gồm văn bản gốc, văn bản đã chuẩn hóa, danh sách câu và danh sách token.

### 2. So khớp từ vựng bằng TF-IDF

Xây dựng module `lexical_matching.py` sử dụng TF-IDF để biểu diễn văn bản dưới dạng vector và Cosine Similarity để tính mức độ tương đồng. Hệ thống hỗ trợ so sánh văn bản đầu vào với tập văn bản tham chiếu, sắp xếp kết quả theo độ tương đồng và trả về các kết quả phù hợp nhất.

### 3. Thực nghiệm và kiểm thử

Xây dựng dataset gồm 100 cặp văn bản thuộc 4 nhóm: sao chép trực tiếp, thay đổi từ ngữ, diễn đạt lại và không liên quan. Tiến hành đánh giá bằng Accuracy, Precision, Recall, F1-score và Confusion Matrix; đồng thời thử nghiệm nhiều ngưỡng tương đồng và thực hiện đánh giá trên tập dữ liệu chia theo tỷ lệ 80/20.

### 4. Tích hợp giao diện

Tích hợp phương pháp TF-IDF vào ứng dụng Streamlit, cho phép nhập văn bản, xem kết quả tiền xử lý, kiểm tra mức độ tương đồng và hiển thị danh sách văn bản tham chiếu có điểm tương đồng cao.

### 5. Kết quả đạt được

- Hoàn thành các module tiền xử lý, đọc dữ liệu và so khớp từ vựng.
- Triển khai thành công TF-IDF kết hợp Cosine Similarity.
- Hoàn thành thực nghiệm trên 100 cặp văn bản. Kết quả đánh giá 80/20 đạt Accuracy 0.80, Precision 1.00, Recall 0.7333 và F1-score 0.8462.
- Hoàn thành tích hợp thuật toán vào giao diện Streamlit.
- Kiểm thử thành