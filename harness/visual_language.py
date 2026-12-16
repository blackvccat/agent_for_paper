"""Free scientific illustration in final print coordinates.

The author supplies local components, their actual positions, visual language,
and evidence. The renderer knows no paper topics, themes or page arrangements.
"""
from __future__ import annotations
from copy import deepcopy
import json
import math
import re
from .atelier import GRAMMAR, ink, label, num
from .review_contracts import need

DIRECTION="""Use the strongest study as the composition, combine its useful parts with the best explanation of each missing step from other studies. A thumbnail can explain just one hard distinction but a main figure must show the full mechanism. Design the whole trace before enlarging a detail. The trace entries give fact number, owner, evidence-based rule, visible effect, and consumer. Reconstruct each branch, invalid case, bypass and final consumer with its actual object. Do not silently turn the assignment into a detail view. Visualize each distinct condition where it acts. An illustration should have enough working parts for the reader to follow the changes in the real subject. A literal printed list on a decorative object is still a list. Use independent part keys for different entities. Deepen craft by drawing working mechanisms with internal contours or a spatially honest shared scale rather than labels repeated on two copies. Art direct a NEW finished illustration using its strongest spatial relationship and silhouette. You have a free drawing surface. Do not transcribe the manuscript into labeled boxes.
First identify what a reader must compare and what must remain invariant. Put the competing cases in the same visual coordinates. Express the decisive action INSIDE the same subject (geometry, material, extent, contact or exposed interior); retain the identifying parts. Let the structure of the science generate the visual style, scale contrast and shape vocabulary. Make the transformation large enough to study. Use a purpose-built cutaway, contour, aligned detail, repeated object or another invention only if it helps explain this paper. Design confident hand-shaped contours with internal detail. Treat frames as functional boundaries. Establish a coherent family of inks derived from the subject and print style; use area and contrast to direct the eye. Pair colour with shape. Keep enough colour to separate relationships. Avoid fake paper texture, unrelated illustrative props, decorative dot codes, dashboard cards or a header plus lists.
Work backwards from each real output. Draw where all operands actually originate and meet, including exceptional routes. Tie the operation to one concrete worked example and make consequences for later reasoning visible. Use direct labels, short terms, no prose or microcopy. Place arrows against actual marks with clear entry, direction and endpoint. Preserve real quantities and ownership. Do not invent data or a counterfactual result. Any real observations require the supplied source.
"""

SYNTAX="""scene = {height,ink,pieces,nodes,edges,focus,detail}. Optional palette maps your own role names to hex inks. In any colour slot use "$role" for its exact ink, "$role/18" for 18% ink coverage on uncoated white (a solid, not alpha). Use a family of related contours, open accents and lighter surfaces to distinguish roles. Width is fixed. Height chosen for the evidence. nodes maps unique short Latin identifiers to arrays of marks on ONE shared canvas, in painting order. Group by visible scientific object or action, not decorative headers. The local compiler underlines an original changed text span and inlays its replacement and separates orthogonal route crossings unless a junction is drawn. You must still show the mechanism with native shapes. Each of 2–24 groups needs meaningful visible internal art after lettering and optional images are removed. focus and detail name two different groups. edges are [fromGroup,toGroup,[x,y,...,x,y],optionalHex] arrows between touching ports in absolute coordinates, include your bends. Inline arrows can instead be 'a'. No automatic panel layout. Keep labels away from strokes and arrowheads. Minimum clearance 3pt. All colors hex.
"""+GRAMMAR+"""
Additional marks for visual reasoning:
* pieces defines local drawings keyed by identity. Each is a map from a meaningful part name to an array of ordinary primitives, starting in local coordinates. ["show","id",x,y] draws the same whole object at x,y. ["keep","id",x,y] deliberately carries it intact. ["drop","id",x,y] shows the last occurrence then removes it, draw the physical separation or termination yourself. ["replace","id",x,y,"part",arrayOfNewLocalPrimitives] redraws the SAME object at x,y with ONLY that part substituted. Thereafter show uses its new state. Use these identity operations for repeat appearances, changed fields and variants. Show the original before replacement. Use ["select","id",x,y,["partA","partB"]] to display and retain only named parts at their original local positions. Use ["veil","id",x,y,"part",ink] to physically seal one exact text-only part, erasing its characters while preserving the rest. For multiple separate fields, put only those affected words in the targeted part, each with its own coordinates. Prefer veil for withholding where no exact substitute must be shown. Never hide the owner identifier or evidence needed downstream. Use replace when a named substitute is required. Keep exact observed data out of visual metaphors. All offsets apply to geometry and lettering. Use absolute SVG commands M L H V Q C Z for local paths. Unrepeated art can be drawn directly.
* ["borrow","A2",x,y,scale] reuses a native sketch contour from the supplied list. x,y are the new top-left of its bounds. Recompose or develop it with your other marks.
* For numeric position only, ["scale","id",min,max,x1,y1,x2,y2] defines an invisible shared linear coordinate. ["at","id",value,localMarks] places a set of primitives on it. ["span","id",valueA,valueB,ink,width] draws the exact interval. Draw needed axes, units, limits and labels.
"""

