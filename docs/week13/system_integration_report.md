# Tích hợp hệ thống tuần 13

Ứng dụng giữ kiến trúc Python, Streamlit và SQLite hiện có. Phần việc tuần này tập trung vào sự nhất quán giữa nội dung, vector, điểm theo câu và dữ liệu mở lại từ lịch sử.

1. `app.py` kiểm tra session và điều hướng theo vai trò. Người dùng thường nộp bài tại `views/submit_page.py`. Trang hỗ trợ nhập trực tiếp, TXT và DOCX. FileUploader kiểm tra kích thước, file_parser trích nội dung, người dùng xem trước khi nộp.
2. `views/ui_shared.py` đồng bộ tài liệu qua semantic_indexing, đọc vector qua semantic_storage và khởi tạo hai matcher trong cache tài nguyên. Kho dùng phiên bản mới nhất của các nguồn đang hoạt động. Khi đổi kho qua giao diện quản trị, warehouse_page xóa cache. CSV cung cấp mã và phân loại. Cả văn bản dùng cho TF-IDF và vector semantic nay thuộc cùng đoạn SQLite.
3. `check_service.py` kiểm tra tài khoản và dữ liệu. preprocessing chuẩn hóa Unicode NFC, khoảng trắng, tách câu và từ bằng underthesea. Vị trí tô màu tính trên văn bản chuẩn hóa. Bản gốc được lưu riêng.
4. lexical_matching dùng cosine của TF-IDF. semantic_matching mã hóa câu bằng paraphrase-multilingual-MiniLM-L12-v2, 384 chiều, L2. hybrid_matching ghép theo chỉ số nguồn. Điểm câu tốt nhất là cực đại của `alpha × TF-IDF + (1 − alpha) × max(0, cosine SBERT)`. Mặc định alpha 0,5, ngưỡng 0,5, Top-K 5 hoặc ít hơn nếu kho nhỏ.
5. Tỷ lệ toàn tài liệu bằng tổng độ dài những câu đạt ngưỡng chia tổng độ dài. Độ dài dùng số token theo bộ tiền xử lý. Điểm hybrid trung bình có trọng số là chỉ số riêng. Với một nguồn có nhiều đoạn, bộ đếm số câu nghi ngờ tính mỗi câu đầu vào một lần.
6. Dịch vụ ghi kết quả sau khi phân tích thành công, theo transaction hiện có. Header, cấu hình, câu, nguồn và cặp đoạn cùng commit hoặc rollback. Nguồn ngoài Top-K toàn tài liệu vẫn có thể góp mặt trong Top-K của từng câu. Dòng lưu cho nguồn này có hạng NULL và chứa điểm tối đa cùng tổng số câu thực tế.
7. Chỉ nút nộp kích hoạt phân tích. Kết quả mới ở session cùng mã lượt kiểm tra. Mở từ lịch sử sẽ đọc lại SQLite theo chủ sở hữu. Trang kết quả, lịch sử và báo cáo có thể đọc dữ liệu đã lưu khi matcher không khởi tạo được. Trang báo cáo hỗ trợ Markdown, HTML và CSV.

## Phạm vi file

| Nhóm | File |
|---|---|
| Nghiệp vụ | src/plagiarism_checker/check_service.py, file_parser.py, history_repository.py, semantic_matching.py |
| Streamlit | views/ui_shared.py, submit_page.py, results_page.py, history_page.py, report_page.py |
| Kiểm thử | tests/test_week13.py, scripts/e2e_week13.py |
| Log chạy thực | docs/week13/evidence/pytest-before.xml, pytest.xml, edge.json |
| Bàn giao | docs/week13/initial_source_audit.md, system_integration_report.md, test_cases.md, bug_report.md, integration_test_results.md, database_schema_verification.md và bốn ảnh trong screenshots/ |

## Chạy trên Windows

Từ thư mục dự án với môi trường hiện có:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Đăng nhập bằng tài khoản người dùng thường, chọn **Kiểm tra mới**, nhập nội dung rồi nhấn **Kiểm tra trùng lặp**. Đăng ký trên giao diện nếu chưa có tài khoản. Trên máy đã có snapshot đúng revision, có thể đặt `$env:HF_HUB_OFFLINE='1'` để dùng cache.
