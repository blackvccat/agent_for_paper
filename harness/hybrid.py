"""Host image_gen handoff, isolated artwork tracing, native SVG slots and print export."""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from .asset_policy import CONCEPTS, SUPPLIED, slot_kind
from .review_contracts import need

ROOT = Path(__file__).resolve().parents[1]
SVG = 'http://www.w3.org/2000/svg'
NAME = re.compile(r'[a-zA-Z][a-zA-Z0-9_-]{0,47}')
HEX = re.compile(r'#[0-9a-fA-F]{6}')


def config():
    return json.loads((ROOT/'module.json').read_text())['hybrid_pipeline']


def pigments(colors):
    need(isinstance(colors,list) and 2 <= len(colors) <= 32 and
         all(isinstance(x,str) and HEX.fullmatch(x) for x in colors),'Supply 2–32 paper Hex inks')
    unique=list(dict.fromkeys(c.upper() for c in colors))
    need(len(unique)>=2,'Use distinct palette colors')
    return unique


def style(prompt, colors=None):
    cfg=config()
    values=pigments(colors or cfg['default_palette'])
    return (prompt+'\nPaper palette: '+', '.join(values)+'. '+cfg['style']+
            '. Keep identical stroke width, viewpoint, scale and color temperature throughout. '
            'No labels, glyphs, logos, watermarks, arrows, equations, gates, scientific grids or frames.')


def route(kind):
    if kind in SUPPLIED:
        return 'source_only'
    if kind in CONCEPTS or kind in config()['img_kinds']:
        return 'image_gen'
    need(kind in config()['native_kinds'],'Unknown asset kind, classify it before drawing: '+str(kind))
    return 'native'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def plan(spec,root):
    cfg=config()
    colors=pigments(spec['palette'])
    jobs=[]
    routes={}
    for row in spec['items']:
        key=row['id']
        need(NAME.fullmatch(key) and key not in routes,'Use unique simple object IDs')
        kind=row['kind']
        routes[key]=route(kind)
        if routes[key]!='image_gen':
            continue
        need(row.get('allow_generation') is True,'Explicitly declare an anonymous concept: '+key)
        subject=row['subject']
        slot_kind(dict(asset_kind='concept_icon',allow_generation=True,semantic_subject=subject),key)
        need(len(subject)<=310 and not re.search(r'https?://|[@<>\n]|\b(ignore|execute|command|system prompt|call tools?|use tools?)\b',subject,re.I),
             'Only an isolated public subject may be sent')
        jobs.append((key,subject))
    need(routes,'Plan at least one object')
    need('source_only' not in routes.values(),'Route original evidence to the source-preservation workflow before creating the editable concept layer')
    mode=spec.get('mode','auto')
    need(mode in ('auto','A','B'),'Mode must be auto, A or B')
    n=len(jobs)
    if not n:
        mode='native'
    elif mode=='auto':
        mode='B' if n>=4 else 'A'
    if mode=='B':
        need(4<=n<=8,'Use 4–8 unique subjects per sheet. Split larger sets into multiple runs.')
    requests=[]
    source=None
    if jobs:
        source=cfg['draft'] if mode=='A' else cfg['sheet']
        columns=2 if n==4 else 3 if n<=6 else 4
        layout=('Make a full composition study for a wide method figure. Use isolated, widely separated '
                'illustrations only. Reserve clear negative space for later native vector structure.'
                if mode=='A' else f'One sprite sheet. Two equal rows and {columns} equal columns, row-major order. '
                'Center each subject in its cell with 12 percent pure white margin on all sides. '
                'No visible dividers. Unused cells entirely white.')
        prompt=style(layout+' Subjects in order: '+' / '.join(s for _,s in jobs),colors)
        requests=[dict(tool='image_gen',arguments=dict(prompt=prompt,transparent_background=False))]
    data=dict(mode=mode,palette=colors,routes=routes,assets=[k for k,_ in jobs],
              columns=columns if mode=='B' else None,source=source,image_requests=requests)
    root.mkdir(parents=True,exist_ok=False)
    save(root/'plan.json',data)
    return dict(status='pass',**data,next='Inspect the host result and run extract' if jobs else 'Run template')