COMMISSION="""Use commissioned artwork only when it gives the working object a useful recognizable surface. ["image",tile,x,y,side] is an optional square at its actual site of use. Each tile 0..3 is a removable, non-evidentiary illustration. Reserve an ink-free area inside or adjacent to the working contour for its footprint, retain all facts and identities in native marks. Don't duplicate a picture with an adjacent icon. Return spots as four short generic English subject descriptions of complementary parts or views in one medium, with NO private content, text, data, measurements or topology. Medium describes the palette and technique in English. Use spots=[] if imagery is merely decorative or unsafe."""

def packed(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':'))

def transform_path(path,dx,dy,scale=1):
    """Translate and scale SVG point coordinates, including repeated segments."""
    tokens=re.findall(r'[a-zA-Z]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?',path)
    out=[];cmd=None;col=0
    for token in tokens:
        if token.isalpha():
            need(token.upper() in 'MLHVQCTSZ','Use ordinary line or Bézier segments in a local contour')
            cmd=token;out.append(cmd);col=0
            continue
        need(cmd and cmd.upper()!='Z','Path must start with a move')
        offset=0
        if cmd.isupper() or (cmd=='m' and len(out)<=2):
            offset=(dy if cmd.upper()=='V' or (cmd.upper()!='H' and col%2) else dx)
        out.append(str(round(num(float(token))*scale+offset,5)))
        col+=1
    return ' '.join(out)

def catalog(studies):
    """Supply exact authored contours, without copying a prior figure or its labels."""
    import fitz
    from .atelier import shape
    result={}
    for letter,marks in zip('ABC',studies):
        for i,m in enumerate(marks,1):
            if m[0]!='d' or len(m)<5:continue
            try:
                path=transform_path(m[1],0,0)
                raw='<svg xmlns="http://www.w3.org/2000/svg" width="300" height="160">'+shape(m,[])+'</svg>'
                with fitz.open(stream=raw.encode(),filetype='svg') as doc:
                    bb=doc[0].get_bboxlog()[0][1]
                x,y,r,b=bb
                if r-x>=4 and b-y>=4:
                    result[letter+str(i)]=dict(mark=m,box=[round(t,3) for t in bb])
            except (IndexError,ValueError,RuntimeError):
                continue
    return result

def grammar(info,bank,commission):
    w=info['layout']['width_pt']
    pt=max(9,min(11,info['style'].get('body_pt',10)*.86))
    contours={k:v['box'] for k,v in bank.items()}
    return (SYNTAX+f'\nPage width {w:g} pt. Keep all ink inside. Type {math.ceil(pt)}–13pt. Sketch contours ID:[x0,y0,x1,y1] in original studies: '+packed(contours)+
            ('\n'+COMMISSION if commission else '\nNo image commission. Set spots=[] and use native marks throughout.'))

