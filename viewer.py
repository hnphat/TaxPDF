from bisect import bisect_right
from PySide6.QtCore import Qt, QTimer, QRectF, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap, QImage
from PySide6.QtWidgets import QLabel, QAbstractScrollArea
import engine as core


from collections import OrderedDict
from concurrent.futures import Future
from time import monotonic
from render_pdf import Renderer


class Sheet(QLabel):
    def __init__(self,area,index):
        super().__init__(area.viewport())
        self.divider=QLabel(area.viewport())
        self.divider.setStyleSheet("background:#dce5ec")
        self.divider.show()
        self.area=area
        self.index=index
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background:white;color:#547081")
        self.setText(f'Đang mở trang {index+1}…')
        self.setScaledContents(True)
        self.setCursor(Qt.CrossCursor)
        self.words=[]
        self.selected=[]
        self.sx=self.sy=1
        self.start=None
        self.stage=0

    def rectangle(self,b):
        x,y,r,t=b
        return QRectF(x*self.sx,y*self.sy,(r-x)*self.sx,(t-y)*self.sy)

    def paintEvent(self,event):
        super().paintEvent(event)
        painter=QPainter(self)
        for boxes,color in [(self.area.hits.get(self.index,[]),QColor(66,183,203,80)),
                            (self.area.marks.get(self.index,[]),QColor(255,224,0,132)),
                            ([w[0] for w in self.selected],QColor(0,115,225,90))]:
            for box in boxes: painter.fillRect(self.rectangle(box),color)
        painter.end()

    def mousePressEvent(self,e):
        self.area.activate(self.index)
        self.start=e.position()
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self,e):
        if self.start is None: return
        area=QRectF(self.start,e.position()).normalized().adjusted(-1,-1,1,1)
        self.selected=[w for w in self.words if area.intersects(self.rectangle(w[0]))]
        self.update()

    def mouseReleaseEvent(self,e):
        self.mouseMoveEvent(e)
        self.start=None
        self.area.changed.emit()


