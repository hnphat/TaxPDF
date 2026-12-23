# TaxPDF cho Windows x64

Chạy **TaxPDF.exe** trong thư mục đã giải nén. Giữ nguyên thư mục `_internal` bên cạnh. Bản chạy sẵn nằm trong `dist/v5/TaxPDF` của dự án. Không cần cài Python, Word hay Tesseract. OCR dùng dữ liệu Việt và Anh lưu cục bộ.

## Xem tài liệu dài và xuất Word trong V5

- Trình xem PDFium giữ tệp mở, tải các trang đang xem trước, sau đó nạp tối đa 6 trang theo hướng cuộn và 2 trang phía ngược lại. Bộ nhớ đệm ảnh giới hạn 96 MiB, ngoài các ảnh đang hiển thị và bộ nhớ của các thư viện. Với hồ sơ nhiều khổ giấy, kích thước các trang sau 32 trang đầu được cập nhật ở nền.
- Có thể tiếp tục cuộn khi chương trình đang nhận dạng chữ. Khi dừng trên trang quét, chờ nhận dạng hoàn tất trước khi chọn chữ, sao chép hoặc tô vàng. Nhảy xa hoặc phóng to trang có ảnh lớn vẫn cần thời gian dựng ảnh.
- Tìm kiếm và xuất Word có thể dùng tối đa 4 tiến trình OCR theo CPU và RAM khả dụng, giữ thứ tự trang nguồn. Quá trình khởi động OCR lần đầu có thể mất vài giây. Phần mềm dùng lại chữ đã đọc khi xem, tìm kiếm và chuyển Word trong cùng phiên.

## Bản quét

