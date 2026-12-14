"""Native vector thumbnails at print scale. These are method studies, never measurements."""
import math
from pathlib import Path
from functools import lru_cache
import random
import fitz

from .svg_validator import validate_svg_bytes

FONTS=Path(__file__).resolve().parents[1]/"fonts"
INK="#172F43"
BLUE="#285FA0"
RED="#BE4E2E"
GREEN="#007968"
PURPLE="#73518E"
GOLD="#E7AD38"
GREY="#425B70"
PALE="#DFE9EF"
WHITE="#FFFFFF"
COLOURS=(BLUE,RED,GREEN,PURPLE)


def rgb(c):
    return None if not c else tuple(bytes.fromhex(c[1:])[i]/255 for i in range(3))


@lru_cache(maxsize=1)
def faces():
    return {k:fitz.Font(fontfile=str(FONTS/p)) for k,p in (
        ("body","sourcesans/SourceSans3-Regular.otf"),("bold","sourcesans/SourceSans3-Bold.otf"),
        ("title","tex-gyre/texgyretermes-bold.otf"))}


class Pen:
    def __init__(self,page):
        self.page=page
        self.fonts=dict(faces())
        self.used=set()

    def label(self,x,y,s,size=9,colour=INK,font="body",maxw=None,center=False):
        face=self.fonts[font]
        if not all(face.has_glyph(ord(c)) for c in s):
            if "cjk" not in self.fonts:
                self.fonts["cjk"]=fitz.Font("china-s")
            face=self.fonts["cjk"]
            font="cjk"
            if not all(face.has_glyph(ord(c)) for c in s):
                raise ValueError("Missing glyphs. Choose a suitable script-specific face.")
        length=face.text_length(s,fontsize=size)
        if maxw and length>maxw:
            size*=maxw/length
            length=maxw
        if size<6.7:
            raise ValueError("Unreadable label. Simplify view or increase page size.")
        x-=length/2 if center else 0
        if font not in self.used:
            self.page.insert_font(fontname="F"+font,fontbuffer=face.buffer)
            self.used.add(font)
        self.page.insert_text((x,y),s,fontsize=size,fontname="F"+font,
                              color=rgb(colour))

    def path(self,points,col=INK,sw=1,fill=None):
        self.page.draw_polyline(points,color=rgb(col),width=sw,fill=rgb(fill),
                                closePath=bool(fill),lineCap=1,lineJoin=1)

    def rect(self,x,y,w,h,fill=None,col=None,sw=.7):
        self.page.draw_rect(fitz.Rect(x,y,x+w,y+h),color=rgb(col),fill=rgb(fill),width=sw)

    def dot(self,x,y,r,fill=BLUE,col=None,sw=1):
        self.page.draw_circle((x,y),r,color=rgb(col),fill=rgb(fill),width=sw)


def fit(area,aspect):
    x,y,w,h=area
    W=min(w,h*aspect)
    H=W/aspect
    return x+(w-W)/2,y+(h-H)/2,W,H


