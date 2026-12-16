"""Paper-specific artwork compiled from authored relations, lettering and shapes.

The author owns the scene tree, operands, changes, topology, contours, palette,
and aesthetic emphasis. Coordinates, type metrics and channels stay local.
"""
from __future__ import annotations
from functools import lru_cache
import base64, heapq, json, math, re
from .review_contracts import need
from .iconography import translate,palette
from .print_design import label_width
from .atelier import ink
from .production import read
from .concept_art import artwork,witness

DIRECTION="""Your visual materials will be printed INSIDE the author's own silhouettes. For the four commissioned spots describe 4 different, finely crafted FLAT continuous samples of artist's material (ink, fibres, engraving, micro-pattern, etc. chosen afresh). Each covers the entire quadrant. No isolated object, letters, symbols, edges, layout, pictograms, shadows, data or evidence. Pick the medium and inks to make each purposeful. Give the artist a distinct sculptural idea for each physical subject, with its own recognisable contour, construction, stance, detail and movement, rather than an icon grid. Choose a coherent palette derived from the subject with one warm or cool point of tension and related material colours. Art should live where the science happens."""

LANGUAGE="""You are the principal scientific illustrator. Return one JSON object, no markdown.
Design the argument as a finished full-width journal illustration. Choose your own rhythm, hierarchy, surfaces, silhouettes and branching structure from this manuscript and selected thumbnail. Compose as a connected piece of art. Show real objects with working internal parts, local scope boundaries and decisions. Replace a row of text cards by changes to the same tangible subject. Show what enters, acts, splits, merges, survives, is lost, and exits. Design the most consequential change FIRST. Then trace every case backwards to its actual inputs, preserving actor, order, operands, conditions, exact recipient and outcome. Show the branch point and return of each exception. Include the paper's original example if applicable. Do not invent numbers. Use the manuscript language. Do NOT print these instructions, explanatory subtitles, caveats or a title strip.
You draw paths and design composition, a local typesetter places the ink. JSON schema:
"ink": dark six-digit hex for text.
"forms": object keyed by your own short identifiers. Each value is {"tile":0,"color":"#hex","shape":"M...Z","detail":"M...","ratio":1}. Author several rich, distinct, relevant miniatures with meaningful internal details in SVG coordinates 0..100. Use absolute M L H V Q C Z only, one closed silhouette and several interior strokes. ratio = width/height (0.45..2.5). Optional "inset" = another closed path inside for a contrasting enamel inlay. Tile 0..3 selects a generated material swatch in reading order. These are pigments on YOUR functional objects. Give a recognisable object enough space at a key junction, repeat it at the point of use, vary it when the object changes. Don't use unrelated icons as decoration. Art must not carry the sole scientific evidence.
"values": map each independent field to a short original string (stable field) or {"before": "original field", "replacement":"short neutral token"} for a substitution. Use the actual replacement from the evidence where specified, otherwise a concise neutral role label from the paper. Transparent bars are not substitutions. Use an empty replacement ONLY for literal blackout. "nodes": map of unique simple IDs to {"title":"1–3 words","color":"#hex","rows":[[...],...],"weight":1}. Optional "corners":[NW,NE,SE,SW] chooses four individual signed corner radii in points (-8..8): positive round, negative chamfer, zero sharp. Optional "ground" is the author's near-white six-digit tint inside this contour. A module can be a page, hinge, a cutaway, die-cut assembly or field. Deliberately vary its shape with FUNCTION; choose each finish yourself and repeat it consistently for shared meaning. Each node is a functional module including its own objects. May omit title for an unheaded component. weight 1..4 gives it extra available space. Use boundaries to show scope. Do NOT split every line into a node.
Each row is a list of short strings in visual order. Tokens:
@form or @form:36 for YOUR miniature at height 36 points (18..62). Use your own forms inside the actions. Include a generous (45–60pt) functional cutaway at the critical operation. Use multiple paths within the detail for craftsmanship at print scale. Give the largest region to the actual operation and represent its internals with parts that physically fit together. Draw the changes, not generic metaphors. A change can use e.g. two authored silhouettes that preserve the same material, not just the same icon stamped twice. Plain text token is a direct label. Use =text for strong ink, [text] for an enclosed operand, ?text for an explicit condition, !text for a terminal result, -text for a struck-through removal. $key renders a value from values. ~key prints ONLY its replacement tag, suppressing all original glyphs. Missing replacement yields a black bar; use that only for blackouts. Use $key -> ~key if the operation is masking. Keep each changing field separate. Never write an old value as text alongside its mask in the after state. Use the same $key for the untouched field elsewhere only if the paper retained it. Use separate operands for retained fields. + and & are physical merge and logical AND nodes. Tokens -> and <- make actual internal arrows, | divides adjacent parts. Each token occupies space. Tokens are individual JSON strings. No long sentences. Illustrate actions by SHAPE, continuity and material, not captions. No loose abbreviations. Use short local labels. Show each independent chain and every condition forming each result.
"layout": nested tree of {"across":[...]} or {"down":[...]} whose leaves are node IDs, each ONCE. Use both dimensions and plan a dominant focal region, avoid a row of uniform cards. "edges": list of [fromID,toID] arrows between physically separate modules. An optional third entry is a hex ink; an optional fourth entry "reference" joins a limitation or scope annotation to its exact subject with a fine undirected leader, never an arrow. Do not give a limitation a flow into a decision. Diagram each compared subset as actual, countable before/retained/excluded objects, attributed per case. Use separate per-case tokens and matching visual forms for preserved parts. A generic book or folder alone cannot carry those changes. To bind to a specific row use ID/1 for row one, ID/2 etc. Use direct, short, noncrossing connections between neighbours, not a line per object when a shared flow is correct. Put the branch condition AT the branch. "focus" and "detail" are DIFFERENT node IDs for the main change and a smaller local detail. "retention" and "keys" are short notes for production only.
A 10pt character needs ~5pt plus inter-token space. Aim for 35–55 words, rich artwork, many short visible operations. Prioritize the scientific case over decoration. The composition must fit in the width provided, usually about as tall as wide, a maximum of 780pt. Do not use external files, scripts or ready-made images."""

