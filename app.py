if __name__=='__main__':
    from multiprocessing import freeze_support
    freeze_support()

import sys
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt, QTimer, QRectF, QSize
from PySide6.QtGui import (QColor, QPainter, QPixmap, QFont, QIcon, QShortcut, QKeySequence,
                           QImage)
from PySide6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QLabel, QPushButton, QLineEdit,
    QSpinBox, QListWidget, QScrollArea, QHBoxLayout, QVBoxLayout, QCheckBox,
    QProgressBar, QDialog, QInputDialog, QFileDialog, QMessageBox,
    QAbstractItemView, QSlider)
import engine as core
from about import AboutDialog

STYLE = """
QWidget {background:white;color:#192f45;font: 14px 'Segoe UI'}
QLabel#title {font-size:20px;font-weight:700}
QLabel#sub {color:#577085;font-size:13px}
QWidget#desk, #desk QLabel, QScrollArea, QScrollArea>QWidget>QWidget {background:#eef2f6;border:none}
QPushButton,QLineEdit,QSpinBox,QComboBox {border:1px solid #d6e0e7;border-radius:7px;padding:9px;background:white}
QPushButton {font-weight:600}
QPushButton#side {text-align:left;padding:11px;border:none}
QPushButton:hover,QPushButton#side:hover {background:#e3f5f0;color:#04675b}
QPushButton#main {background:#087969;color:white;border-color:#087969}
QPushButton#main:hover {background:#036052}
QPushButton:disabled,QPushButton#main:disabled,QPushButton#side:disabled {background:#f3f6f8;color:#8193a2;border-color:#edf1f3}
QLineEdit:focus,QSpinBox:focus {border:1px solid #087969}
QListWidget {border:0}
QListWidget::item {padding:10px 4px;border-bottom:1px solid #edf1f4}
QListWidget::item:selected {background:#def4ef;color:#04675b}
QProgressBar {background:#d1e2e5;border:0;min-height:10px;max-height:10px;border-radius:5px}
QProgressBar::chunk {background:#087969;border-radius:5px}
QToolTip {background:white;color:#193047;padding:6px}
"""

def label(s,kind=''):
    w=QLabel(s)
    w.setObjectName(kind)
    w.setTextFormat(Qt.PlainText)
    return w

def icon(code,color='#087969',size=22):
    pm=QPixmap(size,size)
    pm.fill(Qt.transparent)
    painter=QPainter(pm)
    painter.setPen(QColor(color))
    f=QFont("Segoe MDL2 Assets")
    f.setPixelSize(size-3)
    painter.setFont(f)
    painter.drawText(pm.rect(),Qt.AlignCenter,chr(code))
    painter.end()
    return QIcon(pm)

def button(title,fn,code=None,kind=''):
    b=QPushButton(title)
    b.setObjectName(kind)
    if code:
        b.setIcon(icon(code,'white' if kind=='main' else '#087969'))
        b.setIconSize(QSize(20,20))
    b.clicked.connect(lambda:fn())
    return b

def row(layout,*items):
    line=QHBoxLayout()
    for w in items:
        if w is None: line.addStretch()
        else: line.addWidget(w)
    layout.addLayout(line)

def panel(parent,width=0,name=''):
    w=QWidget()
    w.setObjectName(name)
    if width: w.setFixedWidth(width)
    parent.addWidget(w,0 if width else 1)
    box=QVBoxLayout(w)
    box.setContentsMargins(16,22,16,20)
    box.setSpacing(12)
    return box

