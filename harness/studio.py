"""Publication-size, source-bound design studies. No chart-picker or automatic art verdict."""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .review_contracts import need
from .method_reading import sha
from .studio_data import profile, table, compose, NS


def add_parser(commands):
    p=commands.add_parser('studio',help='Profile actual measurements, render or replay authored artwork and inspect scale')
    modes=p.add_subparsers(dest='studio',required=True)
    board=modes.add_parser('compare',help='Compare different encodings of one question at equal scale')
    board.add_argument('--candidate',action='append',required=True,type=Path)
    board.add_argument('--out-dir',required=True,type=Path)
    a=modes.add_parser('profile')
    a.add_argument('--csv',type=Path,required=True)
    for key in ('group','field'):
        a.add_argument('--'+key,action='append',default=[])
    for key in ('render','verify','view'):
        a=modes.add_parser(key)
        a.add_argument('--svg',required=True,type=Path)
        a.add_argument('--out-dir',required=True,type=Path)
        if key!='view':
            a.add_argument('--study',required=True,type=Path)
            a.add_argument('--source',type=Path)
            a.add_argument('--csv',type=Path)


def encoded(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def proofs(raw):
    from .communication import vector,raster,png,strip_labels
    from PIL import ImageOps
    tree=vector(raw)
    small=raster(tree,320)
    out={'thumbnail.png':png(small),'greyscale.png':png(ImageOps.grayscale(raster(tree,740))),
         'silhouette.png':png(raster(strip_labels(raw),320))}
    return out,dict(svg_sha256=digest(raw.encode()),images={k:digest(v)for k,v in out.items()})


def write_fresh(out,files):
    need(not out.exists(),'Keep each design attempt separate')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent)as tmp:
        d=Path(tmp)/'study';d.mkdir()
        for k,v in files.items():(d/k).write_bytes(v)
        d.rename(out)


def view(path,out):
    files,key=proofs(path.read_bytes().decode())
    write_fresh(out,dict(files,**{'view.json':encoded(key)}))
    return key


def pixels(tree,focus,width=900):
    from .divergence import raster,remove
    from PIL import ImageChops
    return ImageChops.difference(raster(tree,width),raster(remove(tree,focus),width)).convert('L')


def visible(tree,focus):
    diff=pixels(tree,focus)
    need(sum(diff.histogram()[8:])>=12,'Focus is invisible at review size: '+focus)
    return list(diff.getbbox())


def unobscured(tree):
    """Compare with a copy where data draw last. Data/data overlap is an explicit review question."""
    from .divergence import raster
    from PIL import ImageChops
    import copy
    lifted=copy.deepcopy(tree)
    for child in list(lifted):
        if child.get('id','').startswith('plot-'):
            lifted.remove(child);lifted.append(child)
    diff=ImageChops.difference(raster(tree,1400),raster(lifted,1400)).convert('L')
    mask=diff.point(lambda v:255 if v>=24 else 0)
    need(mask.histogram()[255]<5,'Later artwork hides data near '+str(mask.getbbox())+' at 1400 px')


def verify_data(raw,study,csv):
    """Recompute all layer geometry. Unrelated artwork is judged separately."""
    from .divergence import vector
    tree=vector(raw)
    spec=study['data']
    _,rows=table(csv,spec['sha256'])
    need(spec['sha256']==sha(csv),'Missing source fingerprint')
    planned=[layer['id']for layer in spec['layers']]
    nodes={e.get('id'):e for e in tree.iter() if e.get('id','').startswith('plot-')}
    need(planned and set(planned)==set(nodes),'Incomplete or unexpected data layer')
    need(not (set(tree.attrib)-{'width','height','id','viewBox','version','preserveAspectRatio'}),
         'Avoid inherited graphical effects on measured data')
    source=ET.Element(NS+'svg')
    for key in planned:ET.SubElement(source,NS+'g',id=key)
    info=compose(source,rows,spec)
    from .studio_data import within_canvas
    for layer in source:
        within_canvas(layer,tree.attrib['viewBox'])
        name=layer.attrib['id'];observed=nodes[name]
        need(observed in list(tree) and observed.attrib==layer.attrib and
             [(e.tag,e.attrib,len(e))for e in observed]==[(e.tag,e.attrib,0)for e in layer],
             'Geometry or ink differs from data: '+name)
        info[name]['bounds_900']=visible(tree,name)
    unobscured(tree)
    return info