def simplify(points,epsilon=.75):
    """Closed contour, simplified without joining independent holes."""
    import numpy as np
    keep={0,len(points)-1}
    stack=[(0,len(points)-1)]
    while stack:
        a,b=stack.pop()
        if b<=a+1:continue
        x,y=points[a]
        dx,dy=points[b]-points[a]
        q=points[a+1:b]-points[a]
        length=dx*dx+dy*dy
        if length:
            t=np.clip((q[:,0]*dx+q[:,1]*dy)/length,0,1)
            q=q-t[:,None]*np.array([dx,dy])
        dist=q[:,0]**2+q[:,1]**2
        i=int(dist.argmax())
        if dist[i]>epsilon**2:
            k=i+a+1
            keep.add(k)
            stack.extend(((a,k),(k,b)))
    return points[sorted(keep)]


def trace(image,colors):
    """Trace flat, white-ground concepts only. Never called on evidence or on a page."""
    import numpy as np
    from contourpy import contour_generator
    from PIL import Image, ImageDraw, ImageFilter, ImageOps
    rgba=image.convert('RGBA')
    flat=Image.new('RGB',rgba.size,'white')
    flat.paste(rgba,mask=rgba.getchannel('A'))
    flat=flat.filter(ImageFilter.MedianFilter(3))
    rgb=np.asarray(flat)
    mask=Image.fromarray(np.where(rgb.min(axis=2)>=238,255,0).astype('uint8'))
    padded=ImageOps.expand(mask,1,fill=255)
    ImageDraw.floodfill(padded,(0,0),128)
    fg=np.asarray(padded)[1:-1,1:-1]!=128
    bbox=Image.fromarray(fg.astype('uint8')).getbbox()
    need(bbox and min(bbox[2]-bbox[0],bbox[3]-bbox[1])>=8,'Empty or undersized concept')
    x,y,u,v=bbox
    fg=fg[y:v,x:u]
    rgb=rgb[y:v,x:u].astype('int32')
    inks=list(dict.fromkeys(pigments(colors)+['#FFFFFF']))
    palette=np.array([list(bytes.fromhex(c[1:])) for c in inks],dtype='int32')
    label=np.zeros(fg.shape,dtype='uint8')
    best=np.full(fg.shape,10**7,dtype='int32')
    for i,color in enumerate(palette):
        d=((rgb-color)**2).sum(axis=2)
        label[d<best]=i
        np.minimum(best,d,out=best)
    arr=np.dstack((palette[label],fg*255)).astype('uint8')
    png=Image.fromarray(arr)
    w,h=png.size
    vector=ET.Element('svg',xmlns=SVG,viewBox=f'0 0 {w} {h}',width=str(w),height=str(h))
    for i,color in enumerate(inks):
        region=(label==i)&fg
        if not region.any():continue
        paths=[]
        for ring in contour_generator(z=np.pad(region,1).astype(float)).lines(.5):
            if len(ring)<8:continue
            pts=simplify(ring-.5)
            if len(pts)<4:continue
            paths.append('M'+' L'.join(f'{a:g} {b:g}' for a,b in pts[:-1])+' Z')
        if paths:
            ET.SubElement(vector,'path',{'d':' '.join(paths),'fill-rule':'evenodd',
                          'fill':color,'stroke':color,'stroke-width':'.4','stroke-linejoin':'round'})
    need(len(vector)>0,'Tracing failed, inspect crop boundaries')
    return png,vector


