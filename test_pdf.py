import tempfile
from engine import *

def tick(*args): pass

def sample(path):
    with pdf.open() as doc:
        for i in range(5):
            p = doc.new_page()
            p.insert_text((65,100), f"Tax Document Number {i}",fontsize=24)
        doc.save(path)

def test_files(root):
    path = root/'test.pdf'
    sample(path)
    split(path, root, 2, tick)
    parts = sorted(root.glob("test_*.pdf"))
    assert [len(opened(p)) for p in parts] == [2,2,1]
    merge(parts[::-1],root/'all.pdf',tick)
    with opened(root/'all.pdf') as d:
        assert [int(p.get_text().strip()[-1]) for p in d]==[4,2,3,0,1]
    try: merge(parts,path,tick)
    except FileExistsError: pass
    else: raise AssertionError

with tempfile.TemporaryDirectory() as folder:
    test_files(Path(folder))
    print("split merge OK")

def scans(path):
    with pdf.open() as d, pdf.open() as sample:
        p=sample.new_page(width=600,height=400)
        for i,s in enumerate(["HÓA ĐƠN GIÁ TRỊ GIA TĂNG","Công ty Việt Nam","Tax Document Number 12345","Total Invoice Number"]):
            p.insert_text((55,80+i*60),s,fontname='arial',fontfile='C:/Windows/Fonts/arial.ttf',fontsize=24)
        for a in (0,180,90,270):
            page=d.new_page(width=400 if a%180 else 600,height=600 if a%180 else 400)
            page.insert_image(page.rect,stream=raster(p,3,a).tobytes())
        d.save(path)

with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    path=root/'scan.pdf'
    scans(path)
    hits=search(path,'Việt Nam',False,tick)
    print(ascii(content(read(path,0,False)[0])))
    assert hits
    highlight(path,root/'marked.pdf',hits,tick)
    with opened(root/'marked.pdf') as d: assert d[0].first_annot
    rotate(path,root/'up.pdf',None,None,tick)
    with opened(root/'up.pdf') as d:
        print([p.rotation for p in d])
        assert [p.rotation for p in d]==[0,180,270,90]
    word(root/'up.pdf',root/'out.docx',False,True,tick)
    doc=Document(root/'out.docx')
    assert len(doc.inline_shapes)==4 and 'Việt Nam' in doc.paragraphs[0].text
    print("OCR highlight rotate DOCX OK")


with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    path=root/'large.pdf'
    with pdf.open() as d:
        for i in range(1000):
            page=d.new_page()
            page.insert_text((45,80),f'Tax invoice document number {i:04}')
            if i<4: page.set_rotation(i*90)
        d.save(path)
    hits=search(path,'Invoice',False,tick)
    assert len(hits)==1000
    highlight(path,root/'copy.pdf',hits,tick)
    with opened(root/'copy.pdf') as d:
        for p in d:
            assert p.first_annot.rect.intersects(p.search_for('invoice')[0])
            if p.number<4: assert (p.rotation+correction(p))%360==0
    assert search(path,'number 0999',False,tick)[0][0]==999
    def cancel(i,n):
        if i==3: raise InterruptedError()
    try: word(path,root/'cancel.docx',False,False,cancel)
    except InterruptedError: pass
    assert not (root/'cancel.docx').exists()
    print('1000 pages and cancellation OK')


