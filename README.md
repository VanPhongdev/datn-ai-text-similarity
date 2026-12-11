# AI Text Similarity

Đồ án tốt nghiệp về đánh giá mức độ trùng lặp văn bản tiếng Việt. Hệ thống dùng React và Tailwind CSS cho giao diện, FastAPI cho API và PostgreSQL để lưu tài khoản, lượt kiểm tra, kho tham chiếu và embedding.

## Cài đặt và chạy trên Windows

Môi trường đã kiểm chứng gồm Python 3.13, Node.js 22, npm 10 và PostgreSQL 18 với encoding UTF-8.

### 1. Cài phụ thuộc

Chạy các lệnh sau từ thư mục gốc. Có thể bỏ qua lệnh tạo môi trường nếu dự án đã có `.venv`.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
```

### 2. Cấu hình PostgreSQL và môi trường

Khởi động dịch vụ PostgreSQL. Nếu `ai_text_similarity` đã có các bảng và dữ liệu của ứng dụng, dùng database đó. Khi cài mới, tạo database UTF-8 rồi chạy lệnh sau **một lần trên database trống** để tạo schema. Chạy lệnh từ thư mục gốc với `psql` có trong PATH.

```powershell
psql -h 127.0.0.1 -p 5432 -U postgres -d ai_text_similarity -W -v ON_ERROR_STOP=1 --single-transaction -f database/schema.sql
```

Có thể dùng DBeaver để kết nối vào database mới và thực thi toàn bộ [schema PostgreSQL](database/schema.sql). Khi chạy ứng dụng, chỉ cần dịch vụ PostgreSQL đang hoạt động.

Nếu chưa có file `.env` tương ứng, sao chép từ [mẫu backend](backend/.env.example) và [mẫu frontend](frontend/.env.example). Điều chỉnh các giá trị sau theo cấu hình máy.

| File | Biến | Giá trị hoặc mục đích |
|---|---|---|
| `backend/.env` | `PLAGIARISM_POSTGRES_DSN` | Ví dụ dùng `host=127.0.0.1 port=5432 dbname=ai_text_similarity user=postgres`. |
| `backend/.env` | `PGPASSWORD` | Mật khẩu PostgreSQL nếu kết nối yêu cầu. Có thể dùng biến của phiên PowerShell hoặc password file của PostgreSQL. Khi dùng password file, xóa dòng mật khẩu mẫu. |
| `backend/.env` | `PLAGIARISM_CORS_ORIGINS` | Danh sách origin frontend được phép, phân tách bằng dấu phẩy. |
| `frontend/.env` | `VITE_API_BASE_URL` | Dùng `/api` để gửi yêu cầu qua Vite khi chạy local. |
| `frontend/.env` | `API_PROXY_TARGET` | Địa chỉ FastAPI, mặc định là `http://127.0.0.1:8000`. |

Backend và frontend tự đọc file cấu hình riêng khi khởi động. Các biến đã đặt trong phiên PowerShell được ưu tiên. Git bỏ qua các file `.env` cục bộ. Khởi động lại tiến trình tương ứng sau khi sửa cấu hình.

### 3. Chạy ứng dụng

Từ thư mục gốc, chạy một lệnh trong PowerShell.

```powershell
.\dev.ps1
```