def colour(s,default):
    try:return ink(s) if s!='none' else default
    except (ValueError,TypeError):return default

def dark(s):
    # Preserve a chosen dark pigment; correct only unreadable foreground ink.
    return palette(s)['ink']

def local_path(path,x,y,w,h):
    return translate(path,x+w/2,y+h/2,w,height=h)

def reference(name,values):
    if name.startswith(('$','~')):
        key=name[1:]
        field=values.get(key,key)
        if isinstance(field,dict):
            # Replacement never draws the source or inherits its text width.
            if name.startswith('~'):
                token=field.get('replacement')
                return ('substitute',str(token)) if token else ('mask','')
            field=field['before']
        v=str(field)
        # Never turn a mask into a typeset string. Even editable SVG only
        # contains a path. Its extent does not disclose the original length.
        if name.startswith('~'):return 'mask',''
        return 'value',v
    if name.startswith('@'):return 'picture',name[1:]
    if name in ('->','→','<-','←','&','+','|'):return 'op',name
    if name.startswith('[') and name.endswith(']'):return 'value',name[1:-1]
    if len(name)>1 and name[0] in '=?!-' and not (name.startswith('-') and name[1].isdigit()):
        return {'=':'bold','?':'test','!':'result','-':'remove'}[name[0]],name[1:]
    return 'label',name

def path_form(s):
    """Limit to a local vector alphabet. Keep absolute path segments intact."""
    s=str(s).strip()
    if not s:return ''
    # Scientific values never enter the vector coordinate parser.
    return re.sub(r'(?<![a-zA-Z0-9.])100\.0+(?!\d)','100',s)

def line_width(words,space):
    return sum(w['w'] for w in words)+max(0,len(words)-1)*space

def lines(words,available,space):
    """Minimum-raggedness wrap. Keep joining operators off orphan lines."""
    n=len(words)
    @lru_cache(None)
    def solve(i):
        if i==n:return 0,[]
        options=[]
        for j in range(i+1,n+1):
            part=words[i:j]
            w=line_width(part,space)
            if w>available+.001:break
            penalty=0 if j==n else 2600
            if j<n and part[-1]['k']=='op':penalty+=12000
            if i and part[0]['k']=='op':penalty+=2500
            cost,tail=solve(j)
            options.append((cost+penalty+(available-w)**2*.13,[part]+tail))
        return min(options,key=lambda pair:pair[0]) if options else (1e12,[])
    out=solve(0)[1]
    need(sum(map(len,out))==n,'One operand exceeds the paper width')
    return out

def plan_tree(spec,available):
    todo=set(available);count=0
    def build(item,level):
        nonlocal count
        count+=1
        need(count<180 and level<18,'Excessive nesting')
        if isinstance(item,str):
            if item not in todo:return None
            todo.remove(item)
            return item
        if isinstance(item,list):kind='across' if level%2==0 else 'down';entries=item
        elif isinstance(item,dict):
            kind='across' if 'across' in item else 'down'
            entries=item.get(kind,[])
        else:return None
        parts=[build(q,level+1) for q in entries]
        parts=[p for p in parts if p is not None]
        if not parts:return None
        return parts[0] if len(parts)==1 else (kind,parts)
    tree=build(spec,0)
    rest=[k for k in available if k in todo]
    if rest:tree=('down',([tree] if tree else [])+rest)
    return tree

def boundary(x,y,w,h,radii):
    corners=[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]
    start=(x+abs(radii[0]),y)
    d=f'M{start[0]} {start[1]}'
    for n in (1,2,3,0):
        u,v=corners[n]
        r=abs(radii[n])
        def near(i):
            a,b=corners[i%4]
            return (u+r*(a-u)/w,v+r*(b-v)/h)
        a,b=near(n-1);c,f=near(n+1)
        d+=f'L{a} {b}'+(f'Q{u} {v} {c} {f}' if radii[n]>0 else f'L{c} {f}')
    return d+'Z'