def check_review(gate,row,role,svg,*,geometry=None):
    """Current plans require a fresh reaction to the visible hierarchy, not the authors' notes."""
    from .communication import concrete,strip_labels
    art=row.get('studio')
    need(isinstance(art,dict) and art.get('decision')=='accept','Studio veto or missing independent assessment')
    raw=geometry if geometry is not None else svg.read_bytes().decode()
    _,key=proofs(raw)
    need(art.get('view')==key,'Review the exact colour, greyscale and unlettered thumbnail')
    concrete(art,('first_fixation','next_relation','strongest_alternative','reason_to_keep')+
             (('comparison_basis','unsupported_inference') if role=='science' else
              ('negative_space','print_risk')))
    tree=strip_labels(raw)
    focus=row['focus']
    need(any(e.get('id')==focus for e in tree.iter()),'No real focus mark')
    visible(tree,focus)
    declared=art.get('evidence_mode')
    layers=any(e.get('id','').startswith('plot-')for e in tree.iter())
    need(declared in ('measured','source_art','concept','mixed'),'State the evidence mode')
    measured = layers or declared in ('measured','mixed')
    if getattr(gate,'composition',False):
        from .composition import verify_facets
        verify_facets(art,raw,measured)
    if getattr(gate,'art_proof',False):
        from .art_proof import verify as verify_art
        verify_art(gate,art,raw,focus,role)
    if measured:
        need(declared in ('measured','mixed') and 'data_file' in art and 'study_file' in art,
             'Measured figures need traceable readings')
        locks={gate.key(p['path']):p['sha256'] for p in gate.plan['scope']['protected_inputs']}
        paths=[gate.path(art[k])for k in ('data_file','study_file')]
        need(all(locks.get(gate.key(p))==sha(p)for p in paths),'Review protected data and specification')
        verify_data(raw,read(paths[1]),paths[0])
        if getattr(gate,'composition',False):
            from .composition import check_alternative
            need(art.get('alternate_svg') and art.get('alternate_study'), 'Missing second data reading')
            alternate = [gate.path(art[k]) for k in ('alternate_svg','alternate_study')]
            need(all(locks.get(gate.key(p))==sha(p) for p in alternate), 'Protect the alternate view and study')
            check_alternative(raw,read(paths[1]),alternate[0].read_text(),read(alternate[1]),paths[0])
    if declared in ('source_art','mixed'):
        concrete(art,('source_fidelity',))


def source_style(source,spec):
    from .lettering import match
    from .method_reading import clean
    if source:
        import fitz
        need(sha(source)==spec['paper_sha256'],'Source paper changed')
        with fitz.open(source)as doc:
            for item in spec['passages']:
                i=item['page'];quote=clean(item['quote'])
                need(type(i)is int and 1<=i<=len(doc) and len(quote)>=12 and quote in clean(doc[i-1].get_text()),
                     'Read actual paper passages before designing')
        need(spec['passages'],'Missing article evidence')
        return match(source)
    need('data'in spec and not spec.get('paper_sha256'),'Standalone studies need actual data')
    from .scientific_typesetting import PROFILES
    family=spec['profile'];title,label,_=PROFILES[family]
    return dict(source_sha256=spec['data']['sha256'],profile=family,body_pt=spec['body_pt'],
                fallback=False,title=title,label=label)


def build(args):
    from .communication import concrete,vector,probes
    from .lettering import compile_labels
    import fitz
    spec=read(args.study)
    concrete(spec,('question','claim','boundary','reader_path','visual_choice','counterfactual','alternative'))
    style=source_style(args.source,spec)
    tree=vector(args.svg.read_text(encoding='utf8'))
    need(bool(args.csv)==('data'in spec),'Declare supplied data explicitly')
    if args.csv:
        box=list(map(float,tree.attrib['viewBox'].replace(',',' ').split()))
        need(box[:2]==[0,0] and abs(spec['width_pt']-box[2])<.001,
             'Use a zero-origin data drawing at final physical width')
        data=spec['data'];concrete(data,('provenance','observation_unit'))
        _,rows=table(args.csv,data['sha256'])
        compose(tree,rows,data)
    else:
        need(not any(e.get('id','').startswith('plot-')for e in tree.iter()),'Unbound quantitative marks')
    ET.register_namespace('',NS[1:-1])
    source=ET.tostring(tree,encoding='utf-8')
    if spec.get('purpose') in ('method','mixed') or spec.get('flow'):
        from .flow import route
        need(bool(spec.get('flow')),'Input/output path missing')
        source=route(source.decode(),spec['flow']).encode()
    params=dict(width=spec['width_pt'],size=spec.get('label_pt'),family=spec.get('family','label'),
                minimum=spec.get('minimum_pt'),hierarchy=True)
    editable,svg,report=compile_labels(source,style,**params)
    need(compile_labels(editable,style,**params)==(editable,svg,report),'Lettering does not replay')
    raw=svg.decode()
    layers=verify_data(raw,spec,args.csv) if args.csv else {}
    files,key=proofs(raw)
    if spec.get('flow'):
        from .flow import check,check_tiers
        check_tiers(editable.decode())
        files['trace.json']=encoded(check(raw,spec['flow']))
        if 'narrative' in spec['flow']:
            from .narrative import validate
            files['narrative.json']=encoded(validate(spec['flow']['narrative'],spec['flow'],None,raw))
    focus=spec['focus']
    evidence,_=probes(raw,[focus])
    files.update(evidence)
    with fitz.open(stream=svg,filetype='svg')as d:
        need(abs(d[0].rect.width-spec['width_pt'])<.01,'Physical width mismatch')
        files['print.png']=d[0].get_pixmap(dpi=180).tobytes('png')
        files['figure.pdf']=d.convert_to_pdf()
    files.update({'method.svg':svg,'editable.svg':editable,'view.json':encoded(key),
                  'lettering.json':encoded(report),'study.json':encoded(spec)})
    record=dict(version=1,author_svg=sha(args.svg),spec=sha(args.study),view=key,layers=layers,
                scope='Study only. Requires independent science and visual decisions.',
                files={n:digest(b)for n,b in files.items()})
    files['evidence.json']=encoded(record)
    return files,record


