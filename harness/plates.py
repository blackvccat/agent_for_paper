"""Print-sized graphic scores. A selected object remains live in the final vector scene."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from PIL import Image

from .figure_studio import Bounds, Plate, elbow_route
from .production import read, store
from .method_reading import clean, sha
from .review_contracts import need


def tint(color, amount=.12):
    return '#'+''.join(f'{round(255+(int(color[k:k+2],16)-255)*amount):02x}' for k in [1,3,5])


def icon(p,w,h,kind,color,ink,letter=''):
    """Media and geometry, not a lookup from a paper topic to a layout."""
    pale=tint(color,.17)
    m=w/2
    if kind=='leaf':
        for i in range(2,-1,-1):
            x=2*i
            y=4-2*i
            p.rect(x,y,w-4,h-4,pale if i else '#ffffff',color,.7,1)
        p.rect(0,4,2.6,h-4,color)
        for j in range(3):
            p.line([(4,h*(.65+.12*j)),(w-(7 if j==2 else 6),h*(.65+.12*j))],color,.65)
        if letter:p.text((w-1)/2,h*.55,letter,8.3,ink,True,'middle')
        return
    if kind=='sheet':
        k=w*.27
        p.path(f'M0 0H{w-k}L{w} {k}V{h}H0Z',pale,color,.8)
        p.path(f'M{w-k} 0V{k}H{w}Z',color)
        p.line([(w*.18,h*.84),(w*.78,h*.84)],color,.85)
    elif kind=='slab':
        for i in (2,1,0):
            y=i*h*.2
            p.path(f'M0 {y+h*.28} L{m} {y} {w} {y+h*.28} {m} {y+h*.56}Z',
                   pale if i==0 else tint(color,.8-.19*i),color,.75)
        h*=.56
    elif kind in ('disc','ring'):
        p.dot(m,h/2,m-.4,pale if kind=='ring' else color,color,.8)
        if kind=='disc':
            p.dot(m,h/2,m-2.3,None,'#ffffff',.52)
    elif kind=='cut':
        k=w*.22
        p.path(f'M{k} 0H{w}V{h-k}L{w-k} {h}H0V{k}Z',color)
    elif kind=='lozenge':
        p.path(f'M0 {h/2}L{m} 0 {w} {h/2} {m} {h}Z',pale,color,.92)
    elif kind=='hole':
        p.rect(0,0,w,h,'#ffffff',color,.7,1.5)
        p.line([(1,h-1),(w-1,1)],color,.8)
    elif kind=='grain':
        p.path(f'M{w*.5} 0 Q{w*1.35} {h*.32} {w*.58} {h} Q{-w*.38} {h*.65} {w*.5} 0Z',pale,color,.95)
        p.line([(w*.5,h*.09),(w*.58,h*.9)],color,.7)
    else:
        raise ValueError('Unknown mark '+kind)
    if letter:
        fill='#ffffff' if kind in ('cut','disc') else ink
        p.text(m,h*.5+2.95,letter,8.2,fill,True,'middle')


def book(desk):
    sheet=read(desk/'paper.json')
    return dict(style=sheet['style'],layout=sheet['layout'],width=sheet['layout'].get('width_pt'),
                source=sheet['style']['source_sha256'])


class Score:
    def __init__(self,style,palette,w,h,assets=None):
        self.assets=assets or {}
        self.palette=palette
        self.ink=self.color('ink')
        self.p=Plate(w,h,self.ink,style['label'],style['title'])
        self.refs={}
        self.used=[]
        self.pending=[]
        self.copy_edits=[]
        self.paths=[]
        self.illustrations=[]
        self.tracks={}
        self.frames={}
        self.motifs={}
        self.finishes={}
        self.glyphs={}
        self.details=[]
        self.measurements=[]
        self.area=(w,h)
        self.symbols={}
        self.legends=[]
        self.transitions=[]
        self.scales={}
        self.extents=[]

    def studio(self,data,name):
        self.symbols=data.get('logic',{}).get(name,{}).get('signals',{})
        self.motifs=data.get('motifs',{})
        self.glyphs=data.get('glyphs',{})
        self.finishes=data.get('finishes',{})

    def detail(self,role,name,x,y,w,h):
        self.details.append((role,str(name),[x+self.p.dx,y+self.p.dy,w,h]))

    def glyph(self,kind,w,h,color,letter=''):
        """A paper-specific original at print size. The key uses the same drawing."""
        if kind not in self.glyphs:
            return icon(self.p,w,h,kind,color,self.ink,letter)
        shape=self.glyphs[kind]
        need((w,h)==(shape['w'],shape['h']),'Use the glyph at its authored point size')
        need(all(m[0] in ('line','path','dot','box','t') for m in layers(shape)),
             'Use native ink and lettering in a glyph')
        local=Score.__new__(Score)
        local.__dict__={**self.__dict__,'refs':{},'extents':[],'scales':{}}
        palette={'$ink':color,'$letter':letter}
        local.draw([[op,*[palette.get(a,a) if isinstance(a,str) else a for a in args]]
                    for op,*args in layers(shape)])

    def color(self,name):
        if not name or name=='-':return None
        if name.startswith('~'):return tint(self.color(name[1:]))
        value=self.palette.get(name,name)
        need(re.fullmatch('#[0-9a-fA-F]{6}',value),'Define ink '+name)
        return value

    def register(self,name,x,y,w,h):
        if name!='-':
            need(name not in self.refs and '.' not in name,'Unique object id required: '+name)
            self.refs[name]=Bounds(x,y,w,h)
        self.extents.append((name,x,y,x+w,y+h))

    def port(self,code):
        name,side,*t=code.split('.',2)
        r=self.refs[name]
        f=float(t[0]) if t else .5
        pt=r.port(side,f)
        cut=self.frames.get(name,{}).get('cut',0)
        if cut:
            from dataclasses import replace
            inset=max(0,cut-min(f,1-f)*(r.h if pt.dx else r.w))
            pt=replace(pt,x=pt.x-inset*pt.dx,y=pt.y-inset*pt.dy)
        return pt

    def enclosure(self,key,x,y,w,h,style):
        """Use the visible stroke itself for ports. A frame can enclose other frames."""
        self.p.physical_dashes=True
        self.register(key,x,y,w,h)
        if 'finish' in style:style={**self.finishes[style['finish']],**style}
        ink=self.color(style.get('ink','ink'))
        paper=self.color(style.get('fill','-'))
        p=self.p
        cut=style.get('cut',0)
        weight=style.get('weight',.92)
        if cut:
            need(0<cut<min(w,h)/2,'Cut inside the frame')
            u,v=x+w,y+h
            p.path(f'M{x+cut} {y} H{u-cut} L{u} {y+cut} V{v-cut} L{u-cut} {v} H{x+cut} L{x} {v-cut} V{y+cut} Z',paper,ink,weight)
        else:p.rect(x,y,w,h,paper,ink,weight,style.get('radius',3))
        # An author can quote a material or a visual hierarchy at the corners,
        # leaving the long edges (and the live ports) clear.
        if 'inlay' in style:
            pigment,inset,run,sw=style['inlay']
            for a,b,i,j in ((x,y,1,1),(x+w,y,-1,1),(x,y+h,1,-1),(x+w,y+h,-1,-1)):
                p.line([(a+i*run,b+j*inset),(a+i*inset,b+j*inset),(a+i*inset,b+j*run)],
                       self.color(pigment),sw)
        if 'index' in style:
            kind,label=style['index']
            g=self.glyphs[kind]
            self.draw([['mark',key+'_index',x+style.get('margin',3),y+(style['header']-g['h'])/2,
                        kind,g['w'],g['h'],style.get('ink','ink'),label]])
        title=style.get('title')
        if title:
            size=style.get('pt',10)
            inset=style.get('inset',6)
            if isinstance(title,dict):title=self.caption(title,size,'hb')
            p.text(x+inset,y+size+1.5,title,size,ink,True,serif=style.get('serif',True))
        self.frames[key]=dict(title=title or '',ink=ink)
        if cut:self.frames[key]['cut']=cut
        if 'opening' in style:
            gap,paper=style['opening']
            self.frames[key]['opening']=[gap,self.color(paper),weight]
        if style.get('art'):
            asset=style['art']
            u,v,a,b=style['window']
            self.draw([['art',key+'_art',asset,x+u,y+v,a,b]])
            self.frames[key]['material']=asset

    def hierarchy(self):
        """Smallest enclosing frame owns a child, regardless of drawing order."""
        parents={}
        for name in self.frames:
            b=self.refs[name]
            options=[(r.w*r.h,k) for k in self.frames for r in [self.refs[k]]
                     if r.w*r.h>b.w*b.h and r.x<=b.x and r.y<=b.y
                     and r.x+r.w>=b.x+b.w and r.y+r.h>=b.y+b.h]
            parents[name]=min(options)[1] if options else None
        return parents

    def key(self,x,y,signal):
        """A swatch and its signal share the same style. No generated legend pixels."""
        s=self.symbols[signal]
        color=self.color(s.get('ink','ink'))
        h=12
        if 'shape' in s:
            g=self.glyphs.get(s['shape'],{})
            length,h=g.get('w',12),g.get('h',12)
            top=y-3-h/2 if g else y-9
            with self.p.group('key'+str(len(self.p.ids)),x,top):
                self.glyph(s['shape'],length,h,color,s.get('letter',''))
        else:
            length=20
            self.p.line([(x,y-3),(x+length,y-3)],color,s.get('weight',1),s.get('tip',4),s.get('dash'))
        self.p.text(x+length+4,y,s['label'],s.get('pt',8.5),self.ink)
        self.legends.append(signal)
        self.detail('legend',signal,x,y-3-h/2,length+4+self.p.width(s['label'],s.get('pt',8.5)),h)

    def ruler(self,axis,scale,at,reach,ticks,style):
        """Keep reference rules and labels on the same projection as the observations."""
        need(axis in ('x','y') and reach!=0,'Choose a direction and a signed tick or guide length')
        size=style.get('pt',8.5)
        sign=1 if reach>0 else -1
        gap=style.get('gap',3)
        for tick in ticks:
            v,label=tick if isinstance(tick,list) else (tick,str(tick))
            u=self.scales[scale](v)
            tx,ty=(u,at) if axis=='x' else (at,u)
            end=(u,at+reach) if axis=='x' else (at+reach,u)
            self.p.line([(tx,ty),end],self.color(style['ink']),style.get('weight',.65))
            if label:
                if axis=='x':
                    ty+=-gap if sign>0 else gap+.72*size
                    align='middle'
                else:
                    tx-=sign*gap
                    ty+=.34*size
                    align='end' if sign>0 else 'start'
                self.p.text(tx,ty,label,size,self.color(style.get('text','ink')),align=align)
            self.detail('tick',str(scale)+' · '+str(v),tx-6,ty-size,12,size+3)

    def interval(self,key,axis,scale,at,low,high,depth,style):
        """Draw signed spans, ranges and deltas in data space, on either axis."""
        import math
        a,b=(self.scales[scale](v) for v in (low,high))
        need(axis in ('x','y') and all(map(math.isfinite,(a,b,depth,at))) and depth>0,
             'Use a finite interval on x or y')
        def xy(u,v):return (u,v) if axis=='x' else (v,u)
        x,y=xy(min(a,b),at-depth/2)
        w,h=xy(abs(b-a),depth)
        self.register(key,x,y,w,h)
        self.detail('range',key,x,y,w,h)
        self.measurements.append(dict(id=key,axis=axis,scale=scale,values=[low,high],
                                      bounds=self.details[-1][2]))
        c,p=self.color,self.p
        if style.get('fill'):p.rect(x,y,w,h,c(style['fill']))
        if 'hatch' in style:
            ink,pitch,sw=style['hatch']
            need(pitch>=.5 and (w+h)/pitch<10000,'Use printable hatch spacing')
            # Intersect each diagonal with the actual data rectangle.
            for i in range(1,math.ceil((w+h)/pitch)):
                t=i*pitch
                p.line([(x+max(0,t-h),y+min(h,t)),(x+min(w,t),y+max(0,t-w))],c(ink),sw)
        if style.get('ink'):
            ink=c(style['ink'])
            sw=style.get('weight',.85)
            if a!=b:p.line([xy(a,at),xy(b,at)],ink,sw,0,style.get('dash'))
            if style.get('caps'):
                for u in set((a,b)):
                    p.line([xy(u,at-depth/2),xy(u,at+depth/2)],ink,sw)
        for end,pos in (('start',a),('end',b)):
            if end not in style:continue
            kind,col,*letter=style[end]
            g=self.glyphs[kind]
            u,v=xy(pos,at)
            self.draw([['mark',key+'_'+end,u-g['w']/2,v-g['h']/2,kind,g['w'],g['h'],col,*letter]])

    def automatic(self,a,b,tip):
        ends=[c.split('.')[0] for c in (a,b)]
        parents=self.hierarchy()
        ancestors=set()
        for name in ends:
            while parents.get(name):
                name=parents[name]
                ancestors.add(name)
        obstacles=[]
        for key in self.frames:
            if key in ancestors:continue
            r=self.refs[key]
            pad=0 if key in ends else 2
            obstacles.append((r.x-pad,r.y-pad,r.x+r.w+pad,r.y+r.h+pad))
        for _,_,(x,y,u,v) in self.p.labels:
            obstacles.append((x-self.p.dx-1,y-self.p.dy-1,u-self.p.dx+1,v-self.p.dy+1))
        return elbow_route(self.port(a),self.port(b),*self.area,obstacles,tip)

    def strip(self,name,x,y,axis,unit,depth,parts):
        """A cut through a measured population. Every part gets its own geometric address."""
        need(axis in ('x','y') and unit>0 and depth>0 and parts,'Use a positive shared unit')
        u,v=x,y
        for key,value,col in parts:
            need(value>0,'Omit zero-width parts')
            w,h=(value*unit,depth) if axis=='x' else (depth,value*unit)
            self.register(name+'_'+key,u,v,w,h)
            self.detail('range',name+' · '+key,u,v,w,h)
            self.p.rect(u,v,w,h,self.color(col))
            if axis=='x':u+=w
            else:v+=h
        self.register(name,x,y,u-x or depth,v-y or depth)

    def stream(self,src,dst,col):
        """Join matching cuts, with no implied rounding or adjustment of observations."""
        a,b=self.refs[src],self.refs[dst]
        trim=None
        if isinstance(col,dict):
            edge,weight=col['trim']
            trim=(self.color(edge),weight)
            col=col['fill']
        if a.x+a.w<b.x and abs(a.h-b.h)<1e-6:
            self.p.band(a.x+a.w,a.y,b.x,b.y,a.h,self.color(col),trim=trim)
        elif a.y+a.h<b.y and abs(a.w-b.w)<1e-6:
            self.p.band(a.x,a.y+a.h,b.x,b.y,a.w,self.color(col),vertical=True,trim=trim)
        else:
            raise ValueError('Place matching cuts left to right or top to bottom, same thickness')

    def flow(self,name,x,y,u,v,axis,unit,depth,gap,rows):
        """Lay out both margins and the matching ribbons from a single observed cross-tab."""
        horizontal=axis=='x'
        need(axis in ('x','y') and rows and gap>=0 and
             (u-x if horizontal else v-y)>depth,'Place the second margin downstream')
        order=[list(dict.fromkeys(r[i] for r in rows)) for i in (0,1)]
        totals={}
        for side,(a,b,label) in enumerate(((x,y,'in'),(u,v,'out'))):
            totals[label]={}
            opposite={k:i for i,k in enumerate(order[1-side])}
            groups={key:[] for key in order[side]}
            for idx,row in enumerate(rows):
                groups[row[side]].append((opposite[row[1-side]],str(idx),row[2],row[3]))
            for key,cuts in groups.items():
                parts=[(idx,n,ink) for _,idx,n,ink in sorted(cuts)]
                self.strip(name+'_'+label+'_'+key,a,b,'y' if horizontal else 'x',unit,depth,parts)
                total=sum(n for _,n,_ in parts)
                totals[label][key]=total
                if horizontal:b+=unit*total+gap
                else:a+=unit*total+gap
        for idx,(src,dst,n,ink,*wash) in enumerate(rows):
            self.stream(name+'_in_'+src+'_'+str(idx),name+'_out_'+dst+'_'+str(idx),
                        wash[0] if wash else '~'+ink)
        self.transitions.append(dict(flow=name,margins=totals,observations=len(rows)))

    def place(self,key,study,x,y,aliases):
        """Reuse the actual drawing, varying local pigments and short labels by instance."""
        p=self.p
        def apply(v):
            if isinstance(v,list):return [apply(item) for item in v]
            return aliases.get(v,v) if isinstance(v,str) else v
        with p.group('part'+str(len(p.ids)),x,y):
            sub=Score.__new__(Score)
            sub.__dict__={**self.__dict__,'refs':{},'pending':[],'scales':{},'extents':[],'tracks':{},
                          'paths':[],
                          'frames':{},'area':(study['w'],study['h'])}
            sub.draw([[op,*apply(args)] for op,*args in layers(study)])
            sub.route()
        for path in sub.paths:
            if sub.frames or self.frames:path['ports']=[key+'_'+port for port in path['ports']]
            self.paths.append(path)
        for name,b in sub.refs.items():
            self.register(key+'_'+name,b.x+x,b.y+y,b.w,b.h)
        for name,items in sub.tracks.items():
            self.tracks[key+'_'+name]=items
        for name,meta in sub.frames.items():
            self.frames[key+'_'+name]=meta
        self.register(key,x,y,study['w'],study['h'])

    def draw(self,rows,studies=None):
        p=self.p
        c=self.color
        for j,row in enumerate(rows):
            try:
                op,*args=row
                if op=='scale':
                    from .figure_studio import scale
                    key,domain,extent=args
                    self.scales[key]=scale(domain,extent)
                    continue
                if self.scales:
                    def project(v):
                        if isinstance(v,list):return [project(i) for i in v]
                        if isinstance(v,str) and v.startswith('@') and ':' in v:
                            name,n=v[1:].split(':',1)
                            return self.scales[name](float(n))
                        return v
                    args=project(args)
                if op=='use':
                    key,x,y,*opts=args
                    need(studies is not None and key in studies,'Choose a real object study')
                    self.used.append(key)
                    instance,aliases=(opts+ [key,{}][len(opts):])
                    self.place(instance,studies[key],x,y,aliases)
                elif op=='item':
                    key,design,x,y,aliases=args
                    motif=self.motifs[design]
                    need(all(mark[0]!='item' for mark in layers(motif)),'A motif must be a leaf')
                    self.place(key,motif,x,y,aliases)
                    self.detail('object',key,x,y,motif['w'],motif['h'])
                elif op=='interval':
                    self.interval(*args)
                elif op=='ruler':
                    self.ruler(*args)
                elif op=='art':
                    name,key,x,y,w,h=args
                    need(key in self.assets,'Mount the concept material first: '+str(key))
                    u,v,a,b=p.illustration(self.assets[key],x,y,w,h)
                    self.register(name,u,v,a,b)
                    self.illustrations.append(dict(material=key,at=[u+p.dx,v+p.dy,a,b]))
                elif op=='strip':
                    self.strip(*args)
                elif op=='stream':
                    self.stream(*args)
                elif op=='flow':
                    self.flow(*args)
                elif op=='scope':
                    self.enclosure(*args)
                elif op=='key':
                    self.key(*args)
                elif op=='symbol':
                    name,x,y,w,h,signal,*badge=args
                    s=self.symbols[signal]
                    self.draw([['mark',name,x,y,s['shape'],w,h,s['ink'],*badge]])
                elif op=='track':
                    # Name each item, so deleting or reordering neighbours cannot change its identity.
                    name,x,y,kind,w,h,dx,dy,items=args
                    need(name not in self.tracks,'Duplicate track '+name)
                    self.tracks[name]=series={}
                    for i,item in enumerate(items):
                        if item is None:continue
                        key,col,*label=item
                        need(key not in series,'Use a distinct identity per occurrence')
                        series[key]=col
                        self.draw([['mark',name+'_'+key,x+i*dx,y+i*dy,kind,w,h,col,*label]])
                elif op=='carry':
                    left,right,depart,arrive,*opts=args
                    before,after=self.tracks[left],self.tracks[right]
                    keep=[k for k in before if k in after]
                    self.transitions.append(dict(stages=[left,right],retained=keep,
                        removed=[k for k in before if k not in after],
                        introduced=[k for k in after if k not in before]))
                    for key in keep:
                        self.pending.append([left+'_'+key+'.'+depart,right+'_'+key+'.'+arrive,
                                             before[key],*opts])
                elif op=='t':
                    x,y,s,*o=args
                    o+= [9,'ink','r','s'][len(o):]
                    size,col,mode,align=o
                    if isinstance(s,dict):
                        s=self.caption(s,size,mode)
                    p.text(x,y,s,size,c(col),'b' in mode,dict(s='start',m='middle',e='end')[align],'h' in mode)
                elif op=='path':
                    d,fill,*o=args
                    o+=['-',.8][len(o):]
                    p.path(d,c(fill),c(o[0]),o[1])
                elif op=='line':
                    col,sw,tip,pts,*dash=args
                    p.line(pts,c(col),sw,tip,*dash)
                    if tip:
                        for u,v in (pts[0],pts[-1]):
                            self.detail('tip',col,u-6,v-6,12,12)
                elif op=='band':
                    role,*g=args
                    p.band(*g,fill=c(role))
                elif op=='link':
                    self.pending.append(args)
                elif op in ('box','frame','port'):
                    name,x,y,w,h,*o=args
                    self.register(name,x,y,w,h)
                    if op=='box':
                        o+=['-','-',.8,0][len(o):]
                        p.rect(x,y,w,h,c(o[0]),c(o[1]),o[2],o[3])
                        if name!='-':self.detail('box',name,x,y,w,h)
                    if op=='frame':
                        col,title=o
                        p.rect(x,y,w,h,None,c(col),.84,4)
                        tw=p.width(title,11,True,True)
                        p.rect(x+8,y-4,tw+9,9,'#ffffff')
                        p.text(x+12,y+3.5,title,11,c(col),True,serif=True)
                elif op=='dot':
                    name,x,y,r,col,*o=args
                    self.register(name,x-r,y-r,2*r,2*r)
                    p.dot(x,y,r,c(col),c(o[0]) if o else None)
                elif op in ('mark','row'):
                    name,x,y,kind,w,h,*rest=args
                    if op=='mark':
                        col,*label=rest
                        slots=[[col,*label]]
                        dx=dy=0
                    else:
                        dx,dy,slots=rest
                    for i,values in enumerate(slots):
                        col,*label=values if isinstance(values,list) else [values]
                        u,v=x+i*dx,y+i*dy
                        key=name+str(i+1) if op=='row' and name!='-' else name
                        self.register(key,u,v,w,h)
                        self.detail('glyph',kind+' · '+key,u,v,w,h)
                        with p.group('m'+str(len(p.ids)),u,v):
                            self.glyph(kind,w,h,c(col),*label)
                else:
                    raise ValueError('Unknown brush '+str(op))
            except (IndexError,KeyError,TypeError,ValueError,AttributeError) as e:
                raise ValueError('Mark '+str(j+1)+' '+str(row)[:100]+': '+str(e)) from e

    def caption(self,copy,size,mode):
        """Typeset author-approved alternatives, preserving quantities at a fixed point size."""
        forms=copy['forms']
        need(forms and all(isinstance(s,str) and s.strip() for s in forms),'Supply label forms')
        tokens=lambda s:re.findall(r'[≤≥<>±=×%−+]|(?<!\w)-?\d+(?:[.,]\d+)*',s)
        for text in forms:
            if tokens(text)!=tokens(forms[0]):continue
            width=self.p.width(text,size,'b' in mode,'h' in mode)
            if width<=copy['width']:
                self.copy_edits.append(dict(original=forms[0],printed=text,pt=size,width=round(width,2)))
                return text
        raise ValueError('Widen label or provide a faithful shorter form: '+forms[0])

    def openings(self,points):
        """Interrupt a parent rule only where a perpendicular connector crosses it."""
        for key,meta in self.frames.items():
            if 'opening' not in meta:continue
            gap,ground,weight=meta['opening']
            rect=self.refs[key]
            for (x,y),(u,v) in zip(points,points[1:]):
                if x!=u and y!=v:continue
                vertical=x==u
                a,b,lo,span=(y,v,rect.x,rect.w) if vertical else (x,u,rect.y,rect.h)
                along=x if vertical else y
                if min(along-lo,lo+span-along)<meta.get('cut',0)+gap/2:continue
                for edge in ((rect.y,rect.y+rect.h) if vertical else (rect.x,rect.x+rect.w)):
                    if min(a,b)<edge<max(a,b):
                        pts=[(t,edge) if vertical else (edge,t) for t in (along-gap/2,along+gap/2)]
                        self.p.line(pts,ground,weight+.55)
                        i,j=(x,edge) if vertical else (edge,y)
                        self.detail('crossing',key,i-6,j-6,12,12)

    def route(self):
        for a,b,*o in self.pending:
            o+=['ink',1,4,None,None][len(o):]
            color,sw,tip,via,dash=o
            start,end=self.port(a),self.port(b)
            if via=='auto':
                try:via=self.automatic(a,b,tip)
                except ValueError as e:raise ValueError(f'{a} → {b}: {e}') from e
            if isinstance(via,dict):
                # Bend positions are relative to the ports, not the old canvas.
                x,y=start.at()
                u,v=end.at()
                axis,fraction=next(iter(via.items()))
                need(axis in ('x','y') and 0<=fraction<=1,'Use x or y and a fractional turn')
                mid=x+(u-x)*fraction if axis=='x' else y+(v-y)*fraction
                via=([(mid,y),(mid,v)] if axis=='x' else [(x,mid),(u,mid)])
                via=[pt for pt in via if pt not in ((x,y),(u,v))]
                if len(via)==2 and via[0]==via[1]:via=[]
            if via is not None:self.openings([start.at(),*via,end.at()])
            self.p.connect(start,end,self.color(color),sw,tip,via,dash)
            self.paths.append(dict(ports=[a,b],ends=[[z.x+self.p.dx,z.y+self.p.dy] for z in (start,end)]))
            if self.frames and via is not None:
                self.paths[-1]['bends']=[[x+self.p.dx,y+self.p.dy] for x,y in via]
        self.pending.clear()

    def export(self,path):
        self.route()
        result=self.p.export(path,216)
        result['outside']=[k for k,x,y,u,v in self.extents if min(x,y)<-.2 or u>self.p.w+.2 or v>self.p.h+.2]
        return result


def identity(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def _designs(data):
    drawings=data['figures']
    need(isinstance(drawings,dict) and 1<=len(drawings)<=8,'Name one to eight figures')
    for name in drawings:
        need(re.fullmatch('[a-zA-Z0-9_-]{1,60}',name),'Choose a short figure identifier')
    return drawings


def editable(desk,spec,study=False):
    """Expand a sparse edit over an immutable edition. Store a self-contained new source."""
    patch=spec if isinstance(spec,dict) else read(spec)
    if not isinstance(patch,dict) or 'from' not in patch:
        return patch
    key=patch['from']
    need(re.fullmatch('[0-9a-f]{16}',key),'Choose an edition to edit')
    base=read(desk/'editions'/key/'edition.json')
    data=base['source']
    need(identity(data)[:16]==key and base['paper']==book(desk)['source'],'Unrelated edition')
    if study:
        key=data['study']
        need(re.fullmatch('[0-9a-f]{16}',key),'Invalid study reference')
        data=read(desk/'studies'/key/'source.json')['data']
        need(identity(data)[:16]==key,'Unrelated studies')
        data['palette'].update(patch.get('palette',{}))
        for field in ('details','motifs','finishes','glyphs'):
            for key,value in patch.get(field,{}).items():
                if value is None:
                    data[field].pop(key)
                    if field=='details':data.get('detail_hashes',{}).pop(key,None)
                else:data.setdefault(field,{})[key]=value
        for field in ('layout','logic','publication'):
            for name,delta in patch.get(field,{}).items():
                need(name in data['figures'],'Unknown figure '+name)
                target=data.setdefault(field,{}).setdefault(name,{})
                for attr,value in delta.items():
                    if field=='logic' and attr=='facts':
                        facts=target.setdefault('facts',{})
                        for fact,relation in value.items():
                            if relation is None:del facts[fact]
                            else:facts[fact]=relation
                    else:target[attr]=value
    elif 'study' in patch:
        data['study']=patch['study']
    for name,edits in patch.get('figures',{}).items():
        need(name in data['figures'],'Edit an existing figure')
        if study:
            for part,delta in edits.items():
                # Marks are an ordered drawing. Changing them does not discard the actor,
                # its viewing window, or the underpainting. An explicit null retires it.
                obj=data['figures'][name].setdefault(part,{})
                obj.update({k:v for k,v in delta.items() if k!='wording'})
                # Address existing labels simultaneously, before typesetting and without
                # requiring the author to reissue unchanged geometry or the illustration.
                wording=delta.get('wording',{})
                if wording:
                    matches={k:[] for k in wording}
                    for row in layers(obj):
                        if row[0]!='t':continue
                        key=row[3] if isinstance(row[3],str) else row[3]['forms'][0]
                        if key in matches:matches[key].append(row)
                    for key,found in matches.items():
                        need(len(found)==1,'Choose a unique label in '+part+': '+key)
                        found[0][3]=wording[key]
        else:
            data['figures'][name].update(edits)
    return data


def layers(part):
    """An illustrated object can carry arbitrary data, geometry and named ports in its own coordinates."""
    if not part.get('actor'):
        return [*part.get('under',[]),*part.get('marks',[])]
    window=part.get('window',[0,0,part['w'],part['h']])
    return [*part.get('under',[]),['art','face',part['actor'],*window],*part.get('marks',[])]


def arrange(node,parts):
    """Intrinsic sizing. The author supplies the composition tree and every relation."""
    if isinstance(node,str):
        part=parts[node]
        return part['w'],part['h'],[['use',node,0,0]]
    axis=node.get('axis','x')
    need(axis in ('x','y') and node['items'],'Use a row or column of studies')
    i=int(axis=='y')
    items=[arrange(it,parts) for it in node['items']]
    gap=node.get('gap',12)
    pad=node.get('pad',0)
    cross=max(it[1-i] for it in items)
    alignment={'start':0,'center':.5,'end':1}[node.get('align','center')]
    primary=pad
    marks=[]
    for item in items:
        shift=[primary,pad+(cross-item[1-i])*alignment]
        for op,name,x,y,*args in item[2]:
            marks.append([op,name,x+shift[i],y+shift[1-i],*args])
        primary+=item[i]+gap
    extent=[primary-gap+pad,cross+2*pad]
    w,h=extent[i],extent[1-i]
    if 'scope' in node:
        frame=node['scope']
        dy=frame.get('header',frame.get('pt',10)+3 if frame.get('title') else 0)
        h+=dy
        for row in marks:row[3]+=dy
        marks.insert(0,['scope',frame['id'],0,0,w,h,frame])
    return w,h,marks


def spread(data):
    plates={}
    for key,layout in data['layout'].items():
        width,height,marks=arrange(layout,data['figures'][key])
        plates[key]=dict(w=width,h=height,marks=[*layout.get('under',[]),*marks,*layout.get('over',[])])
    return plates


def compose(desk,data,name,scene,settings,assets):
    """Compile one source-backed drawing for both the proof and the final print."""
    score=Score(settings['style'],data['palette'],scene['w'],scene['h'],assets)
    graph=data.get('logic',{}).get(name,{})
    score.studio(data,name)
    score.draw(scene['marks'],data['figures'][name])
    facts=[]
    arcs=[]
    routes={}
    inherited={}
    pages={}
    def norm(s):
        return re.sub(r'[\s\u00ad-]+','',clean(s)).casefold()
    for key,entry in graph.get('facts',{}).items():
        page,quote=entry['source']
        page=str(int(page))
        if page not in pages:
            pages[page]=norm((desk/f'p{page}.txt').read_text(encoding='utf8'))
        need(norm(quote) and norm(quote) in pages[page],f'{name}/{key}: missing excerpt on p{page}')
        item=dict(id=key,page=page,quote=quote,meaning=entry['meaning'])
        if 'at' in entry:
            need(entry['at'] in score.refs,'Unknown visible object '+entry['at'])
            item['at']=entry['at']
        else:
            a,b=entry['from'],entry['to']
            if 'signal' in entry:
                item['signal']=entry['signal']
                entry={**entry,**score.symbols[entry['signal']]}
            ends=[port.split('.')[0] for port in (a,b)]
            route='auto' if all(k in score.frames for k in ends) else None
            if 'carry' in entry:
                inherited[key]=entry['carry']
                item['carry']=entry['carry']
            else:
                routes[key]=[len(score.paths)+len(score.pending)]
                score.draw([['link',a,b,entry.get('ink','ink'),entry.get('weight',1),
                             entry.get('tip',4),entry.get('via',route),entry.get('dash')]])
            item.update(ports=[a,b])
            arcs.append((a.split('.')[0],b.split('.')[0],key))
        facts.append(item)
    score.route()
    # A bundle of actual item transfers already IS the connection between its two frames.
    # Index those strokes rather than superimposing a second summary arrow.
    for k,(left,right) in inherited.items():
        pairs={(left+'_'+n,right+'_'+n) for n in score.tracks[left] if n in score.tracks[right]}
        routes[k]=[i for i,row in enumerate(score.paths)
                   if tuple(p.split('.')[0] for p in row['ports']) in pairs]
        need(routes[k],'No shared item is carried for '+k)
    # Walk in both directions. Loops and merging paths need no special layout.
    origins=set(graph.get('inputs',[]))
    exits=set(graph.get('outputs',[]))
    need((origins|exits)<=score.refs.keys(),'Unknown input or output object')
    def reach(seeds,back=False):
        result=set(seeds)
        pending=list(seeds)
        while pending:
            node=pending.pop()
            for u,v,_ in arcs:
                if back:u,v=v,u
                if node==u and v not in result:
                    result.add(v)
                    pending.append(v)
        return result
    forward=reach(origins)
    backward=reach(exits,True)
    live={node for u,v,_ in arcs for node in (u,v)}
    dimensions=score.p.labels
    roles=dict(
        researcher=dict(sources=facts,scope='excerpt located, meaning needs independent reading'),
        reviewer=dict(inputs=sorted(origins),outputs=sorted(exits),unreachable=sorted(exits-forward),
                      dead_ends=sorted((live|origins)-backward),
                      off_path=[k for u,v,k in arcs if u not in forward or v not in backward],
                      independent=False),
        artist=dict(objects=score.used,art=score.illustrations,connections=score.paths,
                    transitions=score.transitions,
                    print_pt=[score.p.w,score.p.h]),
        copyeditor=dict(labels=len(dimensions),edits=score.copy_edits,
                        longest=sorted((s for s,_,_ in dimensions),key=len,reverse=True)[:3],
                        smallest_pt=min((z[1] for z in dimensions),default=None)))
    if score.measurements:roles['researcher']['intervals']=score.measurements
    if score.frames or score.symbols:
        parents=score.hierarchy()
        roles['artist'].update(scopes={k:dict(v,parent=parents[k],bounds=list(vars(score.refs[k]).values()))
                                       for k,v in score.frames.items()},
                               legend=score.legends)
        roles['artist']['objects_in_use']=[]
        for item in score.illustrations:
            x,y,w,h=item['at']
            r=[(b.w*b.h,k) for k in score.frames for b in [score.refs[k]]
               if b.x<=x+.01 and b.y<=y+.01 and b.x+b.w>=x+w-.01 and b.y+b.h>=y+h-.01]
            tag=item['material']
            roles['artist']['objects_in_use'].append(dict(material=tag,
                in_frame=min(r)[1] if r else None,print_pt=[round(w,2),round(h,2)],
                purpose=data.get('bindings',{}).get(tag)))
        # Each fork is read from the same origin. Re-entry closes an existing loop.
        from collections import deque
        queue=deque(graph.get('inputs',[]))
        visited=set(queue)
        walk=[]
        while queue:
            origin=queue.popleft()
            for u,v,k in arcs:
                if u!=origin:continue
                walk.append(dict(step=k,start=u,end=v,owner=parents.get(v),connections=routes[k],
                                 framed=v in score.frames,revisit=v in visited))
                if v not in visited:
                    visited.add(v)
                    queue.append(v)
        roles['reviewer']['walk']=walk
    if 'type_height' in settings['layout']:
        from .composition import print_choices
        roles['copyeditor']['fit']=print_choices(settings['layout'],[score.p.w,score.p.h],
              roles['copyeditor']['smallest_pt'],settings['style']['body_pt'],
              data.get('publication',{}).get(name))
    return score,roles


def detail_proof(path,score):
    """Show every instance in context, including both ends of each live connection."""
    from html import escape
    from xml.etree import ElementTree as ET
    rows=list(score.details)
    for key in score.frames:
        rows.append(('frame',key,list(vars(score.refs[key]).values())))
    for item in score.illustrations:rows.append(('art',item['material'],item['at']))
    for edge in score.paths:
        for name,(x,y) in zip(edge['ports'],edge['ends']):
            rows.append(('port',name,[x-6,y-6,12,12]))
        for x,y in edge.get('bends',[]):
            rows.append(('turn',' → '.join(edge['ports']),[x-5,y-5,10,10]))
    if not rows:return
    w,h=score.area
    # Reuse the trusted in-memory outline, including path lettering. A magnified
    # print PNG makes fine line joins and small glyphs look artificially blurry.
    outline=''.join(ET.tostring(el,encoding='unicode') for el in score.p.layers[1])
    body=['''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Print details</title><style>
body{font:15px system-ui;color:#193342;margin:auto;padding:1em;max-width:1140px}
nav{position:sticky;top:0;background:white;z-index:2;padding:.6em 0}
button{font:inherit;border:1px solid #b1c2c8;border-radius:4px;padding:.35em .6em;background:white}
button:focus{background:#def0ec} main{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,256px),1fr));gap:14px}
figure{margin:0;border:1px solid #d0d9dc;padding:.5em;overflow-wrap:anywhere}
figure svg{width:100%;height:180px} body>svg{max-width:100%}
figure{content-visibility:auto;contain-intrinsic-size:auto 214px;scroll-margin-top:6em}
figure:target{border-color:#127463} .mono svg{filter:grayscale(1)}
figcaption{font-size:.9em;padding-top:.4em}
</style>''',f'<svg width="{w}pt" viewBox="0 0 {w} {h}"><g id="im">{outline}</g></svg>',
        '<nav><button id="gray">Grayscale</button> <button data-filter="">All</button> ']
    for kind in sorted({r[0] for r in rows}):
        body.append(f'<button data-filter="{kind}">{kind} · {sum(r[0]==kind for r in rows)}</button> ')
    body.append('</nav><main>')
    for i,(kind,name,(x,y,a,b)) in enumerate(rows,1):
        pad=max(5,min(a,b)*.12)
        view=f'{x-pad} {y-pad} {a+2*pad} {b+2*pad}'
        body.append(f'<figure id="d{i}" data-kind="{kind}"><svg viewBox="{view}"><use href="#im"/></svg>'
                    f'<figcaption>{i} · {kind} · {escape(str(name))}</figcaption></figure>')
    body.append('''</main><script>
document.querySelector('#gray').onclick=()=>document.body.classList.toggle('mono')
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{
const k=b.dataset.filter
document.querySelectorAll('figure').forEach(f=>f.hidden=!!k&&f.dataset.kind!==k)
document.querySelector('nav').scrollIntoView()})
</script>''')
    path.with_suffix('.details.html').write_text(''.join(body),encoding='utf8')


def focus_proof(path,roles):
    """Reveal an edge at a time on the actual print. Never give this author view to blind readers."""
    walk=roles['reviewer'].get('walk')
    if not walk:return
    import base64
    art=roles['artist']
    labels={item['id']:item['meaning'] for item in roles['researcher']['sources']}
    rows=[]
    for step in walk:
        lines=[]
        for idx in step['connections']:
            route=art['connections'][idx]
            a,b=route['ends']
            lines.append([a,*route.get('bends',[]),b])
        frames=[art['scopes'][k]['bounds'] for k in (step['start'],step['end']) if k in art['scopes']]
        rows.append([labels[step['step']],frames,lines])
    pixels=base64.b64encode(path.with_suffix('.png').read_bytes()).decode()
    w,h=art['print_pt']
    content="""<!DOCTYPE html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Reading proof</title><style>
