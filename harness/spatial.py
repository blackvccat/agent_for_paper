"""Arrange an author's local drawings without assigning topics, icons or panel layouts."""
from __future__ import annotations
import math
from copy import deepcopy
from functools import lru_cache
from .review_contracts import need
from .atelier import draw,ink,label,num
from .visual_language import swatch,move,transform_path


def measure(scene,info,bank,illustrated,edition):
    from .visual_language import compile_art
    import fitz
    w=info['layout']['width_pt']
    # Author order is state chronology. Never reorder actions to suit a floor plan.
    draft=dict(scene,edges=[],height=min(780,2*w))
    draft.pop('flow')
    local=compile_art(draft,info,bank,illustrated,edition=edition,local=True)
    boxes={}
    for key,rows in local['groups'].items():
        raw=draw(w,local['height'],{key:rows},info['style'],sketch=True)[0]
        b=fitz.Rect()
        with fitz.open(stream=raw.encode(),filetype='svg') as doc:
            for mark in doc[0].get_drawings():
                b.include_rect(mark['rect']+(-.01,-.01,.01,.01))
        for m in local['materials']:
            if m['node']==key:
                x,y,a,c=m['box']
                b.include_rect(fitz.Rect(x,y,x+a,y+c))
        need(not b.is_empty and b.width<=w and b.height<=780,'Object exceeds print area: '+key)
        boxes[key]=[round(v,3) for v in (b.x0+.01,b.y0+.01,b.x1-.01,b.y1-.01)]
    return local,boxes


def layouts(items,cap,gutter):
    """Beam search over order-preserving binary partitions, retaining varied shapes."""
    def shortlist(options):
        kept={}
        for a,b,loc in options:
            if a>cap or b>780:continue
            key=(round(a/5),round(b/5),tuple((k,round(x/6),round(y/6)) for k,(x,y,*_) in loc.items()))
            if key not in kept or a*b<kept[key][0]*kept[key][1]:kept[key]=(a,b,loc)
        # Keep a spectrum of widths so a compact inner layout can still fit its neighbours.
        bands={}
        for a,b,loc in sorted(kept.values(),key=lambda z:(z[0]*z[1],z[1])):
            bands.setdefault(int(a/cap*12),[]).append((a,b,loc))
        limit=24 if len(items)<=8 else 8
        return [v[i] for i in range(8) for v in bands.values() if len(v)>i][:limit]
    @lru_cache(None)
    def solve(l,r):
        if r==l+1:return items[l]
        def options():
            for k in range(l+1,r):
                for a,b,p in solve(l,k):
                    for c,d,q in solve(k,r):
                        if a+c+gutter<=cap:
                            height=max(b,d)
                            yield a+c+gutter,height,{**shift(p,0,(height-b)/2),**shift(q,a+gutter,(height-d)/2)}
                        if b+d+gutter<=780:
                            width=max(a,c)
                            yield width,b+d+gutter,{**shift(p,(width-a)/2,0),**shift(q,(width-c)/2,b+gutter)}
        return shortlist(options())
    return solve(0,len(items))


def shift(positions,x,y):
    return {n:(a+x,b+y,w,h) for n,(a,b,w,h) in positions.items()}


def empty_area(rects,width,height):
    """Largest axis-aligned opening between content envelopes. No credit for decoration."""
    xs=sorted({0.,width}|{x for a,b,w,h in rects for x in (a,a+w)})
    best=0
    for i,x in enumerate(xs):
        for end in xs[i+1:]:
            if (end-x)*height<=best:continue
            y=0
            for top,bottom in sorted((b,b+h) for a,b,w,h in rects if a<end-1e-5 and a+w>x+1e-5):
                best=max(best,(end-x)*(top-y));y=max(y,bottom)
            best=max(best,(end-x)*(height-y))
    return round(best/(width*height),5)


