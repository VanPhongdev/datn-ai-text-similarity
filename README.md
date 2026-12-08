# Đồ án tốt nghiệp

## Hệ thống đánh giá mức độ trùng lặp văn bản tiếng Việt

Ứng dụng thử nghiệm hai phương pháp so khớp văn bản: TF-IDF cho tương đồng từ vựng và Sentence-BERT cho tương đồng ngữ nghĩa. Kết quả được hiển thị riêng theo từng phương pháp và có thể xem thêm xếp hạng kết hợp.

## Chức năng hiện có

### Tiền xử lý

Module `src/plagiarism_checker/preprocessing.py` chuẩn hóa Unicode NFC và khoảng trắng, tách câu và tách từ tiếng Việt bằng Underthesea.

### So khớp TF-IDF

Module `src/plagiarism_checker/lexical_matching.py` dùng TF-IDF và Cosine Similarity để xếp hạng văn bản tham chiếu theo độ tương đồng từ vựng.

### So khớp Sentence-BERT

Module `src/plagiarism_checker/semantic_matching.py` dùng model đa ngôn ngữ `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, cố định tại revision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, để mã hóa câu thành embedding 384 chiều. Embedding được chuẩn hóa L2; tích vô hướng giữa các vector chuẩn hóa được dùng làm Cosine Similarity. Matcher hỗ trợ so khớp với kho tham chiếu và lấy Top-K kết quả.

### Kết hợp kết quả

Module `src/plagiarism_checker/hybrid_matching.py` kết hợp điểm TF-IDF và Sentence-BERT theo trọng số điều chỉnh được trên Streamlit. Mặc định hai phương pháp có trọng số 50/50. Điểm kết hợp phục vụ xếp hạng thử nghiệm, không phải xác suất đạo văn.

### Cách đọc điểm và tỷ lệ tổng thể

- **TF-IDF/Cosine** phản ánh mức tương đồng từ vựng; **Sentence-BERT/Cosine** phản ánh mức tương đồng ngữ nghĩa. Cosine Sentence-BERT gốc được giữ để hiển thị; khi tính Hybrid, giá trị âm được cắt về 0.
- **Điểm Hybrid** được tính theo công thức hiện tại: `alpha × TF-IDF + (1 - alpha) × max(0, Sentence-BERT cosine)`. Với mỗi câu, hệ thống lấy kết quả Hybrid tốt nhất; câu được đánh dấu khi điểm này lớn hơn hoặc bằng ngưỡng do người dùng chọn.
- **Số câu vượt ngưỡng / tổng số câu** là số đếm, không phải tỷ lệ phần trăm câu. Ứng dụng không tính riêng phần trăm câu vượt ngưỡng.
- **Tỷ lệ tổng thể** = `tổng đơn vị/token thuộc các câu vượt ngưỡng / tổng đơn vị/token của văn bản đầu vào × 100%`. Độ dài mỗi câu được lấy từ số token do bộ tách từ Underthesea trả về; dấu câu có thể được tính là token. Nếu không có token, code dùng số phần tử theo khoảng trắng; nếu vẫn bằng 0 thì tính tối thiểu 1 đơn vị cho câu đã tách được.
- **Điểm Hybrid trung bình theo độ dài** là trung bình có trọng số theo số đơn vị/token của các câu. **Điểm Hybrid cao nhất** là điểm câu lớn nhất. Cả hai là chỉ số riêng, không phải tỷ lệ tổng thể.
- Mức phân loại tổng thể hiện dùng các mốc cố định: dưới 20% là thấp, từ 20% đến dưới 50% là trung bình, từ 50% trở lên là cao. Đây là quy tắc phân loại riêng, không thay đổi theo ngưỡng đánh dấu câu mà người dùng chọn.

Các điểm và tỷ lệ trên hỗ trợ rà soát mức độ tương đồng; chúng không phải xác suất đạo văn và không tự đưa ra kết luận một văn bản đã đạo văn.

### Lưu và tái sử dụng embedding

Các tham chiếu trong `data/experimental/text_pairs.csv` được đồng bộ vào SQLite dưới dạng phiên bản tài liệu và đoạn tham chiếu. Embedding float32 được lưu trong bảng `vector_nhung`. Khi khởi động, ứng dụng tạo embedding còn thiếu rồi đọc vector đã lưu để tái sử dụng.

### Giao diện và chức năng hệ thống
Hệ thống được xây dựng bằng Streamlit, cung cấp giao diện trực quan để người dùng thực hiện kiểm tra mức độ tương đồng giữa văn bản đầu vào và kho dữ liệu tham chiếu.

Các chức năng giao diện chính bao gồm:

Nộp văn bản kiểm tra: Cho phép người dùng nhập nội dung văn bản cần kiểm tra thông qua giao diện ứng dụng.

Hiển thị kết quả so sánh: Trình bày kết quả đánh giá dựa trên phương pháp TF-IDF và Sentence-BERT, hỗ trợ người dùng quan sát và đối chiếu điểm tương đồng từ vựng và ngữ nghĩa.

Thông tin đoạn văn bản tương đồng: Hiển thị các đoạn văn bản đầu vào có mức độ tương đồng với nội dung trong kho dữ liệu tham chiếu, giúp người dùng xác định những vị trí cần xem xét.

Tra cứu lịch sử kiểm tra: Cung cấp giao diện xem lại các lần kiểm tra đã thực hiện và kết quả tương ứng.

Điều hướng giữa các chức năng: Tổ chức giao diện thành các trang chức năng riêng biệt, giúp quá trình nộp văn bản, xem kết quả và tra cứu lịch sử thuận tiện hơn.

Giao diện kết quả được tổ chức để hiển thị đồng thời kết quả từ TF-IDF và Sentence-BERT, hỗ trợ so sánh hai phương pháp trên cùng một văn bản đầu vào. Việc hiển thị điểm tương đồng nhằm cung cấp thông tin tham khảo, không được xem là xác suất hoặc kết luận khẳng định văn bản đạo văn.

### Kiểm thử giao diện

Sử dụng Streamlit AppTest để kiểm tra hoạt động của giao diện và xác nhận các thành phần kết quả từ TF-IDF, Sentence-BERT được hiển thị trong cùng luồng kiểm tra.

## Cài đặt và chạy

```bash
python -m venv .venv
```

Kích hoạt môi trường ảo, sau đó cài phụ thuộc và chạy ứng dụng:

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Tài khoản người dùng

Người dùng có thể đăng ký trực tiếp ở màn hình **Đăng ký**. Tài khoản mới có vai trò `user`; mật khẩu được băm trước khi lưu. Sau khi đăng nhập, mỗi tài khoản chỉ xem được lịch sử kiểm tra của mình.

Để tạo tài khoản admin đầu tiên (tài khoản này cũng có quyền quản lý kho), chạy lệnh sau trong thư mục dự án:

```bash
python scripts/bootstrap_admin.py
```

Script sẽ hỏi tên đăng nhập, email, tên hiển thị và mật khẩu (mật khẩu không hiện trên màn hình). Script chỉ tạo tài khoản nếu database chưa có admin; nếu đã có, nó thông báo và không tạo tài khoản đặc quyền thứ hai.

Lần đầu chạy, Sentence-BERT cần kết nối Internet để tải model đúng revision từ Hugging Face nếu snapshot chưa có trong cache. Sau khi tải thành công, các lần chạy tiếp theo dùng snapshot đã lưu trong Hugging Face cache; có thể dùng cache đó khi offline. Vị trí cache do Hugging Face mặc định hoặc biến `HF_HOME` / `HF_HUB_CACHE` quyết định.

Nếu snapshot chưa có trong cache và không thể kết nối tới Hugging Face, ứng dụng báo model, revision và nguyên nhân khởi tạo rồi dừng trước khi mở giao diện kiểm tra. Hệ thống không bỏ qua Sentence-BERT, không tạo kết quả hybrid thiếu thành phần và không lưu lượt kiểm tra thành công trong trường hợp này. Hãy kết nối Internet để tải snapshot hoặc kiểm tra `HF_HOME` / `HF_HUB_CACHE` và khởi động lại ứng dụng.

Ứng dụng khởi tạo schema SQLite và lưu dữ liệu vào `storage/app.db`.

## Kiểm thử

Chạy các test cho matcher semantic và lưu trữ SQLite:

```bash
pytest tests/test_semantic_matching.py tests/test_semantic_storage.py
```

Test hiện bao gồm embedding, chuẩn hóa vector, xếp hạng/Top-K, đầu vào rỗng hoặc không hợp lệ và vòng lưu-đọc embedding SQLite. Luồng giao diện Streamlit cũng đã được chạy bằng AppTest với kết quả TF-IDF và Sentence-BERT cùng hiển thị.

## Đánh giá

### Bộ dữ liệu nội bộ

`data/experimental/text_pairs.csv` gồm 100 cặp do nhóm tự xây dựng, chia thành bốn nhóm: sao chép trực tiếp, thay đổi từ ngữ, diễn đạt lại và không liên quan. Đây là dữ liệu thử nghiệm nội bộ; các kết quả trên bộ này chưa đại diện cho hiệu năng trên tài liệu thực tế.

Kết quả TF-IDF 80/20 trước đó được lưu tại `data/experimental/independent_test_results.csv`: Accuracy 0.80, Precision 1.00, Recall 0.7333, F1 0.8462. Cần đọc kết quả này trong phạm vi bộ dữ liệu nhỏ và cách chia cặp hiện tại.

### Benchmark ViePAWS

Script `scripts/evaluate_viepaws.py` đánh giá nhận diện paraphrase trên benchmark tiếng Việt ViePAWS. Script chọn ngưỡng trên split dev (1.106 cặp) và báo cáo trên split test độc lập (1.096 cặp). Nếu chưa có dữ liệu trong `storage/benchmark_cache/`, script tải các split dev/test từ [ViePAWS trên Hugging Face](https://huggingface.co/datasets/ngwgsang/ViePAWS). Kết quả được ghi vào `data/experimental/viepaws_results.csv`.

| Phương pháp | Trọng số TF-IDF | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| TF-IDF | — | 0.5356 | 0.5185 | 0.9487 | 0.6706 |
| Sentence-BERT | — | 0.7391 | 0.6976 | 0.8407 | 0.7625 |
| Hybrid | 0.50 | 0.6223 | 0.5759 | 0.9176 | 0.7076 |
| Hybrid, trọng số chọn trên dev | 0.00 | 0.7391 | 0.6976 | 0.8407 | 0.7625 |

ViePAWS gồm các cặp câu tiếng Việt được xây dựng từ Wikipedia, có bước lọc đối kháng và xác minh thủ công. Đây là benchmark paraphrase identification, không phải bộ dữ liệu đạo văn; kết quả không thể diễn giải trực tiếp thành độ chính xác phát hiện đạo văn. Dataset card hiện không nêu rõ giấy phép phân phối. Hãy trích dẫn nguồn và kiểm tra điều khoản trước khi phân phối dữ liệu. Bài báo: [A Large-Scale Benchmark for Vietnamese Sentence Paraphrases, Findings of NAACL 2025](https://aclanthology.org/2025.findings-naacl.59/).

Trên ViePAWS, hybrid 50/50 chưa vượt Sentence-BERT. Trọng số 0.00 được chọn khi tối ưu F1 trên dev trong lưới trọng số đã thử; đây không phải bằng chứng TF-IDF không hữu ích cho phát hiện sao chép trực tiếp. Cần thêm dữ liệu đạo văn tiếng Việt có nhãn và tài liệu dài để chọn ngưỡng/trọng số phù hợp với mục tiêu đồ án.
