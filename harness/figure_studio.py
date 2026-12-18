"""A free-form, print-sized drawing surface shared by sketches and final plates.

No subject taxonomy. Geometry comes from the author. All coordinates in points.
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
import math
from pathlib import Path
from dataclasses import dataclass
from xml.etree import ElementTree as ET
ET.register_namespace('xlink','http://www.w3.org/1999/xlink')

from .scientific_typesetting import Lettering, face, _path


@lru_cache(maxsize=32)
def _type(family, bold):
    return Lettering(face(family, bool(bold)))


def divide(start, span, weights, gap=0):
    """Return start and width for each relative share. Shared by both axes."""
    if not weights or any(i <= 0 for i in weights) or span <= gap*(len(weights)-1):
        raise ValueError("Invalid subdivision")
    pitch = (span-gap*(len(weights)-1))/sum(weights)
    result = []
    for weight in weights:
        result.append((start, weight*pitch))
        start += weight*pitch+gap
    return result


def scale(domain, extent):
    """One shared quantitative axis. Never infer a domain from a visible subset."""
    a, b = domain
    lo, hi = extent
    if a == b:
        raise ValueError("Degenerate quantitative domain")
    return lambda v: lo+(v-a)*(hi-lo)/(b-a)


@dataclass(frozen=True)
class Port:
    x: float
    y: float
    dx: float
    dy: float

    def at(self, distance=0):
        return self.x+distance*self.dx, self.y+distance*self.dy


@dataclass(frozen=True)
class Bounds:
    """Local object bounds. A port can sit anywhere along an edge."""
    x: float
    y: float
    w: float
    h: float

    def port(self,side,t=.5):
        if not 0<=t<=1:
            raise ValueError("Use a fraction along the edge")
        u,v,i,j={'N':(t,0,0,-1),'S':(t,1,0,1),'E':(1,t,1,0),'W':(0,t,-1,0)}[side]
        return Port(self.x+u*self.w,self.y+v*self.h,i,j)


def elbow_route(start,end,width,height,obstacles,tip=4,clearance=2):
    """Orthogonal visibility graph. Leave and enter normal to each inked side."""
    from heapq import heappop, heappush
    def inside(x,y):
        return any(l<x<r and t<y<b for l,t,r,b in obstacles)
    def clear(a,b):
        x,y=a; u,v=b
        if x==u:
            return all(not(l<x<r and max(t,min(y,v))<min(b,max(y,v))) for l,t,r,b in obstacles)
        return all(not(t<y<b and max(l,min(x,u))<min(r,max(x,u))) for l,t,r,b in obstacles)
    start_xy,end_xy=start.at(),end.at()
    if (start.dx==-end.dx and start.dy==-end.dy and
        (end.x-start.x)*start.dx+(end.y-start.y)*start.dy>0 and
        (start.x==end.x if start.dy else start.y==end.y) and clear(start_xy,end_xy)):
        return []
    a,b=start.at(clearance+1),end.at(max(tip+1,clearance+1))
    if not clear(start_xy,a) or not clear(b,end_xy):
        raise ValueError('Move the port to a clear part of its edge')
    xs={a[0],b[0],(a[0]+b[0])/2,clearance,width-clearance}
    ys={a[1],b[1],(a[1]+b[1])/2,clearance,height-clearance}
    for left,top,right,bottom in obstacles:
        xs.update((left,right));ys.update((top,bottom))
    xs=sorted(x for x in xs if 0<=x<=width)
    ys=sorted(y for y in ys if 0<=y<=height)
    if any(x not in xs or y not in ys or inside(x,y) for x,y in (a,b)):
        raise ValueError('No channel at this port')
    queue=[(0,xs.index(a[0]),ys.index(a[1]),start.dx,start.dy,())]
    seen=set()
    while queue:
        cost,i,j,dx,dy,bends=heappop(queue)
        if (i,j,dx,dy) in seen:continue
        seen.add((i,j,dx,dy))
        pt=xs[i],ys[j]
        if pt==b and (dx,dy)!=(end.dx,end.dy):
            return list(bends)+([] if (dx,dy)==(-end.dx,-end.dy) else [pt])
        for vx,vy in ((1,0),(-1,0),(0,1),(0,-1)):
            if (vx,vy)==(-dx,-dy) or not (0<=i+vx<len(xs) and 0<=j+vy<len(ys)):continue
            to=xs[i+vx],ys[j+vy]
            if not clear(pt,to):continue
            turn=(dx,dy)!=(vx,vy)
            length=abs(pt[0]-to[0])+abs(pt[1]-to[1])
            heappush(queue,(cost+length+turn*12,i+vx,j+vy,vx,vy,bends+((pt,) if turn else ())))
    raise ValueError('No open lane between frames. Move a port or separate the siblings')


class Plate:
    def __init__(self, w, h, ink='#202327', family='texgyreheros', title='texgyretermes'):
        self.w, self.h, self.ink = w, h, ink
        self.family, self.title = family, title
        self.layers = [ET.Element('svg', xmlns='http://www.w3.org/2000/svg',
                                   width=f'{w}pt', height=f'{h}pt', viewBox=f'0 0 {w} {h}')
                       for _ in range(3)]
        self.parents = self.layers
        self.dx = self.dy = 0
        self.labels = []
        self.ids = set()
        self.alternatives = {}

    @contextmanager
    def native_carrier(self):
        """Keep the authored fallback for ink/withdrawal proofs, never double its rim."""
        editable,outline,_=self.parents
        i,j=len(editable),len(outline)
        yield
        group=outline.get('id')
        if not group or group in self.alternatives:
            raise ValueError('Give each carrier its own named drawing group')
        self.alternatives[group]=list(outline)[j:]
        del editable[i:]
        del outline[j:]

    @contextmanager
    def group(self, name, x=0, y=0):
        if name in self.ids:
            raise ValueError('Repeated group ID '+name)
        self.ids.add(name)
        was = self.parents, self.dx, self.dy
        self.parents = [ET.SubElement(p, 'g', id=name, transform=f'translate({x} {y})')
                        for p in self.parents]
        self.dx += x
        self.dy += y
        try:
            yield self
        finally:
            self.parents, self.dx, self.dy = was

    def motif(self,name,painter,x,y,w,h,**state):
        """Draw the author's function in local coordinates, return its addressable bounds."""
        with self.group(name,x,y):
            painter(self,w,h,**state)
        return Bounds(x,y,w,h)

    def connect(self,a,b,color=None,sw=.95,arrow=4,via=None,dash=None):
        """Use a shared tangent at each end. Explicit intermediate bends stay authored."""
        if via is not None:
            return self.line([a.at(),*via,b.at()],color,sw,arrow,dash)
        length=math.hypot(b.x-a.x,b.y-a.y)
        if not length:
            raise ValueError('Coincident ports')
        size=min(arrow,length*.55)
        lead=max(size*1.3,length*.44)
        x,y=a.at()
        x1,y1=a.at(lead)
        x2,y2=b.at(lead)
        u,v=b.at(size*.92)
        self.path(f'M{x} {y} C{x1} {y1} {x2} {y2} {u} {v}',None,color or self.ink,sw,dash)
        if size:
            self.line([b.at(size),b.at()],color,sw,size)

    def band(self,x,y,u,v,thickness,fill,vertical=False,trim=None):
        """Cubic ribbon, identical widths at both ends. Top/left edges in data space."""
        if thickness<=0:
            raise ValueError("A ribbon requires positive mass")
        if vertical:
            x,y,u,v=y,x,v,u
        def point(a,b):
            return f'{b} {a}' if vertical else f'{a} {b}'
        mid=(x+u)/2
        def ribbon(y,v,power,color):
            self.path(f'M{point(x,y)} C{point(mid,y)} {point(mid,v)} {point(u,v)} '
                      f'L{point(u,v+power)} C{point(mid,v+power)} {point(mid,y+power)} {point(x,y+power)}Z',color)
        ribbon(y,v,thickness,fill)
        if trim:
            # An inner ink line follows the same cubic, with no change to either margin.
            color,width=trim
            if not 0<2*width<thickness:
                raise ValueError("Leave a visible center in the measured ribbon")
            ribbon(y,v,width,color)
            ribbon(y+thickness-width,v+thickness-width,width,color)

    def _mark(self, tag, fill, stroke, sw, **attrs):
        params = {k.replace('_','-'): str(v) for k,v in attrs.items() if v is not None}
        for parent in self.parents:
            ET.SubElement(parent, tag, {'fill': fill or 'none','stroke':stroke or 'none',
                'stroke-width':str(sw), 'stroke-linejoin':'round', **params})

    def rect(self, x,y,w,h,fill=None,stroke=None,sw=.8,r=0):
        self._mark('rect',fill,stroke,sw,x=x,y=y,width=w,height=h,rx=r)

    def dot(self,x,y,r,fill=None,stroke=None,sw=.8):
        self._mark('circle',fill or ('none' if stroke else self.ink),stroke,sw,cx=x,cy=y,r=r)

    def path(self,d,fill=None,stroke=None,sw=.8,dash=None):
        self._mark('path',fill,stroke,sw,d=d,stroke_dasharray=dash)

    def line(self,points,color=None,sw=.9,arrow=0,dash=None):
        pts=list(points)
        if getattr(self,'method',False):
            self.__dict__.setdefault('rules',[]).append([(x+self.dx,y+self.dy) for x,y in pts])
        color=color or self.ink
        if arrow:
            x,y=pts[-1]
            a,b=pts[-2]
            norm=math.hypot(x-a,y-b)
            if not norm: raise ValueError('Arrow needs a direction')
            dx,dy=(x-a)/norm,(y-b)/norm
            size=min(arrow,norm)
            u,v=x-size*dx,y-size*dy
            e=size*.44
            self.path(f'M{x} {y} L{u-dy*e} {v+dx*e} {u+dy*e} {v-dx*e} Z',color)
            pts[-1]=u+dx*size*.08,v+dy*size*.08
        if dash and getattr(self,'physical_dashes',False):
            # Some SVG-to-PDF backends silently lose dash arrays. Carry the same phase
            # around corners in the legend and the diagram, leaving the tip untouched.
            values=[float(n) for n in str(dash).replace(',',' ').split()]
            if not values or any(not math.isfinite(v) or v<.1 for v in values):
                raise ValueError('Supply positive dash and gap lengths')
            if len(values)%2:values*=2
            parts=[];k=0;remain=values[0]
            for (x,y),(u,v) in zip(pts,pts[1:]):
                length=math.hypot(u-x,v-y)
                if not 0<=length<=5000:raise ValueError('Invalid line length')
                pos=0
                while pos<length:
                    end=min(length,pos+remain)
                    if k%2==0:
                        parts.append(f'M{x+(u-x)*pos/length} {y+(v-y)*pos/length} '
                                     f'L{x+(u-x)*end/length} {y+(v-y)*end/length}')
                    remain-=end-pos
                    pos=end
                    if remain<=1e-8:
                        k=(k+1)%len(values)
                        remain=values[k]
            if parts:self.path(' '.join(parts),None,color,sw)
        else:self.path('M'+' L'.join(f'{x} {y}' for x,y in pts),None,color,sw,dash)

    def width(self,s,size=9,bold=False,serif=False):
        if hasattr(self,'lettering'):
            size=self.lettering['title' if serif else 'body']
            bold=serif
        return _type(self.title if serif else self.family,bold).width(str(s),size)

    def text(self,x,y,s,size=9,color=None,bold=False,align='start',serif=False):
        """Anchor at baseline. Record actual glyph ink for proof, never shrink to fit."""
        if hasattr(self,'lettering'):
            size=self.lettering['title' if serif else 'body']
            bold=serif
        font=_type(self.title if serif else self.family,bold)
        s=str(s)
        color=color or self.ink
        w=font.width(s,size)
        x -= {'start':0, 'middle':.5, 'end':1}[align]*w
        ET.SubElement(self.parents[0],'text',{'x':str(x),'y':str(y),'font-family':font.name,
            'font-size':str(size),'font-weight':'bold' if bold else 'normal','fill':color}).text=s
        ratio=size/font.em
        boxes=[]
        for ch,g,step in font.run(s,size):
            if not ch.isspace():
                d,box=_path(g.draw,(ratio,0,0,-ratio,x,y))
                if box:
                    ET.SubElement(self.parents[1],'path',d=d,fill=color)
                    boxes.append(box)
            x+=step
        if boxes:
            self.labels.append((s,size,(min(t[0] for t in boxes)+self.dx,
                min(t[1] for t in boxes)+self.dy,max(t[2] for t in boxes)+self.dx,
                max(t[3] for t in boxes)+self.dy)))
        return w

    def illustration(self,asset,x,y,w,h):
        """Fit the immutable colour layer without stretching. Return its actual ports."""
        import base64
        if min(w,h)<=0:
            raise ValueError('Use positive illustration dimensions')
        iw,ih=asset['size']
        ratio=min(w/iw,h/ih)
        a,b=iw*ratio,ih*ratio
        u,v=x+(w-a)/2,y+(h-b)/2
        if 'component' in asset:
            # Repeated miniature artwork need not embed the full master on every occurrence.
            from PIL import Image
            import io
            dims=(math.ceil(a*600/72),math.ceil(b*600/72))
            cache=asset.setdefault('proofs',{})
            if dims not in cache:
                with Image.open(asset['path']) as img:
                    img.thumbnail(dims,Image.Resampling.LANCZOS)
                    stream=io.BytesIO()
                    img.save(stream,format='PNG')
                    cache[dims]=stream.getvalue()
            payload=cache[dims]
        else:payload=asset['path'].read_bytes()
        url='data:image/png;base64,'+base64.b64encode(payload).decode('ascii')
        for root in self.parents[:2]:
            ET.SubElement(root,'image',{'x':str(u),'y':str(v),'width':str(a),'height':str(b),
                'data-concept':asset['name'],'{http://www.w3.org/1999/xlink}href':url})
        return u,v,a,b

    def withdrawn(self,names=None):
        """Restore just the requested native appearances in the same full plate."""
        import copy
        plain=copy.deepcopy(self.layers[1])
        for node in plain.iter():
            for image in list(node):
                if 'data-concept' not in image.attrib:continue
                if names is not None and image.get('data-concept') not in names:continue
                index=list(node).index(image)
                node.remove(image)
                for i,mark in enumerate(self.alternatives.get(node.get('id'),[])):
                    node.insert(index+i,copy.deepcopy(mark))
        return ET.tostring(plain,encoding='utf-8')

    def export(self, dest, dpi=180):
        import fitz
        from PIL import Image
        dest=Path(dest)
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not (0<self.w<=1600 and 0<self.h<=1600 and 36<=dpi<=600):
            raise ValueError('Use publication points and print DPI')
        issues=[]
        for i,(s,_,box) in enumerate(self.labels):
            a=fitz.Rect(box)
            if not fitz.Rect(0,0,self.w,self.h).contains(a): issues.append('outside: '+s)
            for t,_,prior in self.labels[:i]:
                overlap=a & fitz.Rect(prior)
                if overlap.width*overlap.height>.3: issues.append(s+' / '+t)
        for mode,root in zip(('','.outline','.ink'),self.layers):
            blob=ET.tostring(root,encoding='utf-8')
            base=str(dest)+mode
            if mode!='.ink': Path(base+'.svg').write_bytes(blob)
            if not mode: continue
            with fitz.open(stream=blob,filetype='svg') as doc:
                if mode=='.outline':
                    with fitz.open(stream=doc.convert_to_pdf(),filetype='pdf') as pdf:
                        if getattr(self,'method',False):
                            # An all-white SVG alpha mask needlessly changes the transparency
                            # group of a whole journal page in some PDF rasterizers.
                            for xref,mask,*_ in pdf[0].get_images():
                                if mask and set(pdf.xref_stream(mask))=={255}:
                                    pdf.xref_set_key(xref,'SMask','null')
                        pdf.save(str(dest)+'.pdf',garbage=4,deflate=True)
                        if getattr(self,'method',False):
                            with fitz.open(str(dest)+'.pdf') as printed:
                                pix=printed[0].get_pixmap(dpi=dpi)
                        else:
                            pix=pdf[0].get_pixmap(dpi=dpi)
                        pix.save(str(dest)+'.png')
                        im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
                        im.convert('L').resize((round(self.w*1.6),round(self.h*1.6))).save(str(dest)+'.gray.png')
                else:
                    doc[0].get_pixmap(dpi=120).save(base+'.png')
        artwork=[n.get('data-concept') for n in self.layers[1].iter() if 'data-concept' in n.attrib]
        if artwork:
            # Same coordinate system, including all labels, with illustrations switched off.
            with fitz.open(stream=self.withdrawn(),filetype='svg') as doc:
                doc[0].get_pixmap(dpi=144).save(str(dest)+'.vector.png')
        return dict(name=dest.name,size=[self.w,self.h],**({'art':artwork} if artwork else {}),smallest=min((z[1] for z in self.labels),default=None),
                    collisions=issues)


