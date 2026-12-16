"""Point-space primitives for authored drawings. No topic, layout or palette lookup."""
import math
import re
from itertools import combinations
from functools import lru_cache
from xml.sax.saxutils import escape
from .review_contracts import need
from .concept_batch import svg, group
from .divergence import vector, signature, distance, raster, remove
from .scientific_typesetting import Lettering, face, _path
from .logic_layout import parallel_routes

GRAMMAR = """Draw in print points, origin top left. Use JSON lists of arbitrary primitives, no code, no external files. Colors are 6-digit hex or "none". Numeric positions. Every primitive starts with ONE of:
["r",x,y,width,height,fill,stroke,cornerRadius]
["c",cx,cy,radius,fill,stroke]
["d","SVG path data",fill,stroke,strokeWidth]
["l",stroke,strokeWidth,x1,y1,x2,y2,...] polyline
["a",stroke,strokeWidth,x1,y1,x2,y2,...] polyline with a 5pt arrowhead at final point
["t",centerX,baselineY,"short label",size,ink] centered on x, baseline y, optional final "bold" or "serif". Use plain Unicode, no LaTeX. Allow 0.57em per letter and ~1.35em baseline spacing. Avoid uncommon glyphs. Strict JSON, no markdown. No scripts or tools."""
def num(v):
    need(type(v) in (int,float) and math.isfinite(v) and abs(v)<=5000, 'Bad point coordinate')
    return v

def ink(x):
    if x == 'none':
        return x
    need(isinstance(x,str) and re.fullmatch('#?[0-9a-fA-F]{6}',x),'Bad color '+str(x)[:18])
    return '#'+x.lstrip('#')

def overlap(a,b):
    return min(a[2],b[2])-max(a[0],b[0]), min(a[3],b[3])-max(a[1],b[1])

@lru_cache(maxsize=16)
def font(key):
    return Lettering(key)

def label(s,style,size,x,y,weight,i,color,sketch):
    if weight in ('regular','sans','plain'):weight='normal'
    need(weight in ('bold','serif','normal') and isinstance(s,str) and s.strip(),
         'Use nonempty t(x,y,text,size,color,optional bold/serif) at '+str((x,y,s,weight))[:84])
    x,y,size=num(x),num(y),num(size)
    need(size>0,'Bad font size')
    key=face(style['title'] if weight=='serif' else style['label'],weight=='bold')
    import unicodedata
    f=font(key)
    runs=[]
    try:
        glyphs=list(f.run(s,size))
    except ValueError:
        f=font('STIXTwoMath-Regular')
        try:
            glyphs=list(f.run(s,size))
        except ValueError:
            # If a Unicode sub/superscript is absent, use its base glyph
            # at a scaled baseline. Never drop or substitute an unknown symbol.
            glyphs=None
            for ch in s:
                parts=unicodedata.decomposition(ch).split()
                script=len(parts)==2 and parts[0] in ('<sub>','<super>')
                letter=chr(int(parts[1],16)) if script else ch
                em=size*.74 if script else size
                shift=(.22 if parts[0]=='<sub>' else -.38)*size if script else 0
                for _,glyph,advance in f.run(letter,em):
                    runs.append((ch,glyph,advance,em,shift))
    if glyphs is not None:
        runs=[(c,g,w,size,0)for c,g,w in glyphs]
    length=sum(t[2]for t in runs)
    at=x-length/2
    paths=[];bounds=[]
    for ch,g,w,em,shift in runs:
        scale=em/f.em
        if not ch.isspace():
            path,bb=_path(g.draw,(scale,0,0,-scale,at,y+shift))
            if bb:
                paths.append(path);bounds.append(bb)
        at+=w
    need(bounds,'Empty label')
    box=[fn(bb[j]for bb in bounds)for j,fn in enumerate([min,min,max,max])]
    mark='label-'+str(i)
    live=(f'<text id="{mark}" x="{x}" y="{y}" text-anchor="middle" font-family="{escape(f.name)}" '
          f'font-size="{size}" font-weight="{"bold" if weight=="bold" else "normal"}" '
          f'textLength="{length:.3f}" fill="{color}">{escape(s)}</text>')
    return live,group(mark,f'<path fill="{color}" d="{" ".join(paths)}"/>'),dict(text=s,pt=size,box=box)