def direct(info,study,crit,commission):
    from .process_art import language
    intro="""Select after examining the three drawings and their unlettered forms. Return ONE JSON object: chosen and alternative (different A B C), costs (keys A B C with three distinct reasons), reason, retain, change, art, explanation, medium (short strings), spots, scene. In explanation give an exact worked trace with conditions and exceptions. In art state how the specific object and reading order determined visual treatment. Apply both in the actual scene."""
    return '\n'.join([language(info),intro,DIRECTION,grammar(info,catalog(study['studies']),commission),
        'Paper, hypotheses and sketch critique:',storyboard(study,crit),
        'Evidence:',source_spread(info,study['facts']),language(info)])

def move(mark,dx,dy,s=1):
    row=list(mark)
    k=row[0]
    if k=='d':
        if dx or dy or s!=1:row[1]=transform_path(row[1],dx,dy,s)
        return row
    if k in ('a','l'):
        for j in range(3,len(row)):
            row[j]=num(row[j])*s+(dx if j%2 else dy)
    elif k in ('t','c','r'):
        row[1]=num(row[1])*s+dx;row[2]=num(row[2])*s+dy
        if k in ('c','r'):row[3]=num(row[3])*s
        if k=='r':row[4]=num(row[4])*s
    else:raise ValueError('Unknown mark '+str(k))
    return row

def primitives(v):
    need(isinstance(v,list) and v,'Give an array of native marks')
    return [v] if isinstance(v[0],str) else v

def project(axis,v):
    a,b,x,y,u,z=axis
    need(type(v) in (int,float) and math.isfinite(v) and min(a,b)<=v<=max(a,b),'Value outside defined coordinate')
    t=(v-a)/(b-a)
    return x+(u-x)*t,y+(z-y)*t

def swatch(value,roles):
    """Keep the illustrator's ink at full strength. Tints are opaque on white."""
    if not isinstance(value,str) or not value.startswith('$'):return value
    name,sep,tint=value[1:].partition('/')
    pct=float(tint) if sep else 100.
    need(0<=pct<=100 and name in roles,'Undefined ink '+name)
    colour=ink(roles[name])
    need(colour!='none','A named ink must have a real colour')
    return '#'+''.join('%02X'%round(255+(v-255)*pct/100) for v in bytes.fromhex(colour[1:]))

def resolve_colours(mark,roles):
    for i in {'d':(2,3),'t':(5,),'l':(1,),'a':(1,),'c':(4,5),'r':(5,6)}[mark[0]]:
        mark[i]=swatch(mark[i],roles)
    return mark

