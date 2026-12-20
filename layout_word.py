"""Editable DOCX export with ordinary Word paragraphs and tables."""
import io
import re
from dataclasses import dataclass
from statistics import median
from bisect import bisect_right
from lxml import etree
from docx import Document
from docx.text.paragraph import Paragraph
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
import engine as core

pdf = core.pdf
BLACK = RGBColor(0, 0, 0)


def clean(value):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', '', value).strip()


@dataclass
class Piece:
    box: pdf.Rect
    text: str
    size: float
    font: str = 'Arial'
    flags: int = 0


def pieces(page, words, ocr):
    if ocr:
        for coords, text, _ in getattr(words,'aligned',words):
            box = pdf.Rect(coords)
            if clean(text):
                yield Piece(box,clean(text),min(22,max(7,box.height)), 'Times New Roman')
        return
    for block in page.get_text('dict', flags=0)['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                text = clean(span['text'])
                if not text:
                    continue
                font = span['font'].lower()
                family = ('Times New Roman' if 'times' in font else
                          'Courier New' if 'courier' in font else
                          'Calibri' if 'calibri' in font else 'Arial')
                yield Piece(pdf.Rect(span['bbox'])*page.rotation_matrix,
                            text, span['size'], family, span['flags'])


def bounds(items):
    rect = pdf.Rect()
    for item in items:
        rect |= item.box
    return rect


def rows(items):
    result = []
    for part in sorted(items, key=lambda p: p.box.y0+p.box.y1):
        if result:
            last = result[-1][0].box
            if abs(part.box.y0+part.box.y1-last.y0-last.y1) < .85*max(last.height,part.box.height):
                result[-1].append(part)
                continue
        result.append([part])
    for row in result:
        row.sort(key=lambda p: p.box.x0)
    return result


def joinable(group, row, width):
    prev = group[-1]
    a, b = bounds(prev), bounds(row)
    size = median(p.size for p in prev)
    other = median(p.size for p in row)
    gap = b.y0-a.y1
    if gap > .62*size or gap < -.55*size or abs(other-size) > .28*size:
        return False
    if re.match(r'^(?:[•▪●–-]|\d+[.)]|[a-zA-Z][.)])(?:\s|$)', row[0].text):
        return False
    if b.x0-a.x0 > 1.1*size or a.x0-b.x0 > 4*size:
        return False
    if any(y.box.x0-x.box.x1 > 2*size for line in (prev,row) for x,y in zip(line,line[1:])):
        return False
    if any(token.text.endswith(":") for token in row[:3]) and any(token.text.endswith(":") for token in prev[:3]):
        return False
    if a.width < .55*width and b.width > a.width*1.5 and len(group)==1:
        return False
    if prev[-1].text.endswith(('.', '!', '?', ':', ';')) and a.width < .8*width:
        return False
    return not (prev[0].flags & 16 and not row[0].flags & 16 and len(prev)==1)


def paragraphs(items,width):
    groups=[]
    for row in rows(items):
        if groups and joinable(groups[-1],row,width):
            groups[-1].append(row)
        else:
            groups.append([row])
    return groups


def write_text(p, group, scale, origin, ocr):
    # Words in a paragraph reflow when edited. Tabs are only for large gaps.
    fmt=p.paragraph_format
    fmt.space_after=Pt(0)
    fmt.widow_control=False
    fmt.line_spacing=1.0
    chunks=[]
    for j,row in enumerate(group):
        size=median(w.size for w in row)
        for k,item in enumerate(row):
            prefix=' ' if j or k else ''
            if k:
                gap=item.box.x0-row[k-1].box.x1
                if gap>2*size:
                    fmt.tab_stops.add_tab_stop(Pt(max(0,item.box.x0-origin)*scale))
                    prefix='\t'
                elif gap < .08*size and not ocr:
                    prefix=''
            if j and not k and group[j-1][-1].text.endswith('-'):
                prefix=''
            style=(item.font,max(2,round((size if ocr else item.size)*scale*2)/2),
                   bool(item.flags & 16),bool(item.flags & 2))
            if not chunks or chunks[-1][0]!=style:
                chunks.append((style,[]))
            chunks[-1][1].append(prefix+item.text)
    # Format a contiguous span once, not one XML run per OCR token.
    for (font,size,bold,italic),texts in chunks:
        run=p.add_run(''.join(texts))
        run.font.color.rgb=BLACK
        run.font.name=font
        run.font.size=Pt(size)
        run.bold=bold
        run.italic=italic


def clusters(values):
    groups=[]
    for v in sorted(values):
        if not groups or v-groups[-1][-1]>2:
            groups.append([])
        groups[-1].append(v)
    return [sum(g)/len(g) for g in groups]


def scan_grids(page):
    """Locate ruled tables in raster pages by repeated horizontal and vertical lines."""
    zoom=min(2,2400/max(page.rect.width,page.rect.height))
    pix=page.get_pixmap(matrix=pdf.Matrix(zoom,zoom),colorspace=pdf.csGRAY)
    w,h=pix.width,pix.height
    data=pix.samples.translate(bytes(1 if i<175 else 0 for i in range(256)))
    pattern=re.compile(b'\x01{%d,}'%max(60,w//5))
    bands=[]
    for y in range(h):
        for match in pattern.finditer(data[y*w:(y+1)*w]):
            x,r=match.span()
            for left,right,ys in bands:
                if abs(left-x)<5 and abs(right-r)<5:
                    ys.append(y)
                    break
            else:
                bands.append((x,r,[y]))
    for left,right,ys in bands:
        ys=clusters(ys)
        if len(ys)<3:
            continue
        top,bottom=int(ys[0]),int(ys[-1])
        xs=clusters(x for x in range(left,right)
                    if data[top*w+x:bottom*w+x:w].count(1)>.86*(bottom-top))
        if 3<=len(xs)<=64 and min(b-a for a,b in zip(ys,ys[1:]))>6:
            yield [x/zoom for x in xs],[y/zoom for y in ys]


def grids(page,ocr):
    if not page.rotation and page.get_drawings():
        try:
            for table in page.find_tables().tables:
                xs=clusters(x for c in table.cells for x in (c[0],c[2]))
                ys=clusters(y for c in table.cells for y in (c[1],c[3]))
                if 3<=len(xs)<=64 and len(ys)>=3:
                    yield xs,ys
        except (ValueError,RuntimeError,IndexError):
            pass
    if ocr or page.rotation:
        yield from scan_grids(page)


def blocks(page,items,ocr,scan=None):
    result=[]
    candidates=([(g.xs,g.ys,g.merges) for g in scan.grids] if scan is not None
                else [(xs,ys,[]) for xs,ys in grids(page,ocr)])
    for xs,ys,merges in candidates:
        box=pdf.Rect(xs[0],ys[0],xs[-1],ys[-1])
        cells={}
        rest=[]
        for part in items:
            x,y=(part.box.tl+part.box.br)*.5
            if pdf.Point(x,y) in box:
                key=bisect_right(ys,y)-1,bisect_right(xs,x)-1
                cells.setdefault(key,[]).append(part)
            else:
                rest.append(part)
        if len(cells)>=2:
            result.append((box,'table',(xs,ys,cells,merges)))
            items=rest
    for img in page.get_image_info():
        rect=(pdf.Rect(img['bbox'])*page.rotation_matrix)&page.rect
        if rect.width<10 or rect.height<10 or rect.get_area()>.65*page.rect.get_area():
            continue
        if any(rect.intersects(p.box) for p in items) or any(rect.intersects(b[0]) for b in result):
            continue
        result.append((rect,'picture',None))
    width=max(1,bounds(items).width)
    for group in paragraphs(items,width):
        result.append((bounds([p for row in group for p in row]),'text',group))
    return sorted(result,key=lambda b:(b[0].y0,b[0].x0))


def add_table(out,grid,scale,left,ocr):
    xs,ys,cells,merges=grid
    table=out.add_table(rows=len(ys)-1,cols=len(xs)-1)
    table.style='Table Grid'
    table.autofit=False
    table.alignment=WD_TABLE_ALIGNMENT.LEFT
    indent=OxmlElement('w:tblInd')
    indent.set(qn('w:type'),'dxa')
    indent.set(qn('w:w'),str(round((xs[0]-left)*scale*20)))
    table._tbl.tblPr.append(indent)
    for j,col in enumerate(table.columns):
        col.width=Pt((xs[j+1]-xs[j])*scale)
    if ocr:
        margins=OxmlElement('w:tblCellMar')
        for edge in ('left','right','top','bottom'):
            edge_node=OxmlElement('w:'+edge)
            edge_node.set(qn('w:w'),'20' if edge in ('left','right') else '0')
            edge_node.set(qn('w:type'),'dxa')
            margins.append(edge_node)
        table._tbl.tblPr.append(margins)
    for i,row in enumerate(table.rows):
        row.height=Pt((ys[i+1]-ys[i])*scale)
        for j,cell in enumerate(row.cells):
            cell.width=Pt((xs[j+1]-xs[j])*scale)
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.paragraphs[0].paragraph_format.line_spacing=Pt(1)
    ends={}
    for u,v,r,c in merges:
        table.cell(u,v).merge(table.cell(r,c))
        ends[u,v]=(r,c)
        parts=cells.setdefault((u,v),[])
        for i in range(u,r+1):
            for j in range(v,c+1):
                if (i,j)!=(u,v): parts.extend(cells.pop((i,j),[]))
    lookup=table._cells
    for (i,j),parts in cells.items():
        if not parts: continue
        cell=lookup[i*(len(xs)-1)+j]
        group=rows(parts)
        if not ocr:
            write_text(cell.paragraphs[0],group,scale,xs[j],False)
            continue
        r,c=ends.get((i,j),(i,j))
        width=xs[c+1]-xs[j]
        available=(ys[r+1]-ys[i])/len(group)
        for k,line in enumerate(group):
            p=cell.paragraphs[0] if not k else cell.add_paragraph()
            size=min(12,available*.76,scan_size(line,width-3))
            if width<90 or ((r>i or c>j) and i==0):
                p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            for part in line:
                part.size=max(6.5,size)
            write_text(p,[line],scale,xs[j],True)
            p.paragraph_format.line_spacing=Pt(max(7.5,min(available-.6,max(9,size*1.17)))*scale)


_times=pdf.Font('tiro')

def scan_size(row,width):
    # OCR font boxes often span several baselines. Infer point size from
    # horizontal ink extents and the metrics of the chosen serif typeface.
    sizes=[p.box.width/max(.3,_times.text_length(p.text,fontsize=1))
           for p in row if len(p.text)>=2]
    typical=median(sizes) if sizes else median(p.size for p in row)
    units=_times.text_length(' '.join(p.text for p in row),fontsize=1)
    return min(max(8,typical),max(7,width/max(.3,units)*.96),18)


def editable(out,section,page,items,ocr,scale,scan=None):
    footer=getattr(scan,"footer",None)
    if footer:
        above=[part for part in items if (part.box.y0+part.box.y1)/2<footer]
        if above: items=above
        else: footer=None
    content=blocks(page,items,ocr,scan)
    if ocr:
        for box,kind,group in content:
            if kind!='text': continue
            size=median(scan_size(row,page.rect.width-row[0].box.x0-15) for row in group)
            for row in group:
                for part in row:
                    part.size=round(size*2)/2
                    if all(not x.text.islower() and x.text.upper()==x.text for x in row):
                        part.flags|=16
    left=min(box.x0 for box,_,_ in content)
    left=max(0,min(left,page.rect.width*.18))
    right=min(left,max(0,page.rect.width-max(box.x1 for box,_,_ in content)))
    top=max(0,content[0][0].y0)
    if ocr: right=min(right,20)
    section.left_margin=Pt(left*scale)
    section.right_margin=Pt(right*scale*.85)
    section.top_margin=Pt(top*scale)
    last=top
    for box,kind,value in content:
        gap=max(0,box.y0-last)*(.72 if ocr else 1)
        if kind=='table':
            if gap>2:
                spacer=out.add_paragraph()
                spacer.paragraph_format.line_spacing=Pt(gap*scale)
            add_table(out,value,scale,left,ocr)
        else:
            p=out.add_paragraph()
            fmt=p.paragraph_format
            fmt.space_before=Pt(gap*scale)
            fmt.left_indent=Pt(max(0,box.x0-left)*scale)
            if kind=='picture':
                pix=page.get_pixmap(matrix=pdf.Matrix(2,2),clip=box)
                p.add_run().add_picture(io.BytesIO(pix.tobytes('png')),width=Pt(box.width*scale))
            else:
                centered=abs((box.x0+box.x1)-page.rect.width)<20 and box.width<.8*page.rect.width
                if centered:
                    fmt.alignment=WD_ALIGN_PARAGRAPH.CENTER
                    fmt.left_indent=Pt(0)
                elif len(value)>1:
                    fmt.first_line_indent=Pt((value[0][0].box.x0-box.x0)*scale)
                write_text(p,value,scale,box.x0,ocr)
                if len(value)>1:
                    # Follow the original line spacing but let Word wrap the text.
                    size=median(part.size for row in value for part in row)
                    advance=(bounds(value[-1]).y0-bounds(value[0]).y0)/(len(value)-1)
                    fmt.line_spacing=max(1,min(1.6,advance/(1.15*size))) if size else 1
                if ocr:
                    # Leave space for accents and avoid adding another line
                    # of leading for every paragraph in a dense scan.
                    size=value[0][0].size
                    fmt.line_spacing=Pt(size*1.14*scale)
        last=box.y1
    if footer:
        clip=pdf.Rect(0,footer,page.rect.width,page.rect.height)
        pix=page.get_pixmap(clip=clip,matrix=pdf.Matrix(3,3))
        p=out.add_paragraph()
        p.paragraph_format.left_indent=Pt(-left*scale)
        p.paragraph_format.right_indent=Pt(-right*scale)
        p.paragraph_format.space_before=Pt(1)
        p.add_run().add_picture(io.BytesIO(pix.tobytes("png")),width=Pt((page.rect.width-2)*scale))


def flowing_text(words):
    # A single column without per-page positioning for long-form editing.
    items=[Piece(pdf.Rect(b),clean(text),max(1,b[3]-b[1])) for b,text,_ in words if clean(text)]
    if not items:
        return
    for group in paragraphs(items,bounds(items).width):
        yield ' '.join(item.text for row in group for item in row)


def picture_page(out,page,width,height):
    p=out.add_paragraph()
    p.paragraph_format.line_spacing=Pt(1)
    image=core.raster(page,2.5).tobytes('png')
    inline=p.add_run().add_picture(io.BytesIO(image),width=Pt(width),height=Pt(height))._inline
    anchor=OxmlElement('wp:anchor')
    for name,value in dict(distT=0,distB=0,distL=0,distR=0,simplePos=0,relativeHeight=0,
                           behindDoc=1,locked=0,layoutInCell=1,allowOverlap=1).items():
        anchor.set(name,str(value))
    etree.SubElement(anchor,qn('wp:simplePos'),x='0',y='0')
    for axis in 'HV':
        pos=etree.SubElement(anchor,qn('wp:position'+axis),relativeFrom='page')
        etree.SubElement(pos,qn('wp:posOffset')).text='0'
    anchor.append(inline.extent)
    anchor.append(OxmlElement('wp:wrapNone'))
    for child in list(inline):
        anchor.append(child)
    inline.getparent().replace(inline,anchor)


def export(path,target,force,facsimile,tick):
    out=Document()
    core.word_colors(out)
    style=out.styles['Normal']
    style.paragraph_format.space_after=Pt(0)
    style.paragraph_format.space_before=Pt(0)
    style.paragraph_format.line_spacing=1
    missing=[]
    with core.output(target) as tmp, core.opened(path) as doc:
        for i,page,task in core.ordered_pages(doc,path,force,facsimile):
            section=out.add_section() if i else out.sections[0]
            if i:
                # The section break precedes the final sectPr. Building the
                # entire paragraphs list here costs O(n²) on large documents.
                Paragraph(out._element.body[-2],out).paragraph_format.line_spacing=Pt(1)
            width,height=page.rect.width,page.rect.height
            scale=min(1,1584/max(width,height))
            width,height=width*scale,height*scale
            section.orientation=WD_ORIENT.LANDSCAPE if width>height else WD_ORIENT.PORTRAIT
            section.page_width,section.page_height=Pt(width),Pt(height)
            section.top_margin=section.bottom_margin=section.left_margin=section.right_margin=Pt(0)
            section.header_distance=section.footer_distance=Pt(0)
            items=[]
            if not facsimile:
                try:
                    words,ocr=core.resolve(task)
                    items=list(pieces(page,words,ocr))
                except (RuntimeError,ValueError,OSError):
                    items=[]
                if not items: missing.append(i+1)
            if items:
                editable(out,section,page,items,ocr,scale,words if hasattr(words,"grids") else None)
            else:
                picture_page(out,page,width,height)
            tick(i+1,len(doc))
        out.save(tmp)
    return str(target)+(f'\nTrang giữ nguyên dạng ảnh: {missing[:30]}' if missing else '')