class Reader(QAbstractScrollArea):
    changed=Signal()
    error=Signal(str)

    def __init__(self,pool):
        super().__init__()
        self.pool=pool
        self.setFrameShape(QAbstractScrollArea.NoFrame)
        self.viewport().setStyleSheet('background:#eef2f6')
        self.pages={}
        self.dims=[]
        self.hits={}
        self.marks={}
        self.index=0
        self.renderer=Renderer()
        self.images=OrderedDict()
        self.bytes=0
        self.rendering=None
        self.reading=None
        self.metadata=None
        self.scrolled=0
        self.direction=1
        self.version=0
        self.scanned=[]
        self.limit=96*1024*1024
        self.generation=0
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.pump)
        self.verticalScrollBar().setSingleStep(48)
        self.horizontalScrollBar().setSingleStep(36)

    def install(self,path,info,zoom,index,force):
        self.version,count,self.scanned=info
        self.images.clear()
        self.bytes=0
        self.metadata=None
        self.rendering=None
        self.reading=None
        dims=self.scanned+[self.scanned[0]]*(count-len(self.scanned))
        self.configure(path,dims,zoom,index,force)

    def close_reader(self):
        self.timer.stop()
        self.renderer.close()
        self.reading=None

    @property
    def pending(self):
        return self.timer.isActive()

    def configure(self,path,dims,zoom,index,force,offset=0):
        self.generation+=1
        self.path,self.dims,self.zoom,self.force=path,dims,zoom,force
        for item in self.pages.values():
            item.divider.deleteLater()
            item.deleteLater()
        self.pages.clear()
        self._layout()
        self.index=index
        self.ranges()
        self.goto(index,offset)
        self.horizontalScrollBar().setValue(max(0,round((self.width-dims[index][0]*zoom)/2)))

    def _layout(self):
        dims,zoom=self.dims,self.zoom
        self.tops=[0]
        self.width=0
        for w,h in dims:
            self.tops.append(self.tops[-1]+round(h*zoom)+16)
            self.width=max(self.width,round(w*zoom))

    def ranges(self):
        v,h=self.verticalScrollBar(),self.horizontalScrollBar()
        v.setPageStep(self.viewport().height())
        h.setPageStep(self.viewport().width())
        v.setRange(0,max(0,self.tops[-1]-v.pageStep()))
        h.setRange(0,max(0,self.width-h.pageStep()))

    def paintEvent(self,event):
        painter=QPainter(self.viewport())
        painter.fillRect(event.rect(),QColor('#e4ebf1'))
        painter.end()

    def resizeEvent(self,e):
        super().resizeEvent(e)
        if self.dims:
            self.ranges()
            self.refresh()

    def scrollContentsBy(self,dx,dy):
        if dy:
            self.direction=1 if dy<0 else -1
            self.scrolled=monotonic()
        if self.dims: self.refresh()

    def goto(self,index,offset=0):
        self.verticalScrollBar().setValue(self.tops[index]+round(offset*self.zoom))
        self.refresh()
        self.activate(index)

    def activate(self,index):
        if index not in self.pages: return
        if self.index!=index:
            for page in self.pages.values():
                page.selected=[]
                page.update()
        self.index=index
        self.changed.emit()

    def refresh(self):
        top=self.verticalScrollBar().value()
        height=self.viewport().height()
        first=max(0,bisect_right(self.tops,top)-1)
        last=min(len(self.dims),bisect_right(self.tops,top+height))
        current=min(len(self.dims)-1,bisect_right(self.tops,top+height//2)-1)
        for i in list(self.pages):
            if i<first-2 or i>last+1:
                old=self.pages.pop(i)
                old.divider.hide()
                old.divider.deleteLater()
                old.hide()
                old.deleteLater()
        width=max(self.viewport().width(),self.width)
        for i in range(max(0,first-1),min(len(self.dims),last+1)):
            if i not in self.pages:
                self.pages[i]=Sheet(self,i)
            item=self.pages[i]
            w,h=self.dims[i]
            pw,ph=max(1,round(w*self.zoom)),max(1,round(h*self.zoom))
            item.sx,item.sy=pw/w,ph/h
            item.setGeometry((width-pw)//2-self.horizontalScrollBar().value(),self.tops[i]-top,pw,ph)
            item.divider.setGeometry(0,item.y()+ph,self.viewport().width(),16)
            item.show()
        if current!=self.index: self.activate(current)
        self.visible=range(first,last)
        self.pump()

    def _sizes(self):
        if self.metadata:
            if not self.metadata.done(): return
            task,self.metadata=self.metadata,None
            try:
                extra=task.result()
            except Exception as exc:
                self.error.emit(str(exc))
                extra=[]
            if not extra:
                self.scanned=self.dims
                return
            self.scanned.extend(extra)
            if len(self.scanned)==len(self.dims) and self.scanned!=self.dims:
                # Keep the same page and relative offset while exact sizes
                # replace estimates in a mixed-format document.
                bar=self.verticalScrollBar()
                offset=bar.value()-self.tops[self.index]
                self.dims=self.scanned
                self._layout()
                bar.blockSignals(True)
                self.ranges()
                bar.setValue(self.tops[self.index]+offset)
                bar.blockSignals(False)
                self.refresh()
                return
        if len(self.scanned)<len(self.dims) and not self.metadata:
            begin=len(self.scanned)
            self.metadata=self.renderer.pool.submit(self.renderer.sizes,self.version,
                                  begin,min(begin+256,len(self.dims)))

    def _images(self):
        if self.rendering and self.rendering[-1].done():
            version,key,task=self.rendering
            self.rendering=None
            i,z=key
            try:
                image=task.result()
                if image is not None and version==self.version:
                    pix=QPixmap.fromImage(image)
                    self.images[key]=pix
                    self.bytes+=pix.width()*pix.height()*4
                    while self.bytes>self.limit and len(self.images)>1:
                        _,old=self.images.popitem(last=False)
                        self.bytes-=old.width()*old.height()*4
            except Exception as exc:
                if i in self.pages:
                    self.pages[i].setText('Không tải được trang')
                    self.pages[i].stage=3
                self.error.emit(str(exc))
        for i,item in self.pages.items():
            key=i,self.zoom
            if item.stage==0 and key in self.images:
                self.images.move_to_end(key)
                item.setPixmap(self.images[key])
                item.stage=1
        if self.rendering: return
        order=sorted(self.visible,key=lambda i:abs(self.index-i))
        for n in range(1,7):
            order.append(self.index+n*self.direction)
            if n<=2: order.append(self.index-n*self.direction)
        budget=0
        for i in dict.fromkeys(order):
            if i<0 or i>=len(self.dims): continue
            if i in self.pages and self.pages[i].stage: continue
            key=i,self.zoom
            w,h=self.dims[i]
            budget+=min(12000000,w*h*self.zoom**2)*4
            if i not in self.visible and budget>self.limit*.8: break
            if key in self.images: continue
            task=self.renderer.pool.submit(self.renderer.image,self.version,i,self.zoom)
            self.rendering=self.version,key,task
            break

    def _text(self):
        # During rapid scrolling only images are needed. Start OCR after a
        # short dwell and never let it occupy the PDFium render queue.
        if self.reading:
            gen,i,task=self.reading
            if task.done():
                self.reading=None
                try:
                    value=task.result()
                    if value is None:
                        self.scrolled=monotonic()
                    elif isinstance(value,Future):
                        self.reading=gen,i,value
                    elif gen==self.generation and i in self.pages:
                        item=self.pages[i]
                        item.words,item.ocr=value
                        item.stage=2
                        if i==self.index: self.changed.emit()
                except Exception as exc:
                    if gen==self.generation and i in self.pages:
                        self.pages[i].stage=3
                        self.error.emit(str(exc))
            if self.reading:
                gen,i,task=self.reading
                if gen==self.generation and i in self.visible: return True
                # The shared document cache retains any running OCR future.
                self.reading=None
        for i in sorted(self.visible,key=lambda i:abs(self.index-i)):
            if self.pages[i].stage!=1: continue
            if monotonic()-self.scrolled<.20: return True
            self.reading=self.generation,i,self.pool.submit(core.viewer_request,self.path,i,self.force)
            return True
        return False

    def pump(self):
        if not self.dims: return
        self._images()
        self._sizes()
        pending_text=self._text()
        if self.rendering or self.metadata or pending_text:
            delay=8 if self.rendering or self.metadata else 35
            if not self.timer.isActive() or self.timer.interval()!=delay: self.timer.start(delay)
        else:
            self.timer.stop()

    def overlays(self,hits,marks):
        self.hits,self.marks={},{}
        for dest,entries in [(self.hits,hits),(self.marks,marks)]:
            for i,boxes,_ in entries:
                dest.setdefault(i,[]).extend(boxes)
        for item in self.pages.values(): item.update()




