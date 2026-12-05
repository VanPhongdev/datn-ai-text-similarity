# Quy chuẩn giao diện

**Dự án:** Kiểm tra trùng lặp văn bản  
**Phiên bản:** 2.0  
**Trạng thái:** Đặc tả thiết kế thống nhất cho bốn giao diện  
**Nền tảng:** Python + Streamlit  
**Ngôn ngữ giao diện:** Tiếng Việt

## 1. Mục tiêu và nguyên tắc sản phẩm

Ứng dụng giúp người dùng nộp văn bản, đối chiếu với kho tham chiếu tiếng Việt, xem tỷ lệ tương đồng và rà soát các câu hoặc đoạn có nguồn khớp.

Đây là công cụ hỗ trợ rà soát thử nghiệm. Điểm tương đồng không phải kết luận về đạo văn, gian lận hoặc vi phạm học thuật.

Thiết kế phải đáp ứng các nguyên tắc sau:

1. **Bằng chứng trước kết luận:** đặt văn bản được đánh dấu và nội dung nguồn thực tế ở vị trí dễ xem; không biến điểm số thành phán quyết.
2. **Tài liệu là trọng tâm:** ở trang kết quả, dành phần đọc lớn nhất cho văn bản đầu vào.
3. **Liên kết có căn cứ:** chỉ liên kết câu, đoạn và nguồn khi dữ liệu lưu trữ chỉ rõ quan hệ đó.
4. **Nhất quán:** bốn trang dùng chung điều hướng, màu, chữ, nhịp khoảng cách và trạng thái tương tác.
5. **Mật độ vừa đủ:** giảm khoảng trống không cần thiết, tránh KPI lặp lại, card lớn, biểu đồ trang trí và panel không phục vụ tác vụ.
6. **Trung tính:** giúp người dùng tự xem xét ngữ cảnh; không gán ý định hay mức độ vi phạm.

## 2. Tham chiếu Turnitin Enhanced

Chỉ tham khảo mô hình trải nghiệm **Enhanced Similarity Report**, không tham khảo giao diện Turnitin Classic hoặc Feedback Studio Classic. Tài liệu Turnitin mô tả giao diện Enhanced với vùng tài liệu, panel bên phải, Source Cards, số nguồn trên đoạn đánh dấu, chọn dấu khớp để đưa thẻ nguồn liên quan vào tiêu điểm, mở rộng thẻ để xem chi tiết, và ẩn/hiện panel. Trang Resource Center giới thiệu mục tiêu bố cục tinh giản, hướng dẫn trong ứng dụng và phân loại khớp mới.

Các nguyên tắc trên được chuyển hóa cho dữ liệu và khả năng thật của dự án. Không sao chép logo, tên thương mại, biểu tượng, hình ảnh, bảng màu nhận diện, câu chữ độc quyền hoặc hình ảnh giao diện Turnitin. Không đưa phân loại match group, bộ lọc loại trừ, cờ toàn vẹn, xem toàn văn nguồn hoặc điều hướng vị trí vào sản phẩm nếu backend không cung cấp dữ liệu và hành vi tương ứng.

Tài liệu tham khảo chính thức:

