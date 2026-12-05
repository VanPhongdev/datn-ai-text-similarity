---
trigger: always_on
glob:
description:
---

# ĐỊNH HƯỚNG THIẾT KẾ CHUNG (áp dụng cho mọi màn)

Sản phẩm: giao diện cho đồ án tốt nghiệp "Hệ thống đánh giá mức độ trùng lặp văn bản tiếng Việt" (TF-IDF + Sentence-BERT + Cosine; điểm kết hợp = α·từ vựng + (1−α)·ngữ nghĩa; tham số α, ngưỡng đánh dấu τ, Top-K). Mục tiêu: nhìn như một sản phẩm SaaS học thuật hiện đại, chuyên nghiệp, làm NỔI BẬT điểm mạnh của đề tài: phát hiện được cả trùng từ khóa lẫn diễn đạt lại (ngữ nghĩa), và giải thích được vì sao một câu bị đánh dấu.

Phong cách: hiện đại, sạch, nhiều khoảng thở, giống các sản phẩm như Linear, Vercel, Notion, Turnitin bản mới. Có chiều sâu vừa phải, không sặc sỡ.
- Màu: nền #F5F7FB; thẻ trắng, bo 16px, viền 1px #E6EAF2, bóng mềm (0 8px 24px rgba(15,23,42,.06)); chữ chính #0F172A, phụ #5B6478; màu chính xanh #2F5BEA; ink/navy #0B1F3F cho khối nổi bật và sidebar. Được dùng gradient NHẸ (xanh → tím #6C5CE7) chỉ ở các điểm nhấn: nút chính, vòng điểm, khối hero. Màu mức trùng lặp: Cao #EF4444, Trung bình #F59E0B, Thấp #10B981, kèm nền nhạt tương ứng. Màu mô hình: từ vựng (TF-IDF) tím #7C5CFA, ngữ nghĩa (SBERT) lục lam #14B8A6, kết hợp xanh chính.
- Chữ: Inter cho giao diện; Source Serif 4 chỉ cho nội dung tài liệu; JetBrains Mono cho mã/tên mô hình. Số liệu quan trọng dùng cỡ lớn, đậm, tabular.
- Dấu ấn riêng của sản phẩm (dùng nhất quán): (1) vòng điểm tròn có gradient cho tỷ lệ trùng lặp; (2) văn bản có câu nghi ngờ được tô màu theo mức kèm chấm số nguồn; (3) thanh hai màu tím–lục lam thể hiện đóng góp từ vựng và ngữ nghĩa; (4) nhãn lý do ("Trùng từ vựng", "Diễn đạt lại", "Trùng cả hai") bên cạnh mỗi câu nghi ngờ.
- Chuyển động tinh tế: số đếm lên, thẻ nâng nhẹ khi hover, chuyển trạng thái 150–200ms. Không hiệu ứng rườm rà.
- Mức độ không chỉ dựa vào màu: luôn có nhãn chữ.
- Tiếng Việt có dấu cho toàn bộ chữ hiển thị. Số theo kiểu Việt (dấu phẩy thập phân, ví dụ 57,89%).
- Thiếu dữ liệu hiển thị "—". Không bịa số liệu, không tự tính lại điểm; luôn hiển thị lưu ý: "Điểm tương đồng là chỉ số hỗ trợ rà soát thử nghiệm, không phải kết luận tự động về hành vi đạo văn." ở màn kết quả và báo cáo.

# QUY TẮC LÀM VIỆC
- Không sửa logic xử lý, công thức điểm, schema CSDL; không sửa src/plagiarism_checker/. Chỉ làm lớp giao diện.
- Dùng dữ liệu thật qua các hàm sẵn có (run_plagiarism_check, get_check_detail, list_check_history). Chỉ dùng dữ liệu mẫu (views/mock_data.py) khi chạy với UI_DEV=1 hoặc khi chưa có dữ liệu thật.
- Mọi nội dung người dùng đưa vào HTML phải qua html.escape. Không trim hay chuẩn hóa khoảng trắng của văn bản gốc trước khi ánh xạ vị trí câu.
- Chỉ làm đúng màn được giao. Giữ nguyên các trang khác. Có thể tái sử dụng code giao diện hiện có nếu phù hợp, hoặc viết lại nếu cần để đạt thiết kế tốt.
- Chỗ Streamlit không làm được đúng ý thì chọn phương án gần nhất hoạt động thật, không làm giả chức năng.
- KHÔNG viết test, KHÔNG chạy pytest, KHÔNG chụp ảnh, KHÔNG lập báo cáo, KHÔNG dừng lại hỏi duyệt kế hoạch. Cứ làm và hoàn thiện.
- Khi xong chỉ trả lời tối đa hai câu: đã xong gì và mở trang nào để thử. Trả lời bằng tiếng Việt.
- Tham số icon của các hàm Streamlit chỉ dùng emoji đơn hoặc ":material/tên:". Không dùng ký tự Unicode tùy ý làm icon.