- Chọn **Xuất Word → Giữ bố cục · sửa theo đoạn và bảng Word**. Trang có ảnh phủ rộng kèm phần lớn chữ ẩn được tự nhận dạng lại từ ảnh. Với trang chữ hiển thị đúng, giữ chế độ mặc định. Bật **Luôn dùng OCR** khi cần đọc lại cả chữ hiển thị.
- TaxPDF dùng OpenCV để cân thẳng phần ảnh khi nhận dạng, tìm đường kẻ, tách vùng gộp và giảm nhiễu từ đường chấm. Bảng được chuyển thành ô Word khi xác định được lưới. Bản quét nghiêng nhiều, nền phức tạp hoặc bảng thiếu đường kẻ vẫn có thể lệch.
- Khi phát hiện vùng dấu đỏ ở cuối trang, chế độ giữ bố cục có thể giữ nguyên cả vùng cuối trang dưới dạng ảnh, gồm cả chữ in gần chữ ký. Đối chiếu số liệu, tên riêng, mốc thời gian và nội dung chữ viết tay với bản gốc trước khi sử dụng.
- Mô hình tiếng Việt [tessdata_best](https://github.com/tesseract-ocr/tessdata_best) đặt tại tessdata/quality/vie.traineddata. Tệp được đóng gói cục bộ, không cần tải thêm khi chạy. Tốc độ nhận dạng thay đổi theo mật độ chữ, kích thước trang, số ô gộp và CPU.

## Sử dụng

- **Giới thiệu** bên cạnh **Liên hệ** cung cấp thông tin phiên bản, thư viện, văn bản giấy phép ngoại tuyến, cách liên hệ về mã nguồn, bảo mật và khuyến cáo sử dụng.
- Trước khi tạo bản mới, TaxPDF tìm dấu hiệu chữ ký số ở từng PDF đầu vào. Nếu có cảnh báo, chọn **Hủy** để dừng hoặc **Tiếp tục** để xuất bản mới. Giữ tệp gốc để xác thực bằng công cụ chuyên dụng. TaxPDF không kiểm định chữ ký và có thể bỏ sót chữ ký trên tệp không chuẩn.

- **Giảm dung lượng PDF** nằm dưới **Chỉnh hướng**. Kéo thanh trượt từ **1** (nén nhẹ) đến **10** (nén tối đa), rồi chọn nơi lưu bản mới. Mức **5** mặc định cân bằng độ rõ và dung lượng. Với bản quét có chữ nhỏ, hãy thử mức **7–8** trước khi tăng lên **10**. Nếu tệp sau nén không nhỏ hơn, TaxPDF lưu bản sao nguyên gốc và thông báo. Các vùng tô chưa lưu không có trong bản nén.
- Khi nén, thanh tiến trình hiển thị giai đoạn, số trang, phần trăm ước tính và thời gian đã chạy. Chọn **Dừng** để hủy và bỏ tệp tạm. TaxPDF giữ lớp văn bản có sẵn. PDF đã tối ưu hoặc chứa nhiều dữ liệu ngoài ảnh có thể giảm ít. Hãy kiểm tra độ rõ của chữ nhỏ và con dấu trước khi sử dụng bản nén.

- Mở PDF bằng Ctrl+O, kéo thả một tệp hoặc thả tệp lên biểu tượng chương trình. Cuộn chuột để xem liên tiếp các trang. Chỉ các trang gần khung nhìn được dựng ảnh. Chờ nhận dạng chữ trên trang quét trước khi chọn. Dùng PgUp, PgDown hoặc nhập số trang. Nút − và + thu phóng.
- **Tách PDF** nhận số trang tối đa mỗi phần. Ví dụ 5 trang chia theo 2 sẽ được 3 tệp. Chọn thư mục trống để tránh trùng tên. Khi dừng, các phần đã lưu vẫn còn.
- **Gộp PDF** nhận nhiều tệp. Kéo các dòng lên xuống để đổi thứ tự trước khi lưu. Có thể thả nhiều PDF trực tiếp vào cửa sổ.
- **Chỉnh hướng** tự xét từng trang theo hướng chữ hoặc thử đọc ảnh theo bốn chiều. Xem lại kết quả, nhất là với ảnh ít chữ. Có thể xoay tay một trang hoặc cả tệp. Mở lại bản đã xoay trước khi tìm hoặc xuất Word. Chức năng này không chỉnh nghiêng nhẹ.
- **Xuất Word → Giữ bố cục · sửa theo đoạn và bảng Word** là lựa chọn mặc định. Chữ đen trên nền trắng, các dòng cùng đoạn được ghép để Word tự xuống dòng. Nhấn Ctrl+A rồi Ctrl+C trong Word để sao chép cả văn bản và bảng. Chữ không nằm trong các khung riêng.
- **Văn bản liền mạch · Word tự phân trang** dành cho việc biên tập toàn văn. Chế độ này bỏ ngắt trang nguồn, chuyển nội dung bảng thành chữ. **Văn bản kèm ảnh đối chiếu OCR** giữ ngắt trang và ảnh đối chiếu.
- **Giữ nguyên hình ảnh trang** giữ hình thức và màu của bản gốc, không sửa được chữ. Ở các chế độ khác, nếu không đọc được chữ thì trang đó được giữ dạng ảnh và có thông báo khi xuất xong.
- Bố cục Word có thể thay đổi khi tự xuống dòng, thay phông hoặc nhận dạng OCR. Bảng có đường kẻ rõ được chuyển thành bảng Word nếu phát hiện được lưới. Cột báo, ô gộp, hình nền, con dấu, chữ xoay, ảnh chồng chữ và bảng không kẻ có thể bị mất hoặc sai vị trí. Kiểm tra lại tệp trước khi sử dụng. TaxPDF xử lý độc lập, không cần cài ABBYY.
- **Tìm kiếm** bằng Ctrl+F, nhập cụm từ và Enter. Kết quả hiển thị màu xanh. Chọn một dòng để cuộn đến kết quả.
- **Tô vàng** bằng cách kéo chọn các từ trong một trang rồi nhấn Ctrl+H hoặc nút Tô vàng vùng chọn. Lặp lại trên các trang khác. Ctrl+Z hoàn tác lần tô gần nhất. Bấm Ctrl+S hoặc Lưu PDF tô sáng để tạo PDF mới với chú thích màu vàng. Muốn lưu cả kết quả tìm kiếm, chọn Kèm mọi kết quả tìm kiếm. Khi bắt đầu tô thủ công, ứng dụng tự bỏ chọn tùy chọn đó. Khi cần xuất Word kèm phần đã tô, lưu PDF rồi mở lại bản mới trước.
- Kéo khung qua các từ cần lấy và bấm Ctrl+C hoặc **Sao chép chữ**. Nếu chưa chọn, sẽ chép cả trang. Nhấp vào khoảng trắng để bỏ chọn.
- Bật **Luôn dùng OCR** khi PDF có lớp chữ sai hoặc ảnh chưa được đọc. Chế độ này chậm hơn. Hãy đối chiếu tên riêng, số tiền, mã số và dấu tiếng Việt với bản gốc. Không có bảo đảm nhận dạng chính xác mọi nét chữ hoặc hình mờ.

## Giới hạn vận hành

Chọn tên mới khi lưu. Tệp PDF đang khóa cần được mở khóa trước. Nên giữ bản gốc, đặc biệt với hồ sơ có chữ ký số. Không sửa nguồn trong khi làm việc. Ứng dụng không đặt giới hạn dung lượng hay số trang đầu vào. Dung lượng đĩa, RAM, giới hạn PDF và DOCX vẫn áp dụng. Xem và đọc theo trang, giữ tối đa 48 trang chữ trong bộ nhớ đệm. Ảnh gốc dùng cho OCR tối đa 12 triệu điểm ảnh trước bước tách dòng. Kết quả tìm kiếm, bản gộp và tài liệu Word chiếm bộ nhớ theo nội dung. Với hồ sơ lớn, nên tách trước khi xuất Word có ảnh. Nút Dừng kiểm tra giữa các trang, phần hoặc tệp.

## Phát triển

Dùng Python 3.10 x64 trên Windows từ thư mục mã nguồn.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe test_pdf.py
.\.venv\Scripts\python.exe test_layout.py
.\.venv\Scripts\python.exe test_scans.py
.\.venv\Scripts\python.exe test_ui.py
.\.venv\Scripts\python.exe test_view_speed.py
.\.venv\Scripts\python.exe app.py
.\build.cmd
```

Bài thử giao diện dùng clipboard. Kiểm tra bản đóng gói bằng `TaxPDF.exe --selftest` với mã thoát 0 khi OCR, tìm và xuất DOCX chạy được. Lệnh build tạo lại dist/v5/TaxPDF, không lưu hồ sơ vào đó.

Thư viện chính gồm PySide6, PyMuPDF, python-docx và dữ liệu [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast). Xem giấy phép từng thành phần trước khi phân phối, đặc biệt [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright).



