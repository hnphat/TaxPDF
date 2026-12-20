# TaxPDF
Người dùng Windows xử lý hồ sơ PDF ngay trên máy. Giả định Windows x64, giao diện Việt, OCR Việt và Anh, Word ưu tiên chữ sửa được. Xoay từng trang theo chiều đọc, giữ nguyên thứ tự trang.
1. Tách theo số trang và gộp theo thứ tự chọn. Kiểm tra số trang, nội dung và chống ghi đè.
2. Trích chữ, OCR, tìm chuỗi, tô sáng, DOCX và xoay. Kiểm tra bằng mẫu có chữ, ảnh và trang ngược.
3. Giao diện Qt, kéo chọn chữ, sao chép, báo tiến độ, hủy, lưu riêng. Kiểm tra bằng Qt ngoài màn hình.
4. Đóng gói Windows và kiểm tra khởi động.
Không đặt hạn mức trang hay dung lượng đầu vào. Tài nguyên máy và định dạng đầu ra có giới hạn. Không cam kết nhận dạng hoàn hảo, giữ nguyên bảng phức tạp hay khôi phục tài liệu hỏng.
## Thiết kế
Segoe UI 14 px, tiêu đề 20 px, nền #eef2f6, mực #172c40, xanh ngọc #087969. Biểu tượng nét 18 px. Khoảng cách 8/16/24 px. Thanh trái 188 px, bên phải 294 px, trang giữa co giãn. Nút chính xanh, thao tác phụ trắng, vùng tìm thấy vàng.

## Đã xác nhận
Windows x64 ngoại tuyến, OCR Việt và Anh. Word ưu tiên chữ, ngắt trang và ảnh đối chiếu tùy chọn. Người dùng giao tự hoàn thiện giao diện. Kiểm tra cửa sổ Qt gốc thay cho trình duyệt vì sản phẩm là ứng dụng desktop.

| Thành phần | Mẫu HTML | Kết quả Qt và điều chỉnh |
|---|---|---|
| Thanh trái | 188 px | Giữ 188 px và thêm biểu tượng cho từng lệnh |
| Vùng đọc | Giấy trắng trên nền nhạt | Hiển thị PDF thật, cho cuộn hai chiều khi cửa sổ hẹp |
| Tìm kiếm | 294 px | Giữ chiều rộng, ngắt dòng và tắt cuộn ngang danh sách |
| Điều hướng | Số trang nằm giữa hai mũi tên | Ẩn nút tăng giảm thừa trong ô nhập số trang |
| Mở PDF | Nút xanh ở thanh trái | Thêm vùng thả tệp khi trống và sửa màu nền của nút giữa |
| Tiếng Việt | Segoe UI | Qt offscreen thiếu font, kiểm tra lại bằng trình hiển thị Windows với cửa sổ ẩn |

Ảnh kiểm thử trong home.png, reader.png và small.png. Đã chạy test_pdf.py với tài liệu 1.000 trang và mẫu ảnh bốn hướng, test_ui.py và kiểm tra bản đóng gói bằng --selftest.


## Bản cập nhật 2
- Giữ bố cục Word bằng nền trang và hộp chữ sửa được, tùy chọn ảnh toàn trang và hai chế độ văn bản. test_layout.py kiểm tra hai kiểu giữ bố cục. Ảnh xem trước trong Word nằm ở checks/preview1.png và checks/preview2.png. Thử xuất từ Word ngược sang PDF bị treo, đã dùng ảnh xem trước thay thế.
- Cuộn liên tục, tải trang đang xem và trang lân cận. Tìm kiếm màu xanh, tô thủ công màu vàng. test_ui.py kiểm tra cuộn, zoom, hoàn tác, lưu và đọc lại màu chú thích trên hai trang. Xem scroll.png.
- Chạy lại test_pdf.py và --selftest trên bản đóng gói, xác minh ZIP v2.


## Bản cập nhật 3
- Chuyển đầu ra mặc định sang đoạn và bảng Word, chữ đen nền trắng. Bỏ hộp chữ theo dòng. Chế độ liền mạch để Word tự phân trang.
- Tham khảo lựa chọn Editable copy trong tài liệu FineReader 15. Mã xử lý độc lập với ABBYY.
- test_layout.py kiểm tra chữ trắng nguồn, đoạn nhiều dòng, hai bảng, ảnh, trang ngang và chế độ liền mạch. Mẫu ở checks/v3/final. Microsoft Word đọc được 4 trang, 2 bảng, 0 hình nổi, màu chữ 0 và cho phép chèn chữ trong thân văn bản. Đã chạy test_pdf.py, --selftest và kiểm tra ZIP.
- Bản chạy dist/v3/TaxPDF/TaxPDF.exe giữ riêng với phiên cũ.

## Bản cập nhật 4
- Đọc lại ảnh nếu lớp chữ gần như hoàn toàn ẩn. scan_reader.py xử lý nghiêng, đường chấm, lưới, ô gộp, vùng chữ ký. Tọa độ xem và tô sáng được chuyển về hệ trang nguồn.
- Đã kiểm thử test_scans.py, test_layout.py, test_pdf.py, test_ui.py, TaxPDF.exe --selftest và kiểm tra ZIP. Kiểm tra thủ công bằng Word trên mẫu 2 trang có 3 bảng. Không đưa hồ sơ thực vào dữ liệu kiểm thử hay bản phân phối.
- Giới hạn còn lại gồm lỗi dấu, từ dính, ô gộp phức tạp và số liệu cần người đọc đối chiếu. Bản V4 nằm ở dist/v4/TaxPDF.


## Bản cập nhật 5
- Tách PDFium ra luồng riêng giữ tệp mở. Đo 32 trang đầu, cập nhật kích thước còn lại theo lô. Nạp trước theo hướng cuộn. OCR chỉ bắt đầu khi dừng và không chặn việc dựng ảnh. Tối đa 4 tiến trình, chuyển từng trang PDF nén và ghép kết quả theo thứ tự. Loại bỏ việc đọc lại danh sách đoạn Word ở mỗi lần ngắt trang.
- Đã chạy test_view_speed.py (1.200 trang, đổi khổ, cuộn nhanh, nhận dạng bị chặn, đổi tệp và zoom), test_ui.py, test_scans.py, test_layout.py và test_pdf.py. Bản dist/v5/TaxPDF/TaxPDF.exe --selftest trả 0. ZIP đã kiểm tra CRC.
- Mẫu tổng hợp trong bench_speed.py. Đối chiếu bằng --old với mã cũ ở checks/perf. Trên 32 trang dùng cùng ảnh scan, trang 2–4 từ 0,864–0,895 giây xuống khoảng 0,001 giây khi đã nạp trước. Thời gian đo đến khi có ảnh trong Qt, chưa tính thời gian quét màn hình. Nhảy trang 4 tới 16 từ 0,85 xuống 0,14 giây. Xuất 8 trang scan (--export) từ 7,594 xuống 3,744 giây.
- bench_text.py chạy xen kẽ 3 lần mỗi bản với 1.000 trang, mỗi trang một dòng. Trung vị V4 2,458 giây, V5 1,509 giây. Thời gian thực tế phụ thuộc CPU, bộ nhớ, ảnh, độ phức tạp và tải nền.

