---
trigger: always_on
glob:
description:
---

Quy tắc cốt lõi dự án — Kiểm tra trùng lặp văn bản
1. Nguồn sự thật
- UI.md tại thư mục gốc là nguồn sự thật duy nhất cho thiết kế, cấu trúc và hành vi giao diện.
- Đọc UI.md trước khi lập kế hoạch hoặc chỉnh sửa bất kỳ giao diện nào.
- Không tự thêm màu sắc, font, kích thước, khoảng cách, bố cục, thành phần, trang hoặc tính năng ngoài UI.md.
- Nếu yêu cầu mới mâu thuẫn với UI.md, dừng và hỏi người dùng; không tự chọn một phương án.
- Không sử dụng lại quy chuẩn UI cũ hoặc tài liệu thiết kế cũ nếu người dùng chưa yêu cầu.
2. Tham chiếu Turnitin
- Học theo nguyên tắc trải nghiệm của Turnitin Similarity Report: tài liệu là trung tâm, đoạn tương đồng được đánh dấu, nguồn được liệt kê bên cạnh, thao tác chọn đoạn/nguồn giúp người dùng đối chiếu bằng chứng.
- Không sao chép thương hiệu, logo, màu nhận diện, tên tính năng độc quyền hoặc giao diện nguyên bản của Turnitin.
- Không giả định ứng dụng có tính năng mà backend hiện tại chưa hỗ trợ.
- Không tự thêm lọc trích dẫn, loại trừ nguồn, nhóm nguồn, cờ gian lận, xem toàn văn nguồn hoặc điều hướng giữa nhiều match nếu dữ liệu và nghiệp vụ chưa hỗ trợ.
3. Phạm vi giao diện
Bốn giao diện thuộc phạm vi sản phẩm:
1. Trang chủ / Lịch sử.
2. Tạo lần kiểm tra.
3. Kết quả tương đồng.
4. Báo cáo.
   - Chỉ thực hiện đúng giao diện được giao trong task hiện tại.
   - Không tự triển khai trang, tính năng hoặc luồng của giai đoạn sau.
   - Không đổi kiến trúc Streamlit chỉ để đạt hiệu ứng giống sản phẩm tham chiếu.
   - Không tạo nút, liên kết hoặc thành phần chỉ để trang trí.
