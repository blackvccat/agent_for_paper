"""Bind free-layout method arrows to visible objects, route order and scientific dependencies."""
from __future__ import annotations

import hashlib
import math
import re
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from .divergence import vector,raster,remove,read,digest
from .review_contracts import need
from .studio_data import fmt,color,NS


def add_parser(commands):
    p=commands.add_parser('trace-method',help='Draw or replay directed paths at publication size')
    p.add_argument('--svg',required=True,type=Path)
    p.add_argument('--flow',required=True,type=Path)
    p.add_argument('--require-layout',action='store_true',help='Require explicit scopes before refining the artwork')
    p.add_argument('--mechanism',type=Path)
    p.add_argument('--out-dir',type=Path,help='Create arrows in a fresh directory. Omit to check an existing drawing.')


def coords(row):
    pts=[tuple(map(float,p))for p in row['points']]
    need(len(pts)>=2 and all(len(p)==2 and all(math.isfinite(x)for x in p)for p in pts),'Invalid route')
    need(all(math.dist(a,b)>.1 for a,b in zip(pts,pts[1:])),'Repeated arrow point')
    if row.get('curve'):
        need(len(pts)==4,'Use four points for a cubic')
    return pts


def draw_edge(row):
    p=coords(row);c=color(row['ink']);w=float(row.get('width',1.15))
    need(.55<=w<=3,'Select legible line weight at final width')
    size=float(row.get('head',4.5))
    u,v=p[-2];x,y=p[-1];length=math.dist(p[-2],p[-1])
    need(2.8<=size<=10 and length>size,'Short or reversed arrowhead')
    u=(x-u)/length;v=(y-v)/length
    corners=[(x,y),(x-size*u+.46*size*v,y-size*v-.46*size*u),
             (x-size*u-.46*size*v,y-size*v+.46*size*u)]
    p[-1]=(x-.66*size*u,y-.66*size*v)
    f=lambda q:' '.join(map(fmt,q))
    d='M'+f(p[0])+('C' if row.get('curve')else 'L')+' '.join(map(f,p[1:]))
    g=ET.Element(NS+'g',id='flow-'+row['id'])
    path=ET.SubElement(g,NS+'path',d=d,fill='none',stroke=c,**{'stroke-width':fmt(w),'stroke-linejoin':'round'})
    if row['kind']=='feedback':
        # Some SVG-to-PDF backends silently discard dasharray on a cubic.
        # Keep real gaps and a solid last segment up to the arrowhead.
        trail=samples(dict(row,points=p))
        dist=0.;parts=['M'+f(trail[0])]
        for a,b in zip(trail,trail[1:]):
            dist+=math.dist(a,b)
            parts.append(('L' if dist%5.6<3.5 or math.dist(b,p[-1])<2 else 'M')+f(b))
        path.set('d',''.join(parts))
    ET.SubElement(g,NS+'path',d='M'+'L'.join(map(f,corners))+'Z',fill=c)
    return g


def walk(links,ids):
    need(isinstance(ids,list) and ids and all(k in links for k in ids),'Missing path step')
    at=links[ids[0]]['from'];result=[at]
    for name in ids:
        edge=links[name];need(at==edge['from'],'Wrong step order or direction')
        at=edge['to'];result.append(at)
    return result