body{max-width:970px;margin:16px auto;padding:0 14px;color:#182f41;font:16px/1.35 system-ui}
header{display:flex;align-items:center;gap:8px}button{font:inherit;background:#edf2f2;color:inherit;
border:1px solid #abc3c8;border-radius:6px;padding:5px 13px;cursor:pointer}
svg{width:100%;max-height:78vh}output{font-variant-numeric:tabular-nums}p{min-height:2.7em}
</style><header><button id="prev">←</button><output></output><button id="next">→</button>
<button id="all">Overview</button></header><p></p><svg viewBox="0 0 WIDTH HEIGHT">
<image height="HEIGHT" width="WIDTH" href="data:image/png;base64,PIXELS"/>
<defs><mask id="light"><rect width="100%" height="100%" fill="white"/><g id="clear"/></mask></defs>
<rect width="100%" height="100%" fill="white" fill-opacity=".85" mask="url(#light)"/></svg>
<script>const rows=ROWS,sel=x=>document.querySelector(x);let index=0;
function show(i){index=(i+rows.length+1)%(rows.length+1);const [label,frames,line]=rows[index-1]||['',[],[]];
sel('output').value=index+' / '+rows.length;sel('p').textContent=label;
const layer=sel('#clear');layer.replaceChildren();
function draw(tag,attrs){const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
for(const [key,value] of Object.entries(attrs))e.setAttribute(key,value);layer.append(e)}
if(!index)draw('rect',{width:'100%',height:'100%'});
for(const [x,y,w,h] of frames)draw('rect',{x:x-1,y:y-1,width:w+2,height:h+2});
for(const pts of line)draw('polyline',{points:pts.join(' '),fill:'none',stroke:'black','stroke-width':9});}
sel('#next').onclick=()=>show(index+1);sel('#prev').onclick=()=>show(index-1);
sel('#all').onclick=()=>show(0);
document.onkeydown=e=>{if(e.key==='ArrowRight')show(index+1);if(e.key==='ArrowLeft')show(index-1)};show(0)</script>"""
    path.with_suffix('.walk.html').write_text(content.replace('WIDTH',str(w)).replace('HEIGHT',str(h))
        .replace('ROWS',json.dumps(rows).replace('<','\\u003c')).replace('PIXELS',pixels),encoding='utf8')


def studies(desk,spec,edition=None):
    """Build a physical catalog of actual, relocatable relations before page design."""
    settings=book(desk)
    from .concept_art import palette_assets, component
    if edition:
        patch=read(spec)
        need(patch.get('from',edition)==edition,'Conflicting parent edition')
        patch['from']=edition
        data=editable(desk,patch,study=True)
    else:
        data=editable(desk,spec,study=True)
    path=desk/'art'/'index.json'
    if not edition and (desk/'direction.json').is_file():
        brief=read(desk/'direction.json')
        if brief.get('details'):
            data['details']={**brief['details'],**data.get('details',{})}
        if brief.get('bindings'):
            need(path.is_file(),'Mount the commissioned concept sheet before composing')
            need(read(path)['direction']==sha(desk/'direction.json'),'The mounted direction changed')
            data['bindings']=brief['bindings']
    if path.is_file() and 'materials' not in data:
        data['materials']=sha(path)
        for i,ink in enumerate(read(path)['pigments'],1):
            data['palette'].setdefault('pigment'+str(i),ink)
    assets=palette_assets(desk,data,draft=True)
    for key,part in data.get('details',{}).items():
        root=component(desk,part)
        need(sha(root/'direction.json')==read(root/'art/index.json')['direction'],'Replaced detail brief')
        data.setdefault('bindings',{})[key]=read(root/'direction.json')['bindings'][key]
    catalog={}
    thumbs=[]
    for name,items in _designs(data).items():
        need(isinstance(items,dict) and items,'Supply visual studies for '+name)
        catalog[name]={}
        for key,s in items.items():
            need(re.fullmatch('[a-zA-Z0-9_-]{1,48}',key),'Invalid study id')
            score=Score(settings['style'],data['palette'],s['w'],s['h'],assets)
            score.studio(data,name)
            score.draw(layers(s))
            score.route()
            catalog[name][key]=score
    target=desk/'studies'/identity(data)[:16]
    target.mkdir(parents=True,exist_ok=True)
    for name,items in catalog.items():
        for key,score in items.items():
            path=target/(name+'-'+key)
            score.p.export(path,144)
            panels=[]
            for ext in ('.ink.png','.vector.png','.png'):
                f=path.with_suffix(ext)
                if f.exists():
                    with Image.open(f) as im:
                        panels.append(im.copy())
            thumbs.append((name+' / '+key,panels))
    from PIL import ImageDraw
    columns=max(len(panels) for _,panels in thumbs)
    width=min(1130//columns,max(thumb.width for _,panels in thumbs for thumb in panels))
    for _,panels in thumbs:
        for im in panels:im.thumbnail((width,225))
    height=sum(max(im.height for im in panels)+30 for _,panels in thumbs)
    board=Image.new('RGB',(columns*(width+10)+8,height),'white')
    pen=ImageDraw.Draw(board)
    y=0
    for label,panels in thumbs:
        for i,im in enumerate(panels):
            x=8+(width+10)*(columns-1 if i==len(panels)-1 else i)
            tag=label if i==0 else ('Print' if i==len(panels)-1 else 'Science alone')
            pen.text((x,y+2),tag,fill='black')
            board.paste(im,(x,y+21))
        y+=max(im.height for im in panels)+30
    board.save(target/'board.png')
    if not (target/'source.json').exists():
        store(target/'source.json',dict(data=data,paper=settings['source'],board=sha(target/'board.png')))
    result=dict(status='pass',board=str(target/'board.png'),study=target.name,
                next='View the studies, then compose with use or select this layout.')
    if data.get('layout'):
        layout=spread(data)
        result['print_pt']={k:[v['w'],v['h']] for k,v in layout.items()}
        # Keep cross-part geometry live while exploring. Never create a final edition here.
        notes={}
        for key,scene in layout.items():
            pilot,notes[key]=compose(desk,data,key,scene,settings,assets)
            proof=pilot.p.export(target/('proof-'+key),108)
            detail_proof(target/('proof-'+key),pilot)
            focus_proof(target/('proof-'+key),notes[key])
            notes[key]['copyeditor']['collisions']=proof['collisions']
        (target/'editorial.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2),encoding='utf8')
        result['editorial']=str(target/'editorial.json')
        result['fit']={k:v['copyeditor']['fit']['recommend'] for k,v in notes.items()
                       if 'fit' in v['copyeditor']}
        result['proofs']=[str(target/('proof-'+key+'.png')) for key in layout]
        result['details']=[str(p) for p in sorted(target.glob('proof-*.details.html'))]
        result['walks']=[str(target/('proof-'+k+'.walk.html')) for k,v in notes.items()
                         if v['reviewer'].get('walk')]
        result['next']='Read the print, details, grayscale, ink and route proofs. Refine the drawing before committing with paint --study '+target.name
    return result


def paint(desk,spec):
    plan=editable(desk,spec)
    token=plan['study']
    need(re.fullmatch('[0-9a-f]{16}',token),'Use an existing study id')
    target=desk/'studies'/token
    saved=read(target/'source.json')
    data=saved['data']
    settings=book(desk)
    need(identity(data)[:16]==token and saved['paper']==settings['source'] and
         saved['board']==sha(target/'board.png'),'Study or source changed')
    if 'figures' not in plan and data.get('layout'):
        plan['figures']=spread(data)
    need(_designs(plan).keys()==_designs(data).keys(),'Keep the studied figure set')
    from .concept_art import palette_assets
    assets=palette_assets(desk,data)
    scenes,notes={},{}
    for name,plate in plan['figures'].items():
        score,notes[name]=compose(desk,data,name,plate,settings,assets)
        need(score.used,'Compose from a selected object for '+name)
        scenes[name]=score
    revision=identity(plan)[:16]
    directory=desk/'editions'/revision
    if (directory/'edition.json').exists():
        d=read(directory/'edition.json')
        need(d['paper']==settings['source'] and d['source']==plan and all(
            Path(k).name==k and sha(directory/k)==h for k,h in d['files'].items()),'Changed existing edition')
        return dict(status='pass',edition=revision,folder=str(directory),figures=d['figures'],approved=False)
    report={}
    for name,score in scenes.items():
        proof=score.export(directory/name)
        detail_proof(directory/name,score)
        focus_proof(directory/name,notes[name])
        report[name]=dict(proof,studies=score.used)
        notes[name]['copyeditor']['collisions']=proof['collisions']
    store(directory/'editorial.json',notes)
    receipt=dict(paper=settings['source'],edition=revision,study=token,source=plan,
                 files={p.name:sha(p) for p in sorted(directory.iterdir())
                        if p.suffix in ('.png','.pdf','.svg','.html') or p.name=='editorial.json'},
                 figures=report)
    if (directory/'edition.json').exists():
        # PDF trailer IDs may be regenerated. Immutable editions are replayed in memory at selection.
        raise ValueError('Write a fresh edition')
    store(directory/'edition.json',receipt)
    need(read(directory/'edition.json')==receipt,'Changed artwork in an existing edition')
    return dict(status='pass',edition=revision,folder=str(directory),figures=report,approved=False)


def selected(desk,edition,source):
    need(re.fullmatch('[0-9a-f]{16}',edition or ''),'Provide the selected edition id')
    path=desk/'editions'/edition
    d=read(path/'edition.json')
    need(d['paper']==sha(source) and identity(d['source'])[:16]==edition,'Wrong artwork or paper')
    for name,expected in d['files'].items():
        need(Path(name).name==name and sha(path/name)==expected,'Artwork changed: '+name)
    # Never accept arbitrary previews, including a swapped PNG with a refreshed file index.
    # Recompose the selected marks without executing any designer-supplied code.
    import tempfile
    import shutil
    token=d['source']['study']
    need(re.fullmatch('[0-9a-f]{16}',token),'Unknown study')
    with tempfile.TemporaryDirectory() as tmp:
        clean=Path(tmp)
        shutil.copyfile(desk/'paper.json',clean/'paper.json')
        study=Path('studies')/token
        (clean/study).mkdir(parents=True)
        for f in ('source.json','board.png'):
            shutil.copyfile(desk/study/f,clean/study/f)
        data=read(clean/study/'source.json')['data']
        if data.get('materials'):
            shutil.copytree(desk/'art',clean/'art')
        from .concept_art import component
        for part in set(data.get('details',{}).values()):
            shutil.copytree(component(desk,part),component(clean,part))
        pages={str(int(f['source'][0])) for g in data.get('logic',{}).values()
               for f in g.get('facts',{}).values()}
        if pages:
            from .figures import manuscript
            for page,text in manuscript(source,','.join(sorted(pages))).items():
                (clean/f'p{page}.txt').write_text(text,encoding='utf8')
        store(clean/'selection.json',d['source'])
        demo=paint(clean,clean/'selection.json')
        if 'editorial.json' in d['files']:
            need(sha(path/'editorial.json')==sha(Path(demo['folder'])/'editorial.json'),
                 'Replayed editorial record disagrees')
        need(demo['figures']==d['figures'],'Study or measured edition changed')
        for name in _designs(d['source']):
            detail=name+'.details.html'
            if detail in d['files']:
                need(sha(path/detail)==sha(Path(demo['folder'])/detail),'Changed detail proof')
            for ext in ('.png','.svg','.outline.svg','.gray.png','.ink.png','.vector.png','.walk.html'):
                if ext in ('.vector.png','.walk.html') and not (Path(demo['folder'])/(name+ext)).exists():continue
                need(sha(path/(name+ext))==sha(Path(demo['folder'])/(name+ext)),'Replayed marks disagree')
    return [path/(name+'.png') for name in d['figures']]

def handoff(desk,edition,out):
    """The author gets editable inputs for one selected proof, never reader transcripts."""
    d=read(desk/'editions'/edition/'edition.json')
    obj=read(desk/'studies'/d['study']/'source.json')
    store(out/'studies.json',obj['data'])
    store(out/'plates.json',d['source'])
    store(out/'edit.json',{'from':edition,'figures':{}})
    # Preserve the selected composition, not just two unrelated arrays of drawing commands.
    path=desk/'editions'/edition/'editorial.json'
    if path.exists():
        import shutil
        shutil.copyfile(path,out/'editorial.json')
    if (desk/'direction.json').exists():
        store(out/'direction.json',read(desk/'direction.json'))
    if (out/'redesign.md').exists():
        with (out/'redesign.md').open('a',encoding='utf8') as f:
            f.write('\nEdit the selected objects in edit.json. Omitted layers and illustration windows '
                    'are inherited. Use figures revise --desk DIR --spec edit.json. Read editorial.json '
                    'for the current traces, type and image placements. Compare the revised and prior '
                    'proofs before committing. Keep reader observations out of the printed labels.\n')