def shape(cmd,arrows):
    op,*args=cmd
    if op=='r':
        x,y,w,h,fill,stroke,*rest=args
        rx=num(rest[0]) if rest else 0
        need(num(w)>0 and num(h)>0 and rx>=0,'Invalid rectangle')
        attr=f'rect x="{num(x)}" y="{num(y)}" width="{w}" height="{h}" rx="{rx}"'
    elif op=='c':
        x,y,r,fill,stroke=args
        need(num(r)>0,'Invalid radius')
        attr=f'circle cx="{num(x)}" cy="{num(y)}" r="{r}"'
    elif op=='d':
        d,fill,stroke,weight=args
        need(isinstance(d,str) and 0<len(d)<4096 and re.fullmatch('[MmZzLlHhVvCcSsQqTtAaEe0-9 .,+-]+',d),'Invalid path')
        attr=f'path d="{d}" stroke-width="{num(weight)}"'
    else:
        need(op in ('l','a'),'Unknown primitive '+str(op))
        stroke,width,*p=args
        need(len(p)>=4 and len(p)%2==0 and .4<=num(width)<=12,'Bad polyline '+str(cmd)[:99])
        pts=list(zip(map(num,p[::2]),map(num,p[1::2])))
        tip=''
        if op=='a':
            a,b=pts[-2];x,y=pts[-1]
            length=math.dist(pts[-2],pts[-1])
            need(length>=5,'Arrow too short')
            arrows.append(dict(id='route'+str(len(arrows)+1),points=list(pts),width=width))
            u=(x-a)/length;v=(y-b)/length
            pts[-1]=x-3*u,y-3*v
            tip=f'<path d="M{x} {y} L{x-5*u-2.6*v} {y-5*v+2.6*u} L{x-5*u+2.6*v} {y-5*v-2.6*u} Z" fill="{ink(stroke)}"/>'
        coords=' '.join(f'{x},{y}' for x,y in pts)
        return f'<polyline points="{coords}" fill="none" stroke="{ink(stroke)}" stroke-width="{width}"/>'+tip
    return f'<{attr} fill="{ink(fill)}" stroke="{ink(stroke)}"/>'

def prose_label(s):
    """Count words in prose, never count delimiter/operator spacing as words in math."""
    if len(s)>39 or '\n' in s:return True
    if len(s.split())<=6:return False
    # A short draw and decision can share one mathematical line. Every clause
    # must be symbolic, with at most one short local name before its predicate.
    clauses=re.split(r'[;；]',s)
    if 1<=len(clauses)<=2 and all(re.fullmatch(
        r'\s*(?:[^\W\d_]{1,8}\s*[:：]\s*)?[a-zA-Zα-ωΑ-Ω]\w{0,2}\s*(?:[~∼=<>≤≥≈≠]|[<>]=)\s*'
        r'(?:[a-zA-Zα-ωΑ-Ω]{1,4}[([]|[+−\-]?\d|[a-zA-Zα-ωΑ-Ω]\b)[\w+()|,\-−*/×·.₀-₉{}⁺⁻\[\] ]*',
        term) and not re.search(r'\w+\s+[a-zA-Z]{2}',term) for term in clauses):
        return False
    if not re.search(r'[=≡≈<>≤≥∼→∝]',s):return True
    if not re.fullmatch(r'[\w\s+()|,\-−*/×·.=≡≈<>≤≥∼→∝₀-₉{}⁺⁻\[\]]+',s):return True
    if len(re.findall(r'[^\W\d_]{2,}',s))>2 or len(re.findall('[A-Za-z]{7,}',s))>0:return True
    return not (re.search(r'[^\W\d_][₀-₉]*\s*\(',s) or
                all(len(t)==1 for t in re.findall(r'[^\W\d_]+',s)))


