import layout_word
from engine import *
from zipfile import ZipFile
from lxml import etree as ET

def tick(*a): pass

def check(root):
    path=root/'form.pdf'
    with pdf.open() as d:
        p=d.new_page(width=595,height=842)
        p.draw_rect((60,105,510,177),width=1)
        p.draw_line((260,105),(260,177))
        p.draw_line((60,142),(510,142))
        p.insert_text((130,70),'HÓA ĐƠN BÁN HÀNG',fontname='arial',fontfile='C:/Windows/Fonts/arialbd.ttf',fontsize=23)
        for x,y,s in [(70,130,'Công ty Việt Nam'),(280,130,'Tax Document Number'),(70,165,'Thành tiền'),(280,165,'5.000.000 VND')]:
            p.insert_text((x,y),s,fontname='regular',fontfile='C:/Windows/Fonts/arial.ttf',fontsize=15)
        img=raster(p,3).tobytes()
        d.new_page(width=595,height=842).insert_image((0,0,595,842),stream=img)
        d.new_page(width=842,height=595).insert_text((150,200),'Landscape test',fontsize=20)
        page=d.new_page(width=595,height=842)
        page.draw_rect(page.rect,color=None,fill=(0,0,0))
        for y,line in [(72,"NỘI DUNG ĐỐI CHIẾU"),(120,"Hồ sơ này được lập để đối chiếu các thông tin"),(139,"trong tài liệu và xác nhận kết quả cuối cùng."),(190,"Đây là đoạn tiếp theo.")]:
            page.insert_text((65,y),line,fontfile="C:/Windows/Fonts/arial.ttf",fontname="arial",fontsize=14,color=(1,1,1))
        d.save(path)
    for mode in (False,True):
        dest=root/f'layout{mode}.docx'
        layout_word.export(path,dest,False,mode,tick)
        with ZipFile(dest) as z:
            xml=ET.fromstring(z.read('word/document.xml'))
            assert len(xml.findall('.//{*}anchor'))==(4 if mode else 0)
            assert len(xml.findall('.//{*}sectPr'))==4
            assert not xml.findall('.//{*}txbxContent')
            assert not xml.findall('.//{*}pBdr')
            assert not xml.findall('.//{*}framePr')
            if not mode:
                from docx.oxml.ns import qn
                assert xml.find(qn('w:background')).get(qn('w:color'))=='FFFFFF'
                for node in xml.findall('.//{*}r'):
                    if node.find(qn('w:t')) is not None:
                        assert node.find('.//{*}color').get(qn('w:val'))=='000000'
                result=Document(dest)
                assert len(result.tables)==2
                for table in result.tables:
                    assert table.cell(0,0).text=='Công ty Việt Nam'
                    assert '5.000.000' in table.cell(1,1).text
                assert result.paragraphs[-2].text=='Hồ sơ này được lập để đối chiếu các thông tin trong tài liệu và xác nhận kết quả cuối cùng.'
                assert result.paragraphs[-1].text=='Đây là đoạn tiếp theo.'
            if not mode: assert 'Công ty Việt Nam' in ''.join(xml.itertext())
    word(path,root/'flow.docx',False,False,tick)
    flow=Document(root/'flow.docx')
    assert 'thông tin trong tài liệu' in flow.paragraphs[-2].text
    assert len(flow.sections)==1 and not flow.tables
    print('DOCX layout and reflow OK')

if __name__=='__main__':
    import sys
    if len(sys.argv)>1: check(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as folder: check(Path(folder))


