"""Data to native SVG marks. No topics, palette defaults, layout search or aesthetic scores."""
from __future__ import annotations
import csv
import io
import math
import hashlib
import bisect
import re
from collections import Counter
from xml.etree import ElementTree as ET
from .review_contracts import need

NS='{http://www.w3.org/2000/svg}'
EMPTY={'','NA','N/A','null','NaN'}
EMPIRICAL={'swarm','ecdf','histogram','quantiles'}
KINDS=EMPIRICAL|{'point','trace','bar','interval','cell','pair'}


def number(v):
    need(type(v) in (int,float,str),'A finite numeric value is required')
    x=float(v)
    need(math.isfinite(x),'Nonfinite observation')
    return x


def fmt(x):
    return ('%.6f'%number(x)).rstrip('0').rstrip('.') or '0'


def color(c):
    need(isinstance(c,str) and re.fullmatch('#[0-9a-fA-F]{6}',c),'Specify opaque RGB colours')
    return c


def table(path,expected=None):
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if expected is not None:
        need(expected==digest,'Data changed, review original evidence')
    it=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
    names=next(it,[])
    need(names and all(n.strip()==n and n for n in names) and len(set(names))==len(names),'Use distinct field names')
    rows=[]
    for i,row in enumerate(it,1):
        need(len(row)==len(names),'Unexpected column count at record '+str(i))
        rows.append(dict(zip(names,(s.strip() for s in row))))
    need(rows,'No observations')
    return digest,rows


def quantile(a,p):
    t=(len(a)-1)*p; i=int(t)
    return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(t-i)


def describe(rows,field):
    raw=[r[field] for r in rows if r[field] not in EMPTY]
    result=dict(valid=len(raw),missing=len(rows)-len(raw),distinct=len(set(raw)))
    try:
        x=sorted(number(v) for v in raw)
    except ValueError:
        return dict(result,levels=Counter(raw).most_common(8))
    if x:
        result.update(five_number=[quantile(x,p) for p in (0,.25,.5,.75,1)],ties=len(x)-len(set(x)))
    return result


def profile(path,groups=(),fields=()):
    digest,rows=table(path)
    fields=fields or list(rows[0])
    need(set(fields)|set(groups)<=rows[0].keys(),'Unknown columns')
    blocks={}
    for r in rows:
        key=tuple(r[g] for g in groups)
        blocks.setdefault(key,[]).append(r)
    return dict(sha256=digest,records=len(rows),groups=[
        dict(group=dict(zip(groups,k)),n=len(data),columns={f:describe(data,f) for f in fields})
        for k,data in blocks.items()])


def scale(spec):
    need(isinstance(spec,dict),'Declare domain, output range and transform')
    kind=spec.get('type','linear')
    domain=spec['domain']; a,b=map(number,spec['range'])
    need(a!=b and min(a,b)>=0 and max(a,b)<=5000,'Invalid plot range')
    if kind=='category':
        need(isinstance(domain,list) and domain and all(isinstance(s,str) and s not in EMPTY for s in domain)
             and len(set(domain))==len(domain),'Distinct category names required')
        def project(x):
            need(x in domain,'Unmapped level '+str(x))
            return a+(b-a)*(domain.index(x)+.5)/len(domain)
    else:
        need(kind in ('linear','log'),'Unsupported transform')
        lo,hi=map(number,domain)
        need(lo<hi and (kind!='log' or lo>0),'Ascending domain required, positive for log')
        def project(x):
            v=number(x)
            need(lo<=v<=hi,'Value outside domain: '+str(x))
            t=(math.log(v)-math.log(lo))/(math.log(hi)-math.log(lo)) if kind=='log' else (v-lo)/(hi-lo)
            return a+(b-a)*t
    return project


