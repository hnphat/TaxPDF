from app import *
from PySide6.QtTest import QTest
import tempfile
import time

def wait():
    start=time.monotonic()
    while win.job or win.area.pending:
        app.processEvents()
        time.sleep(.01)
        assert time.monotonic()-start<45
    app.processEvents()

if __name__=='__main__':
    app=QApplication([])
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    win=Window()
    win.setAttribute(Qt.WA_DontShowOnScreen)
    win.show()
    app.processEvents()
    win.grab().scaledToWidth(790,Qt.SmoothTransformation).save("home.png")
    with tempfile.TemporaryDirectory() as folder:
        file=Path(folder)/'Hồ sơ.pdf'
        with core.pdf.open() as doc, core.pdf.open() as sample:
            p=sample.new_page()
            for i,line in enumerate(['BIÊN BẢN ĐỐI CHIẾU','Công ty Việt Nam','Hóa đơn bán hàng','Ngày lập hóa đơn']):
                p.insert_text((65,95+i*50),line,fontname='arial',fontfile='C:/Windows/Fonts/arial.ttf',fontsize=20 if not i else 15)
            first=doc.new_page()
            first.insert_text((70,760),'End of first page',fontsize=20)
            doc.new_page().insert_image(p.rect,stream=core.raster(p,3).tobytes())
            doc.save(file)
        win.load(str(file),1)
        wait()
        win.query.setText("hóa đơn")
        win.search()
        wait()
        print(ascii(win.hits))
        assert win.hits
        win.grab().scaledToWidth(960,Qt.SmoothTransformation).save("reader.png")
        win.resize(980,620)
        app.processEvents()
        win.grab().scaledToWidth(780,Qt.SmoothTransformation).save("small.png")
        r=win.sheet.rectangle(win.sheet.words[0][0])
        QTest.mousePress(win.sheet,Qt.LeftButton,pos=r.topLeft().toPoint())
        QTest.mouseRelease(win.sheet,Qt.LeftButton,pos=r.bottomRight().toPoint())
        assert win.sheet.selected
        win.copy()
        assert QApplication.clipboard().text()==core.content(win.sheet.selected)
        assert win.yellow.isEnabled()
        win.yellow.click()
        assert len(win.marks)==1 and win.mark.isEnabled() and not win.all_hits.isChecked()
        win.undo.click()
        assert not win.marks and not win.dirty
        win.sheet.selected=win.sheet.words[:4]
        win.add_mark()
        win.query.clear()
        assert win.mark.isEnabled()
        win.scale(.2)
        wait()
        assert win.area.marks[1]
        win.scale(-.2)
        wait()
        win.page.setValue(1)
        wait()
        assert win.index==0
        win.resize(1200,620)
        app.processEvents()
        win.area.verticalScrollBar().setValue(600)
        wait()
        assert win.area.pages[0].geometry().bottom()<win.area.pages[1].y()<win.area.viewport().height()
        win.sheet.selected=win.sheet.words
        win.add_mark()
        win.grab().scaledToWidth(940,Qt.SmoothTransformation).save("scroll.png")
        dest=Path(folder)/'yellow.pdf'
        win.save=lambda *a:str(dest)
        QMessageBox.information=lambda *a:None
        win.highlight()
        wait()
        with core.opened(dest) as marked:
            for page in marked:
                assert page.first_annot.colors['stroke']==[1,1,0]
        assert not win.dirty
        win.query.setText('hóa đơn')
        win.search()
        wait()
        assert win.index==1
        win.close()
        print("Qt OK")
    
    
    
    
    