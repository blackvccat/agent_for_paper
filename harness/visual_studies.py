"""Visual reasoning exercises and retrieval of public precedents. No stored layouts."""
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


# Public observations, not stored images, layouts or manuscript facts.
# The relations describe what was visible in the cited panel.
_EXAMPLES = [
    ('2025.acl-long.1198',4,2,'architecture framework','OMGM multimodal image text retrieval encoder',
     'branch merge fusion retrieval coarse fine','Two tapered modality encoders. The fusion encoder is rectangular.'),
    ('2024.acl-long.142',2,2,'architecture','CEPE long context parallel encoder attention',
     'branch parallel concatenate cross attention shared','Equal rectangular encoders feed a single context strip. The key distinguishes frozen and trainable.'),
    ('2022.acl-long.393',3,2,'architecture framework','SpeechT5 speech text encoder decoder',
     'branch adapter shared merge split training','Two modality adapters converge on one shared stack. The training detail sits beside it.'),
    ('2025.acl-long.288',3,2,'interpretability conceptual','Output-centric feature descriptions',
     'compare intervention input output scoring','Align example tokens across two explanations and their scoring targets.'),
    ('2025.acl-long.1113',3,1,'architecture interpretability','Look Both Ways and No Sink attention encoder',
     'compare mask intervention layer attention','Match each stack to its attention pattern. The visible mask is more informative than an operation name.'),
    ('2021.acl-long.446',4,2,'architecture','Transfer learning sequence generation decoder',
     'shared split branch layer attention','Show shared layers once. Keep key and value destinations distinct from initialization colours.'),
    ('2023.acl-long.695',3,1,'framework architecture','Hybrid transducer speech recognition',
     'compare branch shared training loss','Compare models at corresponding layers. Loss paths are distinct from the forward stream.'),
    ('2024.acl-long.344',2,1,'interpretability conceptual','Multilingual latent alignment',
     'compare language representation layer zoom','Separate the language key from the metric and retain the parent of the zoom.'),
]
_GALLERY='https://raw.githubusercontent.com/qwdwqfwq/topconf-paper-figure-gallery/main/'


def mechanism_windows(desk,graph):
    """Find nearby explanations omitted by an umbrella description. Local author evidence only."""
    import re
    def continuous(text):
        return ' '.join(re.sub(r'[-\u00ad]\s*\n\s*', '', text).split())
    anchors={a['id']:a for a in graph.get('source_anchors',[])}
    pages={}
    windows={}
    for node in graph.get('nodes',[]):
        for key in node['source_anchors']:
            a=anchors[key]
            page=a['page']
            if page not in pages:
                pages[page]=(desk/f'p{page}.txt').read_text(encoding='utf8')
            text=pages[page]
            quote=a['quote']
            start=text.find(quote)
            if start<0:
                text,quote=continuous(text),continuous(quote)
                start=text.find(quote)
            if start<0:
                windows.setdefault(key,dict(page=page,nodes=[],locate_manually=quote))['nodes'].append(node['id'])
                continue
            end=start+len(quote)
            context=text[max(0,start-220):end+570]
            following=desk/f'p{int(page)+1}.txt'
            if end+570>len(text) and following.is_file():
                context+='\n'+following.read_text(encoding='utf8')[:end+570-len(text)]
            windows.setdefault(key,dict(page=page,nodes=[],context=context))['nodes'].append(node['id'])
    return windows


