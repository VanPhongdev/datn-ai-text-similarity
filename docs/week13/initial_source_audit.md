# Khảo sát trước khi sửa mã nguồn

Ngày 09/12/2026, nhánh `feature/user-auth`. Git sạch khi bắt đầu. Đã chụp sqlite_master và các PRAGMA ở chế độ chỉ đọc trước khi chỉnh mã.

| Thành phần | Hiện trạng |
|---|---|
| app.py, views | Streamlit điều hướng theo vai trò. Khách có đăng nhập/đăng ký. Người dùng có trang chủ, nộp bài, kết quả, lịch sử, báo cáo, phương pháp và hồ sơ. Admin có dashboard và quản lý kho. auth_ui và ui_shared quản lý session, sidebar, cache. |
| file_parser, preprocessing | TXT và DOCX (đoạn và bảng), Unicode NFC, chuẩn hóa khoảng trắng, underthesea tách câu/từ, vị trí tính trên chuỗi chuẩn hóa. Chưa có ngưỡng số từ tối thiểu cho bài nộp. |
| dataset_loader, lexical_matching, semantic_matching, hybrid_matching | Đọc data/experimental/text_pairs.csv, TF-IDF dùng chung vocabulary, cosine giữa các vector L2 của MiniLM đa ngôn ngữ 384 chiều. Hybrid dùng alpha 0,5 và ngưỡng 0,5 theo mặc định. |
| semantic_indexing, semantic_storage, reference_repository/service | Nhập CSV có phiên bản, tạo vector còn thiếu, đọc phiên bản hiện hành đang hoạt động. Admin thêm/sửa/vô hiệu hóa tài liệu. |
| check_service, history_repository/service | Tách câu, chạy hai matcher theo batch, lấy Top-K, tổng hợp theo độ dài, lưu header/cấu hình/câu/nguồn/cặp đoạn trong transaction rồi mở kết quả. Lịch sử truy vấn theo tài khoản. |
| database, schema.sql, user_repository/service, access_service | Kết nối SQLite bật FK, commit/rollback, xác thực và phân quyền. scripts/init_db.py là điểm khởi tạo độc lập, bootstrap_admin.py tạo quản trị viên. |
| Các thư mục khác | scripts có đánh giá ViePAWS và E2E Work 4B, tests có pytest và script đánh giá thực nghiệm. test_results và WORK_4B_E2E_REPORT.md là minh chứng cũ. static/fonts chứa font, .streamlit/config.toml cấu hình giao diện, pytest.ini cấu hình import. storage chứa DB, bản sao lưu và cache benchmark. tmp chứa dữ liệu chạy thử. .venv, node_modules, .github, .vscode và thư mục cache là môi trường hoặc công cụ phát triển. |

## Kiểm tra ban đầu

- Python 3.13.7 trong .venv. pip check không phát hiện phụ thuộc hỏng. compileall đã kiểm tra app.py, views, src, scripts và tests. Máy chủ Streamlit thực trả `ok` tại /_stcore/health trên loopback.
- Đã khởi chạy bộ pytest gốc riêng với HF_HUB_OFFLINE=1. Bộ kiểm thử UI và round-trip hiện dùng semantic stub. Snapshot của revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42 có trọng số trên máy. Cần chạy nộp bài với chính mô hình này mới xác nhận toàn luồng.
- SQLite mặc định là storage/app.db. Có 10 bảng nghiệp vụ và sqlite_sequence. Integrity OK, foreign_key_check rỗng. SQL tạo đối tượng khớp schema.sql. Không tìm thấy file ERD riêng trong kho mã. Bản đối chiếu chi tiết bàn giao tại database_schema_verification.md.
- Đã tái hiện CP1258 bytes 63 E1 thành U+E163 thay vì “cá”. Parser thử UTF-16 không yêu cầu BOM trước CP1258. TXT chứa byte điều khiển cũng có thể đi tiếp vào NLP.
- Đã tái hiện StreamlitInvalidMinMaxError khi min_value và max_value của slider Top-K cùng bằng 1.
- Khi quản trị viên tạo phiên bản mới cho tài liệu từ CSV, catalog vẫn dùng reference_text của CSV nhưng embedding thuộc phiên bản SQLite hiện hành. Hai matcher có thể đối chiếu hai nội dung khác nhau.
- semantic_matching nhập SentenceTransformer ngay ở cấp module dù đã có hàm import trì hoãn và xử lý lỗi tải model. Script trình duyệt Work 4B giả định vào thẳng màn hình nộp, không phù hợp điều hướng sau khi bổ sung đăng nhập.
- Các hàm tiện ích so khớp độc lập phục vụ kiểm thử/thực nghiệm. Luồng Streamlit dùng matcher đã fit và cache_resource. Chưa có bằng chứng tuần này cho chức năng chỉ dựa trên script cũ.

## Kế hoạch

Sửa parser, Top-K, import và nguồn văn bản của catalog. Đối chiếu kết quả và lịch sử bằng một tài khoản kiểm thử, chạy mô hình thật offline, kiểm tra lỗi lưu giữa transaction và chạy lại pytest. Kiểm tra hash toàn bộ file SQLite và schema sau cùng. Chỉ ghi dữ liệu kiểm thử vào DB tạm tách khỏi DB vận hành.