def craft_samples(out):
    """Anonymous drawing exercises, never a candidate, palette or measured outcome."""
    import fitz
    p=Plate(522,143)
    black='#20343d'
    def seed(p,w,h,open_shell):
        cx=w*.5
        for sign in [-1,1]:
            gap=4 if open_shell else 0
            edge=cx+sign*gap
            outer=edge+sign*23
            p.path(f'M{edge} 3 Q{outer} 9 {outer} 27 Q{outer} 43 {edge} 49Z',
                   '#f4c272' if sign<0 else '#ed9261',black,1)
            for k in range(1,5):
                p.path(f'M{edge+sign} 6 Q{edge+sign*k*10} 25 {edge+sign} 46',
                       None,'#aa532e',.53)
        if open_shell:
            p.dot(cx,25,9,'#165967',black,.9)
            p.dot(cx-2,23,3,'#f4eabf')
    p.text(10,13,'ONE INVARIANT',8,black,True)
    a=p.motif('left',seed,11,26,50,52,open_shell=False)
    b=p.motif('right',seed,100,26,58,52,open_shell=True)
    p.connect(a.port('E'),b.port('W'),black,1.4,5)
    p.text(10,101,'Shape carries identity',12,black,True,serif=True)
    p.text(10,118,'Open a seam to reveal a rule.',9)
    p.text(184,13,'REORDERING',8,black,True)
    for y,v,w,c in [(23,54,20,'#4a7789'),(43,74,7,'#d68042'),(50,23,31,'#8bac83')]:
        p.band(211,y,308,v,w,c)
        for x,t in [(204,y),(308,v)]:
            p.rect(x,t,7,w,c,black,.65)
            p.line([(x+2,t+w/2),(x+5,t+w/2)],'#ffffff',1)
    p.text(184,101,'Invariant thickness',12,black,True,serif=True)
    p.text(184,118,'Follow the same quantity.',9)
    p.text(358,13,'AN ADDRESSABLE DETAIL',8,black,True)
    for i in range(4):
        y=36+7*i
        p.path(f'M361 {y} l29 -12 32 12 -29 12 Z','#dd8369' if i==2 else '#dee8e7',black,.85)
    p.dot(408,56,3,'#fff5e1',black,.7)
    p.line([(411,56),(437,56),(453,45)],black,.8)
    p.dot(475,51,27,'#fff5e1',black,1.1)
    for t in range(-2,3):
        for j in range(-2,3):
            if t*t+j*j<7:
                p.dot(475+8*j,51+t*8,3.25,'#ce614a' if t==j else '#cfdfdf',black,.45)
    p.text(358,101,'Return to the parent',12,black,True,serif=True)
    p.text(358,118,'A leader locates. A tip transfers.',9)
    p.text(10,138,'DRAWING STUDIES    /    INVENT YOUR OWN FORMS AND COLORS    /    NO EXPERIMENTAL DATA',7,black)
    with fitz.open(stream=ET.tostring(p.layers[1]),filetype='svg') as d:
        d[0].get_pixmap(dpi=144).save(out)
