"""Local synthetic benchmark. Run with a clean Python process."""
import os,sys,time,tempfile
from pathlib import Path

def main():
    if '--old' in sys.argv: sys.path.insert(0,str(Path('checks/perf').resolve()))
    import app, engine as e, layout_word as l, scan_reader
    e.DATA=str(Path('tessdata').resolve())
    scan_reader.DATA=Path(e.DATA)
    app.QApplication.setAttribute(app.Qt.AA_Use96Dpi)
    qt=app.QApplication([])
    w=app.Window()
    w.setAttribute(app.Qt.WA_DontShowOnScreen)
    w.show()
    qt.processEvents()
    with tempfile.TemporaryDirectory() as folder:
        folder=Path(folder)
        plain=folder/'plain.pdf'
        scans=folder/'scans.pdf'
        with e.pdf.open() as doc:
            for i in range(1000):
                p=doc.new_page()
                p.insert_text((50,60),f'Page number {i} of 1000',fontsize=15)
            doc.save(plain)
        with e.pdf.open() as doc,e.pdf.open() as sample:
            p=sample.new_page()
            for i,line in enumerate(['HÓA ĐƠN BÁN HÀNG','Công ty Việt Nam','Tổng số tiền thanh toán','Ngày lập hóa đơn','Đơn vị tính và số lượng','Hồ sơ tài liệu kèm theo']):
                p.insert_text((50,70+i*54),line,fontfile='C:/Windows/Fonts/arial.ttf',fontname='arial',fontsize=17)
            data=e.raster(p,3.5).tobytes('png')
            for i in range(32):
                page=doc.new_page()
                page.insert_image(p.rect,stream=data)
            doc.save(scans)
        def wait(check):
            start=time.perf_counter()
            while not check():
                qt.processEvents()
                time.sleep(.002)
                if time.perf_counter()-start>90:raise TimeoutError()
        def visible(i):
            item=w.area.pages.get(i)
            return item is not None and not item.pixmap().isNull()
        def measure(name,fn):
            t=time.perf_counter()
            fn()
            print(name,round(time.perf_counter()-t,3),flush=True)
        def first(src):
            w.load(str(src))
            wait(lambda:not w.job and visible(0))
        if '--export' not in sys.argv:
            measure('plain_first_1000',lambda:first(plain))
            measure('scan_first_32',lambda:first(scans))
            for i in [1,2,3,15,14,15]:
                qt.processEvents()
                time.sleep(.12)
                qt.processEvents()
                def jump():
                    w.area.verticalScrollBar().setValue(w.area.tops[i])
                    wait(lambda:visible(i))
                measure('page_'+str(i+1),jump)
            if '--old' not in sys.argv:
                wait(lambda:w.sheet.stage==2)
                assert 'Việt Nam' in e.content(w.sheet.words)
            wait(lambda: not w.area.pending)
            w.close()
            return
        w.close()
        if hasattr(e,"page_tasks"): e.page_tasks.start()
        with e.opened(scans) as d:
            d.select(range(8))
            d.save(folder/'eight.pdf')
        def export(src,name):
            target=folder/(name+'.docx')
            l.export(src,target,False,False,lambda *a:None)
            doc=e.Document(target)
            if name=='plain':
                assert [p.text for p in doc.paragraphs if p.text]==[f'Page number {i} of 1000' for i in range(1000)]
            else:
                assert sum('Việt Nam' in p.text for p in doc.paragraphs)==8
        measure('scan_docx_8',lambda:export(folder/'eight.pdf','scan'))
        measure('plain_docx_1000',lambda:export(plain,'plain'))

if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    main()