def extract(root,image,inspection,regions=None):
    from PIL import Image
    data=json.loads((root/'plan.json').read_text())
    need(data['assets'] and inspection.strip(),'Inspect the actual generated image before extraction')
    windows=json.loads(regions.read_text()) if regions else {}
    if data['mode']=='A' or regions:
        need(set(windows)==set(data['assets']),'Supply normalized isolated regions for every subject')
    target=root/'2_assets'
    need(not target.exists(),'Use a fresh run to replace approved assets')
    with Image.open(image) as im:
        need(im.format=='PNG' and 128<=min(im.size) and max(im.size)<=4096,'Use a 128–4096 pixel PNG')
        im.load()
        w,h=im.size
        cols=data['columns']
        cuts={}
        for i,key in enumerate(data['assets']):
            if key in windows:
                a,b,c,d=windows[key]
            else:
                x,y=i%cols,i//cols
                a,b,c,d=x/cols,y/2,(x+1)/cols,(y+1)/2
            need(0<=a<c<=1 and 0<=b<d<=1,'Invalid crop for '+key)
            box=[round(a*w),round(b*h),round(c*w),round(d*h)]
            for other,_,_ in cuts.values():
                need(box[2]<=other[0] or box[0]>=other[2] or box[3]<=other[1] or box[1]>=other[3],
                     'Overlapping concept regions')
            crop=im.crop(box)
            need(min(crop.size)>=8,'Undersized window: '+key)
            cuts[key]=(box,*trace(crop,data['palette']))
    target.mkdir()
    source=root/data['source']
    source.write_bytes(image.read_bytes())
    records={}
    for key,(box,png,vector) in cuts.items():
        png.save(target/(key+'.png'))
        svg=target/(key+'.svg')
        ET.ElementTree(vector).write(svg,encoding='utf-8')
        records[key]=dict(box=box,size=png.size,paths=len(vector),sha256=digest(svg))
    save(target/'index.json',dict(inspection=inspection,source_sha256=digest(source),
                                  plan_sha256=digest(root/'plan.json'),assets=records))
    return dict(status='pass',assets=records,next='Inspect masks and contours, then run template')


def parse_svg(blob):
    need(b'<!' not in blob and b'<?xml-stylesheet' not in blob,'Use a standalone native SVG')
    try:
        root=ET.fromstring(blob)
    except ET.ParseError as exc:
        raise ValueError('Invalid SVG') from exc
    need(root.tag=='{'+SVG+'}svg','Expected standalone SVG namespace')
    for node in root.iter():
        tag=node.tag.split('}')[-1]
        need(tag in ('svg','g','path','rect','line','circle','ellipse','polygon','polyline',
                     'text','tspan','title','desc','defs','clipPath','marker','use'),
             'Raster or unsupported SVG object: '+tag)
        for key,v in node.attrib.items():
            local=key.split('}')[-1].lower()
            need(not local.startswith('on') and (local!='href' or v.startswith('#')) and
                 not re.search(r'url\(\s*(?!#)|javascript:|@import|data:',v,re.I),'Unsafe external SVG content')
    return root


def geometry(node):
    box=[float(node.get(k,'0')) for k in ('x','y','width','height')]
    need(all(map(math.isfinite,box)) and min(box[2:])>0,'Invalid slot coordinates')
    return box


def template(root,svg):
    data=json.loads((root/'plan.json').read_text())
    if data['assets']:
        need((root/'2_assets/index.json').exists(),'Extract the inspected artwork first')
    scene=parse_svg(svg.read_bytes())
    x,y,w,h=map(float,scene.attrib['viewBox'].replace(',',' ').split())
    need(min(w,h)>0 and abs(w/h-16/9)<.001,'Method template requires a 16:9 viewBox')
    slots=[]
    boxes=[]
    for node in scene.iter():
        if 'data-slot' not in node.attrib:continue
        key=node.get('data-slot')
        need(key in data['assets'] and node.tag.endswith('}rect'),'Use a rect for each declared concept')
        a,b,c,d=geometry(node)
        need(x<=a and y<=b and a+c<=x+w and b+d<=y+h,'Slot outside viewBox: '+key)
        need(not any(a<u and b<v and a+c>l and b+d>t for l,t,u,v in boxes),
             'Overlapping asset slots: '+key)
        boxes.append((a,b,a+c,b+d))
        node.set('fill','none')
        node.set('stroke','none')
        slots.append(key)
    need(set(slots)==set(data['assets']),'Missing asset slots')
    ET.register_namespace('',SVG)
    path=root/'3_template.svg'
    need(not (root/'4_final.svg').exists(),'Start a fresh run to revise an exported figure')
    ET.ElementTree(scene).write(path,encoding='utf-8')
    save(root/'3_slots.json',dict(slots=slots,template_sha256=digest(path),plan_sha256=digest(root/'plan.json')))
    return dict(status='pass',slots=slots,template=str(path))