def draw(w,h,groups,style,*,sketch=False,check_rules=True,check_notes=True,detail_range=None):
    from .flow import check_tiers
    need(48<=num(h)<=min(2*w,780) and 72<=num(w)<=1300, 'Bad paper extent')
    need(isinstance(groups,dict) and groups and all(re.fullmatch('[a-zA-Z][A-Za-z0-9_]{0,39}',k)for k in groups),'Bad group id')
    live=[];out=[];labels=[];arrows=[];problems=[];rules=[]
    for name,rows in groups.items():
        a=[];b=[]
        need(isinstance(rows,list) and 0<len(rows)<=520,'Empty or oversized group')
        for row in rows:
            need(isinstance(row,list) and row, 'Drawing rows must be arrays')
            if row[0]=='t':
                _,x,y,s,size,color,*weight=row
                lt,ot,item=label(s,style,size,x,y,weight[0] if weight else 'normal',len(labels),ink(color),sketch)
                labels.append(item)
                a.append(lt);b.append(ot)
            else:
                el=shape(row,arrows);a.append(el);b.append(el)
                if row[0]=='l' and check_rules:
                    rules.append(dict(points=list(zip(row[3::2],row[4::2])),width=row[2],name=name))
        if detail_range and detail_range[0]==name:
            _,start,end,anchor=detail_range
            need(0<=start<end<=len(rows),'Missing member for local review')
            for marks in (a,b):
                marks[start:end]=[group(anchor,*marks[start:end])]
        live.append(group(name,*a));out.append(group(name,*b))
    editable=svg(w,h,*live);raw=svg(w,h,*out)
    vector(raw);vector(editable)
    if not sketch:
        need(labels,'Missing direct labels')
        for item in labels:
            s=item['text']
            if item['pt']<max(9,min(11,(style.get('body_pt') or 10)*.86)):
                problems.append('Small lettering: '+s)
            if prose_label(s):
                problems.append('Replace prose by direct labels: '+s)
            x,y,u,v=item['box']
            if min(x,y,w-u,h-v)<-.1:
                problems.append('outside '+item['text'])
        for a,b in combinations(labels,2):
            if min(overlap(a['box'],b['box']))>.5:
                problems.append('overlap '+a['text']+' / '+b['text'])
        for arrow in arrows+rules:
            for a,b in zip(arrow['points'],arrow['points'][1:]):
                for item in labels:
                    import fitz
                    box=fitz.Rect(item['box'])
                    if box.intersects(fitz.Rect(min(a[0],b[0])-.4,min(a[1],b[1])-.4,max(a[0],b[0])+.4,max(a[1],b[1])+.4)):
                        count=math.ceil(math.dist(a,b))
                        if any(fitz.Point(a[0]+(b[0]-a[0])*j/count,a[1]+(b[1]-a[1])*j/count) in box for j in range(count+1) if count):
                            problems.append(arrow.get('name','arrow')+' through '+item['text'])
        try:
            check_tiers(editable)
        except ValueError as error:
            def name(m):
                return repr(labels[int(m[1])]['text'])
            problems.append(re.sub(r'label-(\d+)',name,str(error)))
        if check_notes and margin_notes(labels,h):
            problems.append('Stacked explanation: '+str(margin_notes(labels,h)))
        need(not problems,'; '.join(dict.fromkeys(problems))[:540])
    return raw,editable,dict(labels=labels,arrows=len(arrows),parallel=parallel_routes(arrows))

