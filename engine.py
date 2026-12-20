import math
import os
import multiprocessing
import shutil
from pathlib import Path
import tempfile
from contextlib import contextmanager
import pymupdf as pdf

def opened(path):
    doc = pdf.open(path)
    if not doc.is_pdf or doc.needs_pass or not len(doc):
        doc.close()
        raise ValueError("Cần PDF có trang và đã mở khóa.")
    return doc

@contextmanager
def output(target):
    target = Path(target)
    if target.exists():
        raise FileExistsError(f"Tệp đã tồn tại. Hãy chọn tên mới.\n{target}")
    fd, tmp = tempfile.mkstemp(dir=target.parent, suffix=target.suffix)
    os.close(fd)
    try:
        yield tmp
        os.rename(tmp, target)  # Windows refuses existing destinations
    finally:
        Path(tmp).unlink(missing_ok=True)

# Target image resolution (dpi) and JPEG quality, from high to smallest.
COMPRESSION_LEVELS = {
    1: (220, 88), 2: (200, 84), 3: (180, 80), 4: (165, 76), 5: (150, 72),
    6: (135, 66), 7: (120, 60), 8: (105, 52), 9: (95, 42), 10: (80, 30),
}

def _shrink_image(doc, xref, scale, quality, budget):
    # Leave stencils, transparency and images with special colour mappings intact.
    if any(doc.xref_get_key(xref, key)[0] != 'null'
           for key in ('SMask', 'Mask', 'SMaskInData', 'Alternates')):
        return
    if doc.xref_get_key(xref, 'ImageMask')[1] == 'true':
        return
    pix = pdf.Pixmap(doc, xref)
    if pix.alpha or not pix.colorspace:
        return
    if pix.n not in (1, 3):
        pix = pdf.Pixmap(pdf.csRGB, pix)
    mono = pix.n == 1 and doc.xref_get_key(xref, 'BitsPerComponent')[1] == '1'
    if mono:
        # Keep thin strokes at a higher resolution than colour photographs.
        scale = min(1, scale*2)
    if scale < 1:
        pix = pdf.Pixmap(pix, max(1, round(pix.width*scale)),
                         max(1, round(pix.height*scale)), None)
    if mono:
        import numpy as np
        import zlib
        gray = np.frombuffer(pix.samples_mv, dtype=np.uint8).reshape(pix.height, pix.stride)
        packed = np.packbits(gray[:, :pix.width] >= 160, axis=1)
        data = zlib.compress(packed.tobytes())
    else:
        data = pix.tobytes('jpeg', jpg_quality=quality)
        if budget and len(data)>budget and max(pix.width,pix.height)>720:
            # A second, bounded reduction for photo-heavy scans. Keep colour
            # (including stamps) and avoid shrinking an entire page indefinitely.
            ratio = max(720/max(pix.width,pix.height), math.sqrt(budget/len(data)))
            pix = pdf.Pixmap(pix, max(1, round(pix.width*ratio)),
                             max(1, round(pix.height*ratio)), None)
            data = pix.tobytes('jpeg', jpg_quality=22)
    if len(data) >= len(doc.xref_stream_raw(xref)):
        return
    # Keep the same object number so shared images, forms and text stay in place.
    doc.update_stream(xref, data, compress=False)
    for key, value in [('Width', str(pix.width)), ('Height', str(pix.height)),
                       ('Filter', '/FlateDecode' if mono else '/DCTDecode'),
                       ('DecodeParms', 'null'), ('Decode', 'null'),
                       ('ColorSpace', '/DeviceGray' if pix.n == 1 else '/DeviceRGB'),
                       ('BitsPerComponent', '1' if mono else '8')]:
        doc.xref_set_key(xref, key, value)

