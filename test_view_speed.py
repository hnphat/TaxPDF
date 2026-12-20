"""Regression: scrolling must work even if text recognition is stalled."""
from pathlib import Path
import tempfile
import time
from concurrent.futures import Future
from unittest.mock import patch
from app import QApplication, Window, Qt, core


def main():
    app=QApplication([])
    win=Window()
    win.setAttribute(Qt.WA_DontShowOnScreen)
    win.show()
    app.processEvents()
    def wait(condition):
        start=time.monotonic()
        while not condition():
            app.processEvents()
            time.sleep(.003)
            assert time.monotonic()-start<10
    def rendered(i):
        item=win.area.pages.get(i)
        return item and not item.pixmap().isNull()
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'many.pdf'
        small=Path(folder)/'small.pdf'
        with core.pdf.open() as d:
            for i in range(1200):
                p=d.new_page(width=600,height=800)
                p.insert_text((50,80),'Page %d'%i)
                if i in (310,901): p.set_rotation(90)
            d.save(path)
            d.select([1,2])
            d.save(small)
        slow=Future()
        with patch.object(core,'request',return_value=slow):
            win.load(str(path))
            wait(lambda:win.area.reading and win.area.reading[-1] is slow)
            wait(lambda:len(win.area.scanned)==1200)
            assert win.area.dims[310]==(800,600)
            for i in [1,2,310,903,1175,4,901]:
                win.go(i+1)
                wait(lambda:rendered(i))
                assert not slow.done()
            for i in range(0,1199,13):
                win.area.verticalScrollBar().setValue(win.area.tops[i])
                app.processEvents()
            win.go(1200)
            wait(lambda:rendered(1199))
            win.scale(.2)
            wait(lambda:rendered(1199))
            assert win.area.bytes<=win.area.limit and len(win.area.pages)<=7
            win.load(str(small))
            wait(lambda:win.path==str(small) and rendered(0))
            slow.set_result(([],False))
        win.go(2)
        wait(lambda:win.sheet and win.sheet.stage==2)
        assert win.page.maximum()==2
        assert core.content(win.sheet.words)=='Page 2'
        win.close()
    print('Mixed sizes, rapid scroll, zoom, switch and stalled recognition OK')


if __name__=='__main__':
    main()