def topology(scene):
    flow=scene['flow']
    nodes=scene['nodes']
    scales={}
    for k,items in nodes.items():
        for m in items['marks'] if isinstance(items,dict) else items:
            if m[0]=='scale':scales[m[1]]=k
            if m[0] in ('at','span'):need(scales.get(m[1])==k,'Keep one measured scale in one local drawing')
    need(isinstance(flow,dict) and 2<=len(nodes)<=24 and all(isinstance(k,str) and '/' not in k
         and not k.startswith('_') and k not in ('Connections','ScopeFrames') for k in nodes),'Use 2–24 distinct named local objects')
    arcs=[]
    for e in scene['edges']:
        need(isinstance(e,list) and 2<=len(e)<=5 and all(isinstance(k,str) and k.split('/')[0] in nodes for k in e[:2]),'Unknown local signal endpoint')
        a,b=[k.split('/')[0] for k in e[:2]]
        kind=e[3] if len(e)>3 else 'signal'
        need(kind in ('signal','reference') and (len(e)<3 or isinstance(e[2],str)),'Use [from,to,ink,kind] with local flow')
        arcs.append((a,b,kind))
    need(1<=len(arcs)<=42,'Supply the actual incoming and outgoing relations')
    # Paths supplement edges. A zoom leader must never become a scientific input.
    for walk in flow.get('walks',[]):
        need(isinstance(walk,list) and len(walk)>=2 and all((a,b,'signal') in arcs
             for a,b in zip(walk,walk[1:])),'Unconnected declared path '+str(walk)[:110])
    return arcs


def candidates(scene,info,boxes,arcs):
    flow=scene['flow'];w=info['layout']['width_pt']
    cap=w-12
    gap=num(flow.get('gap',16))
    need(13<=gap<=45,'Allow 13–45 pt routing clearance')
    order=flow.get('order',list(boxes))
    need(len(order)==len(boxes) and set(order)==set(boxes),'Each local object occurs once in the reading order')
    specs=flow.get('scopes',[])
    membership={};headings={}
    for i,spec in enumerate(specs):
        name='_scope'+str(i)
        members=spec['members']
        need(members and all(k in boxes and k not in membership for k in members)
             and len(set(members))==len(members),'Use disjoint, named scientific scopes')
        membership.update({k:name for k in members})
        title=spec.get('title','')
        col=ink(swatch(spec.get('ink',scene.get('ink','#24313C')),scene.get('palette',{})))
        pt=max(11.5,min(13,info['style']['body_pt']*1.1))
        need(col!='none','Visible frame ink')
        coords=label(title,info['style'],pt,0,0,'bold',0,col,False)[2]['box'] if title else [0]*4
        headings[name]=(title,pt,col,coords)
    tiles=[]
    def single(k):
        a,b,c,d=boxes[k]
        return [(c-a,d-b,{k:(0,0,c-a,d-b)})]
    for k in order:
        if k not in membership:
            tiles.append(single(k));continue
        name=membership[k]
        members=[q for q in order if membership.get(q)==name]
        if members[0]!=k:continue
        title,_,_,(x0,y0,x1,y1)=headings[name]
        pads=8;top=18 if title else 8
        opts=[]
        for a,b,p in layouts([single(q) for q in members],cap-2*pads,gap):
            width=max(a+2*pads,x1-x0+26);height=b+top+pads
            if width<=cap:opts.append((width,height,{name:(0,0,width,height),**shift(p,(width-a)/2,top)}))
        need(opts,'No space for '+name+' at original type size')
        tiles.append(opts)
    budget=num(flow.get('height_pt',min(780,2*w)))
    alternatives=[]
    channel=max(gap,24) if any(len(e)>4 for e in scene['edges']) else gap
    for a,b,p in layouts(tiles,cap,channel):
        h=round(b+16,4)
        if a>cap or h>min(budget,780,2*w):continue
        p=shift(p,(w-a)/2,8)
        spaces=[p[k] for k in boxes]
        waste=empty_area(spaces,w,h)
        fill=sum(r*s for _,_,r,s in spaces)/(w*h)
        effort=0
        for u,v,_ in arcs:
            x,y,r,s=p[u];i,j,t,l=p[v]
            effort+=max(0,abs(x+r/2-i-t/2)-(r+t)/2)+max(0,abs(y+s/2-j-l/2)-(s+l)/2)
        score=h+120*waste+effort*.13+42*(1-fill)
        alternatives.append((score,p,dict(height_pt=h,width_pt=w,content_fraction=round(fill,4),
                              largest_opening=waste,span_fraction=round(a/w,4))))
    need(alternatives,'No fit at native type and clearance. Split the largest object or change the reading order.')
    return sorted(alternatives,key=lambda item:item[0]),headings