def object_proof(raw, ids):
    """Render the scientific marks alone. Containers and wires cannot serve as state witnesses."""
    from .communication import strip_labels, png
    from PIL import ImageChops
    tree=strip_labels(raw)
    need(isinstance(ids,list) and len(ids)>=2 and all(isinstance(i,str) and i for i in ids)
         and len(set(ids))==len(ids),'Name distinct visible states')
    groups=[]
    def retain(node):
        for el in list(node):
            if el.get('id') in ids:
                groups.append(el)
            elif el.tag.split('}')[-1]=='g' and retain(el):
                continue
            else:
                node.remove(el)
        return len(node)>0
    retain(tree)
    need(len(groups)==len(ids) and {el.get('id') for el in groups}==set(ids),
         'Missing object group or nested states')
    # Make line-only or frame-only certificates fail. Contiguous fields of
    # small samples, points or cells can legitimately encode an object.
    w,h=map(float,tree.get('viewBox').split()[2:])
    full=raster(tree,680)
    evidence={}
    for child in groups:
        name=child.get('id')
        marks=[x for x in child.iter() if x.tag.split('}')[-1] in ('rect','circle','ellipse','path','polygon','line','polyline')]
        actual=[e for e in marks if e.tag.split('}')[-1]!='rect' or float(e.get('width'))*float(e.get('height'))<w*h*.015]
        need(len(actual)>=2, 'State needs internal marks, not an empty frame: '+name)
        diff=ImageChops.difference(full,raster(remove(tree,name),680)).convert('L')
        pixels=sum(diff.histogram()[22:])
        need(pixels>=50,'Invisible object: '+name)
        evidence[name]=pixels
    return png(full),evidence

def margin_notes(labels,height):
    """Catch explanatory stacks split over several labels, not normal axes or a title."""
    rows=[]
    for tag in labels:
        box=tag.get('box')
        if not box:continue
        s=tag['text']
        if len(s.split())<3 and len(re.findall(r'[\u3400-\u9fff]',s))<7:continue
        left,top,right,bottom=box
        y=(top+bottom)*.5
        if y<height*.18 or y>height*.89:
            rows.append((y,(left+right)*.5,tag['pt'],s))
    # Paragraphs also occur inside a frame. Require a continuous run of long,
    # horizontally registered text, not two short object labels.
    lines=sorted(((r['box'][1]+r['box'][3])/2,(r['box'][0]+r['box'][2])/2,r['pt'],r['text'])
        for r in labels if r.get('box') and (len(r['text'].split())>=3 or
        len(re.findall(r'[㐀-鿿]',r['text']))>=7))
    for i,(y,x,pt,a) in enumerate(lines):
        nearby=[a]
        for v,u,em,b in lines[i+1:]:
            if v-y>2.3*max(pt,em):break
            if abs(u-x)<.65*pt and v-y>.75*pt:
                nearby.append(b)
                y=v
                if len(nearby)>=4 and (sum(len(s.split()) for s in nearby)>=15 or
                    len(re.findall(r'[㐀-鿿]',''.join(nearby)))>=31):return nearby
    rows.sort()
    for (y,x,pt,a),(v,u,em,b) in zip(rows,rows[1:]):
        if (abs(x-u)<.65*pt and .8*pt<v-y<2.25*max(pt,em) and
                (len(a.split())+len(b.split())>=8 or len(re.findall(r'[\u3400-\u9fff]',a+b))>=17)):
            return [a,b]
    return []