def compile_art(scene,info,bank,illustrated=False,*,edition=2,local=False):
    """Expand the authored picture. No topic tests, redraw loops or latent row layout."""
    if edition>=7 and 'flow' in scene:
        from .spatial import arrange,assemble
        return assemble(arrange(scene,info,bank,illustrated,edition),scene.get('take',0))
    h=num(scene['height']);w=info['layout']['width_pt']
    roles=scene.get('palette',{})
    data=scene['nodes'];foreground=ink(swatch(scene.get('ink','#202020'),roles))
    studies={}
    if edition>=8 and ('hand' in scene or 'details' in scene or '_depth' in bank):
        from .detail_art import expand
        data,studies=expand(scene,bank)
    state=deepcopy(scene.get('pieces',{}));start=deepcopy(state)
    groups={};ports={};links=[];signals=[];masks=[];materials=[];members=[]
    lifts=[];tracks={};views=[]
    actions=[];coordinates={};observed=[];borrowed=[]
    for name,rows in data.items():
        if isinstance(rows,dict):rows=rows['marks']
        out=groups[name]=[];members.append([name,name,0])
        def append(items,x=0,y=0,s=1):
            for raw in primitives(items):
                if edition>=5 and raw[0]=='lift':
                    from .art_direction import lift
                    _,ref,u,v,width=raw
                    marks=lift(bank['_motifs'][ref],x+s*u,y+s*v,s*width)
                    lifts.append(dict(node=name,ref=ref,marks=len(marks)))
                    append(marks)
                    continue
                row=resolve_colours(move(raw,x,y,s),roles)
                if s!=1 and row[0]=='r':row[7]*=s
                if row[0]=='t':row[3]=str(row[3])
                if row[0]=='a':signals.append([name,len(out),row[3:]])
                out.append(row)
        if edition>=5:
            from .visual_studies import expand,focus
            rows=expand(rows,tracks,state,views,name)
        for row in rows:
            op,*args=row
            if edition>=5 and op=='echo':
                x,y,scale,fields=focus(row,state)
                for _,marks in fields:append(marks,x,y,scale)
                views.append([name,*row])
                need(len(out)<=520,'Oversized object')
                continue
            if op in ('show','keep','drop','replace','select','veil'):
                key,x,y=args[:3]
                need(key in state and state[key] is not None,'Object unavailable: '+str(key))
                before=state[key];after=deepcopy(before)
                if op=='replace':
                    part,new=args[3:5]
                    need(part in before,'Missing original part '+str(part))
                    after[part]=primitives(new)
                    need(after[part]!=before[part],'Replacement must change the named part')
                    masks.append(dict(node=name,part=part,source=key))
                if op=='select':
                    wanted=args[3]
                    need(isinstance(wanted,list) and wanted and set(wanted)<=before.keys(),'Select existing named parts')
                    after={k:v for k,v in before.items() if k in wanted}
                if op=='veil':
                    part,colour=args[3:5]
                    need(part in before,'Name the exact field to be withheld')
                    hidden=[]
                    for raw in primitives(before[part]):
                        need(raw[0]=='t','Isolate the affected text from unchanged artwork')
                        _,xx,yy,t,pt,c,*face=raw
                        pp=max(pt,max(9,min(11,info['style'].get('body_pt',10)*.86)))
                        a,b,u,z=label(str(t),info['style'],pp,xx,yy,face[0] if face else 'normal',0,swatch(c,roles),False)[2]['box']
                        a-=1.3;u+=1.3;b-=1.2;z+=1.2
                        # A signed corner identifies a sealed slot. No hidden text layer.
                        cut=min((u-a)*.22,(z-b)*.35)
                        hidden.append(['d',f'M{a} {b}H{u-cut}L{u} {b+cut}V{z}H{a}Z',colour,'none',0])
                        hidden.append(['d',f'M{u-cut-1} {b+1}v{cut}h{cut}','none','#FFFFFF',.85])
                    after[part]=hidden
                    masks.append(dict(node=name,part=part,source=key))
                if op=='drop':after=None
                first=len(out)
                for marks in (before if after is None else after).values():append(marks,x,y)
                actions.append(dict(source=key,target=key,op=op,original=before,result=after,node=name,
                                    position=[x,y],marks=[first,len(out)]))
                state[key]=after
            elif op=='lift' and edition>=3:
                from .art_direction import lift
                ref,x,y,width=args
                marks=lift(bank['_motifs'][ref],x,y,width)
                lifts.append(dict(node=name,ref=ref,marks=len(marks)))
                append(marks)
            elif op=='borrow':
                ref,x,y,s=args;cut=bank[ref];x0,y0,_,_=cut['box']
                need(.1<=num(s)<=15,'Use a positive study scale')
                out.append(move(cut['mark'],x-x0*s,y-y0*s,s))
                borrowed.append(dict(study=ref,node=name,mark=len(out)-1))
            elif op=='scale':
                key,a,b,x,y,r,t=args
                need(key not in coordinates and type(a) in (int,float) and type(b) in (int,float)
                     and math.isfinite(a) and math.isfinite(b) and a!=b and (x,y)!=(r,t),'Invalid domain or repeated scale')
                coordinates[key]=[a,b,num(x),num(y),num(r),num(t)]
            elif op in ('span','at'):
                key=args[0];point=project(coordinates[key],args[1])
                if op=='span':
                    q=project(coordinates[key],args[2])
                    append(['l',args[3],args[4],*point,*q])
                else:append(args[2],*point)
                observed.append([name,*row])
            elif op=='image':
                if not illustrated:continue
                if edition>=3 and '_samples' in bank:
                    from .art_direction import fit_subject
                    tile,x,y,wide,*more=args
                    tall=more[0] if more else wide
                    need(type(tile)==int and tile in range(4) and 10<=min(wide,tall) and
                         0<=x<=w-wide and 0<=y<=h-tall,'Outside art area')
                    if bank['_samples'][tile] is None:continue
                    box,mat=fit_subject(tile,[x,y,wide,tall],bank['_samples'])
                    u,v,r,t=box
                    materials.append(dict(node=name,role='artwork'+str(tile),index=len(out),tile=tile,
                                          box=box,registration=mat,path=f'M{u} {v}H{u+r}V{v+t}H{u}Z'))
                    continue
                tile,x,y,size=args
                need(type(tile)==int and tile in range(4) and 12<=num(size)<=min(w,h) and
                     0<=x<=w-size and 0<=y<=h-size,'Outside illustration bounds')
                materials.append(dict(node=name,role='artwork'+str(tile),index=len(out),tile=tile,
                    box=[x,y,size,size],path=f'M{x} {y}H{x+size}V{y+size}H{x}Z'))
            else:append(row)
            need(len(out)<=520,'Oversized object')
        need(out,'An object needs native content: '+name)
    wires=[]
    for i,e in enumerate(scene.get('edges',[])):
        a,b,pts=e[:3];colour=e[3] if len(e)>3 else foreground
        need(a in data and b in data and isinstance(pts,list),'Give endpoints and actual point coordinates')
        if pts and isinstance(pts[0],list):pts=[z for p in pts for z in p]
        need(len(pts)>=4 and len(pts)%2==0,'Incomplete route')
        k='e'+str(i)
        ports[k+'s']=pts[:2];ports[k+'t']=pts[-2:]
        links.append(dict(source=k+'s',target=k+'t',source_object=a,target_object=b,row=i))
        wires.append(['a',swatch(colour,roles),1.05,*pts])
    states=list(groups)
    if wires:
        need('Connections' not in groups,'Reserved group name')
        groups['Connections']=wires
    shifts=[] if local else optical_fit(groups,info,h)
    if edition>=4 and not local:
        from .art_direction import running_head,align_fields
        shifts.extend(running_head(groups,info,h))
        shifts.extend(align_fields(groups,info,h))
    if edition>=6 and not local:
        from .visual_studies import clear_leaders
        shifts.extend(clear_leaders(groups,actions,materials,info,h))
    detail=finish(groups,actions,links,signals,materials,borrowed,info,foreground,dict(scene,separate=False) if local else scene) if edition>=2 else {}
    if studies:detail["studies"]=studies
    return dict(height=h,focus=scene['focus'],detail=scene['detail'],groups=groups,states=states,
        fields=[dict(node=k) for k in states],links=links,signals=signals,ports=ports,members=members,
        materials=materials,masks=masks,spots=[[m['tile'],*m['box']] for m in materials],
        keys=scene.get('keys','Local graphic relationships'),retention=scene.get('retention','Authored study'),
        reference_only=not bool(materials),plate=1,free_surface=True,
        design=dict(**(dict(views=views) if edition>=5 else {}),contours=borrowed,coordinates=coordinates,observations=observed,lettering=shifts,**detail),
        **(dict(lifted=lifts,direction=dict(motifs_used=len(lifts),motifs_available=len(bank.get('_motifs',{})),
                   studied=bool(bank.get('_samples')),painted_parts=len(materials))) if edition>=3 else {}),
        object_history=dict(original=start,actions=actions,live={k:v for k,v in state.items() if v is not None}))