def layout_routes(scene,boxes,pos,headings,metrics,info,profiles):
    from .engraving import network
    nodes={};anchors={};titles=[];roles=scene.get('palette',{})
    for k in boxes:
        x,y,w,h=pos[k]
        nodes[k]=dict(x=x,y=y,w=w,h=h,title='',col='#263946',_pinset={})
        a,b=boxes[k][:2]
        nodes[k]['_contacts']=[(side,x+u-a,y+v-b) for side,u,v in profiles[k][0]]
        anchors[k]={}
    for ref,pin in scene['flow'].get('ports',{}).items():
        k,_,name=ref.partition('/')
        need(k in nodes and name and len(pin)==3 and pin[0] in ('L','R','T','B'),'Port needs object/name and [side,x,y]')
        side,u,v=pin
        x,y,w,h=pos[k];a,b,c,d=boxes[k]
        u=num(u);v=num(v)
        need(a-1<=u<=c+1 and b-1<=v<=d+1,'Port outside local artwork '+ref)
        actual=profiles[k][1](side,v if side in 'LR' else u)
        need(actual and math.dist(actual[1:],(u,v))<=4.5,'Port must touch exposed ink '+ref)
        nodes[k]['_pinset'][name]=(side,x+actual[1]-a,y+actual[2]-b)
    for name,(title,pt,col,ls) in headings.items():
        if not title:continue
        x,y,w,h=pos[name]
        width=ls[2]-ls[0]
        tx=x+10-ls[0];ty=y-(ls[1]+ls[3])/2
        nodes[name]=dict(x=x+7,y=ty+ls[1],w=width+6,h=ls[3]-ls[1])
        titles.append(['t',tx,ty,title,pt,col,'bold'])
    walls=[]
    for name in headings:
        x,y,w,h=pos[name]
        walls.extend([(True,x,y,y+h),(True,x+w,y,y+h),(False,y,x,x+w),(False,y+h,x,x+w)])
    wires=network(nodes,anchors,scene['edges'],metrics['width_pt'],metrics['height_pt'],bands=True,rails=walls)
    wire_rows=wires['rows'][:len(scene['edges'])]
    used=[];turns=cross=0;length=0
    for e,m in zip(scene['edges'],wire_rows):
        m[1]=ink(swatch(e[2] if len(e)>2 else scene.get('ink','#263946'),roles))
        pts=[]
        for x,y in zip(m[3::2],m[4::2]):
            q=round(x,4),round(y,4)
            if pts and math.dist(q,pts[-1])<1e-4:continue
            if len(pts)>=2 and any(pts[-2][i]==pts[-1][i]==q[i] for i in range(2)):pts.pop()
            pts.append(q)
        need(len(pts)>=2 and all(math.dist(p,q)>.1 for p,q in zip(pts,pts[1:])),'Collapsed route bend')
        m[3:]=[v for pt in pts for v in pt]
        turns+=len(pts)-2
        for (x,y),(u,v) in zip(pts,pts[1:]):
            length+=abs(u-x)+abs(v-y)
            vert=x==u
            a,b=sorted((y,v) if vert else (x,u))
            const=x if vert else y
            for axis,i,j,k in used:
                if axis==vert:
                    need(abs(const-k)>=2.5 or min(b,j)<=max(a,i)+.01,'Insufficient channel separation')
                elif a<k<b and i<const<j:cross+=1
            used.append((vert,a,b,const))
    ports=list(wires['ports'].values())
    need(all(math.dist(p,q)>=4.5 for i,p in enumerate(ports) for q in ports[:i]),'Signals need distinct boundary ports')
    rails=[]
    # Cut real openings at frame crossings, including the notch for each title.
    def rule(vertical,fixed,start,end,colour):
        cuts=sorted(k for axis,i,j,k in used if axis!=vertical and i-.1<=fixed<=j+.1 and start-3<k<end+3)
        for part in cuts+[end+3]:
            if part-3-start>.4:
                coords=[fixed,start,fixed,part-3] if vertical else [start,fixed,part-3,fixed]
                rails.append(['l',colour,.85,*coords])
            start=max(start,part+3)
    for name,(title,pt,col,ls) in headings.items():
        x,y,w,h=pos[name]
        if title:rule(False,y,x,x+6,col)
        rule(False,y,x+14+ls[2]-ls[0] if title else x,x+w,col)
        rule(False,y+h,x,x+w,col)
        for side in (x,x+w):rule(True,side,y,y+h,col)
    labels=legend(scene,info,metrics,nodes,wire_rows,walls)
    return dict(wires=wire_rows,links=wires['links'],ports=wires['ports'],frames=rails+titles,labels=labels,
                length_pt=round(length,2),turns=turns,crossings=cross)