def marks(rows,layer,scales,kind):
    """Return a replayable group and its population accounting. Data are never jittered along x."""
    name,op=layer['id'],layer['op']
    need(isinstance(name,str) and re.fullmatch(r'plot-[A-Za-z0-9_-]+',name) and op in KINDS,'Unknown mark or invalid ID')
    need(kind in ('observations','aggregates') and (op not in EMPIRICAL or kind=='observations'),
         'An aggregate cannot establish an empirical distribution')
    required={'bar':['y'],'interval':['low','high','y'],'cell':['y','value'],'pair':['y','x2','y2'],
              'point':['y'],'trace':['y']}.get(op,[])
    fields=[layer[f] for f in ['x']+required]
    where=layer.get('where',{})
    need(all(isinstance(v,str) and v not in EMPTY for v in where.values()) and
         set(fields)|set(where)<=rows[0].keys(),'Unknown field or invalid stratum')
    matched=[(i,r) for i,r in enumerate(rows,1) if all(r[f]==v for f,v in where.items())]
    valid=[(i,r) for i,r in matched if not any(r[f] in EMPTY for f in fields)]
    need(valid,'No valid observations in '+name)
    need(len(valid)==len(matched) or layer.get('missing')=='report','Declare missing=report to omit incomplete records')
    need(layer.get('missing','fail') in ('fail','report'),'Unknown missing policy')
    X=scale(scales[layer['sx']]); xspec=scales[layer['sx']]
    if 'y' in required or op in ('histogram','ecdf'):
        Y=scale(scales[layer['sy']])
    if op in EMPIRICAL|{'bar','interval'}:
        need(xspec.get('type')!='category','Quantitative domain required')
    if op in ('histogram','bar'):
        axis=xspec if op=='bar' else scales[layer['sy']]
        need(axis.get('type','linear')=='linear' and 0 in axis['domain'],'Bars need a zero baseline')
    c=color(layer['ink']);w=number(layer.get('weight',1))
    need(.12<=w<=100,'Invalid physical mark size')
    root=ET.Element(NS+'g',id=name)
    def emit(tag,**attrs):
        ET.SubElement(root,NS+tag,{k.replace('_','-'):v if isinstance(v,str) else fmt(v)for k,v in attrs.items()})
    def dot(x,y):
        symbol=layer.get('symbol','circle')
        if symbol=='circle':emit('circle',cx=x,cy=y,r=w,fill=c)
        elif symbol=='square':
            side=w*math.sqrt(math.pi)
            emit('rect',x=x-side/2,y=y-side/2,width=side,height=side,fill=c)
        elif symbol=='diamond':
            a=w*math.sqrt(math.pi/2)
            emit('polygon',points=' '.join(fmt(v) for v in (x,y-a,x+a,y,x,y+a,x-a,y)),fill=c)
        else:raise ValueError('Unsupported point symbol')
    need('symbol' not in layer or op=='point','Alternative symbols apply to points only')
    def line(x,y,u,v):emit('line',x1=x,y1=y,x2=u,y2=v,stroke=c,stroke_width=w)
    def box(x,y,u,v,fill):
        need(x!=u and y!=v,'Empty rectangle')
        emit('rect',x=min(x,u),y=min(y,v),width=abs(x-u),height=abs(y-v),fill=fill)
    info=dict(op=op,fields=fields,where=where,matched=len(matched),n=len(valid),omitted=len(matched)-len(valid))
    if op in EMPIRICAL:
        x=sorted(number(r[layer['x']]) for _,r in valid)
        X(x[0]);X(x[-1])
        if op=='quantiles':
            pos=number(layer['lane'])
            q=[quantile(x,p) for p in (.25,.5,.75)]
            line(X(q[0]),pos,X(q[2]),pos)
            emit('circle',cx=X(q[1]),cy=pos,r=w,fill=color(layer['median_ink']))
            info['quartiles']=q
        elif op=='histogram':
            edges=list(map(number,layer['edges']))
            need(xspec.get('type','linear')=='linear' and len(edges)>=2 and edges[0]<=x[0]<=x[-1]<=edges[-1] and
                 all(math.isclose(b-a,edges[1]-edges[0]) and b>a for a,b in zip(edges,edges[1:])),
                 'Equal-width count bins must cover all values')
            X(edges[0]);X(edges[-1])
            counts=[0]*(len(edges)-1)
            for a in x:counts[min(len(counts)-1,bisect.bisect_right(edges,a)-1)]+=1
            for i,n in enumerate(counts):
                if n:box(X(edges[i]),Y(0),X(edges[i+1]),Y(n),c)
            info.update(counts=counts,edges=edges,last_closed=True)
        elif op=='ecdf':
            need(scales[layer['sy']]['domain']==[0,1] and scales[layer['sy']].get('type','linear')=='linear',
                 'ECDF uses the full probability scale')
            a,b=xspec['domain'];prev=X(a);n=0
            for value,count in Counter(x).items():
                u=X(value);line(prev,Y(n/len(x)),u,Y(n/len(x)))
                line(u,Y(n/len(x)),u,Y((n+count)/len(x)));n+=count;prev=u
            line(prev,Y(1),X(b),Y(1))
        else:
            lane=number(layer['lane']);half=number(layer['half_span'])
            distance=2*w+number(layer.get('gap',.18))
            need(distance>=2*w and half>=w,'Invalid swarm packing')
            points=[];active=[]
            for value in x:
                u=X(value)
                active=[p for p in active if abs(p[0]-u)<distance]
                offsets=[0.]
                for a,b in active:
                    dy=math.sqrt(max(0,distance**2-(u-a)**2))
                    offsets.extend([b+dy,b-dy])
                y=next((v for v in sorted(offsets,key=lambda t:(abs(t),t))
                        if all((u-a)**2+(v-b)**2>=distance**2-1e-7 for a,b in active)),None)
                need(y is not None and abs(y)+w<=half,'Swarm overflows lane, enlarge it or change encoding')
                active.append((u,y));points.append((u,y));dot(u,lane+y)
            info.update(max_offset=max(abs(p[1])for p in points))
    else:
        seen=set();last=None
        if op=='cell':
            bins=list(map(number,layer['breaks']));inks=list(map(color,layer['inks']))
            need(bins==sorted(set(bins)) and len(inks)==len(bins)+1,'Specify each cell class colour')
            h=number(layer['height']);need(h>0,'Positive cell height required')
        if op=='trace':
            need(scales[layer['sx']].get('type')!='category','Provide ordered numeric x for traces')
            xx=[number(r[layer['x']])for _,r in matched if r[layer['x']]not in EMPTY]
            need(all(a<b for a,b in zip(xx,xx[1:])),'Trace x must increase within one series')
        for i,row in matched:
            if any(row[f] in EMPTY for f in fields):last=None;continue
            v=row[layer['x']]; x=X(v);y=Y(row[layer['y']])
            if op=='point':dot(x,y)
            elif op=='pair':line(x,y,X(row[layer['x2']]),Y(row[layer['y2']]))
            elif op=='trace':
                if last:line(*last,x,y)
                last=(x,y)
            elif op=='interval':
                lo,hi=number(row[layer['low']]),number(row[layer['high']])
                need(lo<=number(v)<=hi,'Invalid uncertainty bounds')
                need(bool(layer.get('interval_type','').strip()),'Name the interval and its coverage')
                line(X(lo),y,X(hi),y);dot(x,y)
            elif op=='bar':
                if number(v):box(X(0),y-w/2,x,y+w/2,c)
            else:
                need((x,y)not in seen,'Duplicate matrix position')
                seen.add((x,y));fill=inks[bisect.bisect_right(bins,number(row[layer['value']]))]
                box(x-w/2,y-h/2,x+w/2,y+h/2,fill)
    need(len(root)>0,'No visible data marks for '+name)
    info['marks']=len(root)
    return root,info