- [Nhận diện phiên bản Similarity Report](https://guides.turnitin.com/hc/en-us/articles/24045832575757-Which-version-of-the-Similarity-Report-am-I-using)
- [Điều hướng Enhanced Similarity Report](https://guides.turnitin.com/hc/en-us/articles/27395528629517-Navigating-the-new-enhanced-Similarity-Report)
- [New Similarity Report Resource Center](https://guides.turnitin.com/hc/en-us/articles/26563840865293-New-Similarity-Report-Resource-Center)

## 3. Design system

### 3.1. Bảng màu

Dùng các token sau làm màu chuẩn. Không thêm màu thương hiệu hoặc màu trạng thái mới tùy tiện.

| Token | Giá trị | Dùng cho |
|---|---|---|
| `page` | `#F4F6F8` | Nền vùng ứng dụng |
| `surface` | `#FFFFFF` | Vùng nội dung, bảng, panel và trường nhập |
| `surface-muted` | `#EDF1F4` | Nền phụ, hàng đang chọn và vùng thông tin trung tính |
| `text` | `#17212B` | Nội dung chính và tiêu đề |
| `text-muted` | `#536170` | Mô tả, nhãn phụ và metadata |
| `border` | `#D5DCE2` | Viền, phân cách và đường kẻ |
| `accent` | `#245C70` | Nút chính, liên kết, focus và điều hướng đang chọn |
| `accent-hover` | `#19485A` | Trạng thái hover của hành động chính |
| `success` | `#28634A` | Xác nhận thao tác thành công |
| `warning` | `#765B1E` | Cảnh báo cần chú ý nhưng không mang ý nghĩa kết luận |
| `error` | `#8B3434` | Lỗi thao tác hoặc lỗi tải dữ liệu |
| `match-1` | nền `#DCECF0`, viền `#47788A` | Đánh dấu nhóm nguồn hiển thị số 1 |
| `match-2` | nền `#F5EBCB`, viền `#9B7E36` | Đánh dấu nhóm nguồn hiển thị số 2 |
| `match-3` | nền `#E5E1F2`, viền `#71639A` | Đánh dấu nhóm nguồn hiển thị số 3 |
| `match-4` | nền `#DDEBDD`, viền `#557A57` | Đánh dấu nhóm nguồn hiển thị số 4 |
| `match-5` | nền `#F2DFE7`, viền `#966277` | Đánh dấu nhóm nguồn hiển thị số 5 |

Màu match chỉ phân biệt nguồn theo thứ tự nguồn thực tế đang hiển thị. Luôn kèm số/nhãn văn bản; không dùng màu làm tín hiệu duy nhất. Không gán màu dựa trên ngưỡng điểm, mức độ nghiêm trọng hoặc nhóm phân loại do backend không cung cấp. Khi có hơn năm nguồn đồng thời, có thể dùng lại màu theo chu kỳ nhưng phải giữ số nguồn; nếu việc tô màu gây nhầm, dùng một kiểu đánh dấu trung tính có số nguồn.

Không dùng gradient, hiệu ứng phát sáng, neon, kính mờ, đỏ/cam làm màu thương hiệu, hoặc màu gợi kết luận sai phạm. Màu trạng thái chỉ áp dụng cho trạng thái thao tác tương ứng.

### 3.2. Typography

- Dùng font sans-serif hệ thống hỗ trợ tiếng Việt: `system-ui`, sau đó `Segoe UI`, `Arial`, sans-serif.
- Không tải font ngoài hoặc dùng font trang trí.
- Cỡ chữ cơ sở: **16 px**, line-height **1.5**.
- Tiêu đề trang: **28 px**, weight **600**, line-height **1.25**.
- Tiêu đề khu vực: **20 px**, weight **600**, line-height **1.35**.
- Tiêu đề thành phần/Source Card: **16 px**, weight **600**.
- Văn bản tài liệu và trích đoạn nguồn: **16 px**, line-height **1.7**.
- Nhãn trường và nội dung thông thường: **14 px**, line-height **1.45**.
- Metadata/chú thích: **13 px**, line-height **1.4**, màu `text-muted`.
- Không dùng chữ in hoa toàn bộ cho tiêu đề hoặc nhãn dài. Không giảm nội dung dài dưới 14 px.

### 3.3. Kích thước, khoảng cách và đường nét

- Dùng lưới khoảng cách cơ sở **4 px**; các mức chuẩn: **4, 8, 12, 16, 24, 32 px**.
- Nội dung ứng dụng: chiều rộng tối đa mục tiêu **1440 px**, căn giữa; ở màn hình nhỏ dùng toàn bộ chiều rộng khả dụng.
- Header ứng dụng: cao mục tiêu **56 px**; tiêu đề trang nằm trong vùng nội dung, không lặp lại tên ứng dụng trong mỗi thanh công cụ.
- Sidebar điều hướng: rộng mục tiêu **240 px**, tối thiểu **216 px**, tối đa **264 px** trên desktop.
- Padding vùng nội dung: **24 px** desktop, **16 px** tablet, **12 px** mobile.
- Khoảng cách giữa các vùng chính: **24 px**; giữa các thành phần cùng nhóm: **12–16 px**; giữa nhãn và điều khiển: **4–8 px**.
- Đường viền: **1 px** `border`; bán kính góc chuẩn **4 px**. Không bo tròn thành viên thuốc các nút hoặc card.
- Nút và trường nhập: chiều cao mục tiêu tối thiểu **40 px**; vùng bấm tối thiểu **40 × 40 px**.
- Trang đọc kết quả có chiều rộng tài liệu mục tiêu tối thiểu **620 px** và panel nguồn tối thiểu **320 px** khi hai cột cùng hiển thị.
- Vùng đọc văn bản dài có chiều cao mục tiêu **560 px** trên desktop; có cuộn bên trong khi nội dung vượt quá chiều cao.

Các kích thước trên là mục tiêu thị giác. Khi vùng chứa Streamlit, sidebar mặc định hoặc viewport không cho phép đúng kích thước tuyệt đối, giữ thứ bậc nội dung và khả năng đọc; áp dụng fallback tại mục 10 và ghi nhận hạn chế, không tạo layout tràn ngang.

### 3.4. Trạng thái tương tác

- **Mặc định:** nền `surface`, chữ `text`, viền `border`.
- **Hover:** hành động chính dùng `accent-hover`; hàng chọn dùng `surface-muted`. Không chỉ thay đổi màu nếu trạng thái cần thiết còn khó nhận ra.
- **Focus:** đường viền ngoài **2 px** `accent`, offset **2 px**; focus phải thấy rõ khi dùng bàn phím.
- **Đang chọn:** dùng nền `surface-muted` hoặc `accent` nhạt, viền rõ và nhãn/biểu tượng trạng thái khi phù hợp.
- **Disabled:** giảm tương phản vừa phải, vẫn đọc được nội dung và giữ nhãn; không tạo cảm giác nút đang hoạt động.
- **Loading:** dùng trạng thái xử lý có sẵn của Streamlit, kèm mô tả hành động đang diễn ra.
- **Lỗi/thành công:** dùng màu trạng thái, biểu tượng/thông báo có nhãn chữ; không chỉ dựa vào màu.

### 3.5. Quy tắc thành phần dùng chung

- **Shell:** điều hướng ứng dụng ở sidebar trái; mục hiện tại có trạng thái chọn. Header ứng dụng chỉ chứa định danh sản phẩm dạng chữ, không dùng logo giả. Bốn mục điều hướng là Trang chủ / Lịch sử, Tạo lần kiểm tra, Kết quả tương đồng và Báo cáo; giữ nguyên các điều kiện hiển thị trang và dữ liệu đích.
- **Page header:** một tiêu đề trang, một mô tả ngắn tối đa hai dòng, hành động chính nếu trang có. Không lặp tiêu đề trong nhiều card.
- **Button:** nút chính dùng `accent`; nút phụ dạng viền hoặc chữ; nhãn là động từ cụ thể. Không có nút trang trí hoặc nút không gắn hành động.
- **Source Card:** nền trắng, viền mảnh, số nguồn rõ, thông tin có thật và trạng thái mở/đóng nhìn thấy được. Nội dung mặc định ngắn; mở rộng mới hiển thị metadata và trích đoạn có sẵn.
- **Document viewer:** vùng đọc có nền `surface`, giữ xuống dòng và khoảng trắng cần thiết, cuộn riêng nếu dài. Nội dung gốc không bị cắt hoặc âm thầm chuẩn hóa.
- **Match marker:** màu hỗ trợ phân biệt, số nguồn/nhãn chữ cho nhận diện; không chèn phần trăm vào văn bản tài liệu nếu không phải nội dung gốc.
- **Status notice:** một thông báo gọn cho rỗng, đang tải, không tìm thấy, dữ liệu thiếu hoặc lỗi. Hướng dẫn bước tiếp theo khi có thể.
- **Field:** nhãn hiển thị, trợ giúp ngắn khi cần, lỗi gần trường liên quan.
- Tránh card lồng card, bóng đổ đậm, emoji, icon trang trí, animation và bảng dùng cho nội dung văn xuôi.

## 4. Điều hướng và dữ liệu dùng chung

Bốn trang và thứ tự điều hướng chuẩn:

1. **Trang chủ / Lịch sử** — bắt đầu kiểm tra hoặc tìm lần kiểm tra đã lưu.
2. **Tạo lần kiểm tra** — nhập/dán hoặc tải tệp rồi gửi xử lý.
3. **Kết quả tương đồng** — đọc tài liệu và đối chiếu câu/đoạn với nguồn.
4. **Báo cáo** — xem lại dữ liệu tổng hợp của một lần kiểm tra đã lưu.

Luồng phổ biến: Trang chủ / Lịch sử → Tạo lần kiểm tra → Kết quả tương đồng → Báo cáo. Từ lịch sử có thể mở kết quả hoặc báo cáo cho đúng `selected_check_id`. Chuyển trang không được làm mất ID đã chọn. Khi ID đổi, phải tải dữ liệu mới theo ID đó và bỏ cache của ID cũ nếu cache không khớp. Không thay ID cụ thể bằng lần kiểm tra gần nhất.

Nguồn dữ liệu giao diện là service/repository hiện có. Không thêm endpoint, API, schema, thuật toán hoặc dữ liệu giả. Các trường điểm, trạng thái, số lượng, thứ tự nguồn, câu và trích đoạn phải dùng dữ liệu backend đã lưu/trả về.

## 5. Đặc tả Trang chủ / Lịch sử

**Mục tiêu:** mở lần kiểm tra mới nhanh chóng hoặc tìm lại một lần kiểm tra trước đó.

### Bố cục

- Page header: tiêu đề **Trang chủ / Lịch sử**, mô tả một dòng và nút chính **Kiểm tra mới**.
- Thanh tìm kiếm/lọc gọn nằm trên danh sách; tìm theo những trường repository hiện hỗ trợ. Bộ lọc nguồn đầu vào chỉ xuất hiện khi backend có dữ liệu tương ứng.
- Bảng/danh sách lịch sử chiếm phần lớn vùng nội dung. Không đặt dãy KPI phía trên.
- Mỗi bản ghi hiển thị tối đa các thông tin cần tìm: tên tệp hoặc mã lần kiểm tra, thời gian, nguồn đầu vào, trạng thái và tỷ lệ trùng lặp.
- Hành động mở kết quả và xóa đặt cạnh bản ghi hoặc trong cột hành động hẹp; xác nhận xóa trước khi gọi xóa.
- Xuất CSV chỉ dành cho dữ liệu lịch sử nếu chức năng hiện có. Không gọi CSV lịch sử là báo cáo chi tiết.

### Trạng thái và hành vi

- Rỗng: nói chưa có lịch sử và đưa ra hành động **Kiểm tra mới**; không tạo bản ghi giả.
- Tìm kiếm/lọc không có kết quả: thông báo không tìm thấy và cho xóa tiêu chí.
- Xóa: hiển thị bản ghi sắp xóa, hai lựa chọn **Xác nhận xóa** và **Hủy**; phản hồi kết quả thao tác.
- Mở kết quả/báo cáo: lưu đúng `selected_check_id`, xóa dữ liệu cache khác ID nếu cần, rồi điều hướng.
- Trường thiếu hiển thị `—`; không tự tính lại tỷ lệ.

## 6. Đặc tả Tạo lần kiểm tra

**Mục tiêu:** cung cấp tài liệu, xem nội dung sẽ gửi và bắt đầu xử lý.

### Bố cục

- Page header: tiêu đề **Tạo lần kiểm tra** và mô tả ngắn.
- Khu nhập chính theo hai cách được hỗ trợ: dán văn bản vào trường rộng hoặc tải tệp `.txt`/`.docx`. Hai lựa chọn có nhãn rõ, xếp dọc trên màn hình hẹp.
- Khu xem trước ngay dưới nguồn nhập, nền `surface`, tối đa **360 px** desktop và cuộn khi cần. Hiển thị nguyên văn đã nhập/trích xuất; không âm thầm trim, chuẩn hóa, sửa dấu câu hoặc cắt nội dung gửi đi.
- Thống kê số từ/ký tự chỉ hiển thị nếu ứng dụng hiện cung cấp chính xác các số đó; không tự thêm chỉ số nghiệp vụ.
- Nút **Bắt đầu kiểm tra** là hành động chính; vô hiệu hóa khi không có nội dung hợp lệ hoặc đang xử lý. Cho phép xóa nội dung/chọn lại tệp bằng thao tác rõ ràng nếu widget hiện có hỗ trợ.
- **Cấu hình nâng cao** mặc định thu gọn. Chỉ hiển thị các tham số thực sự được hỗ trợ hiện tại (ví dụ α, ngưỡng đánh dấu, Top-K) và giữ nguyên mặc định/cách truyền tham số đang có.

### Trạng thái và hành vi

- Chưa nhập: hướng dẫn dán hoặc chọn tệp.
- Tệp rỗng, sai định dạng hoặc không đọc được: nêu rõ vấn đề gần khu vực nhập; giữ nội dung còn dùng được khi có thể.
- Đang xử lý: khóa gửi lặp và hiển thị câu trạng thái ngắn.
- Thành công: lưu kết quả như luồng hiện có, đặt đúng ID lần kiểm tra vừa tạo và chuyển đến Kết quả tương đồng.
- Thất bại: thông báo tiếng Việt, giữ lại đầu vào nếu có thể, không hiển thị traceback.

## 7. Đặc tả Kết quả tương đồng

**Mục tiêu:** rà soát bằng chứng tương đồng trong một lần kiểm tra cụ thể. Đây là màn hình trọng tâm và Document Viewer phải là vùng lớn nhất.

### Header kết quả

- Hiển thị tên tệp hoặc nhãn văn bản đã nộp, mã lần kiểm tra và thời gian nếu có.
- Hiển thị **Tỷ lệ trùng lặp** lấy trực tiếp từ kết quả đã lưu; định dạng theo hàm chung, không tự tính/làm tròn lại.
- Đặt thông điệp ngay cạnh hoặc dưới tỷ lệ: **“Điểm tương đồng là chỉ số hỗ trợ rà soát, không phải kết luận tự động về hành vi đạo văn.”**
- Không thêm KPI, gauge hoặc biểu đồ. Các thông tin kỹ thuật khác nằm trong vùng phụ có thể thu gọn nếu hiện được backend cung cấp.

### Khu vực tài liệu và panel nguồn

- Desktop/tablet đủ rộng: Document Viewer ở cột trái khoảng **66%**, Similarity Panel ở cột phải khoảng **34%**; khoảng cách giữa hai cột **16 px**. Giữ tối thiểu chiều rộng mục tiêu tại mục 3.3.
- Document Viewer hiển thị toàn bộ văn bản gốc theo thứ tự, giữ xuống dòng; chiều cao tối đa ban đầu **560 px**, cuộn nội bộ nếu dài.
- Câu/đoạn chỉ được tô khi vị trí đã được ánh xạ chắc chắn trên văn bản gốc. Nếu offset chỉ áp dụng cho văn bản chuẩn hóa hoặc span không khớp, hiển thị văn bản gốc nguyên vẹn và liệt kê câu nghi ngờ riêng; không tô xấp xỉ.
- Đánh dấu phải có nhãn/số câu ngoài màu. Không nhúng điểm số vào thân văn bản.
- Similarity Panel liệt kê nguồn/thẻ nguồn theo thứ tự backend. Thẻ mặc định gọn; mở thẻ theo yêu cầu để đọc mã nguồn, metadata và trích đoạn thực tế.
- Nếu một câu liên kết nhiều nguồn, hiển thị đủ các nguồn liên quan. Không tự chọn nguồn duy nhất hoặc tạo thứ hạng mới.
- Chọn câu trong danh sách điều khiển Streamlit làm nguồn/các nguồn tương ứng hiện rõ trong panel. Chọn nguồn làm nổi bật câu liên quan khi quan hệ có thật. Nếu không có quan hệ lưu trữ, không giả lập đồng bộ.
- Panel có thể thu gọn chỉ khi thao tác ổn định trong phiên bản Streamlit đang dùng. Nếu không, giữ panel dưới dạng vùng mở rộng trên màn hình hẹp.
- Trích đoạn nguồn chỉ dùng `reference_text` có thật. Không tạo URL, tên nguồn, toàn văn nguồn, vị trí hoặc số liệu không tồn tại.

### Trạng thái

- Chưa chọn lần kiểm tra: hướng dẫn mở một lượt từ Lịch sử.
- Không tìm thấy ID: thông báo lượt có thể đã bị xóa và điều hướng về Lịch sử.
- Không có câu nghi ngờ: báo trạng thái rõ ràng; không tạo vùng highlight.
- Câu không có match: vẫn hiển thị câu, ghi `—` hoặc thông báo không có nguồn đã lưu.
- Không thể tô an toàn: giữ bản gốc, hiển thị câu nghi ngờ riêng cùng nguồn nếu có.
- Không tải được dữ liệu: thông báo thân thiện, không hiện exception.

## 8. Đặc tả Báo cáo

**Mục tiêu:** xem lại một lần kiểm tra đã lưu theo bố cục tổng hợp, dễ đọc.

- Hiển thị mã lần kiểm tra, thời gian, tên tệp/loại đầu vào và trạng thái theo dữ liệu thật; thiếu trường thì `—`.
- Làm rõ **Tỷ lệ trùng lặp** và hiển thị thông điệp giải thích bắt buộc: **“Điểm tương đồng là chỉ số hỗ trợ rà soát, không phải kết luận tự động về hành vi đạo văn.”**
- Hiển thị số câu nghi ngờ/tổng số câu và nguồn nếu các số đó đã được lưu. Không tính lại số liệu.
- Liệt kê câu nghi ngờ theo đúng thứ tự kết quả; dưới mỗi câu hiển thị các nguồn và `reference_text` thực tế có liên quan.
- Hiển thị danh sách nguồn thực tế với metadata đang có; thiếu metadata dùng `—`.
- Có đường dẫn **Mở kết quả tương đồng** giữ nguyên `selected_check_id`.
- Không thêm xuất PDF/DOCX, in, biểu đồ hoặc nút không có hành động. CSV lịch sử không phải chức năng xuất báo cáo.
- Nếu không có ID, ID không tồn tại hoặc dữ liệu thiếu, chỉ rõ trạng thái và đưa người dùng về Lịch sử khi phù hợp.

## 9. Ngôn ngữ và hiển thị dữ liệu

### Thuật ngữ chuẩn

| Khái niệm | Nhãn dùng trong UI |
|---|---|
| Similarity score | Tỷ lệ trùng lặp |
| Matched sources | Nguồn trùng khớp |
| Matched passage | Đoạn tương đồng |
| Suspected sentence | Câu nghi ngờ |
| Check run | Lần kiểm tra |
| New check | Kiểm tra mới |
| History | Lịch sử |
| Results | Kết quả tương đồng |
| Report | Báo cáo |
| Advanced settings | Cấu hình nâng cao |
| Analysis details | Chi tiết phân tích |
| Document viewer | Vùng đọc tài liệu |
| Source card | Thẻ nguồn |

Dùng tiếng Việt có dấu xuyên suốt. Không dùng “đạo văn”, “gian lận”, “vi phạm” làm nhãn trạng thái hoặc kết luận về người dùng. Câu giải thích bắt buộc tại trang kết quả và báo cáo là:

> Điểm tương đồng là chỉ số hỗ trợ rà soát, không phải kết luận tự động về hành vi đạo văn.

### Quy tắc dữ liệu

- Điểm số, tỷ lệ, số lượng, nhãn, trạng thái, thứ tự nguồn và nội dung trích dẫn lấy nguyên tắc từ dữ liệu thật.
- Không suy diễn mức độ nghiêm trọng, không tự tính tỷ lệ theo nguồn, không phân loại theo ngưỡng UI, không tự xếp hạng lại.
- Không làm tròn khác với quy tắc định dạng chung: tỷ lệ hiển thị tối đa **2 chữ số thập phân**, dùng dấu phẩy thập phân; giá trị chưa có/không hợp lệ hiển thị `—`.
- Thời gian dùng định dạng `dd/mm/yyyy, HH:MM` khi parse được; nếu thiếu hiển thị `—`.
- Trường thiếu, `None`, `NaN`, `null` hoặc chuỗi rỗng hiển thị `—` hoặc thông báo rỗng phù hợp.
- Phân biệt chưa có dữ liệu, đang tải, đang xử lý, xử lý thất bại, không tìm thấy bản ghi và hoàn tất không có câu nghi ngờ.
- Nội dung gốc giữ nguyên. Không dùng nội dung chuẩn hóa thay bản gốc nếu làm thay đổi văn bản hoặc vị trí.

## 10. Responsive và giới hạn Streamlit

- **Rộng từ 1200 px:** sidebar mục tiêu 240 px; kết quả dùng hai cột tài liệu/panel nguồn nếu đạt chiều rộng tối thiểu.
- **768–1199 px:** sidebar thu gọn hoặc dùng cơ chế điều hướng Streamlit; kết quả có thể giảm tỷ lệ panel còn 30%, nhưng tài liệu phải giữ ít nhất 60% chiều rộng. Nếu không đạt kích thước tối thiểu, chuyển panel xuống dưới tài liệu.
- **Dưới 768 px:** một cột, thứ tự nội dung là header/tỷ lệ → tài liệu → câu đang chọn → nguồn; không đặt hai panel cạnh nhau. Điều hướng dùng sidebar thu gọn hoặc menu Streamlit có sẵn.
- **Bảng lịch sử:** cho phép cuộn ngang trong vùng riêng nếu viewport hẹp; ưu tiên giữ thông tin nhận diện, thời gian, tỷ lệ và thao tác.
- Không để menu, panel, bảng hoặc thông báo che nội dung chính. Không ép tài liệu thành cột hẹp.

Streamlit không bảo đảm bố cục pixel tuyệt đối, đồng bộ cuộn giữa hai widget, tương tác nhấp trực tiếp vào HTML tĩnh, anchor tới offset trong text area, hoặc sidebar tùy biến hoàn toàn. Khi widget hiện tại không hỗ trợ ổn định:

1. Dùng `selectbox`, danh sách nút có nhãn hoặc `expander` để chọn câu/nguồn.
2. Đưa panel nguồn xuống dưới tài liệu trên viewport hẹp.
3. Giữ nguyên văn bản và cung cấp danh sách câu nghi ngờ riêng nếu highlight không an toàn.
4. Không tuyên bố có cuộn/điều hướng tự đồng bộ nếu chỉ thay đổi session state.
5. Ghi nhận giới hạn trong báo cáo triển khai; không thêm JS/framework để mô phỏng tương tác chưa được hỗ trợ.

## 11. Tiếp cận, bảo mật và xử lý lỗi

- Đảm bảo tương phản chữ/nền dễ đọc; mọi trạng thái màu phải có nhãn hoặc hình thức nhận biết khác.
- Trường nhập có label; lỗi gần trường liên quan; thành phần có thể dùng bằng bàn phím và có focus rõ.
- Nội dung người dùng, tệp tải lên, tên nguồn và trích đoạn phải được escape bằng `html.escape` trước khi nhúng vào HTML. Ưu tiên widget văn bản Streamlit không dùng HTML tùy biến.
- Không ghép nội dung người dùng vào HTML/CSS/JavaScript chưa escape; không tin HTML trong tài liệu tải lên.
- Không hiển thị traceback, đường dẫn máy, secrets hoặc dữ liệu nội bộ.
- Thông báo lỗi bằng tiếng Việt, nêu điều xảy ra và bước tiếp theo nếu biết.

## 12. Phạm vi kỹ thuật

- Giữ Python + Streamlit, `st.navigation`, service/repository và session state hiện tại.
- Chỉ điều chỉnh lớp giao diện/điều hướng khi phase triển khai cho phép.
- Không thêm React, Next.js, JavaScript framework, API HTTP, thư viện hoặc service mới nếu chưa được phê duyệt.
- Không thay đổi database/schema, parser, mô hình, thuật toán, công thức điểm, ngưỡng backend, tập tham chiếu hoặc logic nghiệp vụ để bắt chước tham chiếu.
- Không tạo nguồn, câu, điểm, URL, báo cáo hoặc tương tác mẫu trong luồng thật.
- Hành động xóa phải xác nhận. Thao tác bất đồng bộ phải có phản hồi đang chạy, thành công hoặc thất bại.

## 13. Checklist nghiệm thu

### Shell và design system

- [ ] Bốn mục điều hướng dùng đúng tên, chỉ đến trang đã triển khai và thể hiện trang hiện tại.
- [ ] Sidebar, header, typography, màu, khoảng cách, viền và focus thống nhất theo mục 3.
- [ ] Không có thương hiệu/tài sản Turnitin, gradient, card lồng, emoji hoặc panel trang trí.
- [ ] Đổi trang không làm mất `selected_check_id`; dữ liệu khớp đúng ID.

### Trang chủ / Lịch sử

- [ ] Danh sách là nội dung chính; không lặp KPI.
- [ ] Tìm kiếm/lọc chỉ dùng trường backend hỗ trợ.
- [ ] Tỷ lệ và metadata không bị tính lại; giá trị thiếu là `—`.
- [ ] Mở kết quả/báo cáo giữ đúng ID.
- [ ] Xóa có xác nhận và trạng thái thành công/thất bại.
- [ ] Rỗng và không tìm thấy có hướng dẫn tiếp theo; CSV chỉ xuất lịch sử.

### Tạo lần kiểm tra

- [ ] Dán văn bản và tải TXT/DOCX theo parser hiện có.
- [ ] Preview không làm sai lệch văn bản được gửi.
- [ ] Rỗng, tệp lỗi và trạng thái xử lý có phản hồi rõ.
- [ ] Cấu hình nâng cao giữ nguyên tham số/default/luồng xử lý hiện có.
- [ ] Gửi thành công điều hướng đến đúng kết quả vừa tạo; lỗi không lộ nội bộ.

### Kết quả tương đồng

- [ ] Văn bản gốc là vùng lớn nhất; nội dung/đoạn văn đúng thứ tự.
- [ ] Tỷ lệ lấy từ dữ liệu đã lưu và có thông điệp giải thích.
- [ ] Highlight chỉ hiện khi ánh xạ chính xác; fallback không đánh dấu sai.
- [ ] Mỗi câu/source được chọn chỉ liên kết khi quan hệ có trong dữ liệu.
- [ ] Thẻ nguồn hiển thị metadata/trích đoạn thực tế; không tạo nguồn hoặc URL giả.
- [ ] Nhiều nguồn cho một câu đều được thể hiện; panel responsive không ép hẹp tài liệu.
- [ ] Rỗng, thiếu dữ liệu, ID không tồn tại và lỗi tải được phân biệt.

### Báo cáo

- [ ] Báo cáo tải theo đúng `selected_check_id`, không thay bằng lượt gần nhất.
- [ ] Thông tin, điểm, câu và nguồn lấy từ bản ghi đã lưu; thiếu dữ liệu là `—`.
- [ ] Câu nghi ngờ và đoạn nguồn theo đúng dữ liệu/thứ tự.
- [ ] Có thông điệp giải thích và liên kết về Kết quả tương đồng cùng ID.
- [ ] Không có PDF/DOCX/in hoặc nút xuất giả khi chưa có chức năng thật.

### Chung

- [ ] Nội dung UI tiếng Việt có dấu, thuật ngữ nhất quán.
- [ ] Không kết luận đạo văn, gian lận hoặc vi phạm.
- [ ] Nội dung người dùng/nguồn an toàn khi render; không lộ traceback.
- [ ] Desktop, tablet, mobile không tràn ngang hoặc che nội dung chính.
- [ ] Không có nút chết, liên kết giả, dữ liệu mẫu trong luồng thật hoặc thay đổi nghiệp vụ ngoài phạm vi.
