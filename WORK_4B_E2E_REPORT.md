# WORK 4B — Báo cáo E2E Streamlit và tích hợp

## A. Tổng quan

- Kiểm thử ứng dụng Streamlit trên trình duyệt Microsoft Edge thật ở chế độ headless, điều khiển bằng Playwright; không dùng AppTest để kết luận E2E.
- Môi trường: Windows, Python 3.13.7, Streamlit 1.66.1, Playwright 1.65.3, Microsoft Edge 158.0.4370.45 (Chromium 158).
- Model thật: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`.
- Dùng Hugging Face cache hiện có với chế độ offline. Không tải lại hoặc sửa cache model.
- Database kiểm thử: `test_results/e2e_4b/e2e_test.db`. Ứng dụng được khởi chạy với `PLAGIARISM_DATABASE_PATH` trỏ vào bản sao này. Database chính không được dùng để ghi.
- Để ảnh lịch sử không chứa tài liệu người dùng có sẵn, test copy được tạo từ backup rồi chỉ xóa lịch sử cũ trong bản sao. Corpus, embedding, schema và database chính không bị chỉnh sửa.

## B. Bảng kết quả

| STT | Nội dung | Phương pháp | Kết quả | Bằng chứng |
|---|---|---|---|---|
| 1 | Khởi chạy ứng dụng và trang ban đầu | Playwright + Edge | PASS | `test_results/e2e_4b/01_initial.png`, `streamlit_first_run.log` |
| 2 | Nhập văn bản, phân tích bằng model thật, đối chiếu điểm UI với SQLite | Playwright + Sentence-BERT thật | PASS | `02_text_input.png`, `03_text_result.png`, `playwright_results.json` |
| 3 | Upload TXT và phân tích | Playwright + Edge | PASS | `06_txt_upload.png` |
| 4 | Upload DOCX và phân tích | Playwright + Edge | PASS | `07_docx_upload.png` |
| 5 | TXT rỗng và DOCX hỏng | Playwright + Edge | PASS | Kết quả trong `playwright_results.json`; parser unit tests thuộc pytest |
| 6 | Mở danh sách lịch sử và mở chi tiết | Playwright + Edge | PASS | `04_history.png`, `05_history_detail.png` |
| 7 | Dừng hẳn Streamlit, chạy lại và mở cùng kết quả | Playwright + Edge, browser context mới | PASS | `08_history_after_restart.png`, `streamlit_after_restart.log` |
| 8 | Lỗi lưu lịch sử | SQLite exclusive lock trên test copy | PASS | `playwright_results.json`; UI báo rõ kết quả chưa được lưu và ở lại trang nộp |
| 9 | Model không có trong cache khi chạy offline | HF cache tạm rỗng, app thật trên Edge | PASS | `09_model_unavailable.png`, `streamlit_model_unavailable.log` |
| 10 | Lỗi đọc chi tiết lịch sử | Không mô phỏng phá đường dẫn SQLite trên Windows | NOT VERIFIED | Nhánh bắt lỗi đã có trong source; chưa có xác minh browser an toàn |
| 11 | Mã lịch sử không tồn tại | Không có điều khiển UI để đưa ID tùy ý | NOT VERIFIED | Chưa xác minh trên browser |
| 12 | Database chính không đổi, test DB toàn vẹn | Snapshot logic/schema + SQLite PRAGMA | PASS | `pretest_db_state.json`, `playwright_results.json` |
| 13 | Hồi quy | `python -m pytest -q` | PASS: 46 passed, 0 failed, 0 skipped; exit code 0 | Kết quả tại mục E |

### Văn bản và điểm số thực tế

Văn bản nhập trên UI có ba câu: khớp trực tiếp với P001, diễn đạt lại ý về Internet, và câu không liên quan về gia đình/vườn rau.

Lượt kiểm tra `#7` được lưu trong test database với revision cố định, ba câu và các điểm sau:

| Câu | TF-IDF | SBERT cosine | Hybrid | Đánh dấu | Nguồn khớp đứng đầu |
|---|---:|---:|---:|---|---|
| Sao chép trực tiếp về AI | 100.00% | 100.00% | 100.00% | Có | P001 |
| Diễn đạt lại ý về Internet | 46.75% | 83.27% | 65.01% | Có | P079 |
| Nội dung gia đình/vườn rau | 31.02% | 10.11% | 20.56% | Không | P071 |

Tỷ lệ tổng thể hiển thị và lưu là **57.89%**; điểm kết hợp trung bình theo độ dài **51.82%**; điểm cao nhất **100.00%**; **2/3** câu vượt ngưỡng. Điểm tổng thể trên UI khớp giá trị SQLite. Thời gian service lưu cho lượt này là **80 ms**; không bao gồm khởi tạo ứng dụng/model.

Sau khi restart hoàn toàn tiến trình Streamlit và tạo browser context mới, giao diện mở lại chính lượt `#7` với cùng văn bản và các điểm số trên.

## C. Lỗi và thay đổi

1. **Cấu hình database không thể truyền chắc chắn tới tiến trình Streamlit khác.** `database.py` trước đây cố định đường dẫn về `storage/app.db`, gây khó bảo đảm E2E dùng bản sao. Đã thêm biến môi trường `PLAGIARISM_DATABASE_PATH`; mặc định không đổi và vẫn là `storage/app.db`.
2. **Lỗi lưu không phân biệt với lỗi phân tích.** Service hiện bọc lỗi lưu bằng `CheckResultPersistenceError`; UI thông báo rõ phân tích đã hoàn tất nhưng chưa lưu. Browser test tái hiện lỗi lưu trên bản sao bằng SQLite lock; không sinh lượt lịch sử thất bại và không điều hướng sang trang kết quả.
3. **Lỗi đọc chi tiết lịch sử.** `results_page.py` bắt lỗi repository và hiển thị thông báo. Phần giao diện khi lỗi đọc vẫn NOT VERIFIED do không có cách mô phỏng an toàn trong tiến trình Streamlit trên Windows mà không thay đường dẫn/file SQLite đang mở.