def optical_fit(groups,info,h):
    """Make small optical corrections only. Never move an operand, line or measured point."""
    from .atelier import overlap
    width=info['layout']['width_pt'];style=info['style']
    minimum=max(9,min(11,(style.get('body_pt') or 10)*.86))
    occupied=[];lines=[];shifts=[]
    for rows in groups.values():
        for m in rows:
            if m[0] in ('a','l'):
                pts=list(zip(m[3::2],m[4::2]))
                lines.extend(zip(pts,pts[1:]))
    def clear(box):
        x,y,u,v=box
        if x<.3 or y<.3 or u>width-.3 or v>h-.3:return False
        if any(min(overlap(b,box))>-.8 for b in occupied):return False
        for a,b in lines:
            if max(a[0],b[0])<x-1 or min(a[0],b[0])>u+1 or max(a[1],b[1])<y-1 or min(a[1],b[1])>v+1:continue
            n=max(1,int(math.dist(a,b)))
            if any(x-.75<=a[0]+(b[0]-a[0])*j/n<=u+.75 and y-.75<=a[1]+(b[1]-a[1])*j/n<=v+.75 for j in range(n+1)):return False
        return True
    for group,rows in groups.items():
        for i,m in enumerate(rows):
            if m[0]!='t':continue
            _,x,y,t,pt,c,*face=m
            target=max(minimum,pt)
            box=label(str(t),style,target,x,y,face[0] if face else 'normal',i,c,False)[2]['box']
            offsets=[(0,0)]+[(u*d,v*d) for d in (1,2,3,4,5,6) for u,v in ((1,0),(-1,0),(0,1),(0,-1))]
            for dx,dy in offsets:
                test=[z+(dy if j%2 else dx) for j,z in enumerate(box)]
                if clear(test):
                    if dx or dy or target!=pt:shifts.append([group,i,dx,dy,pt,target])
                    m[1]=x+dx;m[2]=y+dy;m[4]=target;box=test
                    break
            occupied.append(box)
    return shifts