def graph(spec,mechanism=None):
    v=spec['nodes'];a=spec['inputs'];b=spec['outputs']
    need(isinstance(v,dict) and isinstance(a,list) and isinstance(b,list) and a and b and
         len(set(a+b))==len(a+b) and set(a+b)<=set(v),'Distinct visible inputs and outputs required')
    need(all(isinstance(s,str) and s.startswith('label-') for s in v.values()) and
         len(set(v.values()))==len(v),'Name every object separately')
    inc=defaultdict(list);out=defaultdict(list);links={}
    for e in spec['links']:
        i=e['id'];p=e['from'];q=e['to']
        need(re.fullmatch('[A-Za-z][A-Za-z0-9_-]*',i) and i not in links and p in v and q in v and p!=q,
             'Invalid or duplicate directed step')
        need(e['kind'] in ('flow','choice','feedback','control','evaluation') and
             isinstance(e['signal'],str) and e['signal'].strip(),'Name the signal')
        if e['kind'] in ('choice','feedback','control'):
            need(e.get('guard','').startswith('label-'),'Label the condition or control on the drawing')
        links[i]=e;inc[q].append(e);out[p].append(e)
    for n in v:
        need(bool(inc[n])==(n not in a) and bool(out[n])==(n not in b),
             'Only inputs may start paths and only outputs may terminate them: '+n)
        guards=[e.get('guard')for e in out[n]if e['kind']=='choice']
        if guards:need(len(set(guards))==len(guards)>=2,'Every conditional exit needs its own label')
        if len(inc[n])>1:
            need(spec.get('joins',{}).get(n) in ('all','any','compare','repeat'),'Declare join semantics: '+n)
    def reach(start,edges,target):
        got=set(start);todo=list(start)
        while todo:
            for e in edges[todo.pop()]:
                if e[target] not in got:
                    got.add(e[target]);todo.append(e[target])
        return got
    need(reach(a,out,'to')==reach(b,inc,'from')==set(v),'An object is unreachable or has no exit')
    # Feedback must close a real loop, and removing declared returns must leave a DAG.
    degree={n:sum(e['kind']!='feedback' for e in inc[n])for n in v}
    ready=[n for n in v if not degree[n]];visited=set()
    forward=defaultdict(list)
    while ready:
        n=ready.pop();visited.add(n)
        for e in out[n]:
            if e['kind']=='feedback':continue
            forward[n].append(e);degree[e['to']]-=1
            if not degree[e['to']]:ready.append(e['to'])
    need(visited==set(v),'Unmarked cycle')
    for e in links.values():
        if e['kind']=='feedback':
            need(e['from'] in reach([e['to']],forward,'to'),'Feedback does not return to an earlier state')
    if mechanism is not None:
        binding=spec['bind'];paths=spec['dependencies']
        need(set(binding)=={n['id']for n in mechanism['nodes']} and set(binding.values())<=set(v),
             'Map all source entities to the figure')
        need(set(paths)=={d['id']for d in mechanism['dependencies']},'Missing scientific dependency')
        for d in mechanism['dependencies']:
            seq=walk(links,paths[d['id']])
            need(len(seq)==len(set(seq)),'Dependency cannot detour through a cycle')
            need([seq[0],seq[-1]]==[binding[d['source']],binding[d['target']]],'Wrong source or destination: '+d['id'])
    return links


def route(raw,spec):
    tree=vector(raw);links=graph(spec)
    need(not any(n.get('id','').startswith('flow-')for n in tree.iter()),'Reserved flow- identifier')
    for edge in links.values():tree.append(draw_edge(edge))
    ET.register_namespace('',NS[1:-1])
    return ET.tostring(tree,encoding='unicode')