def arrange(scene,info,bank,illustrated,edition=8):
    # The editor and its proofs ask for the same geometry. Keep only print inputs.
    import json
    data=[{k:v for k,v in scene.items() if k!='take'},
          dict(style=info['style'],layout=dict(width_pt=info['layout']['width_pt'])),
          bank,illustrated,edition]
    return deepcopy(_layout(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))))


@lru_cache(maxsize=2)
def _layout(payload):
    import json
    scene,info,bank,illustrated,edition=json.loads(payload)
    arcs=topology(scene)
    local,boxes=measure(scene,info,bank,illustrated,edition)
    local['design']['walks']=deepcopy(scene['flow'].get('walks',[]))
    options,headings=candidates(scene,info,boxes,arcs)
    profiles={k:boundary(local['groups'][k],b,info['style']) for k,b in boxes.items()}
    plans=[];errors=[]
    for _,positions,metrics in options[:10]:
        try:
            nets=layout_routes(scene,boxes,positions,headings,metrics,info,profiles)
        except ValueError as problem:
            errors.append(str(problem)[:100]);continue
        metrics.update({k:nets[k] for k in ('length_pt','turns','crossings')})
        cost=(metrics['height_pt']+nets['length_pt']*.18+10*nets['turns']+90*nets['crossings']+
              135*metrics['largest_opening']+60*(1-metrics['span_fraction']))
        plans.append(dict(positions=positions,metrics=metrics,network=nets,score=round(cost,3)))
        if len(plans)>=5:break
    need(plans,'No legal routing in shortlist. '+str(errors[:2]))
    plans.sort(key=lambda s:s['score'])
    return local,boxes,plans,len(options)


def assemble(prepared,index=0):
    from .visual_language import crossovers
    source,boxes,plans,count=prepared
    need(type(index)==int and 0<=index<len(plans),'Select an available alternative')
    plan=plans[index];nets=plan['network'];d=deepcopy(source)
    for name,rows in d['groups'].items():
        x,y,_,_=plan['positions'][name]
        dx=x-boxes[name][0];dy=y-boxes[name][1]
        d['groups'][name]=[move(m,dx,dy) for m in rows]
        for s in d['signals']:
            if s[0]==name:s[2]=[u+(dy if i%2 else dx) for i,u in enumerate(s[2])]
        for a in d['object_history']['actions']:
            if a['node']==name:a['position']=[a['position'][0]+dx,a['position'][1]+dy]
        for m in d['materials']:
            if m['node']!=name:continue
            m['box'][0]+=dx;m['box'][1]+=dy
            m['path']=transform_path(m['path'],dx,dy)
            if 'registration' in m:
                m['registration'][0]+=dx;m['registration'][1]+=dy
    d['spots']=[[m['tile'],*m['box']] for m in d['materials']]
    wires=deepcopy(nets['wires'])
    gaps,_=crossovers({'Connections':wires},nets['links'])
    contents=[]
    for i,(edge,wire) in enumerate(zip(deepcopy(nets['links']),wires)):
        contents.extend(gaps.get(id(wire),[]))
        if i in nets['labels']:
            j,start,end,title=nets['labels'][i]
            # The two wire tips abut the measured condition label. Preserve the full route.
            edge['route']=wire[3:]
            edge['condition']=title[3]
            edge['lead_row']=len(contents)
            contents.append(['l',wire[1],wire[2],*wire[3:3+2*j],*start])
            contents.append(title)
            wire=[*wire[:3],*end,*wire[3+2*j:]]
        edge['row']=len(contents)
        contents.append(wire);d['links'].append(edge)
    d['ports']={k:[round(a,4) for a in p] for k,p in nets['ports'].items()}
    d['groups']={**({'ScopeFrames':nets['frames']} if nets['frames'] else {}),
                 **d['groups'],'Connections':contents}
    d['height']=plan['metrics']['height_pt']
    d['design']['space']=dict(selected=index,considered=count,
        choices=[dict(**p['metrics'],cost=p['score']) for p in plans],
        positions={k:list(v) for k,v in plan['positions'].items()},
        walks=d['design'].pop('walks'))
    return d