def revise(scene,edits):
    """An editor may return only changed local art or wires, not another full page."""
    need(isinstance(edits,dict) and edits and set(edits)<=set('height ink palette pieces nodes details hand edges focus detail keys retention emphasize separate flow take'.split()),'Invalid correction fields')
    result=deepcopy(scene)
    for k,v in edits.items():
        if k in ('pieces','nodes','palette','details'):
            for name,item in v.items():
                if item is None:result[k].pop(name)
                else:result.setdefault(k,{})[name]=item
        elif k=='hand':
            for kind,roles in v.items():
                result.setdefault('hand',{}).setdefault(kind,{}).update(roles)
        else:result[k]=v
    if ('hand' in scene or 'details' in scene) and 'take' not in edits:result.pop('take',None)
    return result

def rough(scene,info,bank,edition=2,*,sheet=None):
    """Give the editor the actual geometry even when typesetting rejected the proof."""
    from .atelier import draw
    from .communication import png
    from .divergence import raster,vector
    painted=bool(edition>=6 and sheet)
    drawing=compile_art(scene,info,bank,painted,edition=edition)
    raw,live,_=draw(info['layout']['width_pt'],drawing['height'],drawing['groups'],info['style'],sketch=True)
    if painted and drawing['materials']:
        import fitz
        from .concept_art import place
        with fitz.open(stream=raw.encode(),filetype='svg') as doc:
            draft={'figure.svg':raw,'editable.svg':live,'figure.pdf':doc.convert_to_pdf(),
                   'figure.png':doc[0].get_pixmap(dpi=180).tobytes('png'),'drawing.json':drawing}
        place(draft,sheet,drawing['spots'])
        with fitz.open(stream=draft['figure.pdf'],filetype='pdf') as doc:
            z=965/max(doc[0].rect.width,doc[0].rect.height)
            return doc[0].get_pixmap(matrix=fitz.Matrix(z,z)).tobytes('png')
    return png(raster(vector(raw),880))

