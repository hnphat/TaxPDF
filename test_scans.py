"""Synthetic scans only. No private documents are needed for this test."""
from pathlib import Path
from tempfile import TemporaryDirectory
import cv2
import numpy as np
import engine as core
from layout_word import export
from scan_reader import rules,straighten,hidden_layer
from docx import Document

pdf=core.pdf

def fixture(path):
    with pdf.open() as source,pdf.open() as out:
        p=source.new_page(width=595,height=842)
        def text(x,y,value):
            p.insert_text((x,y),value,fontfile='C:/Windows/Fonts/times.ttf',fontname='TimesTest',fontsize=16)
        text(100,74,'CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM')
        for y in [130,190,220,250]:
            p.draw_line((55,y),(540,y))
        p.draw_line((250,160),(540,160))
        for x in [55,250,540]:
            p.draw_line((x,130),(x,250))
        p.draw_line((390,160),(390,250))
        for args in [(80,164,'Họ và tên'),(300,152,'Thời gian'),(270,181,'Tháng'),(415,181,'Năm'),
                     (65,212,'Công ty Việt Nam'),(280,212,'03'),(415,212,'2026'),
                     (65,242,'Kiểm tra'),(280,242,'04'),(415,242,'2026')]:
            text(*args)
        pix=core.raster(p,3)
        raw=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
        mat=cv2.getRotationMatrix2D((pix.width/2,pix.height/2),-0.6,1)
        arr=cv2.warpAffine(raw,mat,(pix.width,pix.height),borderValue=(255,255,255))
        img=cv2.imencode('.png',arr)[1].tobytes()
        for mode in (3,0):
            q=out.new_page(width=595,height=842)
            q.insert_image(q.rect,stream=img)
            q.insert_text((30,450),'Broken old OCR layer' if mode==3 else 'Visible text stays native',render_mode=mode)
        out.save(path)

with TemporaryDirectory() as tmp:
    path=Path(tmp)/'scan.pdf'
    fixture(path)
    with core.opened(path) as d:
        for i in (0,1):
            p=d[i]
            assert hidden_layer(p,[p.rect])==(i==0)
            words,ocr=core.read(path,i,False,p)
            assert ocr==(i==0)
            if i==0:
                assert 'Broken' not in core.content(words)
                assert 'Việt Nam' in core.content(words)
                assert len(words.grids)==1 and len(words.grids[0].merges)==2
                assert all(p.rect.contains(pdf.Rect(w[0])) for w in words)
            else: assert 'Visible text' in core.content(words)
    target=Path(tmp)/'scan.docx'
    export(path,target,False,False,lambda *a:None)
    doc=Document(target)
    assert len(doc.tables)==1
    table=doc.tables[0]
    assert len(table.columns)==3 and len(table.rows)==4
    assert table.cell(0,0)._tc is table.cell(1,0)._tc
    assert table.cell(0,1)._tc is table.cell(0,2)._tc
    assert 'Việt Nam' in table.cell(2,0).text
    assert '2026' in table.cell(3,2).text
    print('Hidden OCR, deskew, coordinates, native text and merged cells OK')