def samples(row):
    pts=coords(row)
    if row.get('curve'):
        def point(t):
            return tuple(sum(q[i]*w for q,w in zip(pts,[(1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3]))for i in (0,1))
        pts=[point(i/80)for i in range(81)]
    pixels=[]
    for (x,y),(u,v) in zip(pts,pts[1:]):
        k=max(1,math.ceil(math.hypot(x-u,y-v)*2))
        pixels.extend((x+(u-x)*j/k,y+(v-y)*j/k)for j in range(k))
    return pixels+[pts[-1]]


def check_tiers(editable):
    """Use final measured text coordinates even when the two lines have different parents."""
    rows=[]
    for el in vector(editable).iter(NS+'text'):
        if not el.get('textLength'):continue
        size=float(el.get('font-size'));x=float(el.get('x'));y=float(el.get('y'))
        width=float(el.get('textLength'))
        x-=width*{'start':0,'middle':.5,'end':1}[el.get('text-anchor','start')]
        rows.append((x,y,width,size,el.get('font-weight') in ('bold','700'),''.join(el.itertext()),el.get('id')))
    for x,y,w,size,bold,line,key in rows:
        # Qualified quantities, isolated decision cutoffs and short units are not glosses.
        if len(re.findall(r"[A-Za-z]+|[0-9]+|[\u3400-\u9fff]",line))<3 or w<3*size:continue
        for u,v,width,em,strong,title,other in rows:
            if not .72*em<=y-v<=1.85*em or not any(c.isalpha()for c in title):continue
            aligned=min(abs(x-u),abs(x+w/2-u-width/2),abs(x+w-u-width))<.55*em
            if aligned and ((strong and not bold and em>=size*1.075) or em>=size*1.2):
                need(False,'Move small explanatory line to the object or path: '+str(other)+' / '+str(key))


def check(raw,spec,mechanism=None):
    """Replay the rendered shafts and tips. Probe actual ink, including outlined labels."""
    from PIL import ImageChops
    links=graph(spec,mechanism);tree=vector(raw)
    w,h=map(float,[tree.get(s,'').removesuffix('pt') for s in ('width','height')])
    vx,vy,vw,vh=map(float,tree.get('viewBox','').replace(',',' ').split())
    need(vx==vy==0 and abs(vw-w)<.01 and abs(vh-h)<.01,'Use native point coordinates')
    index={e.get('id'):e for e in tree.iter() if e.get('id')}
    need({key for key in index if key.startswith('flow-')}=={'flow-'+i for i in links},'Unexpected route set')
    ids=[e.get('id')for e in tree.iter()if e.get('id')]
    need(len(ids)==len(set(ids)),'Duplicate SVG identifier')
    need(all(index.get(k) is not None and index[k].tag==NS+'g' for k in spec['nodes']),'Use real object groups')
    for k in spec['nodes']:
        need(not any(u is not index[k] and u.get('id') in spec['nodes'] for u in index[k].iter()),'Nested objects share endpoints')
    base=vector(raw)
    for item in list(base):
        if item.get('id','').startswith('flow-'):base.remove(item)
    size=min(2100,round(max(w,h)*3))
    paper=raster(base,size);scale=size/max(w,h)
    final=raster(tree,size)
    contacts={};anchors={}
    def mask(key):
        need(key in index,'Missing actual ink: '+key)
        diff=ImageChops.difference(paper,raster(remove(base,key),size)).convert('L')
        img=diff.point(lambda k:255 if k>22 else 0)
        need(img.getbbox() and img.histogram()[255]>=4,'Invisible object: '+key)
        return img
    def near(img,xy,gap):
        x,y=xy;d=math.ceil(gap*scale);a=round(x*scale);b=round(y*scale)
        return img.crop((a-d,b-d,a+d+1,b+d+1)).getbbox() is not None
    label_bounds={}
    for name,label in spec['nodes'].items():
        need(name in index and label in index and index[label] in list(index[name].iter()),'Label belongs to another object: '+name)
        contacts[name]=mask(name)
        label_bounds[name]=mask(label).getbbox()
    for key,e in links.items():
        ident='flow-'+key;group=index[ident]
        expected=draw_edge(e)
        need(group in list(tree) and [(n.tag,n.attrib)for n in group.iter()]==[(n.tag,n.attrib)for n in expected.iter()],
             'Reversed or modified route: '+key)
        pts=coords(e)
        need(all(0<=x<=w and 0<=y<=h for x,y in pts),'Route outside canvas')
        for node,xy in [(e['from'],pts[0]),(e['to'],pts[-1])]:
            need(near(contacts[node],xy,5),'Floating end: '+key+' at '+node)
        diff=ImageChops.difference(final,raster(remove(tree,ident),size)).convert('L')
        need(near(diff.point(lambda v:255 if v>=38 else 0),pts[-1],1.6) and sum(diff.histogram()[38:])>=10,'Invisible or covered arrowhead: '+key)
        seq=samples(e);guard=e.get('guard')
        if guard:
            tag=mask(guard)
            need(any(near(tag,p,12) for p in seq[::4]),'Condition away from branch: '+key)
        anchors[key]=seq
    # Compare the actual drawn arrows with the pure artwork. Whitespace gaps remain legal.
    # A transverse crossing is different from two shafts that use the same lane.
    lanes=defaultdict(set)
    for key,seq in anchors.items():
        overlap=defaultdict(int)
        for x,y in seq[4:-4]:
            cell=round(x),round(y)
            for prev in lanes[cell]-{key}:overlap[prev]+=1
            lanes[cell].add(key)
        need(max(overlap.values(),default=0)<12,'Shared lane: '+key)
    pure=paper.convert('L')
    for key,seq in anchors.items():
        for x,y in seq[4:-4]:
            i,j=round(x*scale),round(y*scale)
            if 0<=i<pure.width and 0<=j<pure.height:
                need(pure.getpixel((i,j))>125,'Arrow crosses ink: '+key+' at '+str((round(x),round(y))))
    from .logic_layout import check_frames
    layout=check_frames(spec,mask,label_bounds,anchors,scale)
    return dict(status='pass',inputs=spec['inputs'],outputs=spec['outputs'],routes=len(links),layout=layout,
                flow_sha256=digest(spec),note='Mechanical only. Check semantics and crossings independently.')


def review(row,raw,spec,mechanism):
    """Require independent forward reconstruction and explicit branch readings."""
    from .communication import concrete
    record=row.get('trace',{})
    concrete(record,('entry','change','result','possible_misread'))
    need(record.get('art_sha256')==hashlib.sha256(raw.encode()).hexdigest(),'Stale illustration reading')
    flow=spec.get('flow')
    if not flow:
        concrete(record,('baseline','quantity'))
        return
    check(raw,flow,mechanism)
    links=graph(flow,mechanism)
    need(record.get('flow_sha256')==digest(flow),'Stale reading')
    actual=record.get('walks',[])
    seen=set()
    for steps in actual:
        seq=walk(links,steps)
        need(seq[0] in flow['inputs'] and seq[-1] in flow['outputs'],'Trace from actual input to actual output')
        seen.update(steps)
    need(seen==set(links),'Unread branch, feedback or output')
    if flow.get('narrative'):
        for path in flow['dependencies'].values():
            need(any(path==steps[i:i+len(path)] for steps in actual for i in range(len(steps))),
                 'Reconstruct the dependency as one continuous walk')
    cases=record.get('decisions',{})
    expected={k for k,e in links.items()if e.get('guard')}
    need(set(cases)==expected,'Read every condition')
    if cases:concrete(cases,tuple(cases))


def command(args):
    from .studio import encoded,write_fresh
    spec=read(args.flow)
    raw=args.svg.read_text(encoding='utf8')
    check_tiers(raw)
    if args.out_dir:raw=route(raw,spec)
    report=check(raw,spec,read(args.mechanism) if args.mechanism else None)
    if getattr(args,'require_layout',False):
        from .logic_layout import require_layout
        require_layout(spec,report['layout'])
    if args.out_dir:
        write_fresh(args.out_dir,{'method.svg':raw.encode(),'trace.json':encoded(report)})
    return report


def audit(spec,mechanism,raw,row=None):
    flow=spec.get('flow')
    if flow:
        need(spec.get('purpose','method') in ('method','mixed'),'Identify the method or mixed figure')
        if row is None:check(raw,flow,mechanism)
    else:
        need(spec.get('purpose')=='comparison' and not any(n['kind']=='operation'for n in mechanism['nodes']),
             'Declare the actual route on method and mixed figures')
    if row is not None:review(row,raw,spec,mechanism)


def scene_read(row,mechanism):
    """Legacy scenes already verify arrowheads and ports. Readers also reconstruct the walk."""
    from .communication import concrete
    record=row.get('trace',{})
    concrete(record,('entry','change','result','possible_misread'))
    expected={p['id']:p['dependency_ids']for p in mechanism['required_paths']}
    need(expected and record.get('source_walks')==expected,'Reconstruct every required scene path')
