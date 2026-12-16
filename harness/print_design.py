"""Paper-specific engraving, object transformations and editorial geometry.

Positions, contours, relations and inks come from this author's study.
No field names, example figures, preferred layouts or domain palettes.
"""
from __future__ import annotations
import math
import json
from collections import Counter
from .review_contracts import need


def label_width(style,s,pt,face='normal'):
    from .atelier import label
    need(isinstance(s,str) and 0<len(s)<=90 and type(pt) in (int,float) and 1<=pt<=90,
         'measure(text, point size, optional face)')
    b=label(s,style,pt,0,0,face,0,'#000000',True)[2]['box']
    return round(2*max(abs(b[0]),abs(b[2])),2)


def frame(style,x,y,w,h,title,ink,pt=11,*,clear=()):
    """An open title notch, with ink paths stopping short of the actual glyphs."""
    need(min(w,h)>12,'A frame needs space for its contents')
    half=label_width(style,title,pt,'bold')/2+5
    need(half+5<w/2,'Widen the frame or shorten '+title)
    mid=x+w/2
    # Preserve authored endpoints. Slide both the title and the gap to a free interval.
    if any(abs(mid-u)<half+4 for u in clear):
        candidates=[q for u in clear for q in (u-half-5,u+half+5)]
        free=[q for q in candidates if x+half+5<=q<=x+w-half-5 and all(abs(q-u)>=half+4 for u in clear)]
        if free:mid=min(free,key=lambda q:abs(q-mid))
    a,b=mid-half,mid+half
    path=(f'M{a} {y}H{x+4}Q{x} {y} {x} {y+4}V{y+h-4}Q{x} {y+h} {x+4} {y+h}'
          f'H{x+w-4}Q{x+w} {y+h} {x+w} {y+h-4}V{y+4}Q{x+w} {y} {x+w-4} {y}H{b}')
    return [['d',path,'none',ink,.7],['t',mid,y+pt*.32,title,pt,ink,'bold']]


def relief(coords,dx,dy,face,edge,ink,width=.8):
    """Turn any authored polygon into a cut form. The silhouette is never inferred."""
    need(isinstance(coords,(list,tuple)) and 6<=len(coords)<=128 and len(coords)%2==0,
         'Use a flat list of 3–64 x,y pairs for a polygon')
    need(all(type(v) in (int,float) and math.isfinite(v) and abs(v)<10000 for v in [*coords,dx,dy,width]),
         'Invalid relief position')
    need(0<math.hypot(dx,dy)<=32 and .35<=width<=4,'Set a short extrusion vector and a print-width line')
    p=list(zip(coords[::2],coords[1::2]))
    if p[0]==p[-1]:p.pop()
    q=[(a+dx,b+dy)for a,b in p]
    def outline(vertices):
        return 'M'+'L'.join(f'{a} {b}' for a,b in vertices)+'Z'
    area=sum(a*d-b*c for (a,b),(c,d) in zip(p,p[1:]+p[:1]))
    need(abs(area)>.5,'Use a non-degenerate closed outline')
    sides=[]
    for j,(a,b) in enumerate(p):
        i=(j+1)%len(p)
        c,d=p[i]
        if area*((c-a)*dy-(d-b)*dx)<0:
            sides.append(['d',outline([p[j],p[i],q[i],q[j]]),edge,ink,width])
    return sides+[['d',outline(p),face,ink,width]]


def wire(ports,src,dst,color,weight,*bends):
    need(src in ports and dst in ports and src!=dst,'Define each port before wiring '+str((src,dst)))
    need(len(bends)%2==0 and len(bends)<100,'Use x,y pairs for wire bends')
    coords=[*ports[src],*bends,*ports[dst]]
    points=[]
    for p in zip(coords[::2],coords[1::2]):
        if points and points[-1]==p:continue
        if len(points)>1:
            a,b=points[-2:]
            if a[0]==b[0]==p[0] or a[1]==b[1]==p[1]:
                need(sum((p[j]-b[j])*(b[j]-a[j]) for j in (0,1))>=0,'Wire doubles back')
                points.pop()
        points.append(p)
    need(len(points)>=2 and math.dist(*points[-2:])>=5,'Leave room at '+str(dst)+' for the arrow')
    return ['a',color,weight,*[v for pt in points for v in pt]]


def journey(inventory):
    """Object provenance, without assuming that two states are causally related."""
    seen={}
    for state,items in inventory.items():
        for obj in items:
            if obj not in seen:seen[obj]={}
            seen[obj][state]=seen[obj].get(state,0)+1
    return seen