File cấu hình/test mới trong Công việc 4B:

- `src/plagiarism_checker/database.py`: cho phép chỉ định test database bằng biến môi trường.
- `requirements.txt`: thêm `playwright==1.65.3`; sử dụng Edge đã cài sẵn, không cài thêm browser.
- `scripts/prepare_e2e_4b_db.py`: backup database, tạo test copy, làm sạch lịch sử chỉ trong bản sao và xác minh schema/toàn vẹn.
- `scripts/e2e_4b_playwright.py`: chạy các luồng browser, ghi ảnh, log và JSON kết quả.

Các xử lý thông báo lỗi ở `check_service.py`, `submit_page.py`, `results_page.py` đã được thêm trong Công việc 4 trước đó và được giữ lại; Công việc 4B không thay đổi thuật toán hay giao diện nghiệp vụ.

## D. Database

- Database chính: `storage/app.db`.
- Backup trước kiểm thử được tạo tạm tại `test_results/e2e_4b/main_before.db`; sau khi đối chiếu xong, file backup được xóa để không lưu thêm bản sao chứa nội dung lịch sử/tài liệu người dùng. Checksum, schema hash, data hash và số lượng trước/sau được giữ trong `test_results/e2e_4b/pretest_db_state.json`.
- Test copy: `test_results/e2e_4b/e2e_test.db`.
- Trước/sau kiểm thử, hash dữ liệu logic là `b906037749ff4a066b8c4e89719fae1a047a0f906abb0df5ad07f62c48e4da3f`, schema hash là `c548e8bfa51982f13ace47b3bb6b23e8888fcdbc8603f9876a8bf3a627bcf897`, và SHA-256 file database chính là `0ab3ea99ab2085f5ab9d9e8d3bbc9090088cfab6bff7c54bd411b64989c11b28`. Giá trị trước/sau bằng nhau.
- Số lượng chính trước/sau: 100 tài liệu, 100 phiên bản, 100 đoạn tham chiếu, 200 vector, 5 lượt kiểm tra, 5 cấu hình, 851 đoạn đầu vào, 333 kết quả so sánh, 4,255 đoạn tương đồng, 1 người dùng.
- `integrity_check`: `ok`; `foreign_key_check`: không có vi phạm.
- Test copy sau E2E có 3 lượt kiểm tra mới, 5 đoạn đầu vào, 24 kết quả so sánh và 25 liên kết đoạn tương đồng; `integrity_check` là `ok`, không có vi phạm khóa ngoại.
- Không thay đổi `schema.sql`, ERD hoặc cấu trúc database.
- **Sai khác mốc lịch sử:** lần kiểm tra đầu Công việc 4B ghi nhận database chính có 5 lượt kiểm tra, trong khi báo cáo Công việc 4 trước đó ghi 4. Số lượng 5 đã có trước khi chụp snapshot của Công việc 4B và vẫn là 5 sau kiểm thử; không sửa/xóa dữ liệu chính để điều tra sai khác này.

## E. Regression

- Lệnh: `python -m pytest -q` trong `.venv`, với `PLAGIARISM_DATABASE_PATH` trỏ tới database isolation riêng để AppTest không thể ghi vào database chính.
- Kết quả: **46 passed, 0 failed, 0 skipped; 86.66 giây; exit code 0**.
- Sau khi pytest hoàn tất, Python in `PermissionError` khi dọn một thư mục tạm Windows. Lỗi xảy ra ở bước dọn dẹp cuối tiến trình; pytest đã kết thúc với 46 passed và exit code 0.
- `git diff --check`: đạt.
- Playwright: 13 PASS, 2 NOT VERIFIED, 0 FAIL trong `playwright_results.json`. Hai mục NOT VERIFIED là lỗi đọc chi tiết lịch sử và ID lịch sử không tồn tại.

## F. Kết luận

**HOÀN THÀNH CÓ ĐIỀU KIỆN.** Các luồng trình duyệt chính, model thật, upload TXT/DOCX, lỗi lưu, lịch sử và khôi phục sau restart đã đạt. Database chính và schema giữ nguyên. Chưa xác minh được bằng browser hai tình huống lỗi đọc lịch sử và ID không tồn tại; vì vậy không kết luận hoàn thành tuyệt đối.

## G. Hướng dẫn chạy lại

Chuẩn bị backup/test copy mới:

```powershell
.\.venv\Scripts\python.exe scripts\prepare_e2e_4b_db.py
```

Chạy browser E2E với Edge hiện có:

```powershell
$env:PLAYWRIGHT_EDGE_PATH = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
.\.venv\Scripts\python.exe scripts\e2e_4b_playwright.py
```

Chạy pytest an toàn với database cô lập:

```powershell
$env:PLAGIARISM_DATABASE_PATH = (Join-Path (Resolve-Path '.\test_results\e2e_4b').Path 'pytest_isolation.db')
.\.venv\Scripts\python.exe -m pytest -q
```

Ảnh, log, JSON kết quả, backup và test database nằm trong `test_results/e2e_4b/`. Ứng dụng thông thường vẫn chạy bằng `streamlit run app.py`; nếu không đặt `PLAGIARISM_DATABASE_PATH`, ứng dụng dùng `storage/app.db` như trước.