def direction(guide):
    """Offer authored topology before mark syntax. Free composition stays available."""
    text="""Design around a reader following one concrete case. What enters, what gets selected or changed, what must bypass that change, where is it consumed? Give a branch a true landing point. Draw short shared frames around mechanisms with an actual inside. Keep aligned cases and continuous scales together. Detail belongs in changing geometry.
For separable workings use scene.flow = {"scopes":[{"title":"short original term","members":["id1","id2"],"ink":"#hex"}],"walks":[["id1","id2","id3"]]} instead of specifying page positions. Invent your own groups, scopes are optional and disjoint. Each node is your own LOCAL drawing starting near (0,0) with its own anatomy and lettering, at final print size. Give enough detail to show the hardest change, plus room for other workings on the same row. Order nodes by scientific chronology. Optional flow.order lists all IDs in spatial reading order. Edges in this mode are [sourceID,targetID,optionalInk,optionalKind,optionalShortCondition] WITHOUT points. Kind defaults to signal. Use reference for a leader. Walks are paths through actual signal edges. Optional named contacts: flow.ports maps "node/port" to ["R",localX,localY] on a visible edge (L R T B). Use that exact node/port in edges, plain node names in walks. Do not route between drawings by hand. Layout is measured and compared locally, height is computed. If a continuous subject requires one inseparable composition, omit flow and use absolute mode below."""
    return text+'\n'+guide.replace('on ONE shared canvas','in local coordinates with flow, otherwise on ONE shared canvas').replace('edges are [','For absolute mode only, edges are [')


def montage(prepared,info,sheet=None):
    import fitz
    from .concept_art import place
    n=min(3,len(prepared[2]))
    scale=308/info['layout']['width_pt']
    h=max(p['metrics']['height_pt'] for p in prepared[2][:n])
    with fitz.open() as doc:
        page=doc.new_page(width=320*n,height=h*scale+31)
        for i in range(n):
            d=assemble(prepared,i)
            w=info['layout']['width_pt']
            raw,live,_=draw(w,d['height'],d['groups'],info['style'],sketch=True)
            with fitz.open(stream=raw.encode(),filetype='svg') as src:
                data={'figure.pdf':src.convert_to_pdf()}
                if sheet and d['materials']:
                    data.update({'figure.svg':raw,'editable.svg':live,'drawing.json':d,
                                 'figure.png':src[0].get_pixmap(dpi=180).tobytes('png')})
                    place(data,sheet,d['spots'])
            with fitz.open(stream=data['figure.pdf'],filetype='pdf') as src:
                x=i*320+6
                page.show_pdf_page(fitz.Rect(x,22,x+308,22+scale*d['height']),src,0)
            page.insert_text((i*320+6,14),str(i),fontsize=11,fontname='hebo')
        return page.get_pixmap(matrix=fitz.Matrix(1.15,1.15),alpha=False).tobytes('png')