# One synthetic pixel mosaic at a fixed grid of patch coordinates. No generated
# image, no model prediction. The target and the input use the same samples.
VISIBLE=(2,4,11,13)
def pixel(i,j):
    if (i-11.5)**2+(j-2.7)**2 < 5:
        return GOLD
    if j>=11:
        return ("#B7D8EA","#6EABCB","#3E88B3","#236083","#184460")[j-11]
    if j>=6+abs(i-11)*.75:
        return "#13766B" if i<11 else "#1D584F"
    if j>=3+abs(i-5)*.95:
        return ("#F5F3E9" if j<6 else "#488D82") if i<6 else "#246C67"
    return ("#CBE2F2","#D2E8F7","#DFEFF6","#E9F5FA")[min(3,j//3)]


def mosaic(p,area,key):
    x,y,side,_=fit(area,1)
    side-=9
    x+=4.5;y+=6.5
    cell=side/4
    for i in range(16):
        u,v=x+1.5+(i%4)*cell,y+1.5+(i//4)*cell
        if key=="gather":
            if i not in VISIBLE:
                continue
            j=VISIBLE.index(i)
            u=x+side*(.15+.4*(j%2))
            v=y+side*(.09+.43*(j//2))
        c=cell-1.5
        if i in VISIBLE and key=="insert":
            p.rect(u,v,c,c,BLUE)
            for z in (.25,.5,.75):
                p.path([(u+.23*c,v+z*c),(u+.77*c,v+z*c)],WHITE,.86)
        elif i in VISIBLE or key=="reconstruct":
            for j in range(16):
                a,b=j%4,j//4
                p.rect(u+a*c/4,v+b*c/4,c/4+.16,c/4+.16,pixel((i%4)*4+a,(i//4)*4+b))
            if key!="reconstruct":
                p.rect(u,v,c,c,None,BLUE,1)
        else:
            p.rect(u,v,c,c,WHITE,"#90A8B7",.62)
            if key=="insert":
                for r in (.28,.66,1.04,1.42,1.8):
                    a,b=max(0,r-1)*c,min(1,r)*c
                    p.path([(u+a,v+b),(u+b,v+a)],"#8299AC",.65)
        if key=="masked" and side>=90:
            if i<4:
                p.label(u+c/2,v-2.0,str(i+1),7.4,GREY,"bold",center=True)
            if i%4==0:
                p.label(u-4.9,v+c/2+2,chr(65+i//4),7.4,GREY,"bold",center=True)
        if key=="gather" and side>=90:
            p.label(u+c/2,v+c+9,chr(65+i//4)+str(i%4+1),8,GREY,"bold",center=True)


# Relative coordinates are invariant between the full particle field and the detail.
LOCAL=((0,0),(-.56,-.39),(.18,-.74),(.65,-.12),(.45,.56),(-.36,.61))
EDGES=((1,2),(2,3),(3,4),(4,5),(5,1))
def neighbourhood(p,area,key):
    if key=="step":
        x,y,w,h=fit(area,2.5)
        for i in range(2):
            for j,(a,b) in enumerate(LOCAL):
                u=x+w*(.22+.56*i)+a*h*.4
                v=y+h*(.45+.38*b)
                # Compare states, not measured trajectories.
                if i:
                    u+=h*.085*(1-b)
                    v-=h*.113*(1-a)
                p.dot(u,v,h*(.069 if not j else .05),RED if j==0 else BLUE)
        if h>43:
            for i,t in enumerate(("Now","Next")):
                p.label(x+(.22+i*.56)*w,y+h*.99,t,8,GREY,"bold",center=True)
        return
    x,y,w,h=fit(area,1.46 if key=="field" else 1.4)
    u,v=x+w*.5,y+h*.5
    r=h*(.14 if key=="field" else .46)
    if key=="field":
        rng=random.Random(240)
        points=[]
        for i in range(12):
            for j in range(9):
                a=(i+.5+rng.uniform(-.22,.22))/12
                b=(j+.5+rng.uniform(-.18,.18))/9
                A=x+w*(.05+.91*a)
                B=y+h*(.13+.66*b+.09*math.cos(5*a+b))
                if math.hypot(A-u,B-v)>r*1.12:
                    points.append((A,B))
        for i,pt in enumerate(points):
            for other in points[:i]:
                if math.dist(pt,other)<h*.115:
                    p.path([pt,other],"#B3CCDC",.6)
        for pt in points:
            p.dot(*pt,h*.015,"#729CB9")
    p.dot(u,v,r,"#FFF7E0","#C48B2D",1)
    points=[(u+a*r,v+b*r)for a,b in LOCAL]
    for i,j in EDGES:
        p.path([points[i],points[j]],"#9CABB2",.8)
    for pt in points[1:]:
        p.path([points[0],pt],INK,1.14)
    for j,pt in enumerate(points):
        p.dot(*pt,r*(.15 if not j else .114),RED if not j else BLUE,WHITE,.66)


def trace(t,j):
    return .53*math.sin(13*t+.9*j)+.27*math.sin(32*t-j)+.17*math.cos(69*t+2*j)+.11*math.sin(173*t)


def series(p,area,key):
    x,y,w,h=area
    x+=5;w-=10
    if key=="signals":
        for j,c in enumerate((INK,"#688AA2","#92A8AF")):
            v=y+h*(j+.5)/3
            p.path([(x,v),(x+w,v)],PALE,.6)
            p.path([(x+w*i/100,v-h*.138*trace(i/100,j))for i in range(101)],c,1.2)
        return
    values=[trace(i/100,0) for i in range(101)]
    mean=sum(values)/len(values)
    scale=(sum((p-mean)**2 for p in values)/len(values))**.5
    norm=[(v-mean)/scale for v in values]
    for j,c in enumerate(COLOURS):
        cell=w/4
        a=x+j*cell
        l=a+(.035 if key=="windows" else .078)*cell
        b=cell-2*(l-a)
        v=y+h*.5
        if key=="windows":
            p.path([(l,y+h*.2),(l,y+.08*h),(l+b,y+.08*h),(l+b,y+.2*h)],c,1.12)
            l,b=a,cell
        else:
            p.rect(l-2,y+h*.09,b+4,.82*h,None,c,1.05)
        p.path([(l,v),(l+b,v)],PALE,.6)
        p.path([(l+b*i/25,v-h*.147*norm[j*25+i]) for i in range(26)],c,1.45)


def relations(p,area,key):
    if key in ("angle","basis"):
        x,y,w,h=fit(area,1.3)
        a,b=x+w*.12,y+h*.9
        if key=="angle":
            p.path([(a+w*.25*math.cos(i/45),b-w*.25*math.sin(i/45))for i in range(7,51)],RED,1.45)
        for t,c in ((.16,BLUE),(1.11,GREEN)):
            u,v=math.cos(t),-math.sin(t)
            X,Y=a+u*.80*h,b+v*.80*h
            p.path([(a,b),(X-3*u,Y-3*v)],c,2)
            p.path([(X,Y),(X-9*u-3*v,Y-9*v+3*u),(X-9*u+3*v,Y-9*v-3*u)],None,0,c)
        return
    if key=="matrix":
        x,y,w,h=fit(area,1)
        for i in range(4):
            for j in range(4):
                p.dot(x+(i+.5)*w/4,y+(j+.5)*h/4,h*.073,
                      COLOURS[i] if i==j else PALE)
        return
    x,y,w,h=fit(area,2.2)
    rows=2 if key in ("pairs","permutation") else 1
    points={}
    radius=min(w/12,h*.145)
    for i in range(rows):
        for j,pos in enumerate([2,0,3,1] if key=="permutation" and i else range(4)):
            pt=x+(j+.5)*w/4,y+(i+.5)*h/rows
            if i:
                p.path([points[pos],pt],COLOURS[pos],1.1)
            points[pos]=pt
    for i in range(rows):
        for j,pos in enumerate([2,0,3,1] if key=="permutation" and i else range(4)):
            X,Y=x+(j+.5)*w/4,y+(i+.5)*h/rows
            if key=="context" and j==1:
                p.dot(X,Y,radius+3,None,INK)
            p.dot(X,Y,radius,COLOURS[pos])
            p.label(X,Y+2.6,chr(65+pos),max(7,min(11,radius)),WHITE,"bold",center=True)


def page_of(report,layout):
    doc=fitz.open()
    W,H=report["width_pt"],report["height_pt"]
    page=doc.new_page(width=W,height=H)
    pen=Pen(page)
    carrier=report["carrier"]
    subject=report["choices"][0]["object"]
    title=subject[:1].upper()+subject[1:]
    keys={v["key"] for v in report["views"]}
    if "reconstruct" in keys and "gather" in keys:
        title+=" under masked reconstruction"
    elif "step" in keys and "exchange" in keys:
        title+=" and local message passing"
    elif "clips" in keys and "signals" in keys:
        title+=" as channel-wise patch tokens"
    if carrier=="inventory":
        title="Source objects" if report["language"]=="en" else "原文对象" if report["language"]=="zh" else subject
    tag="Schematic" if carrier!="inventory" else ("Source terms only" if report["language"]=="en" else "仅供核对" if report["language"]=="zh" else "")
    pen.label(15,23,title,17,INK,"title",W-160)
    if tag:
        pen.label(W-56,22,tag,9,GREY,"bold",86,center=True)
    pen.path([(15,31),(W-15,31)],"#A3B8C3",.82)
    for i,(view,region) in enumerate(zip(report["views"],layout["views"])):
        a,b,c,d=region["copy"]
        key=view["key"]
        side=region["orientation"]=="side"
        if key=="quote":
            x,y,w,h=region["rect"]
            pen.label(x+7,y+h*.38,chr(65+i),10,RED,"bold")
            pen.label(x+7,y+h*.63,view["title"],12,INK,"bold",w-14)
            continue
        # Source language labels are typeset outside the artwork, never flattened into a generated image.
        metrics=region["metrics"]
        lines=metrics["lines"]
        span=metrics["span"]
        size=metrics["size"]
        y=b+(max(0,(d-26-span)*.5) if side else 0)+10
        pen.label(a,y,chr(97+i),11,RED,"bold")
        pen.label(a+12,y,view["title"],11.2,INK,"bold",c-13)
        start=y+15 if side else b+d-3-span
        if start+span>b+d+.1 or (not side and start-size<sum(region["art"][1::2])):
            raise ValueError("Insufficient separation for labels. Enlarge the study.")
        for j,s in enumerate(lines):
            pen.label(a,start+j*size*1.16,s,size,GREY,"body",c)
        if key in ("masked","gather","insert","reconstruct"):
            mosaic(pen,region["art"],key)
        elif key in ("field","exchange","step"):
            neighbourhood(pen,region["art"],key)
        elif key in ("signals","windows","clips"):
            series(pen,region["art"],key)
        else:
            relations(pen,region["art"],key)
    return doc


def render(report,out):
    from PIL import Image
    images=[]
    for i,row in enumerate(report["alternatives"]):
        with page_of(report,row) as doc:
            pg=doc[0]
            pix=pg.get_pixmap(dpi=100,alpha=False)
            images.append(Image.frombytes("RGB",(pix.width,pix.height),pix.samples))
            if i==0:

                doc.save(out/"figure.pdf",garbage=4,deflate=True)
                with fitz.open(out/"figure.pdf") as check:
                    page=check[0]
                    page.get_pixmap(dpi=220,alpha=False).save(out/"figure.png")
                    page.get_pixmap(dpi=140,colorspace=fitz.csGRAY,alpha=False).save(out/"grey.png")
                    data=page.get_svg_image(text_as_path=True).encode("utf-8")
                    # MuPDF emits an empty path and matching use for each space.
                    # Remove only empty glyphs, leaving real geometry for validation.
                    import xml.etree.ElementTree as ET
                    docsvg=ET.fromstring(data)
                    ns="{http://www.w3.org/2000/svg}"
                    empty={e.get("id") for e in docsvg.iter(ns+"path") if
                           e.get("id","").startswith("font_") and e.get("d","").strip() in ("","M0 0Z")}
                    for parent in docsvg.iter():
                        for child in list(parent):
                            if (child.get("id") in empty or
                                child.get("{http://www.w3.org/1999/xlink}href","")[1:] in empty):
                                parent.remove(child)
                    ET.register_namespace("",ns[1:-1])
                    data=ET.tostring(docsvg,encoding="utf-8")
                    valid=validate_svg_bytes(data)
                    if valid["status"]!="pass":
                        raise ValueError("Invalid vector export: "+str([x for x in valid["checks"] if x["details"]])[:250])
                    (out/"figure.svg").write_bytes(data)
    w,h=images[0].size
    all_views=Image.new("RGB",(w,h*len(images)+10*(len(images)-1)),"#CAD4D9")
    for i,im in enumerate(images):
        all_views.paste(im,(0,i*(h+10)))
    all_views.save(out/"alternatives.png")