def print_report(page,body,labels=None):
    """Independent of how the original SVG expressed a box or a label.
    Pass a de-lettered page + measured runs for outlined artwork.
    """
    if labels is None:
        labels=[dict(box=s['bbox'],text=s['text'],pt=s['size'])
                for b in page.get_text('dict',flags=0)['blocks']for l in b.get('lines',[])
                for s in l['spans'] if s.get('text','').strip()]
    min_pt=max(9,min(11,(body or 10)*.86))
    tiny=[s['text'] for s in labels if s['pt']<min_pt-.01 and len(s['text'].strip())>=3]
    prose=[s['text'] for s in labels if prose_label(s['text'])]
    area=abs(page.rect)
    panels=details=0
    faces=[];incisions=[]
    for path in page.get_drawings():
        rect=path['rect']
        ops=[x[0]for x in path['items']]
        if abs(rect)>.98*area:
            continue
        box=(ops==['re'] or (len(ops) in (4,5) and set(ops)=={'l'}) or
             (ops.count('c')==4 and ops.count('l')>=3))
        if box and rect.width>=18 and rect.height>=14:
            panels+=1
            if path.get('fill') and max(rect.width,rect.height)<=.22*page.rect.width:
                faces.append(rect)
        elif min(rect.width,rect.height)>=2.5 and (box or 'c' in ops or len(ops)>3):
            details+=1
        elif ops==['l'] and max(rect.width,rect.height)>=5 and path.get('color'):
            incisions.append(rect)
    # Small filled objects with multiple inset cuts in two directions retain
    # information without lettering. A frame, row divider or underline does not.
    for face in faces:
        axes=set()
        for b in incisions:
            if min(b.x0-face.x0,b.y0-face.y0,face.x1-b.x1,face.y1-b.y1)>=.7:
                if b.width>.35*face.width and b.height<1:axes.add(0)
                if b.height>.35*face.height and b.width<1:axes.add(1)
        if len(axes)==2:details+=1
    flags=[]
    if tiny:flags.append('small_labels')
    if prose:flags.append('explanatory_lines')
    if margin_notes(labels,page.rect.height):flags.append('stacked_notes')
    if panels>=4 and details<2:flags.append('frame_only')
    return dict(flags=flags,panels=panels,internal_marks=details,minimum=min_pt,
                tiny=tiny[:4],prose=prose[:4])

def enforce_print(report):
    need(not report['flags'],'Rework visible objects or lettering: '+','.join(report['flags'])+
         ('; draw the object itself, especially the detail and its changed state, with meaningful paths, contour and interior parts. Boxes with titles and dividers alone are inadequate.' if 'frame_only' in report['flags'] else ''))

def validate_decision(record,role):
    from .communication import concrete
    need(isinstance(record,dict) and record.get('decision') in ('PASS','REVISE'),'Invalid judgment')
    concrete(record,('change','loss','misread','art','type','alternative'))
    need(isinstance(record.get('fixes'),list),'Need concrete fixes or an empty list')
    checks=record.get('tests')
    expected={'logic','survives','route','letters','composition','color','fidelity'}
    need(isinstance(checks,dict) and set(checks)==expected and all(type(v)==bool for v in checks.values()),
         'Every dimension needs its own verdict')
    if record['decision']=='PASS':
        need(all(checks.values()) and not record['fixes'],'An unresolved objection vetoes acceptance: '+role)
    else:
        need(record['fixes'],'Explain the veto')

def workflow_read(row, role, geometry, native):
    """Apply the study vetoes to both submitted canvases and final method plates."""
    import fitz
    import json
    from .communication import strip_labels
    from xml.etree import ElementTree as ET
    art=row['studio'].get('method_read',{})
    validate_decision(art,role)
    need(art['decision']=='PASS','Unresolved method review')
    ids=art.get('states')
    need(ids and row['focus'] in ids,'Focus must be a demonstrable object state')
    object_proof(geometry,ids)
    info=json.loads(native.with_name('lettering.json').read_text())
    editable=ET.parse(native.with_name('editable.svg'))
    labels=[dict(text=''.join(el.itertext()),
                 pt=info.get('roles',{}).get(el.get('id'),{}).get('pt',info['label_pt']))
            for el in editable.iter() if el.tag.split('}')[-1]=='text']
    need(labels and len(labels)==info['labels'],'Missing measured labels')
    plain=ET.tostring(strip_labels(native.read_text()))
    # Use the editable anchor and actual artwork scale for margin screening.
    with fitz.open(stream=native.read_bytes(),filetype='svg') as full:
        for item,node in zip(labels,[e for e in editable.iter() if e.tag.split('}')[-1]=='text']):
            coords=node.get('x'),node.get('y')
            if all(coords) and all(re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?',x)for x in coords):
                x,y=map(float,coords)
                factor=full[0].rect.width/float(editable.getroot().get('viewBox').split()[2])
                item['box']=[x*factor,y*factor-item['pt'],x*factor,y*factor]
    with fitz.open(stream=plain,filetype='svg') as doc:
        enforce_print(print_report(doc[0],info['body_pt'],labels))