def proof(scene,info,bank,sheet=None):
    try:
        prepared=arrange(scene,info,bank,bool(sheet),max(7,bank.get('_edition',8)))
        if len(prepared[2])>1:return montage(prepared,info,sheet)
    except (KeyError,IndexError,TypeError,ValueError,ArithmeticError,AttributeError,RuntimeError):
        # The editor receives the compiler's original diagnostic instead.
        return None


def command(args):
    import json
    from .production import read
    from .design_run import paper
    from .atelier import print_report
    from .communication import strip_labels
    from xml.etree import ElementTree as ET
    import fitz
    info=paper(args.source,args.pages,args.page)
    from .detail_art import library,inherit
    scene=read(args.scene)
    if getattr(args,'reuse_art',None):
        scene=inherit(scene,read(args.reuse_art),info['digest'])
    need(not args.out.exists(),'Use a new output directory')
    def native(v):
        if isinstance(v,dict):return all(native(i) for i in v.values())
        if isinstance(v,list):
            return (not v or v[0]!='image') and all(native(i) for i in v)
        return True
    need(native(scene),'Use design with an approved commission for paintings')
    bank={}
    if getattr(args,'plan',None):
        from .mechanism_depth import context
        study=read(args.plan)
        bank=context(study,info)
    base=arrange(scene,info,bank,False,edition=9 if bank else 8)
    index=scene.get('take',0)
    d=assemble(base,index)
    w=info['layout']['width_pt']
    raw,live,layout=draw(w,d['height'],d['groups'],info['style'])
    with fitz.open(stream=ET.tostring(strip_labels(raw)),filetype='svg') as src:
        report=print_report(src[0],info['style']['body_pt'],layout['labels'])
    with fitz.open(stream=raw.encode(),filetype='svg') as doc:
        pdf=doc.convert_to_pdf()
        pic=doc[0].get_pixmap(dpi=180).tobytes('png')
    scope=('Offline mechanism study with quoted anchors. Coverage and clarity require independent review.'
           if bank else 'Geometry only. No mechanism coverage evidence. Independent review required.')
    result=dict(status='draft',approved=False,source=info['digest'],space=d['design']['space'],print_report=report,
                scope=scope,operations=list(bank.get('_depth',{})))
    files={'study.pdf':pdf,'study.png':pic,'study.svg':live.encode(),'alternatives.png':montage(base,info)}
    for k,v in [('scene',scene),('layout',result),('drawing',d),('art',library(scene,info['digest']))]:
        files[k+'.json']=json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False).encode()
    if bank:files['plan.json']=json.dumps(study,ensure_ascii=False,indent=2).encode()
    args.out.mkdir(parents=True)
    for k,blob in files.items():(args.out/k).write_bytes(blob)
    return dict(status='pass',approved=False,scope=result['scope'],out=str(args.out),
                plans=len(base[2]),selected=index,metrics=base[2][index]['metrics'],print_flags=report['flags'])