def _compress_pages(doc, level, send):
    dpi, quality = COMPRESSION_LEVELS[level]
    budget = 4*1024**2//len(doc) if level == 10 else None
    total = 2*len(doc)+1
    scales = {}
    pages = []
    # Size shared images for their largest placement. Avoid decoding every
    # image just to match its xref by hash during this first pass.
    for i, page in enumerate(doc):
        placements = {}
        for info in page.get_image_info():
            a,b,c,d,_,_ = info['transform']
            dims = info['width'], info['height']
            scale = max(math.hypot(a,b)/dims[0], math.hypot(c,d)/dims[1])*dpi/72
            placements[dims] = max(placements.get(dims, 0), scale)
        refs = []
        for xref, mask, w, h, bits, *_ in page.get_images():
            if not xref or mask or w*h < 16384:
                continue
            scale = min(1, placements.get((w,h), 1))
            if level == 10:
                scale = min(scale, 960/max(w,h))
            scales[xref] = max(scales.get(xref, 0), scale)
            refs.append(xref)
        pages.append(refs)
        send((i+1, total))
    for i, refs in enumerate(pages):
        for xref in refs:
            if xref in scales:
                _shrink_image(doc, xref, scales.pop(xref), quality, budget)
        send((len(doc)+i+1, total))

def _compress_worker(path, tmp, level, pipe):
    try:
        with opened(path) as doc:
            pages = len(doc)
            _compress_pages(doc, level, pipe.send)
            doc.save(tmp, garbage=2, deflate=True, deflate_fonts=True,
                     deflate_images=True, use_objstms=True, compression_effort=60,
                     encryption=pdf.PDF_ENCRYPT_KEEP)
        with opened(tmp) as check:
            if len(check) != pages:
                raise ValueError("Số trang sau khi nén không khớp với bản gốc.")
        pipe.send(None)
    except Exception as exc:
        pipe.send(str(exc))
    finally:
        pipe.close()

def compress(path, target, level, tick):
    if level not in COMPRESSION_LEVELS:
        raise ValueError('Mức nén phải từ 1 đến 10.')
    original = Path(path).stat().st_size
    # The parent owns the temporary file, even if the child is stopped in a
    # native PDF operation. Only publish a fully validated result.
    ctx = multiprocessing.get_context('spawn')
    with output(target) as tmp:
        step, total = 0, 1
        tick(step, total)
        reader, writer = ctx.Pipe(duplex=False)
        worker = ctx.Process(target=_compress_worker, args=(path, tmp, level, writer))
        with reader, writer:
            worker.start()
            writer.close()
            try:
                while True:
                    if reader.poll(.1):
                        message = reader.recv()
                        if message is None:
                            break
                        if isinstance(message, str):
                            raise RuntimeError(message)
                        step, total = message
                    tick(step, total)
            except EOFError:
                raise RuntimeError('Tiến trình nén PDF đã dừng bất thường.') from None
            except BaseException:
                worker.terminate()
                raise
            finally:
                worker.join()
                worker.close()
        size = Path(tmp).stat().st_size
        if size >= original:
            # Avoid degrading images when rewriting cannot save space.
            shutil.copyfile(path, tmp)
            size = original
        tick(total, total)
    return original, size

def split(path, folder, size, tick):
    with opened(path) as src:
        if size < 1:
            raise ValueError("Số trang phải dương.")
        for i in range(0, len(src), size):
            end = min(i+size, len(src))
            dest = Path(folder)/f"{Path(path).stem}_{i+1:04}-{end:04}.pdf"
            with output(dest) as tmp, pdf.open() as part:
                part.insert_pdf(src, from_page=i, to_page=end-1)
                part.save(tmp)
            tick(end, len(src))
    return folder

def merge(paths, target, tick):
    with output(target) as tmp, pdf.open() as result:
        for i, path in enumerate(paths):
            with opened(path) as src:
                result.insert_pdf(src)
            tick(i+1, len(paths))
        result.save(tmp)
    return target

import re
import io
import unicodedata
from collections import OrderedDict
from docx import Document
from docx.shared import Inches, Pt

DATA = str(Path(__file__).resolve().parent/'tessdata')

def raster(page, scale, angle=0, limit=12000000):
    r = page.rect
    scale = min(scale, math.sqrt(limit/(r.width*r.height)), 15000/max(r.width,r.height))
    return page.get_pixmap(matrix=pdf.Matrix(scale, scale).prerotate(angle), alpha=False)

def recognize(page, angle=0, scale=3.5):
    pix = raster(page, scale, angle)
    raw = pix.pdfocr_tobytes(language="vie+eng", tessdata=DATA)
    with pdf.open(stream=raw, filetype='pdf') as scan:
        p = scan[0]
        matrix = p.rect.torect(page.rect)
        return [(tuple(pdf.Rect(w[:4])*matrix), w[4], w[5:7])
                for w in p.get_text("words",sort=True)]