def compare(paths,out):
    from .divergence import signature,vector,raster,distance
    from .communication import png,strip_labels
    from PIL import Image
    need(2<=len(paths)<=4,'Compare two to four candidate studies')
    views=[];signatures=[];records=[];gaps=[]
    for folder in paths:
        record=read(folder/'evidence.json')
        spec=read(folder/'study.json')
        raw=(folder/'method.svg').read_bytes()
        need(record['files']['method.svg']==digest(raw) and
             record['files']['study.json']==sha(folder/'study.json'),'Stale preview')
        source=(spec.get('paper_sha256'),spec.get('data',{}).get('sha256'),spec.get('data',{}).get('kind'),
                spec['width_pt'],spec['question'])
        if views:need(source==base,'Compare one question, source, evidence grain and publication width')
        base=source
        tree=vector(raw.decode());shape=signature(tree)
        for i,prev in enumerate(signatures):
            d=distance(shape,prev)
            need(d>0,'Identical structure: do not compare mere recolours')
            gaps.append([i,len(views),d])
        signatures.append(shape)
        viewbox=list(map(float,tree.attrib['viewBox'].replace(',',' ').split()))
        dim=max(1,round(560*max(viewbox[2:])/viewbox[2]))
        need(dim<=1800,'Use a smaller crop for vertical candidates')
        im=raster(strip_labels(raw.decode()),dim)
        views.append(im)
        records.append(dict(candidate=chr(65+len(records)),svg_sha256=digest(raw)))
    y=0
    board=Image.new('RGB',(max(im.width for im in views),sum(im.height for im in views)+12*(len(views)-1)),'white')
    for im in views:
        board.paste(im,(0,y));y+=im.height+12
    seen=png(board)
    rec=dict(candidates=records,board_sha256=digest(seen),distances=gaps,
             note='Blind structure only, in input order. Reader may reject all.')
    write_fresh(out,{'board.png':seen,'board.json':encoded(rec)})
    return rec


def command(args):
    if args.studio=='compare':return dict(status='pass',**compare(args.candidate,args.out_dir))
    if args.studio=='profile':return dict(status='pass',**profile(args.csv,args.group,args.field))
    if args.studio=='view':return dict(status='pass',view=view(args.svg,args.out_dir))
    files,record=build(args)
    if args.studio=='render':
        write_fresh(args.out_dir,files)
    else:
        import fitz
        out=args.out_dir
        old=read(out/'evidence.json')
        need(set(old['files'])==set(record['files']) and all(sha(out/n)==h for n,h in old['files'].items()),
             'Changed or missing study deliverable')
        # Independent PDF serializations may contain different trailer IDs.
        for n,data in files.items():
            if n not in ('figure.pdf','evidence.json'):need((out/n).read_bytes()==data,'Stale study file: '+n)
        with fitz.open(out/'figure.pdf')as a,fitz.open(stream=files['figure.pdf'],filetype='pdf')as b:
            need(len(a)==1 and a[0].rect==b[0].rect and not a[0].get_links() and not a[0].first_annot
                 and not a[0].first_widget and not a[0].get_images() and
                 all(a[0].get_pixmap(dpi=d).samples==b[0].get_pixmap(dpi=d).samples for d in (144,300)),
                 'Static publication PDF does not replay')
        record['files']['figure.pdf']=old['files']['figure.pdf']
        need(old==record,'Changed data, source, study or proof')
    return dict(status='pass',phase=args.studio,release=False,svg=record['view']['svg_sha256'],
                layers={k:[v['n'],v['omitted']]for k,v in record['layers'].items()})