def study_inks(sheet):
    """Sample chromatic studio inks, never modify or interpret scientific pixels."""
    from PIL import Image
    counts=Counter()
    with Image.open(sheet) as image:
        small=image.convert('RGB')
        for y in range(0,small.height,max(1,small.height//160)):
            for x in range(0,small.width,max(1,small.width//160)):
                rgb=small.getpixel((x,y))
                if min(rgb)>230 or max(rgb)<30:continue
                counts[tuple(v//24 for v in rgb)]+=1
    result=[]
    for key,_ in counts.most_common():
        rgb=tuple(min(255,12+24*v) for v in key)
        if all(math.dist(rgb,c)>58 for c in result):result.append(rgb)
        if len(result)==6:break
    return ['#%02X%02X%02X'%x for x in result]


def brief(selected,study,info,sheet):
    from .concept_art import materials
    swatch=materials(study,selected['chosen'])
    compact={k:selected[k] for k in ('art','explanation','inventory','connections','retain','change','routes','marks') if k in selected}
    context=dict(width=info['layout']['width_pt'],design=compact,
                 visual_origin=swatch,paper=info.get('visual_profile',{}),
                 recurrence=journey(selected['inventory']))
    cases=enumerate_cases(selected)
    if cases:context['every_possible_stop_including_completion']=cases
    if sheet:
        context['ink_samples']=study_inks(sheet)
        context['icon_subjects']=selected.get('spots',[])
    if selected.get('cast'):context['cast']=selected['cast']
    return context


def build_guide(context):
    text=json.dumps(context,ensure_ascii=False,separators=(',',':'))
    return """You own the full width in points. Height is your decision. This is the working model from the reader, not material to typeset.
"""+text+"""
Begin with an illustrated object rich enough to recognise at different scales, and show the mechanism working on it. Assign clear, high-chroma coloured outlines, coordinated washes and strong pigment to the related objects and their working boundaries; keep text dark. Black manuscript text never requires a grey figure. Avoid colour sprayed over repetitive rectangles. Compose a richly drawn scientific plate, with expressive, distinct material and shape. Plan clear wiring corridors before ink. Prefer short direct transfers and shared boundaries for things that act together; avoid long return wires. Use correspondence of aligned items inside ONE physical object instead of parallel bundles when this is a faithful registration. Give actors, objects and stages economical physical identities. Plenty of room for actual illustrations. Avoid rows that differ only by text.
Work from object to composition. Sketch on your own mental page one pivotal instant in the selected idea. Draw the actual operation at large scale. Spend your path budget there. Give the small forms the same care as the large form. Preserve the silhouette, distinctive mechanism and material of the study. Every glyph should feel commissioned for this paper. Make the precise changes visible without labels, using placement, contour, cuts, motion, negative space and/or registration. Don't simulate a UI. Frame related actions including their operands, use short embedded headings and connect at visible ports. No uniform cards. A frame need not be a rectangle. Put the focal act next to where its effect becomes visible. Plan the complete set of outcomes at print size before drawing details. Avoid isolated keys and explanatory strips.
Every state in inventory must actually be drawn. Recurrence reports identities only, never an edge. Recur using a single parametric illustration function for each object family. Vary the form at each change in condition. Distinct stages must not share a sign with conflicting meaning. Place the condition on its own branch. Show what each split received, used, kept, excluded and emitted as supported by the evidence, with clear origins of new content. Separate mutually exclusive results. Where many examples would repeat, show the exact rule and a complete minimal example. Any automatically enumerated cases are mandatory to depict, unless expressly ruled out by the manuscript. One outcome per case. For exact positional transfers use a link to the correct member or draw a visibly exact registration; do not use approximate pointers. Show the mechanism of each comparison in graphic form. Show numerator and full denominator unambiguously where normalization matters. A removed object cannot look like another output. Do not invent measurements. Use the paper language. Short direct labels at print size. Preserve whitespace for routes, never run wires through ink. Inspect each endpoint and count independently before answering."""


SELECT="""Resolve the method as a worked visual argument BEFORE allocating space. In connections name the exact operands that change, those that remain unchanged, and each exception’s divergence and re-entry. Keep an atom needing separate tracking visible across states with the same identity. Isolate each property that can be changed from the context it belongs to. Plan an informative visual difference for each competing outcome that will survive removal of colour, titles and concept art. Treat the subject of an illustration and the mechanism that acts upon it separately. Use the smallest nontrivial example which exercises the distinct decisions. Never introduce extra cases which have no room for their full outputs. First test the smallest and largest possible retained sets, forks, equalities and early exits if applicable. Recompute the example. Name visible evidence for each mechanism rather than requesting prose. For invariants, give each status a unique visible behaviour. Terms in the paper govern the choice of representation. No generic funnel, set of cards or standard process axis.
Where a sequence is inspected until a condition first fires, set first_stop to the name of the inspected sequence in inventory. Otherwise set first_stop to null. A first-stop sequence of n distinct items has n+1 paths. Select the shortest adequate example; specify each exit, even if symmetric. For simultaneous operations identify exact source and target positions and preserve identities through the join. No demand for a long example. Do not combine mutually exclusive outcomes. Include 'routes', an array of short original-language strings that trace each genuinely different path from its actual inputs via the local decision to an explicit result, including retained, suppressed or added members where appropriate; 'marks' maps a state meaning to a visual action (not just a color). Write concise 'art' and 'change' in the vocabulary of drawing. Locate the main change within a hierarchy of meaningful groups, conditional ports and magnified detail, with area proportional to importance. State what still works without labels, icons or color. Pay particular attention to scientific credibility and originality in the smallest object. Avoid long notes."""


def enumerate_cases(selection):
    """Expand only a first-stop operation the paper reader explicitly identified.

    No text classification. These are positional partitions, never fabricated
    results or a direction for laying them out. A zero-based boundary separates
    the accepted prefix from the first changed item and the unused remainder.
    """
    name=selection.get('first_stop')
    if not isinstance(name,str) or name not in selection['inventory']:return []
    seq=selection['inventory'][name]
    return [dict(before=seq[:i],stop=seq[i:i+1],unvisited=seq[i+1:])for i in range(len(seq)+1)]


def resolve_links(data,profile,requests):
    """Bind named arrows to rendered contours. Emit the actual host of both ends."""
    import fitz
    from .atelier import shape,ink,label
    from .concept_batch import svg
    groups=data['groups']
    ledger=data['members']
    width=profile['layout']['width_pt']
    height=data['height']
    templates={}
    for i,(group,identity,start) in enumerate(ledger):
        stop=next((s for g,_,s in ledger[i+1:] if g==group),len(groups[group]))
        templates.setdefault(group+'/'+identity,[]).append(groups[group][start:stop])
    cache={}
    layout=data.pop('_attached',False)
    def site(ref):
        need(isinstance(ref,str),'Use an object name in link()')
        if ref in data['ports']:return tuple(data['ports'][ref]),None,None
        name,_,edge=ref.rpartition(':')
        if not name:name,edge=ref,''
        edge={'left':'L','right':'R','top':'T','bottom':'B'}.get(edge,edge.upper())
        need(edge in ('L','R','T','B',''),'Pick L,R,T,B for '+ref)
        if name not in cache:
            if name in templates:
                need(len(templates[name])==1,'Duplicate object name: define unique ports on '+name)
                rows=templates[name][0]
            else:
                need(name in groups,'Missing drawing group '+name)
                rows=groups[name]
            parts=[shape(row,[]) for row in rows if row[0] in ('d','r','c')]
            text_only=not parts
            if not parts:
                parts=[label(row[3],profile['style'],row[4],row[1],row[2],
                         row[6] if len(row)>6 else 'normal',0,ink(row[5]),True)[1] for row in rows if row[0]=='t']
            need(parts,'No visible shape to attach to '+name)
            with fitz.open(stream=svg(width,height,*parts).encode(),filetype='svg') as doc:
                rect=fitz.Rect()
                for path in doc[0].get_drawings():rect|=path['rect']
                rect &= doc[0].rect
                need(not rect.is_empty,'Object is outside page: '+name)
                # Work at print scale. Scan inward from each side, respecting
                # sloping edges, curved silhouettes and a hollow object's rim.
                clip=fitz.Rect(rect.x0-2,rect.y0-2,rect.x1+2,rect.y1+2)&doc[0].rect
                pix=doc[0].get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,alpha=True,colorspace=fitz.csGRAY)
                mask=pix.samples[1::2];w,h=pix.width,pix.height
                def contact(side):
                    horizontal=side in 'LR'
                    along,across=(w,h)if horizontal else (h,w)
                    scan=range(along) if side in 'LT' else reversed(range(along))
                    order=list(scan)
                    for b in sorted(range(across),key=lambda k:abs(k-(across-1)*.5)):
                        for a in order:
                            u,v=(a,b) if horizontal else (b,a)
                            if mask[v*w+u]>40:
                                return ((pix.x+u+.5)/2,(pix.y+v+.5)/2)
                    raise ValueError('Invisible object '+name)
                center=((rect.x0+rect.x1)/2,(rect.y0+rect.y1)/2)
                if layout and text_only:
                    contacts={'L':(rect.x0-3,center[1]),'R':(rect.x1+3,center[1]),
                              'T':(center[0],rect.y0-3),'B':(center[0],rect.y1+3)}
                else:contacts={k:contact(k) for k in 'LRTB'}
                cache[name]=center,contacts
        center,ends=cache[name]
        return center,ends,edge

    # If an item abuts its neighbour, a point on their shared edge is
    # ambiguous. Route from the nearest exposed face of the *same* item.
    offsets={'L':(-1,0),'R':(1,0),'T':(0,-1),'B':(0,1)}
    exposed={}
    if layout:
        for ref in templates:
            if len(templates[ref])!=1 or ':' in ref:continue
            _,s,_=site(ref)
            if s:exposed[ref]=(s['L'][0],s['T'][1],s['R'][0],s['B'][1])
    def choose(ref,side,ends,other):
        if not layout or not ends:return side
        own=ref.split(':')[0]
        def score(k):
            x,y=ends[k];dx,dy=offsets[k]
            occupied=any(a-.15<x+3*dx<c+.15 and b-.15<y+3*dy<d+.15
                         for n,(a,b,c,d) in exposed.items() if n!=own)
            return occupied*10000+(k!=side)*2000+math.dist((x+8*dx,y+8*dy),other)
        return min(ends,key=score)
    for g,i,args in requests:
        left,right,color,*rest=args
        weight=rest[0] if rest else 1
        need(len(rest)<=1,'Use link(from,to,ink,width); for manual turns use wire')
        u,sides,first=site(left);v,far,last=site(right)
        dx,dy=v[0]-u[0],v[1]-u[1]
        axis=('R' if dx>=0 else 'L')if abs(dx)>=abs(dy) else ('B' if dy>=0 else 'T')
        first=first or axis
        last=last or dict(L='R',R='L',T='B',B='T')[axis]
        original=(first,last)
        first=choose(left,first,sides,v)
        last=choose(right,last,far,u)
        start=sides[first] if sides else u
        stop=far[last] if far else v
        if data.get('subjects'):
            from .pictorial import seat
            if sides:start=seat(data,left,first,start,color,g)
            if far:stop=seat(data,right,last,stop,color,g)
        a,b=start;c,d=stop
        bends=[]
        if abs(a-c)>1 and abs(b-d)>1:
            horizontal=first in 'LR'
            if horizontal!=(last in 'LR'):
                bends=[c,b] if horizontal else [a,d]
            elif horizontal and abs(a-c)>=12:
                bends=[(a+c)/2,b,(a+c)/2,d]
            elif not horizontal and abs(b-d)>=12:
                bends=[a,(b+d)/2,c,(b+d)/2]
            if bends and math.dist(bends[-2:],stop)<5:bends=[]
        angled=original!=(first,last)
        if layout and sides and far:
            vec=[*start,*bends,*stop]
            angled=angled or sum((vec[j+2]-vec[j])*offsets[first][j] for j in (0,1))<=0 or sum((vec[j-4]-vec[j-2])*offsets[last][j] for j in (0,1))<=0
        if angled:
            dx,dy=offsets[first];ex,ey=offsets[last]
            px,py=a+9*dx,b+9*dy
            qx,qy=c+9*ex,d+9*ey
            bends=[px,py,*([qx,py] if dy else [px,qy]),qx,qy]
        p,q='__start'+str(len(data['links'])),'__end'+str(len(data['links']))
        need(p not in data['ports'] and q not in data['ports'],'Port name collision')
        data['ports'].update({p:list(start),q:list(stop)})
        if angled:
            groups[g][i]=['a',color,weight,*start,*bends,*stop]
        else:groups[g][i]=wire(data['ports'],p,q,color,weight,*bends)
        data['links'].append(dict(source=p,target=q,source_object=left,target_object=right,group=g,row=i))
        if original!=(first,last):data['links'][-1]['exposed_sides']=[first,last]


def connections(drawing):
    """Read the previous picture as actual endpoints, not the stated intentions."""
    members={}
    for name,identity,pos in drawing['members']:
        members.setdefault(name,[]).append(name+'/'+identity)
    mapping=[]
    for edge in drawing.get('links',[]):
        pair=[]
        for side in ('source','target'):
            ref=edge.get(side+'_object',edge[side])
            name=ref.split(':')[0]
            pair.append(dict(at=ref,individuals=members[name]) if len(members.get(name,[]))>1 else ref)
        mapping.append(pair)
    return """This is the last budgeted studio correction. Both independent reviewers will trace the picture again.
Actual named routes on the latest rejected proof: """+json.dumps(mapping,ensure_ascii=False)+"""
Operate on the evidence, not the previous labels. A line to an entire panel cannot establish a connection to a particular item inside. Split any such boundary into local endpoints on the actual source and target, or show registered adjacency with unequivocal correspondence. Use link('state/member:R','other/item:L',ink) or an explicit wire with named ports on the specific glyph. Show the actual operands plainly and give different operations different physical forms. Show correspondence at the point of change. Reserve enough area for the inner mechanism rather than adding a glossary. Design original small illustrations of the operations, no self-contained display of formulas at the bottom. Resolve every distinct finding of both readers visibly. Use short ergonomic print labels; conceptual objects should have character, depth and informative details. Use ink and shape to carry the core transformation even when every label disappears. Never represent a calculation by a label alone. Respect the primary evidence; avoid inventing measurements or evidence. Output the complete revised drawing program."""
