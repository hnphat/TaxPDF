"""Offline notices and PDF signature prompts. No real certificates are used."""
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QComboBox, QMessageBox, QTabWidget, QTextBrowser

from app import AboutDialog, Window, STYLE, core


def fixture(path, signature):
    with core.pdf.open() as doc:
        page=doc.new_page()
        if signature:
            field=core.pdf.Widget()
            field.field_name='Approval'
            field.field_type=core.pdf.PDF_WIDGET_TYPE_SIGNATURE
            field.rect=core.pdf.Rect(20,20,180,55)
            annot=page.add_widget(field)
            if signature=='filled':
                doc.xref_set_key(annot.xref,'V','<</Type/Sig/Contents<1234>/ByteRange[0 10 20 50]>>')
        doc.save(path)


if __name__=='__main__':
    app=QApplication([])
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    win=Window()
    win.setAttribute(Qt.WA_DontShowOnScreen)
    win.show()
    dialog=AboutDialog(win)
    tabs=dialog.findChild(QTabWidget)
    assert tabs.count()==6
    combo=dialog.findChild(QComboBox)
    assert combo.findText('AGPL-3.0')>=0
    for i in range(combo.count()):
        combo.setCurrentIndex(i)
        assert len(tabs.widget(2).findChild(QTextBrowser).toPlainText())>500
    dialog.close()
    with tempfile.TemporaryDirectory() as folder:
        plain,blank,signed=[str(Path(folder)/name) for name in ('plain.pdf','blank.pdf','signed.pdf')]
        for name,kind in [(plain,None),(blank,'empty'),(signed,'filled')]:
            fixture(name,kind)
        paths=[plain,blank,signed]
        renderer=win.area.renderer
        assert renderer.pool.submit(renderer.check_signatures,paths,lambda *a:None).result()==([signed],[])
        for choice in ('Hủy','Tiếp tục'):
            dest=Path(folder)/'out.pdf'
            seen=[]
            def answer():
                box=app.activeModalWidget()
                if isinstance(box,QMessageBox):
                    timer.stop()
                    seen.append((box.defaultButton().text(),box.text()))
                    next(b for b in box.buttons() if b.text()==choice).click()
            timer=QTimer()
            timer.timeout.connect(answer)
            timer.start(20)
            win.run_export(core.merge,paths,dest,done=lambda path:None)
            start=time.monotonic()
            while win.job:
                app.processEvents()
                time.sleep(.01)
                assert time.monotonic()-start<15
            assert seen==[('Hủy','Phát hiện chữ ký số trong 1 tệp.\nsigned.pdf')]
            assert dest.exists()==(choice=='Tiếp tục')
        with core.opened(dest) as merged:
            assert len(merged)==3
    win.close()
    print('OK')
