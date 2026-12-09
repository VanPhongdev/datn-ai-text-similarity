# Ma trận kiểm thử chức năng

Mỗi dòng dưới đây là một kịch bản nghiệm thu. Có dòng gồm nhiều tham số hoặc nhiều bước trong cùng một test. Tổng theo *test item* chạy được nằm trong integration_test_results.md và file JUnit. Các mã P là pair_id trong data/experimental/text_pairs.csv.

| ID | Mục tiêu | Đầu vào | Mong đợi | Thực tế | Trạng thái |
|---|---|---|---|---|---|
| IN-01 | Nộp tiếng Việt hợp lệ | Văn bản mẫu ba câu, tài khoản thường | Ba câu có điểm và một lượt lưu | ID 1, 2/3 câu đạt ngưỡng | Pass |
| IN-02 | Rỗng/khoảng trắng | Chuỗi rỗng, dấu cách, tab và xuống dòng | UI cảnh báo, service từ chối | AppTest có cảnh báo, service trả ValueError | Pass |
| IN-03 | Đầu vào ngắn | Một ký tự A | Chấp nhận theo quy tắc hiện tại, vị trí đúng | Trích được span đúng ký tự | Pass |
| IN-04 | TXT hợp lệ | UTF-8 BOM, UTF-16 BOM, CP1258 chứa “cá” | Cùng nội dung Unicode | Cả ba đọc đúng | Pass |
| IN-05 | Sai định dạng/hỏng | PDF, DOCX hỏng, TXT chứa NUL, TXT chỉ dấu cách | Từ chối trước khi chấm | Parser trả ValueError cho các mẫu | Pass |
| IN-06 | DOCX có bảng | Một đoạn và bảng hai ô | Trích được đoạn và nội dung ô | Cả hai xuất hiện trong văn bản | Pass |
| IN-07 | Hạn mức upload | TXT dài hơn giới hạn 200 MiB đúng một byte | FileUploader báo vượt cỡ | Edge hiển thị thông báo giới hạn | Pass |
| PP-01 | Unicode và khoảng trắng | Tiếng Việt tổ hợp, thừa khoảng trắng | NFC, giữ dấu | Kết quả “Trí tuệ nhân tạo” | Pass |
| PP-02 | Không dấu | “Toi hoc AI.” | Vị trí trích khớp nguyên câu | Khớp chuỗi chuẩn hóa | Pass |
| PP-03 | Dấu câu, số, lặp, ký tự đặc biệt | Hai đoạn “AI #13!” ngăn bằng xuống dòng | Vị trí từng câu khớp văn bản đã chuẩn hóa | Mọi lát cắt bằng nội dung của span | Pass |
| PP-04 | Tách từ và tính độ dài | Câu mẫu tiếng Việt | Có token cho từng câu | Pipeline thực dùng độ dài 6, 14, 13 cho ba câu | Pass |
| AL-01 | Sao chép nguyên văn | P001 đối chiếu chính nguồn của cặp | Hybrid xấp xỉ 1, gắn cờ | 1,0000 | Pass |
| AL-02 | Đổi từ ngữ | P026 | Gắn cờ | 0,7401 | Pass |
| AL-03 | Diễn đạt lại | P051 | Gắn cờ | 0,5666 | Pass |
| AL-04 | Không liên quan | P076 | Dưới ngưỡng | 0,0369 | Pass |
| AL-05 | Cùng chủ đề khác ý | Nguồn P001 nói về tiến bộ AI, đầu vào yêu cầu đăng ký khóa học AI trước tháng ba | Không gắn cờ | 0,5889, bị gắn cờ | **Fail** |
| AL-06 | Chỉ sao chép một phần | P001 nối câu về nấu canh | Chỉ câu đầu có cờ | 1,0000 và 0,2354 | Pass |
| IT-01 | Nhất quán phiên bản | Dòng CSV cũ, đoạn SQLite mới | Lấy nội dung đoạn gắn embedding | Catalog chọn bản mới | Pass |
| IT-02 | Kho một nguồn | UI với một tham chiếu | Top-K = 1 và lưu được | AppTest hoàn tất sau khi gỡ lỗi mô phỏng | Pass |
| IT-03 | Tổng hợp theo phiên bản | Một câu khớp hai đoạn cùng nguồn, và một nguồn ngoài hạng khớp hai câu | Đếm câu riêng, lấy điểm cao nhất | Bộ đếm 1 ở ca đầu, dòng ngoài hạng có 0,8 và 2 ở ca sau | Pass |
| IT-04 | Điểm và lịch sử | Đăng nhập, nộp, đọc điểm, mở lịch sử, báo cáo, quay lại kết quả | Một lượt, cùng phần trăm trên UI và SQLite | 60,61%, số lượt vẫn là 1 | Pass |
| IT-05 | Quyền truy cập | Hai tài khoản và vai trò admin | Lịch sử theo chủ sở hữu, admin không nộp bài | Các test_user_feature_access và test_user_management đạt | Pass |
| IT-06 | Kho chỉ có nguồn thủ công | CSV rỗng, SQLite có một nguồn do admin thêm | Dùng nguồn SQLite cho cả hai matcher | Catalog có một nguồn, cosine SBERT với chính nguồn xấp xỉ 1 | Pass |
| ER-01 | SQLite không mở được | Đường dẫn trỏ tới thư mục | Báo lỗi kết nối | sqlite3.OperationalError | Pass |
| ER-02 | Truy vấn hiển thị lỗi | Buộc truy vấn chi tiết báo cáo ném OperationalError | Có thông báo, trang không văng ngoại lệ | AppTest có thông báo đọc chi tiết | Pass |
| ER-03 | Lỗi tải SBERT | Buộc loader báo thiếu cache/kết nối | Thông báo có tên model, revision và cache | Kiểm tra SemanticModelLoadError đạt | Pass |
| ER-04 | Lỗi bước semantic và tiền xử lý | Lần lượt buộc matcher và preprocess_text ném lỗi | UI báo lỗi, chưa có lượt thành công | Số dòng header bằng 0 | Pass |
| ER-05 | Lưu lỗi giữa transaction | FK đoạn không tồn tại | Rollback header, cấu hình và các dòng con | Cả năm bảng kết quả có 0 dòng, thử lại thành công | Pass |
| ER-06 | Batch thiếu câu | Hai câu đầu vào, matcher trả một dòng | Dừng trước khi tạo kết quả | ValueError | Pass |
| ER-07 | Xem lại khi AI lỗi | Lịch sử đã lưu, hàm khởi tạo model bị buộc lỗi | Đọc được kết quả từ SQLite | UI hiển thị tỷ lệ toàn văn | Pass |

Các điểm ở AL-01 đến AL-06 được đo với vocabulary TF-IDF fit trên nguồn riêng của từng cặp và SBERT thật. IT-04 dùng kho đầy đủ của ứng dụng. Các lỗi giả lập tại ER kiểm tra nhánh xử lý lỗi; số liệu toàn luồng lấy từ Edge và SQLite thực.