def source_spread(info,facts,limit=8500):
    """Keep manuscript order and overlapping context, without paying twice for repeated passages."""
    from .method_reading import clean
    anchors={}
    for f in facts:
        page=str(f['page'])
        body=clean(info['text'][page])
        quote=clean(f['quote'])
        match=re.search(r'\s*'.join(map(re.escape,quote.split())),body,re.I)
        if match:
            anchors.setdefault(page,[]).append((match.start(),match.end()))
    if not anchors:return packed(info['text'])[:limit]
    def window(padding):
        excerpt=[]
        for page in info['text']:
            if page not in anchors:continue
            body=clean(info['text'][page]);spans=[]
            for start,end in sorted(anchors[page]):
                a=max(0,start-padding);b=min(len(body),end+padding)
                if spans and a<=spans[-1][1]:spans[-1][1]=max(spans[-1][1],b)
                else:spans.append([a,b])
            excerpt.append('p.'+page+' '+' … '.join(body[a:b] for a,b in spans))
        return '\n'.join(excerpt)
    low,high=0,limit
    while low+1<high:
        middle=(low+high)//2
        if len(window(middle))<=limit:low=middle
        else:high=middle
    return window(low)[:limit]

def storyboard(study,crit):
    """Reuse the same first reading for choice and editorial correction."""
    items=[]
    for n,f in enumerate(study['facts'],1):
        items.append([n,f.get('owner',''),f['rule'],f.get('effect',''),f.get('next','')])
    return packed(dict(trace=items,studies=dict(zip('ABC',study['ideas'][:3])),observations=crit))

def change_ink(groups,history,info,style):
    """Highlight only changed fragments of corresponding text, respecting common identity.
    No guesses about the meaning of an operation or the content of a substitute.
    """
    from .print_design import label_width
    from .atelier import overlap
    prior={};detail=[];under={}
    def fields(entry,part):
        roles=entry['result']
        if not roles or part not in roles:return []
        i=entry['marks'][0]
        for k,marks in roles.items():
            end=i+len(primitives(marks))
            if k==part:return [r for r in groups[entry['node']][i:end] if r[0]=='t']
            i=end
    def tokens(text):return list(re.finditer(r'\w+|[^\s\w]',text))
    def bounds(row):
        _,x,y,t,size,c,*font=row
        return label(t,info['style'],size,x,y,font[0] if font else 'normal',0,c,False)[2]['box']
    texts=[(m,bounds(m)) for rows in groups.values() for m in rows if m[0]=='t']
    for event in history:
        key=event['source']
        prev=prior.get(key);prior[key]=event
        if event['op']!='replace' or not prev:continue
        for field,after in event['result'].items():
            if after==event['original'][field]:continue
            before=fields(prev,field);current=fields(event,field)
            if not before or len(before)!=len(current):continue
            for prv,now in zip(before,current):
                if prv[3]==now[3]:continue
                one,two=tokens(prv[3]),tokens(now[3]);a=0;b=0
                while a<min(len(one),len(two)) and one[a][0]==two[a][0]:a+=1
                while b<min(len(one),len(two))-a and one[-b-1][0]==two[-b-1][0]:b+=1
                for output,r,terms in ((False,prv,one),(True,now,two)):
                    if a+b>=len(terms):continue
                    start=a
                    while start<len(terms)-b-1 and terms[start][0] in (':',';',',','.','：'):start+=1
                    _,x,y,t,pt,col,*weight=r
                    width=lambda z:label_width(info['style'],z,pt,weight[0] if weight else 'normal') if z else 0
                    origin=x-width(t)/2
                    l=origin+width(t[:terms[start].start()])-1.1
                    u=origin+width(t[:terms[len(terms)-1-b].end()])+1.1
                    _,top,_,low=bounds(r);top-=1.6;low+=1.7
                    if min(u-l,low-top)<3 or l<1 or u>info['layout']['width_pt']-1:continue
                    if any(z is not r and min(overlap([l,top,u,low],box))>0 for z,box in texts):continue
                    if id(r) in under:continue
                    # Underpaint a changed range. All original letters remain live.
                    paint=col if col!='none' else style
                    base=swatch('$paint/16',dict(paint=paint))
                    if output:
                        path=f'M{l} {top}H{u-2.5}L{u} {top+2.5}V{low}H{l}Z'
                        under[id(r)]=[['d',path,base,paint,.65]]
                    else:
                        under[id(r)]=[['d',f'M{l} {low-.7}H{u}','none',paint,.84]]
                    detail.append(dict(node=(event if output else prev)['node'],part=field,after=output,
                                       range=[terms[start].start(),terms[len(terms)-1-b].end()]))
    return under,detail