def legend(scene,info,metrics,nodes,wire_rows,walls):
    """Attach an authored branch condition to clear wire, with no type reduction."""
    import fitz
    labels={}
    regions=[fitz.Rect(n['x'],n['y'],n['x']+n['w'],n['y']+n['h']) for n in nodes.values()]
    for vert,f,a,b in walls:
        regions.append(fitz.Rect(f-.5,a,f+.5,b) if vert else fitz.Rect(a,f-.5,b,f+.5))
    segments=[]
    for i,wire in enumerate(wire_rows):
        pts=list(zip(wire[3::2],wire[4::2]))
        for j,(p,q) in enumerate(zip(pts,pts[1:]),1):
            segments.append((i,j,p,q,fitz.Rect(*p,*q).normalize()+(-1,-1,1,1)))
    canvas=fitz.Rect(1,1,metrics['width_pt']-1,metrics['height_pt']-1)
    for i,edge in enumerate(scene['edges']):
        if len(edge)<5:continue
        title=edge[4];col=wire_rows[i][1]
        pt=max(10,min(info['style']['body_pt']*.91,11))
        x,y,u,v=label(title,info['style'],pt,0,0,'bold',i,col,False)[2]['box']
        dw=(u-x)/2+3;dh=(v-y)/2+1.2
        choices=[]
        for idx,j,p,q,_ in segments:
            if idx!=i:continue
            axis=int(p[0]==q[0])
            room=math.dist(p,q)/2-(dh if axis else dw)-7
            if room<0:continue
            sign=1 if p[axis]<q[axis] else -1
            for offset in [0]+[s*n for n in range(2,int(room)+1,2) for s in (-1,1)]:
                cx=(p[0]+q[0])/2+(offset if not axis else 0)
                cy=(p[1]+q[1])/2+(offset if axis else 0)
                box=fitz.Rect(cx-dw,cy-dh,cx+dw,cy+dh)
                if not canvas.contains(box) or any(box.intersects(r) for r in regions):continue
                if any(box.intersects(r) for k,t,_,_,r in segments if (k,t)!=(i,j)):continue
                tips=[[cx,cy+f*dh] if axis else [cx+f*dw,cy] for f in (-sign,sign)]
                choices.append((axis*15+abs(offset),j,tips,box,['t',cx-(x+u)/2,cy-(y+v)/2,title,pt,col,'bold']))
                break
        need(choices,'No room beside branch condition '+title)
        _,j,tips,region,mark=min(choices,key=lambda t:t[0])
        regions.append(region)
        labels[i]=(j,*tips,mark)
    return labels


def boundary(rows,box,style):
    """Project sockets onto actual vector contours. Glyphs and arrows are obstacles."""
    import fitz
    from .atelier import shape
    marks=[];typeboxes=[];segments=[]
    for m in rows:
        if m[0]=='t':
            _,x,y,s,pt,c,*face=m
            b=label(s,style,pt,x,y,face[0] if face else 'normal',0,c,False)[2]['box']
            typeboxes.append(fitz.Rect(b)+(-1.8,-1.8,1.8,1.8))
        elif m[0]!='a':marks.append(shape(m,[]))
    def curve(a,b,c,d):
        count=max(6,min(96,math.ceil((abs(a-b)+abs(b-c)+abs(c-d))/2)))
        for j in range(1,count+1):
            u=j/count;v=1-u
            yield a*(v**3)+b*(3*v*v*u)+c*(3*v*u*u)+d*(u**3)
    raw='<svg xmlns="http://www.w3.org/2000/svg" width="1300" height="780">'+''.join(marks)+'</svg>'
    with fitz.open(stream=raw.encode(),filetype='svg') as doc:
        for path in doc[0].get_drawings():
            for t,*pts in path['items']:
                if t=='re':
                    r=pts[0];pts=[r.tl,r.tr,r.br,r.bl,r.tl]
                elif t=='qu':
                    r=pts[0];pts=[r.ul,r.ur,r.lr,r.ll,r.ul]
                elif t=='c':pts=[pts[0],*curve(*pts)]
                elif t!='l':continue
                segments.extend(zip(pts,pts[1:]))
    def contact(side,at):
        axis=int(side in ('T','B'));other=1-axis
        values=[]
        for a,b in segments:
            u,v=a[other],b[other]
            if min(u,v)-.001<=at<=max(u,v)+.001:
                if abs(u-v)<.0001:values.extend([a[axis],b[axis]])
                else:values.append(a[axis]+(b[axis]-a[axis])*(at-u)/(v-u))
        if not values:return None
        actual=(max if side in ('R','B') else min)(values)
        p=[at,at];p[axis]=actual
        q=list(p);q[axis]=box[axis+(2 if side in ('R','B') else 0)]
        reach=fitz.Rect(*p,*q).normalize()+(-.5,-.5,.5,.5)
        if any(reach.intersects(r) for r in typeboxes):return None
        return side,round(p[0],4),round(p[1],4)
    choices=[]
    for ratio in (.5,.24,.76,.12,.88):
        for side in 'RLBT':
            i=int(side in 'RL')
            q=contact(side,box[i]+(box[i+2]-box[i])*ratio)
            if q and all(math.dist(q[1:],v[1:])>=5 for v in choices):choices.append(q)
    return choices,contact