- Giao diện React tại [http://127.0.0.1:5173](http://127.0.0.1:5173).
- Tài liệu Swagger tại [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Mỗi tệp TXT hoặc DOCX tải lên được tối đa 10 MiB. Một lô nhập kho được tối đa 20 tệp và tổng cộng 25 MiB. Lịch sử kiểm tra và danh mục kho có phân trang. CSV lịch sử xuất tất cả kết quả khớp bộ lọc.

`dev.ps1` dùng Python trong `.venv` để chạy FastAPI với `--reload` và khởi động Vite trong cùng terminal. Script báo lỗi nếu cổng `8000` hoặc `5173` đã có tiến trình sử dụng. Nhấn `Ctrl+C` để dừng hai máy chủ và các tiến trình con do script tạo.

Nếu chỉ chạy backend, kích hoạt `.venv` ở thư mục gốc, vào `backend/` và chạy `uvicorn main:app --reload`. Nếu chỉ chạy frontend, vào `frontend/` và chạy `npm run dev`.

Để tạo tài khoản quản trị đầu tiên trên database đã có schema, chạy lệnh sau từ thư mục gốc. Nếu đã có quản trị viên, hãy dùng tài khoản hiện tại.

```powershell
.\.venv\Scripts\python backend/scripts/bootstrap_admin.py
```

Sentence-BERT dùng snapshot đã ghim của mô hình. Lần đầu cần kết nối Hugging Face nếu máy chưa có snapshot trong cache. Có thể đặt `HF_HOME` hoặc `HF_HUB_CACHE` để chọn vị trí cache.

## Đăng nhập và phiên

FastAPI xác thực tài khoản và kiểm tra vai trò người dùng hoặc quản trị viên. Khi đăng nhập thành công, backend cấp hai cookie.

| Cookie | Thời hạn mặc định | Biến cấu hình |
|---|---:|---|
| `text_similarity_session` | 30 phút | `PLAGIARISM_ACCESS_TOKEN_EXPIRE_MINUTES` |
| `text_similarity_refresh` | 7 ngày kể từ lúc đăng nhập | `PLAGIARISM_REFRESH_TOKEN_EXPIRE_DAYS` |

React gửi cookie khi gọi API. Khi cookie truy cập hết hạn, React gọi `POST /api/auth/refresh` rồi thử lại yêu cầu nếu làm mới thành công. Cookie mặc định dùng `HttpOnly` và `SameSite=lax`. Cấu hình chạy local qua HTTP đặt `PLAGIARISM_COOKIE_SECURE=false`. Cấu hình staging và production yêu cầu HTTPS, cookie Secure và HttpOnly, cùng `PLAGIARISM_SECRET_KEY` dài ít nhất 32 ký tự.

Phiên lưu trong bộ nhớ FastAPI. Chạy một worker và đăng nhập lại sau khi backend khởi động lại, kể cả khi `--reload` nạp lại mã.

## Cấu trúc dự án

| Đường dẫn | Nội dung |
|---|---|
| [`dev.ps1`](dev.ps1) | Chạy FastAPI và Vite cùng lúc trên Windows. |
| [`backend/main.py`](backend/main.py) | Nạp cấu hình và cung cấp điểm khởi chạy Uvicorn. |
| [`backend/src/plagiarism_checker/`](backend/src/plagiarism_checker/) | API, nghiệp vụ, AI/NLP và truy cập PostgreSQL. |
| [`frontend/`](frontend/) | React, Tailwind CSS và cấu hình Vite. |
| [`database/schema.sql`](database/schema.sql) | Schema PostgreSQL. |
| [`datasets/`](datasets/) và [`experiments/`](experiments/) | Dữ liệu, script và kết quả thực nghiệm. |
| [`backend/tests/`](backend/tests/) và [`frontend/tests/`](frontend/tests/) | Kiểm thử backend và kiểm thử trình duyệt. |

## Chức năng hiện có

### Tiền xử lý

Module `backend/src/plagiarism_checker/nlp/preprocessing.py` chuẩn hóa Unicode NFC và khoảng trắng, tách câu và tách từ tiếng Việt bằng Underthesea.

### So khớp TF-IDF

Module `backend/src/plagiarism_checker/matching/lexical_matching.py` dùng TF-IDF và Cosine Similarity để xếp hạng văn bản tham chiếu theo độ tương đồng từ vựng.

### So khớp Sentence-BERT

Module `backend/src/plagiarism_checker/matching/semantic_matching.py` dùng model đa ngôn ngữ `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, cố định tại revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, để mã hóa câu thành embedding 384 chiều. Embedding được chuẩn hóa L2; tích vô hướng giữa các vector chuẩn hóa được dùng làm Cosine Similarity. Matcher hỗ trợ so khớp với kho tham chiếu và lấy Top-K kết quả.

### Kết hợp kết quả

Module `backend/src/plagiarism_checker/matching/hybrid_matching.py` kết hợp điểm TF-IDF và Sentence-BERT với trọng số mặc định 50/50 trong giao diện kiểm tra. Điểm kết hợp phục vụ xếp hạng thử nghiệm, không phải xác suất đạo văn.

### Cách đọc điểm và tỷ lệ tổng thể

- **TF-IDF/Cosine** phản ánh mức tương đồng từ vựng; **Sentence-BERT/Cosine** phản ánh mức tương đồng ngữ nghĩa. Cosine Sentence-BERT gốc được lưu trong kết quả đối chiếu, khi tính Hybrid, giá trị âm được cắt về 0.
- **Điểm Hybrid** được tính theo công thức hiện tại: `alpha × TF-IDF + (1 - alpha) × max(0, Sentence-BERT cosine)`. Với mỗi câu, hệ thống lấy kết quả Hybrid tốt nhất; câu được đánh dấu khi điểm này lớn hơn hoặc bằng ngưỡng dùng cho lượt kiểm tra.
- **Số câu vượt ngưỡng / tổng số câu** là số đếm, không phải tỷ lệ phần trăm câu. Ứng dụng không tính riêng phần trăm câu vượt ngưỡng.
- **Tỷ lệ tổng thể** = `tổng đơn vị/token thuộc các câu vượt ngưỡng / tổng đơn vị/token của văn bản đầu vào × 100%`. Độ dài mỗi câu được lấy từ số token do bộ tách từ Underthesea trả về; dấu câu có thể được tính là token. Nếu không có token, code dùng số phần tử theo khoảng trắng; nếu vẫn bằng 0 thì tính tối thiểu 1 đơn vị cho câu đã tách được.
- **Điểm Hybrid trung bình theo độ dài** là trung bình có trọng số theo số đơn vị/token của các câu. **Điểm Hybrid cao nhất** là điểm câu lớn nhất. Cả hai là chỉ số riêng, không phải tỷ lệ tổng thể.
- Mức phân loại tổng thể hiện dùng các mốc cố định: dưới 20% là thấp, từ 20% đến dưới 50% là trung bình, từ 50% trở lên là cao. Đây là quy tắc phân loại riêng, không thay đổi theo ngưỡng đánh dấu câu.

Các điểm và tỷ lệ trên hỗ trợ rà soát mức độ tương đồng; chúng không phải xác suất đạo văn và không tự đưa ra kết luận một văn bản đã đạo văn.

### Lưu và tái sử dụng embedding

Các tham chiếu trong `datasets/text_pairs.csv` được đồng bộ dưới dạng phiên bản tài liệu và đoạn tham chiếu. Embedding float32 được lưu trong bảng `vector_nhung` dưới dạng `bytea` trên PostgreSQL. Khi chuẩn bị bộ đối chiếu, ứng dụng tạo embedding còn thiếu rồi đọc vector đã lưu để tái sử dụng.

### Giao diện và chức năng hệ thống
- **Người dùng:** Dán văn bản hoặc nộp tệp TXT/DOCX, xem câu cần đối chiếu và nguồn tham chiếu, tải báo cáo HTML hoặc Markdown và xuất bảng câu CSV. Có thể mở lại báo cáo, tìm và xóa lượt kiểm tra từ Lịch sử.
- **Quản trị viên:** Quản lý kho tham chiếu, đồng bộ embedding và xem phần Phương pháp & đánh giá.

## Kiểm thử và bản dựng frontend

Cài phụ thuộc kiểm thử và đặt `PLAGIARISM_TEST_POSTGRES_DSN` trỏ tới máy chủ PostgreSQL dành cho kiểm thử. Tài khoản trong DSN cần quyền tạo và xóa các database tạm do bộ kiểm thử tạo. Các lệnh sau chạy từ thư mục gốc.

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q
$env:PLAYWRIGHT_CHANNEL = "chrome"
.\.venv\Scripts\python -X utf8 frontend/tests/e2e.py
```

Playwright dùng Chrome hoặc Edge đã cài để kiểm tra điều hướng theo vai trò, làm mới phiên và luồng kiểm tra văn bản trên bản dựng React. Các bài kiểm thử AI dùng snapshot mô hình hiện tại.

Chạy `npm --prefix frontend run build` để tạo bản production trong `frontend/dist`. Máy chủ phục vụ bản dựng cần trả `index.html` cho đường dẫn trang React và chuyển tiếp `/api` tới FastAPI nếu frontend dùng base URL `/api`.

## Đánh giá

### Bộ dữ liệu nội bộ

Các script trong `experiments/scripts/` đọc `datasets/text_pairs.csv` và ghi kết quả vào `experiments/results/`. Khi gọi trực tiếp từ thư mục gốc, đặt `$env:PYTHONPATH = "backend/src"` trong PowerShell. Bản VNTC dùng chính thức vẫn cần xác nhận từ dữ liệu nguồn của đồ án.

`datasets/text_pairs.csv` gồm 100 cặp do nhóm tự xây dựng, chia thành bốn nhóm: sao chép trực tiếp, thay đổi từ ngữ, diễn đạt lại và không liên quan. Đây là dữ liệu thử nghiệm nội bộ; các kết quả trên bộ này chưa đại diện cho hiệu năng trên tài liệu thực tế.

Kết quả TF-IDF 80/20 trước đó được lưu tại `experiments/results/independent_test_results.csv`: Accuracy 0.80, Precision 1.00, Recall 0.7333, F1 0.8462. Cần đọc kết quả này trong phạm vi bộ dữ liệu nhỏ và cách chia cặp hiện tại.

### Benchmark ViePAWS

Đợt đánh giá nhận diện paraphrase trên ViePAWS chọn ngưỡng trên tập dev (1.106 cặp) và đo kết quả trên tập test độc lập (1.096 cặp). Kết quả đã lưu trong `experiments/results/viepaws_results.csv`.

| Phương pháp | Trọng số TF-IDF | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| TF-IDF | — | 0.5356 | 0.5185 | 0.9487 | 0.6706 |
| Sentence-BERT | — | 0.7391 | 0.6976 | 0.8407 | 0.7625 |
| Hybrid | 0.50 | 0.6223 | 0.5759 | 0.9176 | 0.7076 |
| Hybrid, trọng số chọn trên dev | 0.00 | 0.7391 | 0.6976 | 0.8407 | 0.7625 |

ViePAWS gồm các cặp câu tiếng Việt được xây dựng từ Wikipedia, có bước lọc đối kháng và xác minh thủ công. Đây là benchmark paraphrase identification, không phải bộ dữ liệu đạo văn; kết quả không thể diễn giải trực tiếp thành độ chính xác phát hiện đạo văn. Dataset card hiện không nêu rõ giấy phép phân phối. Hãy trích dẫn nguồn và kiểm tra điều khoản trước khi phân phối dữ liệu. Bài báo: [A Large-Scale Benchmark for Vietnamese Sentence Paraphrases, Findings of NAACL 2025](https://aclanthology.org/2025.findings-naacl.59/).

Trên ViePAWS, hybrid 50/50 chưa vượt Sentence-BERT. Trọng số 0.00 được chọn khi tối ưu F1 trên dev trong lưới trọng số đã thử; đây không phải bằng chứng TF-IDF không hữu ích cho phát hiện sao chép trực tiếp. Cần thêm dữ liệu đạo văn tiếng Việt có nhãn và tài liệu dài để chọn ngưỡng/trọng số phù hợp với mục tiêu đồ án.
