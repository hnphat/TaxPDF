"""Offline scan analysis. Keep OCR coordinates in both deskewed and PDF space."""
from pathlib import Path
from dataclasses import dataclass
from statistics import median
import unicodedata
import cv2
import numpy as np
import pymupdf as pdf

DATA = Path(__file__).resolve().parent/'tessdata'


class ScanWords(list):
    """Regular viewer words plus the aligned geometry needed by the DOCX writer."""


@dataclass
class Grid:
    xs: list
    ys: list
    merges: list


def hidden_layer(page, areas):
    if not areas or sum((a & page.rect).get_area() for a in areas) < .65*page.rect.get_area():
        return False
    traces=page.get_texttrace()
    total=sum(len(t['chars']) for t in traces)
    invisible=sum(len(t['chars']) for t in traces if t['type']==3 or t.get('opacity',1)<.05)
    return total>0 and invisible>=.8*total


def straighten(gray):
    h,w=gray.shape
    ratio=min(1,1500/w)
    small=cv2.resize(gray,None,fx=ratio,fy=ratio,interpolation=cv2.INTER_AREA)
    _,ink=cv2.threshold(small,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    lines=cv2.HoughLinesP(ink,1,np.pi/1800,80,minLineLength=max(80,small.shape[1]//5),
                          maxLineGap=6)
    angles=[]
    if lines is not None:
        for x,y,r,b in lines[:,0]:
            angle=np.degrees(np.arctan2(float(b-y),float(r-x)))
            if abs(angle)<5:
                angles.append(angle)
    if len(angles)>=3 and np.std(angles)<.45:
        angle=median(angles)
    else:
        # Projection sharpness peaks when separate lines of type are horizontal.
        mh,mw=ink.shape
        def score(a):
            mat=cv2.getRotationMatrix2D((mw/2,mh/2),a,1)
            counts=cv2.warpAffine(ink,mat,(mw,mh)).sum(axis=1,dtype=np.float64)
            return counts.dot(counts)
        angle=max(np.arange(-3,3.01,.25),key=score)
        if score(angle)<=score(0)*1.025:
            angle=0
    if abs(angle)<.09: angle=0
    mat=cv2.getRotationMatrix2D((w/2,h/2),angle,1)
    if angle:
        gray=cv2.warpAffine(gray,mat,(w,h),flags=cv2.INTER_CUBIC,borderValue=255)
    return gray,cv2.invertAffineTransform(mat)


def group(values,dist):
    groups=[]
    for v in sorted(values):
        if not groups or v-groups[-1][-1]>dist:
            groups.append([])
        groups[-1].append(v)
    return [round(median(g)) for g in groups]


def rules(gray,scale):
    h,w=gray.shape
    ink=cv2.threshold(gray,190,255,cv2.THRESH_BINARY_INV)[1]
    def strokes(x,y):
        closed=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((min(3,y),min(3,x)),np.uint8))
        return cv2.morphologyEx(closed,cv2.MORPH_OPEN,np.ones((y,x),np.uint8))
    hor=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,max(40,round(scale*24))),np.uint8))
    ver=strokes(1,max(36,round(scale*21)))
    both=cv2.dilate(hor|ver,np.ones((7,7),np.uint8))
    contours=cv2.findContours(both,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    grids=[]
    removed=np.zeros_like(gray)
    for cnt in contours:
        x,y,bw,bh=cv2.boundingRect(cnt)
        if bw<.18*w or bh<18*scale: continue
        area=np.s_[y:y+bh,x:x+bw]
        def coords(mask,axis,minimum,start):
            parts=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
            boxes=[cv2.boundingRect(c) for c in parts]
            return group([start+b[axis]+b[axis+2]/2 for b in boxes
                          if b[3-axis]>minimum and b[axis+2]<scale*6],2*scale)
        xs=coords(ver[area],0,min(.4*bh,scale*32),x)
        ys=coords(hor[area],1,min(.3*bw,scale*45),y)
        if not (3<=len(xs)<=64 and 2<=len(ys)<=250): continue
        if xs[-1]-xs[0]<bw*.85 or ys[-1]-ys[0]<bh*.8: continue
        if min(np.diff(xs))<scale*6 or min(np.diff(ys))<scale*5: continue
        merges=[]
        radius=max(3,round(scale*1.6))
        for j,(a,b) in enumerate(zip(xs,xs[1:])):
            start=0
            for i in range(1,len(ys)):
                k=ys[i]
                fraction=hor[max(0,k-radius):k+radius,a:b].any(axis=0).mean()
                if fraction>.55 or i==len(ys)-1:
                    if i-start>1: merges.append((start,j,i-1,j))
                    start=i
        for i,(a,b) in enumerate(zip(ys,ys[1:])):
            start=0
            for j in range(1,len(xs)):
                k=xs[j]
                fraction=ver[a:b,max(0,k-radius):k+radius].any(axis=1).mean()
                if fraction>.55 or j==len(xs)-1:
                    if j-start>1 and not any(u<=i<=v and low<j and high>=start
                                              for u,low,v,high in merges):
                        merges.append((i,start,i,j-1))
                    start=j
        grids.append(Grid([n/scale for n in xs],[n/scale for n in ys],merges))
        removed[area]=hor[area]|ver[area]
    # Dotted leader lines generate long runs of junk characters in OCR.
    # Mask only small components forming a dense, extended horizontal chain.
    _,labels,stats,_=cv2.connectedComponentsWithStats(ink)
    tiny=(stats[:,2]<scale*2.4)&(stats[:,3]<scale*2.4)
    dots=tiny[labels].astype(np.uint8)
    chain=cv2.morphologyEx(dots,cv2.MORPH_CLOSE,np.ones((3,round(scale*3)),np.uint8))
    chain=cv2.morphologyEx(chain,cv2.MORPH_OPEN,np.ones((1,round(scale*13)),np.uint8))
    removed[cv2.dilate(chain,np.ones((9,9),np.uint8))&dots!=0]=255
    clean=gray.copy()
    clean[cv2.dilate(removed,np.ones((3,3),np.uint8))>0]=255
    for grid in grids:
        for x in grid.xs:
            a=int(x*scale)
            top,bottom=round(grid.ys[0]*scale),round(grid.ys[-1]*scale)
            # Clear only long vertical fragments; leave merged-cell text alone.
            strip=ink[top:bottom,max(0,a-6):a+7]
            mask=cv2.morphologyEx(strip,cv2.MORPH_OPEN,np.ones((28,1),np.uint8))
            clean[top:bottom,max(0,a-6):a+7][cv2.dilate(mask,np.ones((4,4),np.uint8))>0]=255
    return clean,grids


def ocr(gray,language,folder):
    h,w=gray.shape
    pix=pdf.Pixmap(pdf.csRGB,w,h,cv2.cvtColor(gray,cv2.COLOR_GRAY2RGB).tobytes(),False)
    pix.set_dpi(300,300)
    raw=pix.pdfocr_tobytes(language=language,tessdata=str(folder))
    with pdf.open(stream=raw,filetype='pdf') as doc:
        page=doc[0]
        matrix=page.rect.torect(pdf.Rect(0,0,w,h))
        return [(pdf.Rect(t[:4])*matrix,unicodedata.normalize('NFC',t[4]))
                for t in page.get_text('words',flags=pdf.TEXT_PRESERVE_SPANS,sort=True)]


def refine_cells(tokens,gray,grids,scale,language,folder):
    # Read spanning headers independently so surrounding borders, neighbouring
    # labels and symbols do not get interpreted as part of the text.
    for grid in grids:
        for i,j,r,c in grid.merges[:24]:
            x,y,u,v=[round(t*scale) for t in (grid.xs[j],grid.ys[i],grid.xs[c+1],grid.ys[r+1])]
            pad=round(8*scale)
            inset=round(1.2*scale)
            if min(v-y,u-x)<8*scale: continue
            crop=gray[y+inset:v-inset,x+inset:u-inset]
            sub=ocr(np.pad(crop,pad,constant_values=255),language,folder)
            if not any(any(c.isalnum() for c in t) for _,t in sub): continue
            tokens[:]=[(b,t) for b,t in tokens if not (2*x<=b.x0+b.x1<2*u and 2*y<=b.y0+b.y1<2*v)]
            for b,t in sub:
                b=b*pdf.Matrix(1,0,0,1,x+inset-pad,y+inset-pad)
                if b.width>scale: tokens.append((b,t))


def stamp_start(page,grids):
    # Keep the original coloured stamp/signature region instead of inventing
    # characters from handwriting. Only examine the lower part of the page.
    pix=page.get_pixmap(matrix=pdf.Matrix(1,1),alpha=False)
    rgb=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
    red=rgb[:,:,0].astype(np.int16)-rgb[:,:,1]
    stamp=cv2.morphologyEx((red>55).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
    for contour in cv2.findContours(stamp,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv2.boundingRect(contour)
        if y<.6*pix.height or min(w,h)<35 or not .65<w/h<1.5: continue
        if grids:
            bottom=max(g.ys[-1] for g in grids)
            if pix.height*.55<bottom<y-5: return bottom+3
        start=max(0,y-30)
        ink=(rgb[start:y].min(axis=2)<155).sum(axis=1)
        gaps=np.flatnonzero(ink<4)
        if len(gaps): return start+int(gaps[-1])
    return None


def refine_lines(tokens,gray,scale,language,folder):
    # If OCR joined two lines, a large word box overlaps many smaller words.
    # Split on actual horizontal ink valleys and recognise the band again.
    if len(tokens)<25: return
    typical=median(b.height for b,_ in tokens)
    repaired=[]
    for box,_ in list(tokens):
        if len(repaired)>=6: break
        if box.height<1.65*typical or box.height>3*typical: continue
        y=max(0,int(box.y0)-1)
        end=min(len(gray),int(box.y1)+2)
        if any(low<=y<=high for low,high in repaired): continue
        others=[b for b,t in tokens if y<=(b.y0+b.y1)/2<=end]
        if len(others)<8 or not any(b.height<typical*1.15 for b in others): continue
        counts=(gray[y:end]<155).sum(axis=1)
        lo,hi=int(len(counts)*.34),int(len(counts)*.67)
        split=y+lo+int(np.argmin(counts[lo:hi]))
        if counts[split-y]>.1*counts.max(): continue
        fresh=[]
        for a,b in [(y,split),(split,end)]:
            band=np.pad(gray[a:b],((32,32),(0,0)),constant_values=255)
            fresh.extend((r*pdf.Matrix(1,0,0,1,0,a-32),t) for r,t in ocr(band,language,folder))
        if len(fresh)<len(others)*.7: continue
        tokens[:]=[(b,t) for b,t in tokens if not y<=(b.y0+b.y1)/2<=end]+fresh
        repaired.append((y,end))


def read_scan(page):
    scale=min(300/72,(12000000/page.rect.get_area())**.5,15000/max(page.rect.width,page.rect.height))
    pix=page.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csGRAY,alpha=False)
    gray=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
    gray,inverse=straighten(gray)
    clean,grids=rules(gray,scale)
    # Add temporary whitespace between printed lines to prevent OCR joining
    # two baselines. Map every OCR box back to the original row afterwards.
    counts=(clean<155).sum(axis=1)
    blank=counts<max(4,clean.shape[1]*.005)
    edges=np.diff(np.r_[0,blank,0].astype(np.int8))
    repeats=np.ones(len(blank),dtype=int)
    for a,b in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)):
        if 4<=b-a<6*scale and counts[max(0,a-10):a].max(initial=0)>40:
            repeats[(a+b)//2]+=round(4*scale)
    source_y=np.repeat(np.arange(len(blank)),repeats)
    if len(source_y)>len(blank)*1.45: source_y=np.arange(len(blank))
    original=clean
    clean=clean[source_y]
    language,folder='vie',DATA/'quality'
    tokens=ocr(clean,language,folder)
    if sum(any(ord(c)>127 and c.isalpha() for c in text) for _,text in tokens)<max(1,len(tokens)*.035):
        english=ocr(clean,'eng',DATA)
        if len(english)>=len(tokens)*.75:
            tokens,language,folder=english,'eng',DATA
    result=ScanWords()
    result.grids=grids
    result.aligned=[]
    back=pdf.Matrix(*inverse.T.flatten().tolist())
    for box,_ in tokens:
        box.y0,box.y1=source_y[np.clip([round(box.y0),round(box.y1)],0,len(source_y)-1)]
    if not grids:
        refine_lines(tokens,original,scale,language,folder)
    refine_cells(tokens,gray,grids,scale,language,folder)
    result.footer=stamp_start(page,grids)
    previous=None
    line=0
    for box,text in sorted(tokens,key=lambda t:t[0].y0+t[0].y1):
        if box.height<scale*2.8 or box.width<=0: continue
        if len(text)==1 and not text.isalnum() and (box.x0<scale*16 or box.width<scale): continue
        if previous is None or abs(box.y0+box.y1-previous.y0-previous.y1)>.85*max(box.height,previous.height):
            line+=1
            previous=box
        result.aligned.append((tuple(box/scale),text,(0,line)))
    result.aligned.sort(key=lambda w:(w[2],w[0][0]))
    for box,text,key in result.aligned:
        original=(pdf.Rect(box)*scale*back)/scale
        result.append((tuple(original & page.rect),text,key))
    return result



