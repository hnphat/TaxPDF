from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton,
                               QTabWidget, QTextBrowser, QVBoxLayout, QWidget)


ROOT = Path(__file__).resolve().parent
EMAIL = 'hnphat@gdt.gov.vn'


class AboutDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Giới thiệu TaxPDF')
        self.resize(680, 475)
        self.setStyleSheet("""
            QTabWidget::pane {border:1px solid #d6e0e7}
            QTabBar::tab {padding:10px 12px;color:#577085;background:#eef2f6}
            QTabBar::tab:selected {color:#04675b;background:#e3f5f0;border-bottom:2px solid #087969}
            QTextBrowser {border:0;padding:10px}
        """)
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 18, 20, 16)
        box.setSpacing(14)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(parent.windowIcon().pixmap(48, 48))
        header.addWidget(logo)
        header.addSpacing(6)
        header.addWidget(QLabel('<b style="font-size:20px">TaxPDF</b><br>Ứng dụng quản lý tệp PDF'))
        header.addStretch()
        header.addWidget(QLabel('Phiên bản 1.0  ·  Miễn phí'))
        box.addLayout(header)
        tabs = QTabWidget()
        box.addWidget(tabs, 1)

        def section(name, body):
            view = QTextBrowser()
            view.setHtml(body)
            tabs.addTab(view, name)

        section('Giới thiệu', f"""
            <h3>Ứng dụng hỗ trợ xử lý tài liệu</h3>
            <p>TaxPDF giúp bạn đọc, tìm kiếm, tách, gộp, chỉnh hướng, giảm dung lượng
            và tô sáng PDF. Bạn có thể nhận dạng chữ trên bản quét và xuất tài liệu sang Word.</p>
            <p><b>Tác giả sáng kiến</b><br>Huỳnh Ngọc Phát<br>{EMAIL}</p>
            <p>TaxPDF sử dụng các thành phần mã nguồn mở. Quyền tác giả của từng thành phần
            thuộc về chủ sở hữu tương ứng. Xem các mục <b>Thư viện</b> và <b>Giấy phép</b>
            để đọc thông tin bản quyền ngay trên máy.</p>""")
        section('Thư viện', """
            <h3>Thành phần chính và giấy phép</h3>
            <p><b>PyMuPDF / MuPDF</b> · Artifex Software · GNU AGPL v3 hoặc giấy phép thương mại.</p>
            <p><b>Qt 6, PySide6 và Shiboken6</b> · The Qt Company và cộng tác viên · GNU LGPL v3.
            Người dùng có quyền thay thế các thư viện liên kết động theo điều kiện LGPL.</p>
            <p><b>PDFium và pypdfium2</b> · BSD, Apache 2.0 và giấy phép phụ thuộc.</p>
            <p><b>Tesseract OCR, tessdata_fast, tessdata_best</b> · Apache 2.0.</p>
            <p><b>OpenCV</b> · Apache 2.0 · <b>opencv-python</b> · MIT · <b>FFmpeg</b> · LGPL v2.1.</p>
            <p><b>Python</b> · PSF · <b>NumPy và lxml</b> · BSD · <b>python-docx</b> · MIT.</p>
            <p>Các thành phần Microsoft Visual C++ Runtime đi kèm có điều khoản riêng của Microsoft.</p>""")
        licenses = QWidget()
        layout = QVBoxLayout(licenses)
        choices = QComboBox()
        choices.setAccessibleName('Chọn giấy phép')
        text = QTextBrowser()
        layout.addWidget(choices)
        layout.addWidget(text, 1)
        tabs.addTab(licenses, 'Giấy phép')
        choices.addItem('TaxPDF · MIT cho phần mã riêng của dự án', str(ROOT/'LICENSE'))
        for path in sorted((ROOT/'licenses').glob('*.txt')):
            choices.addItem(path.stem, str(path))

        def show_license():
            try:
                text.setPlainText(Path(choices.currentData()).read_text(encoding='utf-8-sig'))
            except (OSError, UnicodeError):
                text.setPlainText('Không đọc được giấy phép. Vui lòng kiểm tra bộ cài TaxPDF.')

        choices.currentIndexChanged.connect(show_license)
        show_license()
        section('Mã nguồn', f"""
            <h3>Tiếp cận mã nguồn</h3>
            <p>Để yêu cầu mã nguồn tương ứng với bản TaxPDF đang dùng, hướng dẫn đóng gói
            hoặc mã nguồn thư viện, hãy liên hệ đơn vị cung cấp bản cài hoặc
            <b>{EMAIL}</b>. Ghi rõ phiên bản 1.0 và ngày nhận bộ cài.</p>
            <p>Không đính kèm hồ sơ nghiệp vụ, thông tin người nộp thuế hoặc dữ liệu cá nhân.</p>
            <p>Giấy phép MIT của mã riêng TaxPDF không thay thế các điều khoản áp dụng
            cho thư viện và bản phân phối kết hợp. Xem AGPL-3.0 và LGPL-3.0 trong mục Giấy phép.</p>""")
        section('Bảo mật', """
            <h3>Dữ liệu được xử lý trên máy</h3>
            <p>Các thao tác PDF, nhận dạng chữ và xuất Word hoạt động ngoại tuyến.
            TaxPDF không tự động tải tài liệu lên máy chủ để xử lý.</p>
            <p>Khi lưu kết quả, ứng dụng có thể tạo tệp tạm trong thư mục đích.
            Nếu chọn thư mục đồng bộ, dịch vụ đồng bộ trên máy có thể tải tệp lên mạng.</p>
            <p>Khi bạn sao chép văn bản, nội dung được đưa vào bộ nhớ tạm của hệ điều hành.
            Lịch sử hoặc đồng bộ clipboard có thể lưu lại nội dung này.</p>
            <p>Chỉ lưu và chia sẻ tài liệu ở nơi được phép theo quy định của cơ quan.
            Không gửi hồ sơ nhạy cảm qua email hỗ trợ.</p>""")
        section('Khuyến cáo', """
            <h3>Giữ bản gốc và đối chiếu kết quả</h3>
            <p>Nhận dạng chữ, xuất Word và chỉnh hướng tự động có thể sai.
            Hãy kiểm tra họ tên, số liệu, ngày tháng, bảng biểu và thứ tự trang trước khi sử dụng.</p>
            <p>Nén mạnh có thể làm mờ chữ nhỏ, chữ ký hoặc con dấu. Tô sáng vẫn để lộ
            nội dung bên dưới và không có tác dụng che thông tin nhạy cảm.</p>
            <p><b>Chữ ký số</b><br>Việc tạo bản mới có thể làm mất chữ ký hoặc khiến chữ ký
            không còn xác thực được. TaxPDF chỉ tìm dấu hiệu chữ ký số, không kiểm định
            hiệu lực. Dù không có cảnh báo, hãy kiểm tra tệp gốc bằng công cụ xác thực phù hợp.</p>""")
        close = QPushButton('Đóng')
        close.setObjectName('main')
        close.setMinimumWidth(90)
        close.clicked.connect(self.accept)
        box.addWidget(close, 0, Qt.AlignRight)