def references(desk,spec,catalog=None,refresh=False):
    """Retrieve by the author's evidence-backed reading. No manuscript search on a remote server."""
    import hashlib,json,os,re,tempfile
    from pathlib import Path
    from urllib.parse import urlsplit
    from .plates import excerpt,type_roles
    from .figure_studio import Plate
    from .production import read

    def save(path,value):
        path.parent.mkdir(exist_ok=True,parents=True)
        with tempfile.NamedTemporaryFile('w',dir=path.parent,encoding='utf8',delete=False) as stream:
            json.dump(value,stream,ensure_ascii=False,indent=2)
        os.replace(stream.name,path)

    def words(value):
        return set(re.findall(r'[\w]+',(' '.join(value) if isinstance(value,list) else value).casefold()))

    def public(link):
        u=urlsplit(link)
        paper_id=u.hostname=='openreview.net' and re.fullmatch(r'id=[\w-]+',u.query)
        return u.scheme=='https' and u.hostname and not (u.username or u.password) and (not u.query or paper_id)

    root=Path(os.environ.get('PAPER_FIGURE_LIBRARY',Path.home()/'.local/share/agent-for-paper/references'))
    profile={k:spec[k] for k in ('source','purpose','genres','relations','topics')}
    excerpt(desk,{},profile['source'],'Reference query')
    figure=spec.get('figure','main')
    need(re.fullmatch('[A-Za-z0-9_-]+',figure),'Use a short figure id')
    path=desk/'references'/(figure+'.json')
    venue=spec.get('venue') or read(desk/'paper.json')['style'].get('venue','')
    notes=root/'notes'
    for card in spec.get('add',[]):
        # An explicit opt-in stores just the public observation, never the local query.
        record={k:card[k] for k in ('paper','figure','venue','title','genres','relations','observation')}
        need(public(record['paper']) and record['figure'] and record['observation'],'Cite a public figure and describe its visible device')
        key=hashlib.sha256((record['paper']+'#'+str(record['figure'])).encode()).hexdigest()
        save(notes/(key+'.json'),record)
    examples=[dict(paper=f'https://aclanthology.org/{p}.pdf#page={page}',figure=n,venue='acl',
                   genres=g,title=t,relations=r,observation=o) for p,page,n,g,t,r,o in _EXAMPLES]
    for paper,page,conf,title,genres,relations,device in (
        ('2304.08485',4,'neurips','LLaVA VLM vision language model','architecture',
         'projection join multimodal','Show image and instruction as distinct inputs. Projection belongs to this architecture only.'),
        ('2301.12597',1,'icml','BLIP-2 VLM frozen vision language model','framework',
         'freeze align multimodal','Mark frozen parts separately from the learned interface. Never assume every VLM uses a Q-Former.'),
        ('1505.04597',3,'miccai','U-Net CNN convolution segmentation','architecture',
         'skip downsample upsample','Separate spatial extent, channels and skip connections. Do not infer pooling from convolution.'),
        ('2103.00020',2,'icml','CLIP image text encoder','architecture framework',
         'branch parallel compare retrieval','Both modalities narrow into a common scoring space. The taper does not specify vector length.'),
        ('2111.06377',1,'cvpr','Masked autoencoders vision','architecture',
         'mask reconstruct restore alignment','Slots for missing patches reappear at the decoder. Keep surviving token order visible.'),
        ('2202.05262',2,'neurips','Causal tracing language model','interpretability',
         'intervention restore compare layer','Match clean, corrupted and restored locations to the same coordinates. Keep measured effects separate.'),
        ('2305.10601',2,'neurips','Tree of Thoughts reasoning decision search','framework conceptual',
         'branch prune search compare','Compare search paths by what survives. Backtracking has a distinct direction.')):
        examples.append(dict(paper=f'https://arxiv.org/pdf/{paper}#page={page}',figure=1,venue=conf,
                             title=title,genres=genres,relations=relations,observation=device))
    cards=Path(__file__).resolve().parents[1]/'paper-figure-workflow/references/precedents.json'
    for row in read(cards):
        preview=root/'previews'/(row['id']+'.png')
        if preview.is_file():row['preview']=str(preview)
        examples.append(row)
    examples.extend(read(f) for f in sorted(notes.glob('*.json')))
    cache=root/'gallery.json'
    warning=None
    if refresh or catalog:
        need(not (refresh and catalog),'Choose one metadata source')
        try:
            if catalog:stream=Path(catalog).open('rb')
            else:
                from urllib.request import urlopen
                stream=urlopen(_GALLERY+'data/figures.json',timeout=12)
            with stream:rows=json.loads(stream.read(16*1024*1024+1))
            index=[]
            for item in rows:
                if not isinstance(item,dict) or not all(isinstance(item.get(k),str) for k in
                        ('paper','venue','title','pattern','image')):continue
                image=item['image']
                if not public(item['paper']) or not re.fullmatch(r'images/[\w./-]+',image) or '..' in image:continue
                index.append(dict(paper=item['paper'],title=item['title'][:300],venue=item['venue'],
                                  genres=item['pattern'],preview=_GALLERY+image))
            if not index:raise ValueError('Empty reference index')
            save(cache,index)
        except (OSError,ValueError,TypeError) as exc:
            warning='Index unavailable. Using previous local references. '+str(exc)[:100]
    gallery=read(cache) if cache.exists() else []
    from collections import Counter
    from math import log
    # Index titles once per batch. An author may relate very different objects
    # by the same operation without inheriting the paper's overall topic.
    titles=[words(row['title']) for row in gallery]
    df=Counter(w for title in titles for w in title)
    def identity(row):
        return row['paper'].split('#')[0].removesuffix('.pdf').rstrip('/')
    def shortlist(query,local=False):
        genres,relations,topics=(words(query[k]) for k in ('genres','relations','topics'))
        need(genres and relations and topics and query['purpose'],'Describe the paper and its visible dependencies first')
        seen={identity(dict(paper=spec['exclude']))} if spec.get('exclude') else set()
        ranked=[]
        for row in examples:
            overlap=words(row.get('relations','')) & relations
            match=words(row['title']) & topics
            if not (match or overlap):continue
            score=5*len(overlap)+2*len(match)+2*bool(words(row['genres']) & genres)+int(row['venue']==venue)
            ranked.append((score,row))
        leads=[]
        for row,title in zip(gallery,titles):
            match=title & topics
            if not match:continue
            weight=sum(log((1+len(gallery))/(1+df[k])) for k in sorted(match))
            leads.append((weight+2*bool(words(row['genres']) & genres)+int(row['venue']==venue),row))
        results=[]
        def take(rows,limit):
            for _,row in sorted(rows,key=lambda pair:-pair[0]):
                if len(results)>=limit:break
                if identity(row) in seen:continue
                seen.add(identity(row))
                results.append(row)
        take(ranked,2 if local else 3)
        take(leads,3 if local else 5)
        take(ranked,3 if local else 5)
        return results

    results=shortlist(profile)
    mechanism=desk/'issue'/'mechanism.json'
    graph=read(mechanism) if mechanism.is_file() and spec.get('modules') else {}
    nodes={n['id']:n for n in graph.get('nodes',[])}
    # Keep publisher text local. Index all candidates by the object's actual
    # connections, including alternatives with a shared external interface.
    evidence={a['id']:[a['page'],a['quote']] for a in graph.get('source_anchors',[])}
    modules={}
    settings=read(desk/'paper.json')
    style=settings['style']
    press=Plate(1,1,family=style['label'],title=style['title'])
    press.lettering=type_roles(settings)
    press.prepare_runs(style,[part.get('labels') for part in spec.get('modules',{}).values()])
    for key,part in spec.get('modules',{}).items():
        query={k:part.get(k,v) for k,v in profile.items()}
        if 'source' in part:excerpt(desk,{},part['source'],key)
        members=part.get('nodes',[])
        for branch,view in part.get('variants',{}).items():
            excerpt(desk,{},view['source'],key+'/'+branch)
        edge_groups={'inputs':[],'within':[],'outputs':[]}
        for e in graph.get('dependencies',[]):
            a,b=e['source'] in members,e['target'] in members
            if not (a or b):continue
            edge_groups['within' if a and b else 'outputs' if a else 'inputs'].append(
                {k:e[k] for k in ('id','source','action','signal','target')})
        # Display the real cost of a word before allocating space for the marks.
        # The final caption resolves again with the selected study's lettering.
        widths={}
        if part.get('labels'):
            for slot,label in part['labels'].items():
                if 'runs' in label:
                    if label.get('source'):excerpt(desk,{},label['source'],key+'/'+slot)
                    widths[slot]=[round(press.typeset(label,press.lettering['body'],label.get('role')=='title'),2)]
                    continue
                widths[slot]=[round(press.width(form,serif=label.get('role')=='title'),2)
                              for form in label['forms']]
        for obj in part.get('witnesses',{}).values():
            for field,states in obj['fields'].items():
                for view in states.values():
                    excerpt(desk,{},view['source'],key+'/'+field)
        sketches={}
        for member in members if nodes else []:
            arrows=[e for group in edge_groups.values() for e in group]
            incoming=[e for e in arrows if e['target']==member]
            outgoing=[e for e in arrows if e['source']==member]
            # Preserve joint inputs and all possible destinations. Semantics
            # (alternatives vs. parallel work) remain the author's reading.
            sketches[member]=dict(
                contrast=dict(inputs=incoming,outputs=outgoing,
                              source=nodes[member].get('description','')),
                receives=[e['signal'] for e in arrows if e['target']==member],
                sends=[e['signal'] for e in arrows if e['source']==member],
                operations=[dict(owner=member,anchor=a,source=evidence[a])
                            for a in nodes[member]['source_anchors'] if a in evidence])
        modules[key]=dict(part,ports=edge_groups,widths_pt=widths,sketches=sketches,
            anchors={k:nodes[k]['source_anchors'] for k in members if nodes},
            examples=shortlist(query,True))
    # Preview the cross-module reading at print size before designing the local views.
    # The author chooses the question, order and words. No domain templates.
    threads={}
    for name,part in modules.items():
        for slot,label in part.get('labels',{}).items():
            if label.get('thread') and 'runs' in label:
                threads.setdefault(label['thread'],[]).append(dict(
                    module=name,label=slot,runs=label['runs'],
                    width_pt=part['widths_pt'][slot][0],source=label.get('source')))
    # Reviewed choices are authored locally after opening the cited figure. A
    # catalogue title alone never contributes a mark, fact, or binding.
    selections=spec.get('use',[])
    for selection in selections:
        need(public(selection['paper']) and selection.get('figure') and selection.get('borrow')
             and selection.get('avoid'),'Name the public figure, transferable relation and possible false inference')
    # A measurement and a removable appearance can coexist in one module.
    # Only explicitly public art direction can leave this desk, never the
    # source, the mechanism description or text in a figure.
    from .asset_policy import slot_kind
    appearances={}
    for module,part in modules.items():
        for key,idea in part.get('appearances',{}).items():
            if idea.get('allow_generation') is not True:continue
            node=idea['node']
            need(node in part['nodes'] and key not in appearances,'Bind each appearance to one local owner')
            slot=dict(asset_kind='concept_icon',allow_generation=True,
                      semantic_subject=idea['public_subject'])
            slot_kind(slot,key)
            appearances[key]=dict(slot,id=key,mechanism_node_ids=[node],
                                  purpose=idea['purpose'],min_size_pt=idea['min_size_pt'])
    result=dict(profile=profile,figure=figure,venue=venue,modules=modules,appearances=appearances,examples=results,use=selections,
                finishes=spec.get('finishes',{}) if selections else {})
    if threads:result['threads']=threads
    from .figure_brief import save_brief
    from .interior import prepare
    brief=prepare(spec.get('brief',{}),result)
    prompt_path=save_brief(desk,settings,result,brief)
    if 'flow' in brief and brief.get('mode','draw') in ('draw','revise'):
        result['flow']=brief['flow']
    result['task_prompt_sha256']=hashlib.sha256(Path(prompt_path).read_bytes()).hexdigest()
    save(path,result)
    # Each entry is a design question, not a prescribed pictogram.
    pending={key:part.get('nodes',[]) for key,part in modules.items()
             if not part.get('appearances') and not part.get('native_reason')}
    from .method_quality import design_questions, representation_audit
    plans, questions=representation_audit(modules)
    explore={}
    for key,part in modules.items():
        # Seek a different subject with the same operation. No manuscript text
        # is sent out, and a candidate is never silently promoted to a source.
        terms=words(part.get('topics',profile['topics']))
        relations=words(part.get('relations',profile['relations']))
        used={identity(row) for row in part['examples']}
        if spec.get('exclude'):used.add(identity(dict(paper=spec['exclude'])))
        other=[]
        for row in examples:
            common=words(row.get('relations','')) & relations
            if not common or identity(row) in used or words(row['title']) & terms:continue
            other.append(dict(paper=row['paper'],figure=row['figure'],title=row['title'],
                              shared=sorted(common),observation=row.get('observation','')))
            used.add(identity(row))
        explore[key]=dict(design_questions({**profile,**part}),analogies=sorted(other,key=lambda r:-len(r['shared']))[:2])
    advice = {}
    if brief.get('mode','draw') in ('draw','revise','prompt') and (
            'flow' in brief or any(g in ('architecture','framework','method') for g in profile.get('genres',[]))):
        # Provide the automatic directions even when replaying a pre-V8 prompt.
        from .motif_review import instructions
        from .figure_brief import _quote
        advice['illustration_prompt'] = '\n'.join(instructions(brief.get('flow',{}).get('illustration'), _quote))
    return dict(status='pass',task_prompt=prompt_path,**advice,notes=len(examples),indexed=len(gallery),warning=warning,
                visual_plans=plans,visual_questions=questions,explore=explore,
                source=_GALLERY+'data/figures.json' if gallery else None,
                modules={k:[r.get('id',r['title']) for r in v['examples']] for k,v in modules.items()},
                sketch_inputs={k:list(v['sketches']) for k,v in modules.items()},
                contrasts={n:dict(inputs=[e['id'] for e in z['contrast']['inputs']],
                                  outputs=[e['id'] for e in z['contrast']['outputs']])
                           for part in modules.values() for n,z in part['sketches'].items()},
                artwork=list(appearances),consider=pending,**({'threads':threads} if threads else {}),
                file=str(path),candidates=results if not selections else [],adopted=len(selections),
                next=('Separate removable carriers from exact states in consider. Add public appearances or a native_reason.' if pending else
                      'Reserve appearances on their owning nodes before drawing. Run figures direct for the host image_requests.' if appearances else
                      'Compose an original study using the selected finishes.') if selections else
                'Inspect the figures and a contrasting example. Rerun with use and optional finishes. Only observation records were seen, gallery titles are unverified leads.')