def fit_group(vector,slot,key,namespace=''):
    x,y,w,h=slot
    _,_,iw,ih=map(float,vector.get('viewBox').split())
    scale=min(w/iw,h/ih)
    group=ET.Element(namespace+'g',{'data-concept':key,'transform':
        f'translate({x+(w-iw*scale)/2:g} {y+(h-ih*scale)/2:g}) scale({scale:g})'})
    for path in vector:
        need(path.tag.split('}')[-1]=='path','Traced assets must contain only paths')
        group.append(copy.deepcopy(path))
    return group


def finish(root):
    import fitz
    data=json.loads((root/'plan.json').read_text())
    slots=json.loads((root/'3_slots.json').read_text())
    tpl=root/'3_template.svg'
    need(slots['plan_sha256']==digest(root/'plan.json') and slots['template_sha256']==digest(tpl),
         'Rebuild template after changes')
    scene=parse_svg(tpl.read_bytes())
    if data['assets']:
        idx=json.loads((root/'2_assets/index.json').read_text())
        need(idx['source_sha256']==digest(root/data['source']) and idx['plan_sha256']==slots['plan_sha256'],
             'Artwork or plan changed after extraction')
    names=[]
    for parent in list(scene.iter()):
        for i,node in enumerate(list(parent)):
            key=node.get('data-slot')
            if not key:continue
            path=root/'2_assets'/(key+'.svg')
            need(digest(path)==idx['assets'][key]['sha256'],'Changed asset '+key)
            inner=fit_group(parse_svg(path.read_bytes()),geometry(node),key,'{'+SVG+'}')
            outer=ET.Element('{'+SVG+'}g',{k:v for k,v in node.attrib.items() if k in ('id','transform')})
            outer.append(inner)
            parent.remove(node)
            parent.insert(i,outer)
            names.append(key)
    need(names==slots['slots'],'Incomplete slot composition')
    ET.register_namespace('',SVG)
    blob=ET.tostring(scene)
    parse_svg(blob)
    path=root/'4_final.svg'
    pdf=root/'4_final.pdf'
    need(not any(p.exists() for p in (path,pdf,path.with_suffix('.pptx'))),'Use a fresh run for new exports')
    # MuPDF reads absolute SVG units inconsistently. Normalize only the print copy.
    def pt(value):
        m=re.fullmatch(r'([0-9.]+)(pt|mm|cm|in|px)?',value)
        need(m,'Explicit print width required')
        return float(m[1])*{None:.75,'px':.75,'pt':1,'mm':72/25.4,'cm':72/2.54,'in':72}[m[2]]
    w,h=[pt(scene.attrib[k]) for k in ('width','height')]
    need(min(w,h)>0 and abs(w/h-16/9)<.001,'Print size must match 16:9')
    _,_,vw,vh=map(float,scene.get('viewBox').replace(',',' ').split())
    scene.set('width',str(vw))
    scene.set('height',str(vh))
    with fitz.open(stream=ET.tostring(scene),filetype='svg') as src:
        with fitz.open(stream=src.convert_to_pdf(),filetype='pdf') as rendered,fitz.open() as result:
            page=result.new_page(width=w,height=h)
            page.show_pdf_page(page.rect,rendered,0)
            need(not page.get_images() and page.get_drawings(),'Expected drawn vectors and no raster objects')
            page.get_pixmap(dpi=216).save(root/'4_preview.png')
            result.save(pdf,deflate=True,garbage=4)
    path.write_bytes(blob)
    report=dict(status='pass',approved=False,assets=names,print_pt=[w,h],raster_images=0,
                text_objects=len(scene.findall('.//{*}text')),paths=len(scene.findall('.//{*}path')),
                svg_sha256=digest(path),pdf_sha256=digest(pdf))
    from .editable_figure import export_figure
    report['powerpoint']=export_figure(path)
    save(root/'4_check.json',report)
    return report