from viewer import Reader
import layout_word

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TaxPDF - Ứng dụng quản lý tệp pdf - phiên bản 1.0 (Miễn phí)")
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("TaxPDF.ico"))))
        self.resize(1260,820)
        self.setMinimumSize(980,620)
        self.path=''
        self.zoom=1.0
        self.index=0
        self.hits=[]
        self.job=None
        self.pool=ThreadPoolExecutor(1)
        core.page_tasks.start()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        body=QWidget()
        self.setCentralWidget(body)
        base=QHBoxLayout(body)
        base.setContentsMargins(0,0,0,0)
        base.setSpacing(0)
        left=panel(base,236)
        logo=label('')
        logo.setPixmap(self.windowIcon().pixmap(30,30))
        row(left,logo,label("TaxPDF","title"),None)
        left.addSpacing(10)
        self.openBtn=button("  Mở PDF",self.choose,0xe8e5,"main")
        left.addWidget(self.openBtn)
        left.addSpacing(14)
        left.addWidget(label("CÔNG CỤ","sub"))
        self.tools=[]
        for title,fn,code in [('Tách PDF',self.split,0xe8c6),('Gộp PDF',self.merge,0xe8c8),
                              ('Xuất Word',self.word,0xe8a5),('Chỉnh hướng',self.rotate,0xe7ad),
                              ('Giảm dung lượng PDF',self.compress,0xe73f)]:
            b=button("  "+title,fn,code,'side')
            self.tools.append(b)
            left.addWidget(b)
        left.addStretch()
        left.addWidget(label('NHẬN DẠNG CHỮ','sub'))
        left.addWidget(label('Tiếng Việt + Anh'))
        self.force=QCheckBox("Luôn dùng OCR")
        self.force.setToolTip("TaxPDF tự đọc lại lớp chữ ẩn trên bản quét. Bật để đọc lại cả trang có chữ hiển thị.")
        self.force.toggled.connect(self.reload)
        left.addWidget(self.force)
        left.addWidget(label("●  Xử lý ngoại tuyến","sub"))
        mid=panel(base,0,'desk')
        self.name=label('Tài liệu')
        self.name.setMaximumWidth(165)
        self.name.setMinimumWidth(30)
        self.page=QSpinBox()
        self.page.setRange(1,1)
        self.page.setKeyboardTracking(False)
        self.page.setButtonSymbols(QSpinBox.NoButtons)
        self.page.setAlignment(Qt.AlignCenter)
        self.page.setMinimumWidth(48)
        self.page.valueChanged.connect(self.go)
        self.total=label('/ 0')
        self.percent=label('100%')
        row(mid,self.name,None,button('‹',self.page.stepDown),self.page,self.total,button('›',self.page.stepUp),
            None,button('−',lambda:self.scale(-.2)),self.percent,button('+',lambda:self.scale(.2)))
        self.marks=[]
        self.saved_marks=[]
        self.dirty=False
        self.area=Reader(self.pool)
        self.area.changed.connect(self.active)
        self.area.error.connect(self.status_error)
        mid.addWidget(self.area,1)
        self.welcome=QWidget()
        self.welcome.setStyleSheet("QWidget#intro {background:transparent}")
        self.welcome.setObjectName("intro")
        intro=QVBoxLayout(self.welcome)
        intro.setAlignment(Qt.AlignCenter)
        logo=label('')
        logo.setPixmap(self.windowIcon().pixmap(64,64))
        for item in [logo,label('Mở tài liệu PDF','title'),label('Kéo tệp vào đây hoặc chọn từ máy tính','sub'),
                     button('  Chọn tệp PDF',self.choose,0xe8e5,'main')]:
            intro.addWidget(item,0,Qt.AlignHCenter)
        mid.addWidget(self.welcome,1)
        self.area.hide()
        self.status=label('Sẵn sàng','sub')
        self.status.setWordWrap(True)
        self.status.setMinimumWidth(210)
        self.cancel=button('Dừng',self.stop)
        self.cancel.setFixedWidth(78)
        self.cancel.hide()
        self.progress=QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        mid.addWidget(self.progress)
        row(mid,self.status,self.cancel)
        sidebar=panel(base,294)
        about=button("Giới thiệu",self.about)
        contact=button("Liên hệ",self.contact,0xe715)
        for action in (about,contact):
            action.setStyleSheet('padding:7px 5px')
        row(sidebar,label("Tìm kiếm","title"),None,about,contact)
        self.searchPanel=QWidget()
        sidebar.addWidget(self.searchPanel,1)
        right=QVBoxLayout(self.searchPanel)
        right.setContentsMargins(0,0,0,0)
        right.setSpacing(sidebar.spacing())
        self.query=QLineEdit()
        self.query.setClearButtonEnabled(True)
        self.query.setPlaceholderText("Nhập từ hoặc cụm từ…")
        self.query.returnPressed.connect(self.search)
        self.query.textChanged.connect(self.reset_hits)
        self.query.setMaxLength(1024)
        right.addWidget(self.query)
        self.find=button("  Tìm toàn bộ",self.search,0xe721,'main')
        right.addWidget(self.find)
        self.count=label('Tìm cả trong bản quét','sub')
        right.addWidget(self.count)
        self.results=QListWidget()
        self.results.setWordWrap(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.results.currentRowChanged.connect(self.jump)
        right.addWidget(self.results,1)
        self.copyBtn=button("  Sao chép chữ",self.copy,0xe8c8)
        self.yellow=button("  Tô vàng vùng chọn",self.add_mark,0xe7e6)
        self.yellow.setStyleSheet("QPushButton:disabled {background:#fff6ce;color:#806b28;border-color:#f6e29a} QPushButton:enabled {background:#ffdf60;color:#43360c;border-color:#ecc43a}")
        self.undo=button("↶",self.undo_mark)
        self.undo.setToolTip("Hoàn tác tô vàng (Ctrl+Z)")
        self.mark=button("  Lưu PDF tô sáng",self.highlight,0xe74e,"main")
        self.all_hits=QCheckBox("Kèm mọi kết quả tìm kiếm")
        self.all_hits.setChecked(True)
        self.all_hits.toggled.connect(self.controls)
        hint=label("Kéo chọn chữ rồi nhấn Ctrl+H để tô vàng hoặc Ctrl+C để sao chép.","sub")
        hint.setWordWrap(True)
        right.addWidget(hint)
        right.addWidget(self.copyBtn)
        row(right,self.yellow,self.undo)
        right.addWidget(self.all_hits)
        right.addWidget(self.mark)
        self.setAcceptDrops(True)
        for seq,fn in [('Ctrl+O',self.choose),('Ctrl+F',self.query.setFocus),('Ctrl+C',self.copy),
                       ('Ctrl+H',self.add_mark),('Ctrl+Z',self.undo_mark),('Ctrl+S',self.highlight),
                       ('PgDown',self.page.stepUp),('PgUp',self.page.stepDown)]:
            QShortcut(QKeySequence(seq),self,activated=fn)
        self.controls()

    def controls(self):
        idle=self.job is None
        ready=idle and bool(self.path)
        self.centralWidget().layout().itemAt(0).widget().setEnabled(idle)
        self.welcome.setEnabled(idle)
        self.searchPanel.setEnabled(ready)
        for b in self.tools: b.setEnabled(ready or b==self.tools[1])
        self.undo.setEnabled(ready and bool(self.marks))
        self.all_hits.setEnabled(ready and bool(self.hits))
        self.mark.setEnabled(ready and bool(self.marks or (self.hits and self.all_hits.isChecked())))
        self.yellow.setEnabled(ready and bool(self.sheet and self.sheet.selected))
        self.page.setEnabled(ready)
        self.cancel.setVisible(not idle)
        self.progress.setVisible(not idle)

    def stop(self):
        self.stopped=True
        self.status.setText("Đang dừng sau bước hiện tại…")

    def run(self,fn,*args,done=None):
        if self.job: return
        self.stopped=False
        self.state=None
        self.callback=done
        self.operation=fn
        self.started=time.monotonic()
        self.status.setText('Đang chuẩn bị nén PDF…' if fn==core.compress else 'Đang xử lý…')
        self.progress.setRange(0,0)
        def tick(i,n):
            if self.stopped: raise InterruptedError()
            self.state=i,n
        renderer=self.area.renderer
        pool=renderer.pool if fn in (renderer.open,renderer.check_signatures) else self.pool
        self.job=pool.submit(fn,*args,tick)
        self.controls()
        self.timer.start(10 if fn==self.area.renderer.open else 60)

    def compression_progress(self):
        step,total=self.state or (0,0)
        pages=total//2
        elapsed=int(time.monotonic()-self.started)
        if not pages:
            self.status.setText(f'Đang chuẩn bị nén PDF…  ·  {elapsed} giây')
            return
        if step<pages:
            percent=10*step//pages
            phase=f'Đang phân tích trang {step+1}/{pages}'
        elif step<2*pages:
            percent=10+85*(step-pages)//pages
            phase=f'Đang nén trang {step-pages+1}/{pages}'
        else:
            percent=100 if step==total else 95
            phase='Đang lưu và kiểm tra PDF'
        self.progress.setRange(0,100)
        self.progress.setValue(percent)
        self.status.setText(f'{phase}  ·  {percent}%  ·  {elapsed} giây')

    def poll(self):
        if self.operation==core.compress and not self.stopped:
            self.compression_progress()
        elif self.state and not self.stopped:
            i,n=self.state
            self.progress.setRange(0,n)
            self.progress.setValue(i)
            phase='Kiểm tra chữ ký số' if self.operation==self.area.renderer.check_signatures else 'Đang xử lý'
            self.status.setText(f'{phase}  ·  {i} / {n}')
        if not self.job.done(): return
        self.timer.stop()
        task,self.job=self.job,None
        self.controls()
        try:
            result=task.result()
            self.status.setText('Hoàn tất')
            if self.callback: self.callback(result)
            else: QMessageBox.information(self,'Đã lưu',str(result))
        except InterruptedError:
            self.status.setText('Đã dừng. Các phần PDF đã tách được giữ lại.'
                                if self.operation==core.split else 'Đã dừng.')
        except Exception as exc:
            self.status.setText('Không thể hoàn tất')
            self.setPage(self.index)
            QMessageBox.warning(self,'TaxPDF',str(exc))

    def closeEvent(self,e):
        if self.job:
            self.stop()
            e.ignore()
        elif not self.confirm_discard(): e.ignore()
        else:
            self.area.close_reader()
            core.page_tasks.stop()
            self.pool.shutdown(wait=False,cancel_futures=True)

    def confirm_discard(self):
        return not self.dirty or QMessageBox.question(self,'Tô vàng chưa lưu',
            'Bỏ các vùng tô vàng chưa lưu?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes

    def dragEnterEvent(self,e):
        if not self.job and e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self,e):
        paths=[u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith('.pdf')]
        if len(paths)>1: self.merge(paths)
        elif paths: self.load(paths[0])

    def about(self):
        AboutDialog(self).exec()

    def contact(self):
        dialog=QMessageBox(self)
        dialog.setWindowTitle("Liên hệ")
        dialog.setText("Huỳnh Ngọc Phát - hnphat@gdt.gov.vn")
        dialog.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        dialog.exec()

    def choose(self):
        if self.job: return
        path=QFileDialog.getOpenFileName(self,'Mở tài liệu','','PDF (*.pdf)')[0]
        if path: self.load(path)

    @property
    def sheet(self):
        return self.area.pages.get(self.index)

    def status_error(self,msg):
        self.status.setText(msg)

    def active(self):
        self.index=self.area.index
        self.setPage(self.index)
        item=self.sheet
        if not self.job and item and item.stage!=3:
            info=('OCR' if item.ocr else 'Văn bản') if item.stage==2 else 'Đang nhận dạng chữ…' if item.stage else 'PDF'
            self.status.setText(f'Trang {self.index+1}   ·   {info}   ·   {len(self.marks)} vùng tô')
        self.controls()

    def reload(self):
        self.reset_hits()
        if self.path: self.area.configure(self.path,self.area.dims,self.zoom,self.index,self.force.isChecked())

    def setPage(self,index):
        self.page.blockSignals(True)
        self.page.setValue(index+1)
        self.page.blockSignals(False)

    def go(self,n):
        if self.path: self.area.goto(n-1)

    def scale(self,step):
        if self.path and not self.job:
            offset=(self.area.verticalScrollBar().value()-self.area.tops[self.index])/self.zoom
            self.zoom=max(.4,min(4,self.zoom+step))
            self.area.configure(self.path,self.area.dims,self.zoom,self.index,self.force.isChecked(),offset)
            self.percent.setText(f'{self.zoom:.0%}')

    def load(self,path,index=0,zoom=1.0):
        if self.job or not self.confirm_discard(): return
        def show(info):
            count=info[1]
            self.marks=[]
            self.all_hits.setChecked(True)
            self.saved_marks=[]
            self.dirty=False
            self.reset_hits()
            self.path,self.index,self.zoom=path,index,zoom
            self.page.blockSignals(True)
            self.page.setMaximum(count)
            self.page.blockSignals(False)
            self.total.setText(f'/ {count}')
            self.name.setText(self.name.fontMetrics().elidedText(Path(path).name,Qt.ElideMiddle,160))
            self.name.setToolTip(path)
            self.percent.setText(f'{zoom:.0%}')
            self.welcome.hide()
            self.area.show()
            self.area.install(path,info,zoom,index,self.force.isChecked())
            self.controls()
        self.run(self.area.renderer.open,path,done=show)

    def reset_hits(self):
        self.hits=[]
        self.results.clear()
        self.area.overlays([],self.marks)
        self.count.setText('Tìm cả trong bản quét')
        self.controls()

    def jump(self,k):
        if k<0: return
        i,boxes,_=self.hits[k]
        x,y,r,b=boxes[0]
        self.area.goto(i,max(0,y-self.area.viewport().height()*.35/self.zoom))
        item=self.area.pages.get(i)
        if item:
            h=self.area.horizontalScrollBar()
            h.setValue(h.value()+item.x()+round((x+r)*item.sx/2)-self.area.viewport().width()//2)

    def add_mark(self):
        if self.job or not self.sheet or not self.sheet.selected: return
        boxes=[w[0] for w in self.sheet.selected]
        if not self.marks: self.all_hits.setChecked(False)
        self.marks.append((self.index,boxes,''))
        self.sheet.selected=[]
        self.dirty=self.marks!=self.saved_marks
        self.area.overlays(self.hits,self.marks)
        self.active()

    def undo_mark(self):
        if self.job or not self.marks: return
        self.marks.pop()
        self.dirty=self.marks!=self.saved_marks
        self.area.overlays(self.hits,self.marks)
        self.active()

    def search(self):
        if not self.query.text().strip(): return
        def found(hits):
            self.reset_hits()
            self.hits=hits
            self.area.overlays(hits,self.marks)
            self.count.setText(f'{len(hits)} kết quả')
            for i,_,line in hits:
                self.results.addItem(f'Trang {i+1}   ·   {line}')
            self.controls()
            if hits: self.results.setCurrentRow(0)
        self.run(core.search,self.path,self.query.text(),self.force.isChecked(),done=found)

    def copy(self):
        if self.job or not self.path: return
        if not self.sheet or self.sheet.stage!=2:
            self.status.setText('Chờ nhận dạng chữ trên trang này để sao chép.')
            return
        text=core.content(self.sheet.selected or self.sheet.words)
        if text: QApplication.clipboard().setText(text)
        self.status.setText(f'Đã chép {len(text)} ký tự' if text else 'Không đọc được chữ trên trang.')

    def save(self,tag,ext='pdf',source=None):
        src=Path(source or self.path)
        name=src.with_name(src.stem+'_'+tag+'.'+ext)
        dest=QFileDialog.getSaveFileName(self,'Lưu bản mới',str(name),f'{ext.upper()} (*.{ext})',
                                          options=QFileDialog.DontConfirmOverwrite)[0]
        if dest and not dest.lower().endswith('.'+ext): dest+='.'+ext
        return dest

    def run_export(self,fn,*args,done=None):
        paths=args[0] if fn==core.merge else [args[0]]
        def checked(result):
            signed,unknown=result
            if self.stopped:
                self.status.setText('Đã dừng.')
                return
            if signed or unknown:
                warning=QMessageBox(self)
                warning.setWindowTitle('Cảnh báo chữ ký số')
                warning.setIcon(QMessageBox.Warning)
                warning.setTextFormat(Qt.PlainText)
                lines=[]
                for group,title in [(signed,'Phát hiện chữ ký số'),(unknown,'Không kiểm tra được chữ ký số')]:
                    if group:
                        lines.append(f'{title} trong {len(group)} tệp.')
                        lines.extend(Path(p).name for p in group[:3])
                        if len(group)>3: lines.append(f'… và {len(group)-3} tệp khác')
                warning.setText('\n'.join(lines))
                warning.setInformativeText('TaxPDF không xác thực chữ ký. Bản xuất có thể mất chữ ký '
                    'hoặc không còn xác thực được. Hãy giữ tệp gốc để đối chiếu.\n\nBạn có muốn tiếp tục?')
                proceed=warning.addButton('Tiếp tục',QMessageBox.AcceptRole)
                cancel=warning.addButton('Hủy',QMessageBox.RejectRole)
                warning.setDefaultButton(cancel)
                warning.setEscapeButton(cancel)
                warning.exec()
                if warning.clickedButton()!=proceed:
                    self.status.setText('Đã hủy. Tệp gốc được giữ nguyên.')
                    return
            self.run(fn,*args,done=done)
        self.run(self.area.renderer.check_signatures,paths,done=checked)

    def highlight(self):
        if self.job or not self.mark.isEnabled(): return
        entries=self.marks+(self.hits if self.all_hits.isChecked() else [])
        def saved(result):
            self.saved_marks=self.marks.copy()
            self.dirty=False
            QMessageBox.information(self,'Đã lưu',str(result))
        dest=self.save('highlight')
        if dest: self.run_export(core.highlight,self.path,dest,entries,done=saved)

    def split(self):
        size,ok=QInputDialog.getInt(self,'Tách PDF','Số trang mỗi tệp',1,1,self.page.maximum())
        if ok:
            folder=QFileDialog.getExistingDirectory(self,'Chọn thư mục lưu')
            if folder: self.run_export(core.split,self.path,folder,size)

    def merge(self,paths=None):
        paths=paths or QFileDialog.getOpenFileNames(self,'Chọn các tệp','','PDF (*.pdf)')[0]
        if not paths: return
        dlg=QDialog(self)
        dlg.setWindowTitle('Gộp PDF')
        dlg.resize(570,400)
        box=QVBoxLayout(dlg)
        box.addWidget(label('Kéo thả để đổi thứ tự các tệp'))
        files=QListWidget()
        files.setDragDropMode(QAbstractItemView.InternalMove)
        files.addItems(paths)
        box.addWidget(files)
        def add():
            files.addItems(QFileDialog.getOpenFileNames(dlg,'Thêm','','PDF (*.pdf)')[0])
        row(box,button('Thêm',add),button('Bỏ chọn khỏi danh sách',lambda:files.takeItem(files.currentRow())),
            None,button('Gộp và lưu',dlg.accept,None,'main'))
        if dlg.exec():
            paths=[files.item(i).text() for i in range(files.count())]
            if len(paths)<2: return QMessageBox.warning(self,'Gộp PDF','Hãy chọn ít nhất hai tệp.')
            dest=self.save('merged',source=paths[0])
            if dest: self.run_export(core.merge,paths,dest)

    def word(self):
        modes=['Giữ bố cục · sửa theo đoạn và bảng Word','Giữ nguyên hình ảnh trang · không sửa chữ',
               'Văn bản liền mạch · Word tự phân trang','Văn bản kèm ảnh đối chiếu OCR']
        mode,ok=QInputDialog.getItem(self,'Xuất Word','Cách trình bày',modes,0,False)
        if not ok: return
        k=modes.index(mode)
        dest=self.save('layout' if k<2 else 'text','docx')
        if dest: self.run_export(layout_word.export if k<2 else core.word,self.path,dest,self.force.isChecked(),k in (1,3))

    def compress(self):
        if self.job or not self.path: return
        dlg=QDialog(self)
        dlg.setWindowTitle('Giảm dung lượng PDF')
        box=QVBoxLayout(dlg)
        box.setContentsMargins(22,20,22,20)
        box.setSpacing(14)
        value=label('10 / 10','title')
        value.setStyleSheet('color:#087969')
        value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row(box,label('Mức nén','title'),None,value)
        value.setMinimumWidth(value.sizeHint().width()+4)
        slider=QSlider(Qt.Horizontal)
        slider.setAccessibleName('Mức nén PDF')
        slider.setRange(1,10)
        slider.setPageStep(1)
        slider.setTickInterval(1)
        slider.setTickPosition(QSlider.TicksBelow)
        box.addWidget(slider)
        row(box,label('1 · Nén nhẹ','sub'),None,label('10 · Nén tối đa','sub'))
        hint=label('')
        box.addWidget(hint)
        def update_level(level):
            value.setText(f'{level} / 10')
            if level<=3:
                hint.setText('Ưu tiên độ rõ của chữ nhỏ và hình ảnh.')
            elif level<=6:
                hint.setText('Cân bằng độ rõ và dung lượng tệp.')
            elif level<=9:
                hint.setText('Nén mạnh, một số chi tiết nhỏ có thể mờ.')
            else:
                hint.setText('Nén tối đa, chữ nhỏ trên bản quét có thể khó đọc.')
        slider.valueChanged.connect(update_level)
        slider.setValue(5)
        box.addWidget(label('Tệp gốc được giữ nguyên. Mức giảm tùy nội dung PDF.','sub'))
        save=button('Chọn nơi lưu…',dlg.accept,None,'main')
        save.setDefault(True)
        row(box,None,button('Hủy',dlg.reject),save)
        if not dlg.exec(): return
        level=slider.value()
        dest=self.save('da_nen')
        if not dest: return

        def saved(sizes):
            before,after=sizes
            if after==before:
                message='Không thể giảm thêm dung lượng. Đã lưu bản sao nguyên gốc.'
            else:
                def size(n):
                    return f'{n/1048576:.2f} MB' if n>=1048576 else f'{n/1024:,.1f} KB'
                message=f'Giảm {(before-after)/before:.1%}  ·  {size(before)} → {size(after)}'
            QMessageBox.information(self,'Đã lưu PDF',f'{message}\n\n{dest}')
        self.run_export(core.compress,self.path,dest,level,done=saved)

    def rotate(self):
        options=['Tự nhận diện từng trang','Trang này · 90° phải','Trang này · 180°','Trang này · 90° trái',
                 'Tất cả · 90° phải','Tất cả · 180°','Tất cả · 90° trái']
        choice,ok=QInputDialog.getItem(self,'Chỉnh hướng','Cách xoay',options,0,False)
        if ok:
            k=options.index(choice)
            dest=self.save('rotated')
            if dest: self.run_export(core.rotate,self.path,dest,self.index if 1<=k<=3 else None,
                              [None,90,180,270,90,180,270][k])

if __name__=='__main__':
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    window=Window()
    window.show()
    if "--selftest" in sys.argv:
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"check.pdf"
            with core.pdf.open() as doc:
                p=doc.new_page()
                p.insert_text((60,100),"Tax Document Number",fontsize=25)
                doc.save(dest)
            render=window.area.renderer
            info=render.pool.submit(render.open,str(dest),lambda *a:None).result()
            image=render.pool.submit(render.image,info[0],0,1).result()
            hits=core.search(dest,"Document",True,lambda *a:None)
            core.compress(dest,Path(folder)/"compressed.pdf",5,lambda *a:None)
            core.word(dest,Path(folder)/"test.docx",True,True,lambda *a:None)
            layout_word.export(dest,Path(folder)/"layout.docx",False,False,lambda *a:None)
            words,_=core.read(dest,0,True)
            window.close()
            sys.exit(0 if hits and hasattr(words,'grids') and not image.isNull() else 2)
    if len(sys.argv)>1 and sys.argv[1].lower().endswith('.pdf'): window.load(sys.argv[1])
    if '--smoke' in sys.argv:
        QTimer.singleShot(600,app.quit)
    sys.exit(app.exec())