def extract(page, force=False, defer=False):
    words = page.get_text("words", sort=True)
    native = [(tuple(pdf.Rect(w[:4])*page.rotation_matrix),w[4],w[5:7]) for w in words]
    areas = [pdf.Rect(img['bbox'])*page.rotation_matrix for img in page.get_image_info()]
    if areas or force:
        from scan_reader import hidden_layer, read_scan
        if force or not native or hidden_layer(page,areas) or any('\ufffd' in w[1] for w in native):
            if defer: return None
            try:
                scanned=read_scan(page)
                if scanned: return scanned, True
            except (RuntimeError,ValueError,OSError):
                pass
            return recognize(page), True
    elif not native or any('\ufffd' in w[1] for w in native):
        if defer: return None
        return recognize(page), True
    # Include text inside images on mixed pages without duplicating a scan's text layer.
    if any(a.get_area()>page.rect.get_area()*.015 and
           sum(pdf.Rect(w[0]).intersects(a) for w in native)<3 for a in areas):
        if defer: return None
        extra = [w for w in recognize(page) if not any(
            pdf.Rect(w[0]).intersects(pdf.Rect(n[0])) for n in native)]
        if extra:
            return sorted(native+extra,key=lambda w:(round(w[0][1]/6),w[0][0])), True
    return native, False

from collections import deque
from concurrent.futures import Future
import page_tasks

# Accessed only from the one document thread. Futures hold the scan results
# for the viewer, search and export without copying or re-running OCR.
_pages = OrderedDict()


def request(path,index,force,page=None,stamp=None):
    if stamp is None:
        stamp=os.stat(path).st_mtime_ns
    key = (str(path),stamp,index,force)
    if key in _pages:
        cached=_pages[key]
        if not isinstance(cached,Future) or not cached.done() or (
                not cached.cancelled() and cached.exception() is None):
            _pages.move_to_end(key)
            return cached
        del _pages[key]
    if page is None:
        with opened(path) as doc:
            return request(path,index,force,doc[index],stamp)
    value=extract(page,force,defer=page_tasks.window()>1)
    if value is None:
        try:
            value=page_tasks.submit(page,force)
        except (RuntimeError,ValueError,OSError):
            value=None
        if value is None: value=extract(page,force)
    _pages[key]=value
    if len(_pages)>48:
        _pages.popitem(last=False)
    return value


def viewer_request(path,index,force):
    key=(str(path),os.stat(path).st_mtime_ns,index,force)
    if key not in _pages:
        busy=sum(isinstance(v,Future) and not v.done() for v in _pages.values())
        if busy>=min(2,page_tasks.window()):
            return None
    return request(path,index,force)


def resolve(value):
    return value.result() if isinstance(value,Future) else value


def read(path,index,force,page=None):
    return resolve(request(path,index,force,page))


def ordered_pages(doc,path,force,images_only=False):
    """Extract a bounded window ahead while emitting pages in source order."""
    queued=deque()
    stamp=os.stat(path).st_mtime_ns
    cursor=0
    try:
        for i in range(len(doc)):
            while cursor<len(doc) and len(queued)<page_tasks.window():
                page=doc[cursor]
                try:
                    task=None if images_only else request(path,cursor,force,page,stamp)
                except (RuntimeError,ValueError,OSError) as error:
                    task=Future()
                    task.set_exception(error)
                queued.append((cursor,page,task))
                cursor+=1
            yield queued.popleft()
    finally:
        for _,_,task in queued:
            if isinstance(task,Future): task.cancel()


def content(words):
    return ''.join(('' if not i else ' ' if words[i-1][2]==w[2] else '\n')+w[1]
                   for i,w in enumerate(words))

def normalized(s):
    return ' '.join(unicodedata.normalize('NFC',s).casefold().split())

