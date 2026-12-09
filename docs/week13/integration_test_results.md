# Kết quả kiểm thử tích hợp ngày 09/12/2026

| Lần chạy | Pass | Fail | Blocked | Minh chứng |
|---|---:|---:|---:|---|
| Pytest trước sửa | 76 | 0 | 0 | [JUnit trước sửa](evidence/pytest-before.xml) |
| Pytest sau sửa | 95 | 1 | 0 | [JUnit sau sửa, gồm tên từng test và điểm sáu tình huống](evidence/pytest.xml) |
| Edge headless, toàn luồng trên bản sau sửa | 1 | 0 | 0 | [Dữ liệu thực đọc từ SQLite](evidence/edge.json) |

Tổng nghiệm thu bản sau sửa là **96 Pass, 1 Fail, 0 Blocked**, tính luồng Edge là một kịch bản, không cộng lại lần chạy trước sửa. Pytest sau sửa chạy 96 test trong 47,01 giây. Hai cảnh báo Pandas4Warning trong mã vẽ biểu đồ của Streamlit. Ca Fail là dương tính giả AL-05, hybrid 0,5889. Toàn bộ 76 test gốc đều đạt trên bản sau sửa.

## Toàn luồng trên trình duyệt

Máy Windows, Python 3.13.7, Streamlit 1.66.1, underthesea 9.5.0, scikit-learn 1.9.1, sentence-transformers 6.2.0, NumPy 2.5.4 và Playwright 1.65.3. Máy chủ Streamlit lắng nghe trên loopback. Edge đăng nhập bằng tài khoản thử. Script tạo fixture SQLite tạm từ schema hiện có, để ứng dụng tự nhập CSV, lập chỉ mục và tải mô hình thật từ cache offline. Không dùng matcher stub trong kịch bản này.

1. FileUploader từ chối TXT 209.715.201 byte, vượt giới hạn 200 MiB. Người dùng chuyển về dán văn bản, nạp ba câu mẫu và nhấn nộp một lần.
2. Ứng dụng lưu nguyên văn, revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, alpha 0,50 và ngưỡng 0,50. Script so sánh nguyên văn đã nhập với cột SQLite trước khi xác nhận.
3. Script tính lại hybrid, cờ và tỷ lệ toàn văn từ dòng thực trong SQLite, rồi so con số với metric trên UI.

| Câu trong bài nộp | Độ dài | TF-IDF | Cosine SBERT | Hybrid | Đạt ngưỡng |
|---|---:|---:|---:|---:|---|
| Trí tuệ nhân tạo đang phát triển nhanh chóng. | 6 | 1,0000 | 1,0000 | 1,0000 | Có |
| Các kỹ thuật học sâu dùng mạng nơ-ron nhân tạo giúp phân tích dữ liệu hiệu quả hơn. | 14 | 0,7392 | 0,9129 | 0,8260 | Có |
| Chiều nay sinh viên khoa Công nghệ thông tin tham gia buổi bảo vệ đồ án tốt nghiệp tại hội trường. | 13 | 0,3304 | 0,3226 | 0,3265 | Không |

Hai câu vượt ngưỡng chiếm (6 + 14) / (6 + 14 + 13) = **60,61%**. ID trong fixture là 1. Mở lịch sử, mở báo cáo của ID 1, quay lại trang kết quả vẫn hiển thị 60,61%. Kết thúc luồng, bảng lan_kiem_tra có đúng một dòng, foreign_key_check trả 0 vi phạm.

Ảnh thực từ cùng lần chạy: [Nộp bài](screenshots/01-nop.png), [Kết quả](screenshots/02-ket-qua.png), [Lịch sử](screenshots/03-lich-su.png), [Báo cáo](screenshots/04-bao-cao.png).

## Kiểm thử lỗi và giới hạn

AppTest buộc FK đoạn tham chiếu thất bại sau khi ghi header và cấu hình. Năm bảng kết quả đều rỗng sau rollback và lần nộp lại thành công. Lỗi tiền xử lý, lỗi matcher và lỗi truy vấn báo cáo có thông báo trên giao diện. Các phép thử nhánh lỗi dùng điều kiện tạo lỗi có kiểm soát. Kho chỉ có một nguồn thủ công cũng khởi tạo được và chấm bản sao nguyên văn bằng SBERT thật.

Trong bài đo theo cặp, một nguồn TF-IDF có vocabulary nhỏ. Dương tính giả ở AL-05 là kết quả của bộ thử cụ thể này. Chưa đo được tỷ lệ dương tính giả của toàn kho từ một ca. Chi tiết đầu vào và kỳ vọng ở [ma trận kiểm thử](test_cases.md). DB sử dụng thật giữ nguyên toàn bộ file theo [đối chiếu SQLite](database_schema_verification.md).

## Chạy lại

Từ thư mục dự án, trên máy Windows có Edge và snapshot đúng revision trong Hugging Face cache:

```powershell
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python.exe -m pytest -q -o junit_family=legacy
.\.venv\Scripts\python.exe scripts/e2e_week13.py
```

Pytest trả mã 1 khi AL-05 còn Fail. Script trình duyệt in JSON khi các xác minh đạt và cập nhật bốn ảnh. Các log JUnit trong evidence là kết quả của lần nghiệm thu nêu trên.