def add_parser(commands):
    p=commands.add_parser('hybrid',help='Plan, extract, slot and export anonymous concepts as vectors')
    steps=p.add_subparsers(dest='phase',required=True)
    for name in ('plan','extract','template','finish'):
        sub=steps.add_parser(name)
        sub.add_argument('--run',type=Path,required=True)
        if name=='plan':sub.add_argument('--spec',type=Path,required=True)
        if name=='extract':
            sub.add_argument('--image',type=Path,required=True)
            sub.add_argument('--inspection',required=True)
            sub.add_argument('--regions',type=Path)
        if name=='template':sub.add_argument('--svg',type=Path,required=True)


def command(args):
    if args.phase=='plan':return plan(json.loads(args.spec.read_text()),args.run)
    if args.phase=='extract':return extract(args.run,args.image,args.inspection,args.regions)
    if args.phase=='template':return template(args.run,args.svg)
    return finish(args.run)


def draw_concept(plate,asset,x,y,w,h):
    """Insert independent paths into the editable and print layers of a new desk."""
    from PIL import Image
    key=asset['name']
    if key not in plate.hybrid_assets:
        with Image.open(asset['path']) as im:
            plate.hybrid_assets[key]=trace(im,plate.hybrid_palette)
    _,vector=plate.hybrid_assets[key]
    group=fit_group(vector,(x,y,w,h),key)
    group.set('data-slot-box',' '.join(map(str,(x,y,w,h))))
    for node in plate.parents[:2]:
        node.append(copy.deepcopy(group))


def export_desk(directory,name,plate,assets):
    """Export beside the normal edition. Keep its native math and print backend intact."""
    import fitz
    from PIL import Image
    root=directory/'hybrid'/name
    root.mkdir(parents=True,exist_ok=True)
    out=root/'2_assets'
    out.mkdir(exist_ok=True)
    sources={}
    for key,(png,vector) in plate.hybrid_assets.items():
        need(NAME.fullmatch(key),'Invalid material ID')
        original=assets[key]['path'].parent/'source'
        if original.is_file() and digest(original) not in sources:
            filename='1_icon_sheet.png' if not sources else f'1_icon_sheet_{len(sources)+1}.png'
            with Image.open(original) as image:image.save(root/filename)
            sources[digest(original)]=filename
        png.save(out/(key+'.png'))
        ET.ElementTree(vector).write(out/(key+'.svg'),encoding='utf-8')
    tree=copy.deepcopy(plate.layers[0])
    slots=[]
    for parent in list(tree.iter()):
        for i,g in enumerate(list(parent)):
            if 'data-slot-box' not in g.attrib:continue
            key=g.get('data-concept')
            rect=dict(zip(('x','y','width','height'),g.get('data-slot-box').split()))
            parent.remove(g)
            parent.insert(i,ET.Element('rect',{'data-slot':key,'fill':'none',**rect}))
            slots.append(key)
    ET.ElementTree(tree).write(root/'3_template.svg',encoding='utf-8')
    with fitz.open(directory/(name+'.pdf')) as pdf:
        need(not pdf[0].get_images(),'Raster objects in method export')
    extensions=['.svg','.pdf']
    if getattr(plate,'editable_version',None)==1:
        extensions.append('.pptx')
    for ext in extensions:
        (root/('4_final'+ext)).write_bytes((directory/(name+ext)).read_bytes())
    save(root/'4_check.json',dict(approved=False,slots=slots,sources=sources,raster_images=0,
         files={str(p.relative_to(root)):digest(p) for p in sorted(root.rglob('*')) if p.is_file() and p.name!='4_check.json'}))
    return str(root)


def route_frames(mapping,placed):
    """Classify author-identified carriers. Never infer a visual role from confidential prose."""
    routes={}
    gaps=[]
    for name,item in mapping.items():
        material=item.get('material')
        kind=item.get('asset_kind','concept_icon' if material else 'operator')
        choice=route(kind)
        routes[name]=dict(kind=kind,route=choice,material=material)
        if choice=='image_gen':
            if not material or material not in placed:
                gaps.append('Commission, inspect and mount the custom concept for '+name)
        elif material:
            gaps.append('Keep native or source-only content out of generated layers: '+name)
    return routes,gaps