4. Giới hạn thay đổi kỹ thuật
- Chỉ sửa lớp giao diện, điều hướng và thành phần trình bày cần thiết.
- Không chỉnh sửa src/plagiarism_checker/ hoặc bất kỳ module xử lý nghiệp vụ nào, trừ khi người dùng cho phép rõ ràng trong task riêng.
- Không thay đổi thuật toán, công thức tính điểm, trọng số, ngưỡng, mô hình NLP, tiền xử lý, dữ liệu tham chiếu hoặc kết quả backend.
- Không thay đổi schema, migration, dữ liệu hoặc cấu trúc cơ sở dữ liệu.
- Không tạo API HTTP mới; ứng dụng hiện tại sử dụng Streamlit và gọi các service/repository Python trực tiếp.
- Tận dụng service, repository, session state và dữ liệu đã có.
- Không cài thêm thư viện/framework nếu chưa giải thích lý do và được người dùng đồng ý.
- Không sửa app.py, điều hướng hoặc khởi tạo tài nguyên dùng chung nếu task không yêu cầu.
5. Quy tắc dữ liệu và tính trung thực
- Mọi điểm số, tỷ lệ, nhãn phân loại, số lượng và thứ hạng phải lấy từ dữ liệu/backend hiện có.
- Không tự tính lại, ước lượng, suy diễn hoặc làm tròn theo cách làm thay đổi ý nghĩa dữ liệu.
- Không tự đặt ngưỡng hoặc quy tắc màu/nhãn phân loại ở tầng giao diện.
- Không có dữ liệu thì hiển thị — hoặc trạng thái rỗng phù hợp; không hiển thị None, NaN, null.
- Không tạo dữ liệu mẫu giả trong luồng sử dụng thật.
- Không gọi một đoạn là đạo văn, gian lận hoặc vi phạm. Dùng ngôn ngữ trung tính như “đoạn tương đồng”, “câu nghi ngờ”, “nguồn trùng khớp”.
- Luôn giữ thông điệp: điểm tương đồng là chỉ số hỗ trợ rà soát, không phải kết luận tự động về hành vi đạo văn.
6. Văn bản và ánh xạ vị trí
- Toàn bộ nội dung UI bằng tiếng Việt có dấu, nhất quán theo thuật ngữ trong UI.md.
- Không tự ý đổi thuật ngữ giữa các trang.
- Không trim, chuẩn hóa, thay thế khoảng trắng hoặc chỉnh sửa văn bản gốc trước khi ánh xạ vị trí highlight.
- Không dùng văn bản đã chuẩn hóa để thay thế bản gốc trong vùng đọc nếu làm sai lệch nội dung người dùng.
- Các vị trí highlight phải dựa trên span/quan hệ do backend cung cấp; không tự suy đoán vị trí.
- Khi không thể ánh xạ chắc chắn, không đánh dấu sai vị trí. Hiển thị thông tin theo phương án dự phòng trung thực và báo rõ giới hạn.
7. HTML và bảo mật
- Mọi nội dung do người dùng cung cấp hoặc lấy từ nguồn dữ liệu phải được escape an toàn trước khi render bằng HTML.
- Không ghép trực tiếp chuỗi người dùng vào HTML/CSS/JavaScript.
- Không tin cậy HTML có sẵn trong văn bản tải lên.
- Không hiển thị traceback, secrets, đường dẫn máy cục bộ hoặc thông tin nội bộ trong giao diện.
- Không thay đổi nội dung gốc của tài liệu để phục vụ render.
8. Hành vi tương tác
- Mỗi nút hoặc thành phần tương tác phải thực hiện đúng hành động được mô tả.
- Không để nút chết, liên kết giả, bộ lọc giả hoặc trạng thái giả.
- Chọn đoạn chỉ làm nổi bật nguồn khi quan hệ đoạn–nguồn có thật trong dữ liệu.
- Chọn nguồn chỉ điều hướng/highlight đoạn khi vị trí match được xác định.
- Nếu một đoạn liên quan nhiều nguồn, phải thể hiện quan hệ nhiều nguồn nếu dữ liệu có; không tự ý bỏ bớt.
- Các thao tác xóa phải có xác nhận.
- Các thao tác xử lý bất đồng bộ phải có trạng thái đang xử lý, thành công và thất bại phù hợp.
- Nếu Streamlit không hỗ trợ ổn định một tương tác mong muốn, dùng phương án dự phòng đã nêu trong UI.md; không mô phỏng rằng tính năng đã hoạt động.
9. Quy trình làm việc bắt buộc
Trước khi sửa:
1. Xác nhận nhánh Git hiện tại; không giả định nhánh feature đã tồn tại.
2. Đọc UI.md và rules.md.
3. Kiểm tra cấu trúc trang, component dùng chung và luồng dữ liệu liên quan.
4. Xác định file dự kiến sửa và lý do.
5. Nêu rõ phần nào có thể tái sử dụng và giới hạn kỹ thuật.
6. Chỉ bắt đầu chỉnh sửa khi người dùng đã cho phép thực hiện task code cụ thể.
Trong khi sửa:
- Chỉ sửa file thuộc phạm vi được duyệt.
- Không xóa code UI cũ hoặc file không liên quan nếu task không yêu cầu.
- Không tự ý đổi nhánh, commit, push, merge, rebase, reset hoặc thao tác làm thay đổi main.
- Không sửa hoặc đưa commit trực tiếp lên main.
- Giữ thay đổi nhỏ, có thể rà soát và hoàn tác.
Sau khi sửa:
- Tóm tắt file đã sửa và hành vi giao diện đã hoàn thành.
- Nêu rõ phần chưa làm được hoặc giới hạn còn tồn tại.
- Không tuyên bố tính năng hoạt động nếu chưa được kiểm chứng.
- Không tự commit, push hoặc merge.
- Việc chạy test, pytest, AppTest, chụp screenshot hoặc tạo báo cáo kiểm thử chỉ thực hiện khi người dùng yêu cầu; mặc định không tự chạy.
10. Khi UI.md chưa mô tả đủ
- Không tự sáng tác một hệ thống thiết kế mới.
- Ưu tiên phương án đơn giản nhất, gần nhất với nguyên tắc đã có trong UI.md.
- Nếu có nhiều phương án hợp lý hoặc có ảnh hưởng đến luồng người dùng, hỏi người dùng trước.
- Nếu buộc phải lệch khỏi UI.md, phải ghi chú ngay tại code theo mẫu:
# LỆCH UI.md mục X: spec yêu cầu ..., thực tế ..., vì ...
- Không dùng ghi chú lệch chuẩn để hợp thức hóa việc tự ý thêm tính năng.
11. Phản hồi
- Trao đổi với người dùng bằng tiếng Việt.
- Trình bày ngắn gọn, cụ thể; không tuyên bố đã sửa file hoặc hoàn thành thao tác Git nếu chưa thực hiện.
- Khi hoàn tất một task code, tối đa hai câu: kết quả chính và cách mở/xem giao diện.