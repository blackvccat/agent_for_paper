"""Original local exercises about relationships. No paper, dataset or page layout.

The plates have no link to the composer's geometry library. An author may use
the lesson, invert it or invent an alternative. No subject-to-style lookup.
"""
from __future__ import annotations

from .review_contracts import need

LESSONS = {
    "lens": ("Inside the joint", "Tie a detail to its exact parent by matching the cut edges. Keep its operands and return point.", "CF-IPT, GNS Fig. 2"),
    "relay": ("Across contexts", "Repeat the recognizable part when its role changes. Mark the boundary between update and use.", "TTL Fig. 2, FNO Fig. 2"),
    "gap": ("What went missing?", "Keep the original coordinates of surviving parts. An empty location, an obscured field and a new value differ.", "ZOO-Prune, MAE Fig. 1"),
    "timing": ("One clock, two effects", "Align events on a shared coordinate. A short interval and a broken one differ.", "wav2vec 2.0 Fig. 1, Diffusion Policy Fig. 3"),
    "contact": ("A local intervention", "Vary only the contact that caused the new outcome. Preserve distinctive anatomy around it.", "SAM Fig. 4"),
    "join": ("Shared or separate?", "Show continuity through a shared operation. Keep distinct ownership at exits.", "TADFormer Fig. 4"),
}