def matches(words, query):
    from bisect import bisect_right
    tokens = [normalized(w[1]) for w in words]
    starts, pos = [], 0
    for t in tokens:
        starts.append(pos)
        pos += len(t)+1
    text = ' '.join(tokens)
    q = normalized(query)
    if not q: return
    pattern = ' ?'.join(re.escape(t) for t in q.split())
    for hit in re.finditer(pattern,text):
        start = bisect_right(starts,hit.start())-1
        end = bisect_right(starts,hit.end()-1)
        boxes = []
        for j in range(start,end):
            x,y,r,b=words[j][0]
            unit=(r-x)/max(1,len(tokens[j]))
            left=max(0,hit.start()-starts[j])
            right=max(0,starts[j]+len(tokens[j])-hit.end())
            boxes.append((x+left*unit,y,r-right*unit,b))
        yield boxes, ' '.join(w[1] for w in words[max(0,start-3):end+5])

def search(path, query, force, tick):
    hits = []
    with opened(path) as doc:
        for i,_,task in ordered_pages(doc,path,force):
            words,_ = resolve(task)
            for boxes,line in matches(words, query):
                hits.append((i,boxes,line))
            tick(i+1,len(doc))
    return hits

def highlight(path,target,hits,tick):
    with output(target) as tmp, opened(path) as doc:
        for j,(i,boxes,_) in enumerate(hits):
            page = doc[i]
            annotation=page.add_highlight_annot([(pdf.Rect(b)*page.derotation_matrix).quad for b in boxes])
            annotation.set_colors(stroke=(1,1,0))
            annotation.update()
            tick(j+1,len(hits))
        doc.save(tmp)
    return target

def word_colors(doc):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import RGBColor
    background=OxmlElement('w:background')
    background.set(qn('w:color'),'FFFFFF')
    doc._element.insert(0,background)
    doc.styles['Normal'].font.color.rgb=RGBColor(0,0,0)

def word(path,target,force,images,tick):
    out = Document()
    word_colors(out)
    style = out.styles['Normal']
    style.font.name = 'Calibri'
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(0)
    missing = []
    with output(target) as tmp, opened(path) as doc:
        for i,page,task in ordered_pages(doc,path,force):
            if i and images: out.add_page_break()
            try:
                words,ocr = resolve(task)
            except (RuntimeError, ValueError, OSError):
                words,ocr = [], True
            text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', '', content(words))
            if text.strip() and not images:
                from layout_word import flowing_text
                for paragraph in flowing_text(words):
                    out.add_paragraph(paragraph)
            elif text.strip(): out.add_paragraph(text)
            else: missing.append(i+1)
            if not text.strip() or (images and ocr):
                pix = raster(page,1.6)
                out.add_picture(io.BytesIO(pix.tobytes('png')),
                                width=Inches(min(6,8*pix.width/pix.height)))
            tick(i+1,len(doc))
        out.save(tmp)
    return str(target)+(f"\nTrang chỉ có ảnh, chưa đọc được chữ ({len(missing)}): {missing[:30]}" if missing else "")

def correction(page):
    votes = [0]*4
    for block in page.get_text('dict',flags=0)['blocks']:
        for line in block.get('lines',[]):
            dx,dy = line['dir']
            index = round(math.atan2(dy,dx)*2/math.pi)+page.rotation//90
            votes[-index%4] += sum(len(s['text']) for s in line['spans'])
    if max(votes)>=12: return votes.index(max(votes))*90
    scores = []
    for angle in range(0,360,90):
        tokens = [w[1].casefold() for w in recognize(page,angle,2)]
        score = sum(len(t) + (6 if t in COMMON else 0) for t in tokens if t.isalpha() and len(t)>1)
        scores.append(score)
    best = max(scores)
    return scores.index(best)*90 if best>=12 and best>sorted(scores)[-2]*1.12 else 0

COMMON = set("cộng hòa xã hội chủ nghĩa việt nam độc lập tự do hạnh phúc biên bản thuế hóa đơn ngày tháng năm công ty số tiền và của người the of to in is for document invoice total tax number".split())

def rotate(path,target,index,angle,tick):
    changed=0
    with output(target) as tmp, opened(path) as doc:
        indices = range(len(doc)) if index is None else [index]
        for j,i in enumerate(indices):
            page=doc[i]
            delta=correction(page) if angle is None else angle
            if delta:
                page.set_rotation((page.rotation+delta)%360)
                changed+=1
            tick(j+1,len(indices))
        doc.save(tmp)
    return f"{target}\nĐã xoay {changed} trang."



