### ĐỒ ÁN TỐT NGHIỆP - ĐỂ TÀI: XÂY DỰNG HỆ THỐNG DỰA TRÊN AI PHỤC VỤ ĐÁNH GIA MỨC ĐỘ TRÙNG LẶP VĂN BẢN



## Tiền xử lý văn bản

Module `preprocessing.py` thực hiện:
- Chuẩn hóa Unicode theo NFC.
- Chuẩn hóa khoảng trắng.
- Tách văn bản thành câu.
- Tách từ tiếng Việt bằng Underthesea.
- Lưu văn bản gốc, văn bản chuẩn hóa,
  danh sách câu và danh sách token.

Đã kiểm thử:
- Văn bản thông thường.
- Văn bản rỗng.
- Nhiều khoảng trắng.
- Văn bản có nhiều câu và dấu câu.
- Văn bản tiếng Việt có dấu.