def crossovers(groups,links):
    """Separate transverse routes. A junction, endpoint or embedded data mark remains intact."""
    wires=[];joints=[]
    for name,marks in groups.items():
        for i,r in enumerate(marks):
            if r[0]=='c':joints.append(r[1:4])
            if r[0] not in ('a','l'):continue
            pts=list(zip(r[3::2],r[4::2]))
            if r[0]=='a' or len(pts)>2:wires.append((name,i,r,pts))
    gaps={};points=[]
    for i,(name,idx,r,pts) in enumerate(wires):
        for _,_,other,path in wires[:i]:
            if r[0]==other[0]=='l':continue
            for p,q in zip(pts,pts[1:]):
                for u,v in zip(path,path[1:]):
                    # Paint a small underpass only at unambiguous orthogonal crossings.
                    if p[0]==q[0] and u[1]==v[1]:x,y=p[0],u[1];dx,dy=0,1
                    elif p[1]==q[1] and u[0]==v[0]:x,y=u[0],p[1];dx,dy=1,0
                    else:continue
                    if any(not (min(a,b)<z<max(a,b)) for z,a,b in
                        ((x,p[0],q[0]),(y,p[1],q[1]),(x,u[0],v[0]),(y,u[1],v[1])) if a!=b):continue
                    if min(math.dist((x,y),corner) for corner in (p,q,u,v))<6:continue
                    if any(math.hypot(x-a,y-b)<=radius+2 for a,b,radius in joints):continue
                    radius=other[2]/2+1.7
                    pathdata=f'M{x-dx*radius} {y-dy*radius}L{x+dx*radius} {y+dy*radius}'
                    gaps.setdefault(id(r),[]).append(['d',pathdata,'none','#FFFFFF',r[2]+3.2])
                    points.append([name,idx,x,y])
    return gaps,points

def finish(groups,history,links,signals,materials,borrowed,info,ink,scene):
    """Rebase all local indices when adding background ink. Geometry is unchanged."""
    colors,details=change_ink(groups,history,info,ink) if scene.get('emphasize',True) else ({},[])
    gaps,bridges=crossovers(groups,links) if scene.get('separate',True) else ({},[])
    if colors or gaps:
        for name,rows in groups.items():
            offsets=[];current=[];rendered=[]
            for mark in rows:
                offsets.append(len(rendered))
                rendered.extend(colors.get(id(mark),[]))
                rendered.extend(gaps.get(id(mark),[]))
                current.append(len(rendered))
                rendered.append(mark)
            offsets.append(len(rendered))
            groups[name]=rendered
            for e in history:
                if e['node']==name:e['marks']=[offsets[i] for i in e['marks']]
            for m in materials:
                if m['node']==name:m['index']=offsets[m['index']]
            for m in borrowed:
                if m['node']==name:m['mark']=current[m['mark']]
            if name=='Connections':
                for link in links:link['row']=current[link['row']]
            for sig in signals:
                if sig[0]==name:sig[1]=current[sig[1]]
    return dict(differences=details,crossovers=bridges)