def compose(tree,rows,spec):
    """Use agent-authored placeholders. Coordinate scales are shared by name, never guessed."""
    need(spec['layers'] and spec.get('kind') in ('observations','aggregates'),'Declare the evidence grain')
    for scale_id,axis in spec['scales'].items():
        scale(axis)
        need(isinstance(axis.get('unit'),str) and axis['unit'].strip(),'Name scale units or the dimensionless quantity')
    info={}
    for layer in spec['layers']:
        key=layer['id']
        nodes=[e for e in tree.iter() if e.get('id')==key]
        need(len(nodes)==1 and nodes[0] in list(tree) and nodes[0].tag==NS+'g' and
             len(nodes[0])==0 and set(nodes[0].attrib)=={'id'} and key not in info,
             'Use a unique empty direct SVG group per data layer')
        node=nodes[0];marks_group,record=marks(rows,layer,spec['scales'],spec['kind'])
        if 'viewBox' in tree.attrib:within_canvas(marks_group,tree.get('viewBox'))
        node.extend(marks_group);info[key]=record
    need({e.get('id')for e in tree.iter() if e.get('id','').startswith('plot-')}==set(info),'Unbound data layer')
    return info

def within_canvas(marks_group,viewbox):
    x0,y0,w,h=map(number,viewbox.replace(',',' ').split())
    for element in marks_group:
        def n(a):return float(element.attrib[a])
        if element.tag==NS+'rect':
            xs=[n('x'),n('x')+n('width')];ys=[n('y'),n('y')+n('height')]
        elif element.tag==NS+'circle':
            xs=[n('cx')-n('r'),n('cx')+n('r')];ys=[n('cy')-n('r'),n('cy')+n('r')]
        elif element.tag==NS+'line':
            xs=[n('x1'),n('x2')];ys=[n('y1'),n('y2')]
            half=n('stroke-width')/2
            if xs[0]==xs[1]:xs=[xs[0]-half,xs[1]+half]
            if ys[0]==ys[1]:ys=[ys[0]-half,ys[1]+half]
        else:
            coords=list(map(number,element.get('points').split()))
            xs=coords[::2];ys=coords[1::2]
        need(x0<=min(xs)<=max(xs)<=x0+w and y0<=min(ys)<=max(ys)<=y0+h,'A data mark would be clipped')
