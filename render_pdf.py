"""One PDFium document, owned by the dedicated render thread."""
from concurrent.futures import ThreadPoolExecutor
import math
import pypdfium2 as pdfium
from PySide6.QtGui import QImage


class Renderer:
    def __init__(self):
        self.pool=ThreadPoolExecutor(1,thread_name_prefix='pdf-view')
        self.doc=None
        self.version=0

    def open(self,path,tick):
        doc=pdfium.PdfDocument(path)
        try:
            doc.init_forms()
            if not len(doc): raise ValueError('PDF không có trang')
            count=len(doc)
            dims=[doc.get_page_size(i) for i in range(min(count,32))]
            tick(len(dims),count)
        except Exception:
            doc.close()
            raise
        if self.doc: self.doc.close()
        self.doc=doc
        self.version+=1
        return self.version,count,dims

    def sizes(self,version,begin,end):
        if version!=self.version: return []
        return [self.doc.get_page_size(i) for i in range(begin,end)]

    def check_signatures(self,paths,tick):
        """Detect signature dictionaries on the PDFium thread without verifying trust."""
        signed,unknown=[],[]
        for i,path in enumerate(paths,1):
            tick(i-1,len(paths))
            try:
                with pdfium.PdfDocument(path) as doc:
                    count=pdfium.raw.FPDF_GetSignatureCount(doc)
                    if count<0:
                        unknown.append(path)
                    # PDFium includes unused signature fields in the count.
                    for index in range(count):
                        sig=pdfium.raw.FPDF_GetSignatureObject(doc,index)
                        if not sig:
                            unknown.append(path)
                            break
                        if (pdfium.raw.FPDFSignatureObj_GetContents(sig,None,0) or
                                pdfium.raw.FPDFSignatureObj_GetByteRange(sig,None,0)):
                            signed.append(path)
                            break
            except (OSError,ValueError,pdfium.PdfiumError):
                unknown.append(path)
        tick(len(paths),len(paths))
        return signed,unknown

    def image(self,version,index,zoom):
        if version!=self.version: return None
        page=self.doc[index]
        try:
            w,h=page.get_size()
            ratio=min(zoom,math.sqrt(12000000/max(1,w*h)),15000/max(1,w,h))
            bitmap=page.render(scale=ratio,rev_byteorder=True,prefer_bgrx=True)
            try:
                return QImage(memoryview(bitmap.buffer),bitmap.width,bitmap.height,
                              bitmap.stride,QImage.Format_RGBX8888).copy()
            finally:
                bitmap.close()
        finally:
            page.close()

    def close(self):
        def release():
            if self.doc: self.doc.close()
            self.doc=None
        self.pool.submit(release)
        self.pool.shutdown(wait=True)