def plate(names=None):
    """Deterministic vector miniatures, with the type outside the artwork."""
    import fitz
    names=list(LESSONS if names is None else names)
    need(1<=len(names)<=len(LESSONS) and all(x in LESSONS for x in names),'Unknown exercise')
    cols=min(3,len(names))
    with fitz.open() as doc:
        page=doc.new_page(width=228*cols,height=120*((len(names)+cols-1)//cols))
        for index,name in enumerate(names):
            x=index%cols*228
            y=index//cols*120
            page.insert_text((x+10,y+16),name.upper(),fontsize=8,fontname="hebo",color=(.48,.24,.13))
            page.insert_text((x+61,y+16),LESSONS[name][0],fontsize=11,fontname="tibo",color=(.11,.19,.23))
            page.draw_line((x+10,y+21),(x+217,y+21),color=(.78,.8,.81),width=.5)
            with fitz.open(stream=fragment(name),filetype='svg') as svg:
                with fitz.open(stream=svg.convert_to_pdf(),filetype='pdf') as art:
                    page.show_pdf_page(fitz.Rect(x+4,y+24,x+224,y+114),art,0)
        return page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).tobytes('png')

def fragment(name):
    ink='#243c45'
    paths=[]
    def draw(d,fill='none',line=ink,w=1.3):
        paths.append(f'<path d="{d}" fill="{fill}" stroke="{line}" stroke-width="{w}"/>')
    def dot(x,y,r,f,stroke=ink):
        paths.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{stroke}" stroke-width="1.2"/>')
    if name=='lens':
        draw('M11 69Q19 14 98 12Q92 68 11 69Z','#afd6bc')
        draw('M7 76L92 17M29 60L27 42M46 47L46 26M66 34L65 22M29 60L56 61M49 46L74 46M68 33L88 32')
        draw('M53 30L62 45L78 36L68 23Z','#f4bb4c')
        draw('M68 23L145 8M62 45L145 81',line='#768c82',w=.8)
        dot(161,44,39,'#fffaeb')
        draw('M126 60Q156 51 186 15L194 24Q167 58 133 71Z','#48947f')
        draw('M151 48L144 12L157 6L160 39Z','#f4bb4c')
        draw('M154 51Q174 46 196 59L188 70Q170 59 143 62Z','#f4bb4c')
        draw('M131 65Q162 54 190 19M153 44L150 19M156 55L184 61',line='#fffef7',w=1.7)
        dot(155,48,5,'#cc542e')
    elif name=='relay':
        def part(x,y,f):
            draw(f'M{x} {y}l12 -9h30l-12 9Z',f)
            draw(f'M{x} {y}h30v6h-30Z','#e1edf1')
            draw(f'M{x+30} {y}l12 -9v6l-12 9Z','#496b86')
            draw(f'M{x+12} {y-4}h10m3 0h3',line='white',w=1.5)
        blue='#537fab'
        for j in range(3):part(12+j*2,69-j*13,blue)
        part(57,20,'#cd5835')
        draw('M77 28Q75 39 56 40M61 35L55 40L62 44')
        draw('M105 9V82',line='#9b9da0',w=.6)
        for j in range(4):part(122+j*2,69-j*13,blue if j<3 else '#cd5835')
        draw('M174 28Q195 29 195 54M189 48L195 55L201 48')
        dot(195,66,9,'#fce3b1')
        draw('M190 66L194 70L200 62')
    elif name=='gap':
        cols=['#328988','#d35c38','#d8a835','#328988','#796598','#d35c38','#d8a835']
        for i,c in enumerate(cols):
            for y in [26,68]:
                x=19+i*30
                if y==68 and i in (1,3,4):
                    for j in range(4):
                        draw(f'M{x-9} {y-10+j*6}v2M{x+9} {y-10+j*6}v2',line='#8a969c',w=.85)
                    draw(f'M{x-6} {y-10}h4m4 0h4M{x-6} {y+10}h4m4 0h4',line='#8a969c',w=.85)
                    continue
                if y==26 and i not in (1,3,4):draw(f'M{x} 39v13m-3 -4l3 4 3 -4',line='#7f9292')
                draw(f'M{x-10} {y+7}v-13l9 -7 11 6v14l-10 5Z',c)
                draw(f'M{x-10} {y-6}l10 6 10 -7M{x} {y}v11')
                for j in range(i%3+1):dot(x-3+j*3,y-6,1,'white','white')
    elif name=='timing':
        draw('M14 44H207M14 74H207',line='#9daba8',w=.7)
        for x in [24,67,117,174]:
            draw(f'M{x} 12V80',line='#b0bdba',w=.6)
            dot(x,12,2.7,ink)
        draw('M24 43C45 42 47 17 67 17S89 41 117 43L24 43Z','#a5c9d3')
        draw('M24 73Q55 72 67 54V73ZM117 73C129 51 136 49 142 52S161 69 174 73Z','#d26241')
        for x in [67,117,174]:dot(x,73,3,'white')
    elif name=='contact':
        for x in [50,165]:
            draw(f'M{x-39} 43c7 -26 25 -31 38 -28c19 5 30 -14 39 9c5 12 -10 20 -8 35c2 23 -25 19 -37 12c-12 -7 -39 1 -32 -28Z','#ffe5ae')
            draw(f'M{x-34} 46q8 -34 38 -24m-27 42q21 -7 33 3',line='#ae692d',w=.9)
            dot(x-6,42,12,'#b46952')
            dot(x-9,39,4,'#f5b677','none')
            for k,j in [(16,29),(18,55),(-22,50),(-19,29),(5,61)]:dot(x+k,j,2,ink)
        draw('M97 28L105 34L95 42L89 36Z','#258a86')
        draw('M194 36L202 42L192 50L186 44Z','#258a86')
        draw('M178 35L169 30M178 43L174 44M180 52L173 58',line='#ae3a2a',w=2)
    elif name=='join':
        draw('M73 8H143L153 18V80H73Z','#f3f1e7')
        for p,c in [('M12 16C58 16 50 38 90 38H130C170 38 160 15 204 15','#315f97'),
                    ('M12 72C58 72 50 50 90 50H130C170 50 160 72 204 72','#b54136')]:
            draw(p,line=c,w=6)
        for x in (87,110,133):
            draw(f'M{x} 26V62',line=ink,w=2)
            dot(x,38,5,'white')
            draw(f'M{x-5} 45h10v10h-10Z','#ffd074')
        for x in [12,204]:
            dot(x,16,6,'#c5ddeb')
            draw(f'M{x-6} 66h12v12h-12Z','#ffd074')
    else:raise ValueError(name)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="220" height="90" stroke-linejoin="round" stroke-linecap="round">'+''.join(paths)+'</svg>').encode()

def selected(study):
    notes=study.get('atelier')
    choices=notes.get('lessons',[]) if isinstance(notes,dict) else []
    if not isinstance(choices,list):return []
    return list(dict.fromkeys(k for k in choices if isinstance(k,str) and k in LESSONS))[:3]

def handoff(study,edition=5):
    keys=selected(study)
    packet={'principles.json':{k:list(LESSONS[k]) for k in keys}}
    if keys:packet['fragments.png']=plate(keys)
    if edition>=6:
        packet['invention.json']=dict(authored=intent(study),references=keys)
        packet.update(closeups(study))
    return packet


def register(row,tracks,parts):
    """Expand a view into ordinary show operations. A view never edits the state."""
    op,key,x,y,*args=row
    if op=='register':
        dx,dy,order=args
        need(key not in tracks and (dx or dy) and isinstance(order,list) and
             1<=len(order)<=128 and all(isinstance(i,str) and parts.get(i) for i in order)
             and len(order)==len(set(order)), 'Register distinct live pieces at a nonzero pitch')
        tracks[key]=(dx,dy,order)
        active=order
        blank=[]
    else:
        dx,dy,order=tracks[key]
        active=args[0]
        need(isinstance(active,list) and len(set(active))==len(active)
             and set(active)<=set(order),'Reference original IDs in a subset')
        blank=args[1] if len(args)>1 else []
        need(len(args)<=2 and isinstance(blank,list) and len(blank)<=24 and
             all(m and m[0] in ('d','r','c','l') for m in blank),'An empty slot is geometry only')
    from .visual_language import move
    for i,part in enumerate(order):
        u=x+dx*i
        v=y+dy*i
        if part in active:yield ['show',part,u,v]
        else:
            for mark in blank:yield move(mark,u,v)


def expand(rows,tracks,state,records,group):
    for row in rows:
        if row[0] in ('register','subset'):
            records.append([group,*row])
            yield from register(row,tracks,state)
        else:yield row


def focus(row,state):
    """An enlarged live subset, editable and with lettering at print scale."""
    _,key,x,y,scale,*rest=row
    source=state.get(key)
    need(source and len(rest)<=1 and .1<=scale<=20,'Choose a live object for a detail')
    fields=rest[0] if rest else list(source)
    need(isinstance(fields,list) and fields and len(set(fields))==len(fields)
         and set(fields)<=source.keys(),'Unknown or repeated detail part')
    return x,y,scale,[(k,v) for k,v in source.items() if k in fields]


BRIEF = """Study the attached original fragments as exercises in seeing. They are unrelated to this paper and give no page layout. Decide what the reader needs to compare before choosing a medium. Use or invent a visual relationship which makes the paper's claim visible. Try different artistic directions across studies. Draw an actual anatomy with a distinctive profile, secondary marks and a moving part. Name the unchanging part and the change in each idea. Only use frames to group real contexts, thin leaders for magnification, directed signals for actual flow. Avoid manufacturing a pipeline for a non-sequential claim. For atelier.lessons use up to three keys lens, relay, gap, timing, contact, join, any original ideas or [], and atelier.transfer as one sentence about your own visual invention."""

INSTRUMENTS = """Optional editable views, in nodes. A piece is live across contexts, so show it again to make its next use visible. Inside pieces you can also use lift. ["echo","pieceID",x,y,scale,["part1","part2"]] enlarges current named parts around the local origin without altering state. Omit the list for the whole. Connect to the exact region with plain leader lines if needed. ["register","rowID",x,y,dx,dy,["p","q","s"]] shows distinct actual piece IDs at equally spaced origins. ["subset","rowID",x,y,["p","s"],localBlankMarks] shows ONLY these IDs at the ORIGINAL offsets. Last argument optional array of local shapes for missing positions. A subset view does not destroy a source. Use drop for destruction and veil for concealment. Use only the views the evidence needs."""


def clear_leaders(groups,history,media,info,height):
    """Move an exterior, free label beside an intersecting line within its original label band.

    Do not move a part of the scientific object. Avoid all other ink and preserve
    the projection of the label's centre onto the same object at print scale.
    """
    import fitz
    from .atelier import label,shape
    width=info['layout']['width_pt']
    typ=[];lines=[];boxes=[];owners={}
    fixed={(q['node'],j) for q in history for j in range(*q['marks'])}
    for name,rows in groups.items():
        shapes=[]
        for i,m in enumerate(rows):
            if m[0]=='t':
                _,x,y,s,pt,c,*face=m
                b=label(s,info['style'],pt,x,y,face[0] if face else 'normal',i,c,False)[2]['box']
                typ.append((name,i,m,fitz.Rect(b)))
            elif m[0] in ('a','l'):
                points=list(zip(m[3::2],m[4::2]))
                for a,b in zip(points,points[1:]):
                    r=fitz.Rect(*a,*b).normalize()
                    lines.append(r+(-.7,-.7,.7,.7))
            else:shapes.append(shape(m,[]))
        if shapes:
            svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'+''.join(shapes)+'</svg>'
            with fitz.open(stream=svg.encode(),filetype='svg') as doc:
                for p in doc[0].get_drawings():
                    b=p['rect']+(-.4,-.4,.4,.4)
                    boxes.append(b)
                    owners.setdefault(name,fitz.Rect()).include_rect(b)
    for mat in media:
        x,y,w,h=mat['box']
        b=fitz.Rect(x,y,x+w,y+h)
        boxes.append(b)
        owners.setdefault(mat['node'],fitz.Rect()).include_rect(b)
    shifts=[]
    for name,i,m,r in typ:
        if (name,i) in fixed or name not in owners:continue
        owner=owners[name]
        # A caption whose baseline lies just below a contour can clip the rim.
        if owner.y0<=m[2]<=owner.y1:continue
        dy=max(0,owner.y1+1.6-r.y0) if m[2]>owner.y1 else min(0,owner.y0-1.6-r.y1)
        if abs(dy)>m[4] or r.y1+dy>height-1 or r.y0+dy<1:continue
        if min(abs(owner.y1-r.y0),abs(r.y1-owner.y0))>m[4]*1.65:continue
        through=[s for s in lines if s.intersects(r) and s.width<2 and s.height>r.height]
        if not through:continue
        dxs=[min(p.x0 for p in through)-r.x1-2.5,max(p.x1 for p in through)-r.x0+2.5]
        for dx in sorted(dxs,key=lambda v:(abs(v),abs(m[1]+v-(owner.x0+owner.x1)/2))):
            if abs(dx)>r.width*.72+3 or not owner.x0<=m[1]+dx<=owner.x1:continue
            test=r+(dx-1,dy-1,dx+1,dy+1)
            if test.x0<1 or test.x1>width-1 or any(test.intersects(b) for b in boxes+lines):continue
            if any(test.intersects(b) for _,_,_,b in typ if b is not r):continue
            shifts.append([name,i,dx,dy,m[4],m[4]])
            m[2]+=dy
            r.y0+=dy
            r.y1+=dy
            m[1]+=dx
            r.x0+=dx
            r.x1+=dx
            break
    return shifts


def intent(study):
    """Authored terms need no catalogue equivalent, and receive no fake citation."""
    notes=study.get('atelier')
    if not isinstance(notes,dict):return []
    ideas=notes.get('lessons')
    if not isinstance(ideas,list):return []
    return list(dict.fromkeys(k.strip()[:64] for k in ideas if isinstance(k,str) and k.strip()))[:3]


def closeups(study):
    """Reprint the author's own selected stroke groups, never the exercise objects."""
    import fitz
    from .art_direction import motifs,lift
    from .atelier import shape
    selected=list(motifs(study).items())[:6]
    if not selected:return {}
    count=min(3,len(selected))
    with fitz.open() as doc:
        page=doc.new_page(width=150*count,height=108*((len(selected)+count-1)//count))
        ids={}
        for i,(name,part) in enumerate(selected):
            x=i%count*150
            y=i//count*108
            a,b,c,d=part['box']
            w=min(134,76*(c-a)/(d-b),30*(c-a))
            h=w*(d-b)/(c-a)
            shapes=lift(part,75-w/2,43-h/2,w)
            raw=('<svg xmlns="http://www.w3.org/2000/svg" width="150" height="86">'+
                 ''.join(shape(m,[]) for m in shapes)+'</svg>')
            with fitz.open(stream=raw.encode(),filetype='svg') as src:
                with fitz.open(stream=src.convert_to_pdf(),filetype='pdf') as art:
                    page.show_pdf_page(fitz.Rect(x,y,x+150,y+86),art,0)
            key=part['study']+' / '+str(i+1)
            page.insert_text((x+66,y+99),key,fontsize=9,fontname='hebo')
            ids[key]=name
        return {'authors.png':page.get_pixmap(matrix=fitz.Matrix(1.45,1.45),alpha=False).tobytes('png'),
                'authors.json':ids}


def comparison(scene,info,bank,edition):
    """Pull an actual sequence out of the author's drawing at one common scale.

    Use only marks from visible instances of a single identity. Never synthesize
    a before-state, never bring back deleted or veiled text in a later state.
    No image commission or paper context is required.
    """
    if edition<6:return None
    import fitz
    from .visual_language import compile_art
    from .atelier import draw
    try:
        d=compile_art(scene,info,bank,False,edition=edition)
        seen={}
        rows=[]
        for a in d['object_history']['actions']:
            key=a['source']
            if a['op'] in ('select','veil','replace','drop') and key in seen:
                if not rows:rows.append(seen[key])
                if key==rows[0]['source']:
                    if rows[-1] is not seen[key]:break
                    rows.append(a)
                if len(rows)>=4:break
            seen[key]=a
        if not rows:return None
        w=info['layout']['width_pt']
        views=[]
        extent=fitz.Rect()
        for a in rows:
            i,j=a['marks']
            selected=d['groups'][a['node']][i:j]
            raw=draw(w,d['height'],{'visible':selected},info['style'],sketch=True)[0]
            with fitz.open(stream=raw.encode(),filetype='svg') as src:
                box=fitz.Rect()
                for path in src[0].get_drawings():
                    box.include_rect(path['rect']+(-1.5,-1.5,1.5,1.5))
                if box.is_empty:return None
                x,y=a['position']
                extent.include_rect(box+(-x,-y,-x,-y))
                views.append((a['op'],src.convert_to_pdf(),x,y))
        zoom=min(158/extent.width,132/extent.height,3)
        with fitz.open() as doc:
            p=doc.new_page(width=174*len(views),height=157)
            for i,(name,blob,x,y) in enumerate(views):
                with fitz.open(stream=blob,filetype='pdf') as source:
                    r=extent+(x,y,x,y)
                    clip=r & source[0].rect
                    dx=i*174+(174-r.width*zoom)/2
                    dy=3+(132-r.height*zoom)/2
                    out=fitz.Rect(dx+(clip.x0-r.x0)*zoom,dy+(clip.y0-r.y0)*zoom,
                                  dx+(clip.x1-r.x0)*zoom,dy+(clip.y1-r.y0)*zoom)
                    p.show_pdf_page(out,source,0,clip=clip)
                    p.insert_text((i*174+6,151),str(i+1)+'    '+name,fontsize=10,fontname='hebo',
                                  color=(.14,.25,.29))
            return p.get_pixmap(matrix=fitz.Matrix(1.4,1.4),alpha=False).tobytes('png')
    except (KeyError,IndexError,TypeError,AttributeError,ArithmeticError,ValueError,RuntimeError):
        # A syntactically incomplete draft still goes to the existing proof pass.
        return None