def compose(scene,info,*,elastic=True):
    """Typeset the same authored scene on its actual manuscript measure."""
    style=info['style'];width=info['layout']['width_pt']
    process=scene.get('_process',False)
    bands=process and scene.get('_bands',False)
    raw=scene['nodes']
    need(isinstance(raw,dict) and 2<=len(raw)<=24,'Provide two or more modules')
    names=list(raw)
    need(all(re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,33}',s) for s in names),'Simple module names required')
    # No scientific text is ever rasterised.
    body=colour(scene.get('ink'),'#222222')
    if sum(bytes.fromhex(body[1:]))>310:body=dark(body)
    forms=scene.get('forms',{});values=scene.get('values',{})
    tree=plan_tree(scene.get('layout'),names)
    size=max(9.5,min(11.,style.get('body_pt',10)*.9))
    cache={}
    def measure(text,pt,face='normal'):
        key=(text,pt,face)
        if key not in cache:cache[key]=label_width(style,text,pt,face)
        return cache[key]
    space=5;gap=19;pad=8;page=9
    if bands:pad=10
    def item(token):
        kind,v=reference(str(token).strip(),values)
        if process and token.startswith(('%+','%-')):
            return dict(k='flag',v=token[1:],w=measure(token[2:],size,'bold')+16,h=16)
        if kind=='picture':
            form,_,scale=v.partition(':');spec=forms[form]
            h=max(18,min(62,float(scale or 33)))
            w=h*max(.45,min(2.5,float(spec.get('ratio',1))))
            return dict(k=kind,v=form,w=w,h=h,shape=spec)
        if kind=='op':
            return dict(k=kind,v=v,w=15 if v!='|' else 3,h=16)
        if kind=='mask':return dict(k=kind,v='',w=32,h=14)
        extra={'test':18,'result':16,'value':11,'remove':16,'substitute':22}.get(kind,1)
        face='bold' if kind in ('result','bold') else 'normal'
        return dict(k=kind,v=v,w=measure(v,size,face)+extra,h=19 if extra>1 else size+3,face=face)
    nodes={}
    for name,obj in raw.items():
        title=str(obj.get('title') or '').strip()
        col=colour(obj.get('color'),body)
        data=[]
        for tokens in obj['rows']:
            if isinstance(tokens,str):tokens=[tokens]
            row=[item(q) for q in tokens if str(q).strip()]
            if row:data.append(row)
        need(data and sum(map(len,data))<=120,'Give each module real contents')
        # Do not let a secondary sketch turn a paired illustration into two
        # separate rows. Keep the print labels and the principal art full size.
        if bands:
            for row in data:
                if len(row)>1 and all(q['k']=='picture' for q in row) and any('artwork' in q['shape'] for q in row):
                    for q in row:
                        if 'artwork' not in q['shape']:
                            ratio=min(1,24/max(q['w'],q['h']))
                            q.update(w=q['w']*ratio,h=q['h']*ratio)
        minimum=max(max(q['w'] for q in row) for row in data)
        head=measure(title,size+1.5,'bold')+24 if title else 0
        desired=max(line_width(row,space) for row in data)
        nodes[name]=dict(id=name,title=title,col=col,rows=data,
            mw=max(42,minimum+2*pad,head),ideal=max(desired+2*pad,head,42),weight=max(.5,min(4,float(obj.get('weight',1)))))
    def minimum(t):
        if isinstance(t,str):return nodes[t]['mw']
        a=[minimum(q)for q in t[1]]
        return max(a) if t[0]=='down' else sum(a)+(len(a)-1)*gap
    def ideal(t):
        if isinstance(t,str):return nodes[t]['ideal']
        a=[ideal(q)for q in t[1]]
        return max(a) if t[0]=='down' else sum(a)+(len(a)-1)*gap
    def weight(t):
        if isinstance(t,str):return nodes[t]['weight']
        return max(weight(c) for c in t[1])
    # Fit shared context once beside related rows. No meaning is inferred:
    # order, operators, colours and labels stay as expressed by the author.
    exits={}
    if bands:
        for link in scene.get('edges',[]):
            if not isinstance(link,list) or len(link)<2:continue
            u,_,idx=link[0].partition('/')
            if idx.isdigit():exits.setdefault(u,{})[int(idx)]=link[1].split('/')[0]
    def block(mod,w):
        def stack(subsets,room):
            chunks=[];height=0
            if not subsets:return [],0
            for ri,row in subsets:
                if max(q['w'] for q in row)>room+.001:return [],math.inf
                for j,tokens in enumerate(lines(row,room,space)):
                    if chunks:height+=leading if not j else (3 if elastic else 4)
                    h=max(q['h'] for q in tokens)
                    chunks.append((ri,tokens,height+h/2,j))
                    height+=h
            return chunks,height
        allrows=list(enumerate(mod['rows']))
        room=w-2*pad
        top=(15 if elastic else 17) if mod['title'] else pad
        entries,hh=stack(allrows,room)
        best=(hh,[(entries,hh,0.,room)])
        if elastic and len(allrows)>1 and any(z['k']=='picture' for z in allrows[0][1]):
            # A semantic operator is inseparable from its operands.
            if not (bands and len(exits.get(mod['id'],{}))>1) and not any(z['k'] in ('op','mask','result') for z in allrows[0][1]):
                rest=allrows[1:]
                keyrow=allrows[0][1]
                if keyrow[0]['k']=='picture':
                    bases=[allrows[:1],[(0,keyrow[:1]),(0,keyrow[1:])]] if len(keyrow)>1 else [allrows[:1]]
                    separation=13
                    for base in bases:
                        cell=max(line_width(r,space) for _,r in base)
                        if cell>room*.53:continue
                        rw=room-cell-separation
                        if rw<20:continue
                        extra,eh=stack(rest,rw)
                        if eh==math.inf or len(extra)>len(rest):continue
                        main,mh=stack(base,cell)
                        combined=max(eh,mh)
                        if combined+4<best[0]:
                            best=(combined,[(main,mh,0.,cell),(extra,eh,cell+separation,rw)])
        # Row-addressed exits ending a surface can face the recipients below.
        # Keep every operand and the precise author-specified row identity.
        ports=exits.get(mod['id'],{})
        if (len(ports)>=2 and len(ports)==len(set(ports.values())) and
                sorted(ports)==list(range(len(allrows)-len(ports)+1,len(allrows)+1))
                and all(any(q['k']=='result' for q in allrows[i-1][1]) for i in ports)):
            top_rows,hh=stack(allrows[:-len(ports)],room)
            available=room-(len(ports)-1)*space
            widths=[line_width(allrows[i-1][1],space) for i in sorted(ports)]
            if sum(widths)>available:
                widths=[available/len(ports)]*len(ports)
            else:
                extra=(available-sum(widths))/len(ports)
                widths=[w+extra for w in widths]
            cols=[stack([allrows[i-1]],cell) for i,cell in zip(sorted(ports),widths)]
            ht=max(c[1] for c in cols)
            line=[(*e,0,room) for e in top_rows]
            if ht<math.inf and ht<best[0]:
                mod['fanout']={}
                for j,(col,h) in enumerate(cols):
                    cell=widths[j]
                    dx=sum(widths[:j])+j*space
                    mod['fanout'][col[0][0]+1]=pad+dx+cell/2
                    for ri,row,cy,wrap in col:
                        line.append((ri,row,cy+hh+leading+(ht-h)/2,wrap,dx,cell))
                # Return positions directly instead of treating adjacent labels as lines.
                return top+hh+leading+ht+pad,[(ri,r,cy+top,j,off,cap,k) for k,(ri,r,cy,j,off,cap) in enumerate(line)],None
        mod.pop('fanout',None)
        height,parts=best
        records=[]
        for c,(entries,total,x0,capacity) in enumerate(parts):
            for i,(ri,row,y,j) in enumerate(entries):
                records.append((ri,row,y+top+(height-total)*(i+.5)/len(entries),j,x0,capacity,i))
        return height+top+pad,records,(parts[1][2]-6.5 if len(parts)>1 else None)
    def flow(t,x,y,w):
        if isinstance(t,str):
            mod=nodes[t]
            total,chunks,divider=block(mod,w)
            mod.update(x=x,y=y,w=w,h=total,lines=chunks,divider=divider,extension=0)
            return mod['h'],[mod]
        axis,children=t
        if axis=='down':
            hh=0;seq=[]
            for q in children:
                if seq:hh+=gap+5
                h,l=flow(q,x,y+hh,w);seq+=l;hh+=h
            return hh,seq
        mins=[minimum(c) for c in children]
        free=w-(len(children)-1)*gap-sum(mins)
        if free<-.001:
            # Keep authored order. Wrap compound subtrees, never scale the type.
            bands=[];band=[];taken=0
            for c,m in zip(children,mins):
                if band and taken+gap+m>w:bands.append(band);band=[];taken=0
                taken+=m+(gap if band else 0);band.append(c)
            if band:bands.append(band)
            return flow(('down',[(('across',b)if len(b)>1 else b[0])for b in bands]),x,y,w)
        want=[max(0,ideal(c)-m) for c,m in zip(children,mins)]
        paid=min(free,sum(want));spare=free-paid
        sizes=[m+paid*needw/max(sum(want),.001)+spare*weight(q)/sum(map(weight,children))
               for m,needw,q in zip(mins,want,children)]
        # Water-fill an asymmetric pair by measured ink height, preserving order.
        if elastic and len(children)==2 and all(isinstance(c,str)for c in children) and free>1:
            candidates=[sizes]+[[mins[0]+free*i/16,mins[1]+free*(16-i)/16]for i in range(17)]
            def cost(v):
                a,b=[block(nodes[c],u)[0] for c,u in zip(children,v)]
                return max(a,b)+.14*abs(a-b)+.07*abs(v[0]-sizes[0])
            sizes=min(candidates,key=cost)
        if scene.get("_bands") and 3<=len(children)<=6 and all(isinstance(c,str) for c in children) and free>1:
            # Balance more than two siblings using measured wrap breakpoints.
            def fit(v):
                hh=[block(nodes[k],u)[0] for k,u in zip(children,v)]
                return max(hh)+.16*(max(hh)-min(hh))+.015*sum(hh)
            for step in (10,5,2):
                for _ in range(4):
                    best=fit(sizes);winner=sizes
                    for i in range(len(sizes)):
                        if sizes[i]-step<mins[i]:continue
                        for j in range(len(sizes)):
                            if i==j:continue
                            trial=sizes[:];trial[i]-=step;trial[j]+=step
                            value=fit(trial)
                            if value<best:best,winner=value,trial
                    if winner is sizes:break
                    sizes=winner
        cols=[];hs=[]
        for q,u in zip(children,sizes):
            h,l=flow(q,x,y,u);hs.append(h);cols.append(l);x+=u+gap
        tallest=max(hs)
        for col,h in zip(cols,hs):
            if elastic and len(col)==1 and tallest>1.48*h:
                # Excess height belongs to the edge channel rather than a hollow frame.
                m=col[0];extra=min(tallest-h,h*.19)
                m['extension']=extra;m['h']+=extra;m['y']+=(tallest-m['h'])/2
                continue
            for mod in col:
                dy=(mod['y']-y)*(tallest/h-1)
                mod['y']+=dy;mod['extension']=mod.get('extension',0)+(mod['h']*(tallest/h-1))
                mod['h']*=tallest/h
        return tallest,sum(cols,[])
    profiles=([(6.5,19,4.5,7),(5,17,4,6),(4.2,15,3.4,5.5)] if elastic else [(8,19,5,8)])
    if process:profiles=[(6,19,4,7),(5,17,3.6,6),(4,15,3.1,5)]
    if bands:
        profiles=[(5,17,3.2,10),(4,16,3.0,10)]
        if scene.get('_pack'):
            from .process_art import pack_tree
            leading,gap,space,pad=profiles[-1]
            tree=pack_tree(tree,nodes,width-2*page,gap,block)
    for leading,gap,space,pad in profiles:
        height,_=flow(tree,page,page+4,width-2*page)
        height+=page*2+4
        if height<=min(width*2,780) and (not process or height<width*1.10):break
    need(height<=min(width*2,780),'Reduce total height by using adjacent modules and shorter labels')
    groups={};members=[];masks=[];materials=[];fields=[];anchors={};signals=[]
    textface=lambda c:dark(c)
    for name,mod in nodes.items():
        rows=groups[name]=[];col=mod['col'];local=palette(col)
        x,y,w,h=[mod[k] for k in ('x','y','w','h')]
        edge=local['line'];title=mod['title']
        members.append([name,name,0])
        # The shape is an actual enclosure with a measured title notch.
        shell=raw[name]
        ground=colour(shell.get('ground'),'#FFFFFF')
        if min(bytes.fromhex(ground[1:]))<219:ground=palette(ground)['wash']
        radii=shell.get('corners',[4]*4)
        if isinstance(radii,(int,float)):radii=[radii]*4
        if not isinstance(radii,list) or len(radii)!=4:radii=[4]*4
        # A short straight shoulder remains on either side of a title.
        radii=[min(5.5,max(-5.5,float(v))) for v in radii]
        path=boundary(x,y,w,h,radii)
        open_paper=process and shell.get('boundary')!='scope'
        if bands:mod['title_end']=(measure(title,size+1.5,'bold')+17 if open_paper else w) if title else 0
        if open_paper:
            from .process_art import ornament
            ornament(rows,mod,style,size+1.5,measure)
        else:rows.append(['d',path,ground,edge,.9])
        if title and not open_paper:
            head=measure(title,size+1.5,'bold')+9
            rows.append(['r',x+(w-head)/2,y-5,head,10,ground,'none',0])
            rows.append(['t',x+w/2,y+(size+1.5)*.32,title,size+1.5,edge,'bold'])
        fields.append(dict(node=name,bounds=[x,y,w,h]))
        line=mod['lines'];exp=mod.get('extension',0)
        centres={}
        mod['rims']=[]
        if mod.get('divider') and not bands:
            axis=x+pad+mod['divider']
            rows.append(['l',local['tone'],.65,axis,y+(13 if title else pad),axis,y+h-pad])
        if bands:
            from .process_art import bands_under
            bands_under(rows,scene['object_history'],name,line,exp,x,y,pad,col,space)
        for n,(ri,part,cy,j,start,capacity,ordinal) in enumerate(line):
            cy+=y+exp*(n+.5)/len(line)
            centres.setdefault(ri+1,cy)
            if bands:mod.setdefault('ranges',{}).setdefault(ri+1,[]).append(cy)
            if not open_paper and ordinal>0 and not j and len(mod['rows'])>=2:
                div=(prev+cy-max(q['h'] for q in part)/2)/2
                rows.append(['l',local['tone'],.52,x+pad+start,div,x+pad+start+capacity,div])
            prev=cy+max(q['h'] for q in part)/2
            room=capacity-line_width(part,space)
            between=space+min(9,room/max(len(part)-1,1)) if len(part)>1 else 0
            cursor=x+pad+start+(room-max(0,between-space)*(len(part)-1))/2
            if process:
                extent=sum(q['w'] for q in part)+between*(len(part)-1)
                span=max(q['h'] for q in part)/2
                if bands and any(r['node']==name and r['row']==ri+1 for r in scene['object_history']['actions']):
                    mod['rims'].append((x+pad+start-4,cy-span,x+pad+start+capacity+3,cy+span,cy))
                else:mod['rims'].append((cursor,cy-span,cursor+extent,cy+span,cy))
            if process and not bands and not j:
                from .process_art import paper_mark
                paper_mark(rows,scene['object_history'],name,ri+1,cursor,cy,extent,part,col,between)
            for q in part:
                u=q['w'];v=q['h'];cx=cursor+u/2;lt=cursor;rt=cursor+u;cursor+=u+between
                k=q['k'];s=q['v'];top=cy-v/2
                if k=='picture':
                    form=q['shape'];fg=colour(form.get('color'),col);p=palette(fg)
                    if process and 'artwork' in form:
                        contour=f'M{lt} {top}H{rt}V{top+v}H{lt}Z'
                        materials.append(dict(node=name,role=s,index=len(rows),tile=form['artwork'],
                                              box=[lt,top,u,v],path=contour))
                        continue
                    contour=local_path(path_form(form['shape']),lt,top,u,v)
                    index=len(rows)
                    rows.append(['d',contour,p['tone'],p['line'],1.1])
                    if form.get('inset'):
                        rows.append(['d',local_path(path_form(form['inset']),lt,top,u,v),fg,p['line'],.7])
                    if form.get('detail'):
                        rows.append(['d',local_path(path_form(form['detail']),lt,top,u,v),'none',p['ink'],.85])
                    if not process:materials.append(dict(node=name,role=s,index=index,tile=int(form.get('tile',0))%4,
                        box=[lt,top,u,v],path=contour))
                elif k=='flag':
                    from .process_art import flag
                    flag(rows,q,cx,cy,lt,rt,edge,body,size)
                elif k=='op':
                    if s in ('+','&'):
                        rows.append(['c',cx,cy,7.3,local['wash'],edge])
                        rows.append(['t',cx,cy+3.4,s,size,textface(col),'bold'])
                    elif s=='|':rows.append(['l',edge,.6,cx,cy-6,cx,cy+6])
                    else:
                        a,b=(lt,rt) if s in ('->','→') else (rt,lt)
                        rows.append(['a',edge,.95,a,cy,b,cy])
                    signals.append([name,ri+1,s,cx,cy])
                elif k=='mask':
                    rows.append(['d',f'M{lt} {cy-5} H{rt} V{cy+5} H{lt}Z',body,body,.65])
                    masks.append(dict(node=name,row=ri+1,box=[lt,cy-5,u,10]))
                else:
                    if k=='test':rows.append(['d',f'M{lt} {cy}L{lt+7} {top}H{rt-7}L{rt} {cy}L{rt-7} {top+v}H{lt+7}Z',local['wash'],edge,.88])
                    if k=='result':rows.append(['d',f'M{lt} {top}H{rt-6}L{rt} {cy}L{rt-6} {top+v}H{lt}Z',edge,edge,.9])
                    if k=='value':rows.append(['r',lt,top,u,v,local['wash'],edge,2])
                    if k=='substitute' and bands:
                        rows.append(['d',f'M{lt} {top+3}l4 -3H{rt}V{top+v}H{lt+4}l-4 -3Z',edge,edge,.85])
                        for dy in (5,9,13):
                            rows.append(['l','#FFFFFF',.95,lt+3,top+dy+1,lt+8,top+dy-2])
                        rows.append(['t',cx+4,cy+size*.33,s,size,'#FFFFFF',q['face']])
                        masks.append(dict(node=name,row=ri+1,box=[lt,top,u,v],replacement=s))
                        continue
                    if k=='substitute':
                        rows.append(['d',f'M{lt} {top}H{rt}V{top+v}H{lt+5}L{lt} {top+v-5}Z',local['wash'],edge,.9])
                        for dy in (5,9,13):
                            rows.append(['l',edge,.8,lt+3,top+dy+1,lt+8,top+dy-2])
                        cx+=4
                        masks.append(dict(node=name,row=ri+1,box=[lt,top,u,v],replacement=s))
                    if k=='remove':
                        rows.append(['c',lt+5,cy,5.4,local['wash'],edge])
                        rows.append(['d',f'M{lt+2} {cy-3}l6 6 M{lt+8} {cy-3}l-6 6','none',edge,1.35])
                        cx+=7
                    rows.append(['t',cx,cy+size*.33,s,size,'#FFFFFF' if k=='result' else (body if k=='label' else textface(col)),q['face']])
        anchors[name]=centres
    edges=scene.get('edges',[])
    routes=network(nodes,anchors,edges,width,height,exposed=process,bands=bands)
    if process:
        from .process_art import contacts
        contacts(raw,nodes,groups,routes,bands=bands)
    groups['Connections' if 'Connections' not in groups else 'Connections2']=routes['rows']
    focus=scene.get('focus')
    if focus not in nodes:focus=max(nodes,key=lambda k:nodes[k]['w']*nodes[k]['h'])
    detail=scene.get('detail')
    if detail not in nodes or detail==focus:detail=min((k for k in nodes if k!=focus),key=lambda k:nodes[k]['w']*nodes[k]['h'])
    return dict(height=height,focus=focus,detail=detail,retention=scene.get('retention') or 'Authored composition',
        keys=scene.get('keys') or 'Direct labels',groups=groups,states=names,members=members,
        materials=materials,masks=masks,fields=fields,links=routes['links'],signals=signals,ports=routes['ports'],
        plate=1,spots=[[m['tile'],*m['box']] for m in materials],reference_only=not bool(materials))


def network(nodes,anchors,edges,width,height,*,exposed=False,bands=False,rails=()):
    """Orthogonal routing in the free channels of an authored composition.

    Each side is a set of physical sockets on its boundary. Protected title
    notches are never sockets. Reusing a channel costs more than a bend.
    """
    used=[];occupied=[];rows=[];links=[];ports={}
    rects=[(d['x']-3,d['y']-3,d['x']+d['w']+3,d['y']+d['h']+3)for d in nodes.values()]
    def valid(pt):
        x,y=pt
        return all(not (a+.001<x<c-.001 and b+.001<y<d-.001)for a,b,c,d in rects)
    def clear(p,q):
        x,y=p;u,v=q
        if rails:
            vertical=abs(x-u)<.0001
            a,b=sorted((y,v) if vertical else (x,u))
            for axis,fixed,left,right in rails:
                if axis==vertical and abs((x if vertical else y)-fixed)<4.5 and min(b,right)>max(a,left):
                    return False
        if abs(x-u)<.0001:
            return all(not (a+.001<x<c-.001 and min(y,v)<d-.001 and max(y,v)>b+.001) for a,b,c,d in rects)
        return all(not (b+.001<y<d-.001 and min(x,u)<c-.001 and max(x,u)>a+.001)for a,b,c,d in rects)
    def sockets(ref):
        name,_,idx=ref.partition('/')
        d=nodes[name];x,y,w,h=[d[k]for k in ('x','y','w','h')]
        if '_pinset' in d:
            pins=d['_pinset']
            need(not idx or idx in pins,'Undefined port '+ref)
            out=[]
            for side,px,py in ([pins[idx]] if idx else d['_contacts']):
                stub={'L':(x-6,py),'R':(x+w+6,py),'T':(px,y-6),'B':(px,y+h+6)}[side]
                if valid(stub):out.append(((px,py),stub))
            return out
        pos=anchors[name].get(int(idx) if idx.isdigit() else -1)
        yy=[pos] if pos else [y+h*.5,y+h*.27,y+h*.73]
        if bands and pos and idx.isdigit() and len(anchors[name])>1:
            # Anchor in the centre of a multi-line record, not just its first fragment.
            spans=d.get('ranges',{}).get(int(idx),[])
            if spans:yy=[(min(spans)+max(spans))/2]
        if exposed and not bands and pos is None:
            yy=sorted(set(anchors[name].values()),key=lambda z:abs(z-y-h*.5))[:5]
        out=[]
        for z in yy:
            out.extend([((x,z),(x-6,z)),((x+w,z),(x+w+6,z))])
        if bands and pos and idx.isdigit() and int(idx) in d.get('fanout',{}):
            z=x+d['fanout'][int(idx)]
            if valid((z,y+h+6)):return [((z,y+h),(z,y+h+6))]
        if pos is None:
            for r in (.5,.25,.75):
                out.append(((x+w*r,y+h),(x+w*r,y+h+6)))
            top=[.5,.23,.77] if not d['title'] else [7/w,1-7/w]
            if bands and d['title']:
                top+=[r for r in (.5,.75,.32) if r*w>d['title_end']+6]
            for r in top:
                out.append(((x+w*r,y),(x+w*r,y-6)))
        return [(p,q)for p,q in out if valid(q)]
    def crossing(p,q):
        cost=0
        for u,v in used:
            axis=int(p[0]==q[0]);other=1-axis
            if u[other]==v[other]:
                if (abs(u[other]-p[other])<2.5 and
                    max(min(u[axis],v[axis]),min(p[axis],q[axis]))<min(max(u[axis],v[axis]),max(p[axis],q[axis]))):
                    cost+=1200 if bands else 260
            elif (min(p[axis],q[axis])<=u[axis]<=max(p[axis],q[axis]) and
                  min(u[other],v[other])<=p[other]<=max(u[other],v[other])):cost+=105 if bands else 26
        return cost
    def near(p):
        return 480 if any(math.dist(p,u)<4.5 for u in occupied) else 0
    def sided_cost(ref,p):
        # A dedicated row lead must never masquerade as a group junction.
        if not bands:return 0
        name=ref.split('/')[0]
        d=nodes[name]
        if '/' in ref and d.get('divider') and p[0]==d['x']:return 180
        if p[0] not in (d['x'],d['x']+d['w']):return 0
        for e in links:
            for key in ('source','target'):
                old=e[key+'_object']
                if (old.split('/')[0]==name and ('/' in ref)!=('/' in old)
                        and ports[e[key]][0]==p[0]):return 180
        return 0
    def route(fr,to):
        start=sockets(fr);end=sockets(to)
        need(start and end,'Missing visible boundary for '+fr+' or '+to)
        axes=[]
        for i,total in enumerate((width,height)):
            coords={2.,total-2,*[q[i]for _,q in start+end]}
            for vertical,fixed,_,_ in rails:
                if vertical==(i==0):coords.update([fixed-8.,fixed+8.])
            for rect in rects:
                for delta in (3.,6.5):
                    coords.update([rect[i]-delta,rect[i+2]+delta])
            axes.append(sorted(c for c in coords if 1<=c<=total-1))
        xs,ys=axes;xp={a:i for i,a in enumerate(xs)};yp={a:i for i,a in enumerate(ys)}
        queue=[];dists={};targets={q:p for p,q in end}
        for i,(p,q) in enumerate(start):
            heapq.heappush(queue,(near(p)+sided_cost(fr,p)+i*.05+(crossing(p,q) if bands else 0),q,1 if q[1]!=p[1]else 0,[p,q]))
        result=None;best=math.inf
        while queue:
            cost,p,axis,path=heapq.heappop(queue)
            if cost>=best:break
            if cost>=dists.get((p,axis),math.inf):continue
            dists[p,axis]=cost
            if p in targets:
                last=targets[p]
                if bands and axis==int(last[1]!=p[1]) and math.dist(path[-2],last)<math.dist(path[-2],p):continue
                total=cost+near(last)+sided_cost(to,last)+12*(axis!=int(last[1]!=p[1]))+(crossing(p,last) if bands else 0)
                if total<best:result=path+[last];best=total
            x,y=p
            for direction in (1,-1):
                for i in (0,1):
                    k=(xp[x] if not i else yp[y])+direction
                    if k<0 or k>=len(axes[i]):continue
                    q=(xs[k],y)if not i else(x,ys[k])
                    if not clear(p,q) or not valid(q):continue
                    new=cost+math.dist(p,q)+(14 if i!=axis else 0)+crossing(p,q)
                    if new>=dists.get((q,i),math.inf) or new>=best:continue
                    if axis==i:
                        if math.dist(path[-2],q)<=math.dist(path[-2],p):continue
                        nextpath=path[:-1]+[q]
                    else:nextpath=path+[q]
                    heapq.heappush(queue,(new,q,i,nextpath))
        need(result,'Unroutable path '+fr+' to '+to)
        return result
    for e in edges:
        if isinstance(e,dict):e=[e.get('from',e.get('source')),e.get('to',e.get('target')),e.get('color'),e.get('kind')]
        if isinstance(e,str):e=[a.strip()for a in e.replace('→','->').split('->')]
        fr,to=e[:2];a,b=fr.split('/')[0],to.split('/')[0]
        need(a in nodes and b in nodes,'Unknown edge endpoint '+str(e)[:100])
        path=route(fr,to)
        prior=[]
        for p in path:
            if len(prior)>1 and any(prior[-2][i]==prior[-1][i]==p[i] for i in (0,1)):
                prior.pop()
            prior.append(p)
        path=prior
        c=colour(e[2] if len(e)>2 else None,nodes[a]['col'])
        c=palette(c)['line']
        leader=len(e)>3 and e[3]=='reference'
        rows.append(['l' if leader else 'a',c,.65 if leader else 1.17,*[v for pt in path for v in pt]])
        used.extend(zip(path,path[1:]));occupied.extend([path[0],path[-1]])
        k='e'+str(len(links));ports[k+'s']=list(path[0]);ports[k+'t']=list(path[-1])
        links.append(dict(source=k+'s',target=k+'t',source_object=fr,target_object=to,row=len(rows)-1))
        if leader:links[-1]['kind']='reference'
    need(rows,'Connect the physical modules')
    for edge in links:
        if edge.get('kind')=='reference':
            x,y=ports[edge['target']]
            rows.append(['c',x,y,2,'#FFFFFF',rows[edge['row']][1]])
        x,y=ports[edge['source']]
        rows.append(['c',x,y,1.52,rows[edge['row']][1],'none'])
    return dict(rows=rows,ports=ports,links=links)


def pdf_path(d,H):
    """Convert the final vector silhouette into a PDF clipping path, including Beziers."""
    from .concept_batch import svg
    import fitz
    with fitz.open(stream=svg(1400,800,'<path d="'+d+'"/>').encode(),filetype='svg') as doc:
        strokes=doc[0].get_drawings()
    buf=[]
    def pt(p):return '%.4f %.4f'%(p.x,H-p.y)
    for s in strokes:
        prev=None
        for item in s['items']:
            op=item[0]
            if op=='re':
                r=item[1];buf.append('%.4f %.4f %.4f %.4f re'%(r.x0,H-r.y1,r.width,r.height))
                prev=None;continue
            if op=='qu':
                q=item[1];buf.append(pt(q.ul)+' m '+pt(q.ur)+' l '+pt(q.lr)+' l '+pt(q.ll)+' l h')
                prev=None;continue
            need(op in ('l','c'),'Invalid contour segment')
            if prev!=item[1]:buf.append(pt(item[1])+' m')
            buf.append(' '.join(pt(p) for p in item[2:])+' '+op)
            prev=item[-1]
    need(buf,'Empty material contour')
    return ' '.join(buf)


def material_print(files,sheet):
    """One removable multiply layer, vector-clipped in both PDF and editable SVG.

    No pixels are invented or edited here. Scientific marks remain native.
    """
    import fitz
    from .production import sha
    drawing=files['drawing.json'];materials=drawing['materials']
    if not materials:
        files['placement.json']=dict(source=sha(sheet),slots=[],role='art study only',evidence=False)
        return files
    blob=sheet.read_bytes()
    illustrated='object_history' in drawing
    alpha=1 if illustrated else .64
    defs=[];uses=[]
    with fitz.open(stream=files['figure.pdf'],filetype='pdf') as pdf:
        page=pdf[0];H=page.rect.height
        refs=pdf.xref_get_key(page.xref,'Resources')
        ext='<< /PFtex << /Type /ExtGState /ca 0.64 /BM /Multiply >> >>'
        if refs[0]=='xref':pdf.xref_set_key(int(refs[1].split()[0]),'ExtGState/PFtex',f'<< /Type /ExtGState /ca {alpha} /BM /Multiply >>')
        else:pdf.xref_set_key(page.xref,'Resources/ExtGState',ext.replace('0.64',str(alpha)))
        image=0
        for i,m in enumerate(materials):
            x,y,w,h=m['box'];t=m['tile'];path=m['path']
            # Register the quarter sheet to the local silhouette. Bleed slightly inside it.
            W=w*2.2;T=h*2.2
            left=x-w*.05-W/2*(t%2);top=y-h*.05-T/2*(t//2)
            if 'registration' in m:left,top,W,T=m['registration']
            rect=fitz.Rect(left,top,left+W,top+T)
            image=page.insert_image(rect,keep_proportion=False,overlay=True,**({'xref':image} if image else {'stream':blob}))
            stream=page.get_contents()[-1]
            enc=pdf.xref_stream(stream)
            pdf.update_stream(stream,('q '+pdf_path(path,H)+' W n /PFtex gs\n').encode()+enc+b'\nQ\n')
            key='paperMaterial'+str(i)
            defs.append(f'<clipPath id="{key}"><path d="{path}"/></clipPath>')
            uses.append(f'<g clip-path="url(#{key})"><use xlink:href="#paperSurface" transform="translate({left} {top}) scale({W} {T})"/></g>')
        files['figure.pdf']=pdf.tobytes(deflate=True)
        files['native.png']=files['figure.png']
        files['native.svg']=files['figure.svg']
    with fitz.open(stream=files['figure.pdf'],filetype='pdf')as published:
        files['figure.png']=published[0].get_pixmap(dpi=180).tobytes('png')
        files['grey.png']=published[0].get_pixmap(dpi=120,colorspace=fitz.csGRAY).tobytes('png')
    payload=base64.b64encode(blob).decode()
    layer=('<g xmlns:xlink="http://www.w3.org/1999/xlink" id="printed-material" style="mix-blend-mode:multiply" opacity="'+str(alpha)+'">'+
           '<defs><image id="paperSurface" width="1" height="1" preserveAspectRatio="none" xlink:href="data:image/png;base64,'+
           payload+'"/>'+''.join(defs)+'</defs>'+''.join(uses)+'</g>')
    for name in ('figure.svg','editable.svg'):
        files[name]=files[name].replace('</svg>',layer+'</svg>')
    files['placement.json']=dict(source=sha(sheet),role='commissioned subject' if illustrated else 'clipped pigment',evidence=False,
        slots=drawing['spots'],hosts=[m['node'] for m in materials])


def issue_text(exc):
    return str(exc)[:280] or type(exc).__name__


def typeset(base,chain,info,caller,chosen,sample,alternate):
    from .design_run import paint,parse,store
    from .concept_art import place
    records=read(base/'explore/ideas.json')
    sheet=artwork(base)
    compact=lambda d:json.dumps(d,ensure_ascii=False,separators=(',',':'))
    source=witness(info,records['facts'],limit=8100)
    fields={k:chosen[k]for k in ('explanation','change','art','medium','traces','connections')if k in chosen}
    context='\nMeasure in points: '+str(info['layout']['width_pt'])+'\nDecision: '+compact(fields)+'\nEvidence: '+source
    prompt=LANGUAGE+context+'\nFirst image: the selected study. '+('Second: material samples.' if sheet else 'Native ink only.')
    images=[sample]+([sheet] if sheet else [])
    first=None;issue=None
    for i in (1,2):
        sid,raw=caller(base,'canvas'+str(i),prompt,images)
        try:
            scene=parse(raw)
            if i==2 and first and scene.get('retain') is True and 'nodes' not in scene:scene=first
            manifest=compose(scene,info)
            files=paint(manifest,info,alternate)
            if sheet:place(files,sheet,manifest.get('spots'))
        except (ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError)as err:
            issue=issue_text(err)
            store(base/f'return-{i}.json',dict(issue=issue,worker=sid))
            if i==2:
                if not first:raise
                # Keep the actual inspected proof, never pass off a broken edit as the author's drawing.
                scene=first;files=prior;sid=first_id
                break
        else:
            if i==2:break
            first=scene;prior=files;first_id=sid
        if first:
            f=base/'attempt-1.png';f.write_bytes(files['figure.png']);images=[f]
            prompt=("You are the scientific illustration editor. Inspect the actual print, recheck each case and all recipients against the paper. Improve the ORIGINAL using this same language. Fix scientific errors first. For a hidden operand use ~key by itself in the changed state. Keep separate identities for distinct cases. Check alternate routes, readability, joins, margins, order and styles. Do not print a caption. Return the complete revised JSON, or just {\"retain\":true} if ready.\n"+LANGUAGE+context+'\nExisting source: '+compact(first))
        else:
            images=[]
            prompt=LANGUAGE+context+'\nReturn a complete corrected composition. Repair: '+issue+'\nOriginal: '+raw[:12000]
    chain.seal('canvas',dict(files,**{'scene.json':scene,'maker.json':dict(worker=sid,attempt=2,
               retained_first=bool(first and sid==first_id))}))
