"""Trace visual communication back to real artwork, source and placement.

No paper topics, diagram families, colour lists or preferred shapes. Machine tests
measure actual changes. Authors and two independent readers judge their meaning.
"""
import hashlib
import io
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

from .review_contracts import need, nonempty
from .divergence import vector, raster, remove, signature, distance
from .method_reading import sha, clean

SCI = ('evidence', 'inference', 'qualification')
ART = ('encoding', 'hierarchy', 'print')
COMMON = ('alternative', 'objection', 'resolution')
ROLES = ('science', 'visual')


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def strip_labels(svg):
    """Remove text, including the paths produced by letter-method and render-scene."""
    tree = vector(svg)
    for group in list(tree.iter()):
        for item in list(group):
            tag = item.tag.split('}')[-1]
            if (tag in {'text', 'title', 'desc'} or item.get('data-type') in {'text', 'math'}
                    or item.get('id', '').startswith('label-')):
                group.remove(item)
    return tree


def png(img):
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()


def probes(svg, focus=(), before=None):
    from PIL import ImageChops, ImageOps
    tree = strip_labels(svg)
    image = raster(tree, size=900)
    key = signature(tree)
    out = {'blind.png': png(image), 'grey.png': png(ImageOps.grayscale(raster(vector(svg), 900)))}
    measurements = {}
    for name in focus:
        need(isinstance(name,str) and re.fullmatch('[a-zA-Z_][a-zA-Z0-9_.-]*',name)
             and name not in measurements, 'Distinct, safe ablation IDs required')
        need(sum(e.get('id') == name for e in tree.iter()) == 1, 'Focus must be unique non-label ink: '+name)
        ablated = raster(remove(tree, name), size=900)
        need(sum(ablated.convert('L').histogram()[:245]) >= 24,
             'Removing the witness erased the entire drawing: '+name)
        diff = ImageChops.difference(image, ablated).convert('L')
        count = sum(diff.histogram()[10:])
        need(count >= 24 and ablated.tobytes() != image.tobytes(), 'Invisible visual witness: '+name)
        measurements[name] = dict(changed=count, bounds=list(diff.getbbox()))
        out['without-'+name+'.png'] = png(ablated)
    changes = None
    if before:
        prior = strip_labels(before)
        baseline = signature(prior)
        changes = min(distance(key, m.rotate(a)) for m in (baseline, ImageOps.mirror(baseline))
                      for a in (0,90,180,270))
        out['prior-blind.png'] = png(raster(prior, size=900))
    return out, dict(features=measurements, shape_distance=changes,
                     warning='Inspect similarity and claim loss; distance alone cannot approve a design.')


def probe(args):
    raw = args.svg.read_text(encoding='utf8')
    old = args.before.read_text(encoding='utf8') if args.before else None
    out, summary = probes(raw, args.focus, old)
    args.out_dir.mkdir(parents=True,exist_ok=False)
    for name, data in out.items():
        (args.out_dir/name).write_bytes(data)
    result = dict(summary,svg=sha(args.svg),baseline=sha(args.before) if old else None,
                  files={k:sha(args.out_dir/k) for k in out})
    (args.out_dir/'measure.json').write_text(json.dumps(result,indent=2))
    return dict(status='pass', **summary)


def concrete(row, keys):
    values = [row.get(k) for k in keys]
    need(all(nonempty(v) and len(clean(v)) >= 8 for v in values)
         and len({clean(v).casefold() for v in values}) == len(keys),
         'Individual observations needed for '+', '.join(keys))


def validate_read(row, role, identity, author, blind, witness, claims):
    need(role in ROLES and row.get('role') == role and row.get('reader') == identity
         and identity.casefold() != author.casefold(), 'Reader identity or role mismatch')
    need(row.get('verdict') == 'pass' and row.get('unresolved') == []
         and row.get('label_dependency') == 'identification_only',
         'Unresolved problems, missing verdict or prose-dependent mechanism')
    need(row.get('blind_sha256') == blind and row.get('witness_sha256') == witness,
         'Missing or stale blind/ablation read')
    concrete(row, ('first_read','lost_relation','surviving_relation') + COMMON +
             (SCI if role == 'science' else ART))
    reads = row.get('claims')
    need(isinstance(reads,dict) and set(reads)==set(claims) and claims, 'Incomplete independent claim read')
    for item in reads.values():
        concrete(item, ('visible','risk'))
    need(len({clean(x['visible']) for x in reads.values()})==len(reads), 'Repeated claim observations')
    need(row.get('prefer')=='candidate', 'Neither design is an acceptable choice unless the candidate earns it')


def check_focus(row, intent):
    need(row.get('focus') and row['focus']==intent['focus'], 'Read the declared focus mark')


def validate_placement(source, article, plate, layout):
    """Verify actual location, not just the selected layout name or a slot hint."""
    import fitz
    concrete(layout, ('format_evidence','purpose','reading_order','alternative','decision'))
    pg=layout['page']
    with fitz.open(source) as old, fitz.open(article) as new, fitz.open(plate) as art:
        need(len(art)==1 and len(new)==len(old) and 1<=pg<=len(new),'Invalid proof pagination')
        slot=fitz.Rect(layout['roi'])
        p=new[pg-1]
        need(p.rect.contains(slot) and not slot.is_empty and
             abs(slot.width-art[0].rect.width)<.05 and abs(slot.height-art[0].rect.height)<.05,
             'Proof must use native physical dimensions')
        for size in layout['permitted_widths']:
            need(isinstance(size,(int,float)) and 0<size<=p.rect.width,'Invalid manuscript width')
        need(any(abs(slot.width-w)<.05 for w in layout['permitted_widths']), 'Outside measured manuscript widths')
        ref=layout['reference']
        need(1<=layout['reference_page']<=len(old),'Reference page outside source')
        need(isinstance(ref,str) and len(ref)>=8 and ref in old[layout['reference_page']-1].get_text(),
             'Quote a real textual reference, not a guessed image position')
        target=layout.get('discussion_page',pg)
        if target!=pg:
            concrete(layout, ('separation_reason',))
            need(1<=target<=len(new) and abs(target-pg)==1,'Discussion is not adjacent')
        caption=fitz.Rect(layout['caption_rect'])
        need(not caption.is_empty and p.rect.contains(caption) and not caption.intersects(slot)
             and p.get_textbox(caption).strip(), 'Missing or overlapping figure caption')
        need(any(target!=pg or (not r.intersects(slot) and not r.intersects(caption))
                 for r in new[target-1].search_for(ref)), 'Quote must identify body prose outside the caption')
        # Verify the proposed column edges against actual lines, not a label like "two-column".
        body = []
        for q in layout['sample_pages']:
            need(1<=q<=len(old),'Format sample page outside source')
            for block in old[q-1].get_text('dict',flags=0)['blocks']:
                for line in block.get('lines',[]):
                    if any(len(span['text'])>15 for span in line['spans']):
                        body.append(line['bbox'])
        tol=1.6
        for x,side in ((slot.x0,0),(slot.x1,2)):
            need(sum(abs(b[side]-x)<tol for b in body)>=3,'Slot edge disagrees with manuscript text block')
        need(abs(caption.x0-slot.x0)<3 and abs(caption.x1-slot.x1)<3,
             'Caption column differs from figure')
        need(isinstance(layout.get('protected'),list) and layout['protected'],
             'Identify the protected manuscript regions')
        need(abs(old[pg-1].rect.width-p.rect.width)<.01 and abs(old[pg-1].rect.height-p.rect.height)<.01,
             'Page geometry changed')
        for z in layout.get('protected',[]):
            q=z['page']-1
            need(0<=q<len(old) and old[q].rect.contains(fitz.Rect(z['rect'])), 'Invalid protected region')
            for dpi in (144,300):
                need(old[q].get_pixmap(clip=z['rect'],dpi=dpi).samples ==
                     new[q].get_pixmap(clip=z['rect'],dpi=dpi).samples,'Protected title/abstract changed')
        # Compare actual pixels at print scale, allowing subpixel phase at a fractional origin.
        from PIL import Image,ImageChops,ImageFilter
        def crop(page,r):
            pix=page.get_pixmap(clip=r,alpha=False,colorspace=fitz.csRGB,matrix=fitz.Matrix(2,2))
            return Image.frombytes('RGB',(pix.width,pix.height),pix.samples).resize((700,round(700*slot.height/slot.width))).convert('L')
        a,b=crop(art[0],art[0].rect),crop(p,slot)
        def lost(a,b):
            gap=ImageChops.subtract(b.filter(ImageFilter.MinFilter(5)),a)
            return sum(gap.histogram()[60:])/max(1,sum(a.histogram()[:195]))
        need(max(lost(a,b),lost(b,a))<.04, 'Different ink in paper and approved plate')


def match_study(source, base, graph, intent):
    """Bind a new native plate to its own reading, not the previous review."""
    import fitz
    from .method_reading import read_pages, validate
    from .lettering import replay
    proof = base/'proof'
    svg = (proof/'method.svg').read_bytes()
    story = read(base/'story.json')
    reading = read(base/'reading.json')
    need(read_pages(source, reading['pages']) == reading and story.get('version') == 2,
         'Read the actual source and compare sketches before replacing a figure')
    design = story['design']
    require_choice(design)
    validate(reading, story, svg)
    replay(source, proof/'lettering.json', svg)
    manifest = read(proof/'report.json')
    for file, field in ((base/'story.json','story'), (base/'reading.json','reading'),
                        (proof/'method.svg','svg'), (source,'source')):
        need(sha(file)==manifest[field+'_sha256'], 'Study input changed: '+field)
    for file in ('figure.pdf','figure.png','grey.png','editable.svg','lettering.json'):
        need(sha(proof/file)==manifest['outputs'][file], 'Study output changed: '+file)
    with fitz.open(proof/'figure.pdf') as generated:
        need(len(generated)==1 and not generated[0].get_images(), 'Expected one vector artwork page')
        if manifest['backend']=='chrome':
            from .render_backends import chrome_pdf
            with fitz.open(stream=svg, filetype='svg') as doc:
                rect = doc[0].rect
                pdf = chrome_pdf(svg, rect.width, rect.height)
        else:
            with fitz.open(stream=svg, filetype='svg') as doc:
                pdf = doc.convert_to_pdf()
        with fitz.open(stream=pdf, filetype='pdf') as rebuilt:
            need(generated[0].get_pixmap(dpi=180).samples==rebuilt[0].get_pixmap(dpi=180).samples,
                 'Changed plate after design review')
    concrete(intent, ('object','relation','counterfactual','omission','choice'))
    groups = {x['id'] for key in ('nodes','dependencies') for x in graph[key]}
    claims = {x['id']:x['ink_ids'] for x in story['claims']}
    need(set(intent['graph'])==groups and set(intent['graph'].values())<=set(claims),
         'Map every approved node and dependency to the actual claims')
    tree = strip_labels(svg.decode())
    ids = {e.get('id') for e in tree.iter()}
    marks = {v for row in claims.values() for v in row}
    need(marks<=ids and intent['focus'] in marks, 'Claim needs ink apart from letters')
    # Every claim must remain traceable without labels, not just the focal claim.
    from PIL import ImageChops
    original = raster(tree,900)
    for name,inks in claims.items():
        stub=tree
        for mark in inks:
            if any(node.get('id')==mark for node in stub.iter()):
                stub=remove(stub,mark)
        diff=ImageChops.difference(original,raster(stub,900)).convert('L')
        need(sum(diff.histogram()[10:])>=24, 'No visible non-label evidence for '+name)
    return claims


def require_choice(design):
    critique=design['critique']
    drafts=[r['id'] for r in design['deck']['drafts']]
    results={r['id']:r.get('verdict') for r in critique['observations']}
    for i,name in enumerate(drafts):
        verdict=results.get(chr(65+i))
        need(verdict in ('keep','reject'), 'Explicit keep or reject required for every draft')
        if name==design['decision']['primary']:
            need(verdict=='keep' and critique.get('preference')!='none', 'Redesign after a veto')


def declared(gate):
    """Validate the production graph before accepting new reports."""
    contracts={row['figure_id']:(stage,row) for stage in gate.steps.values()
               for row in stage.get('figure_reviews', [])}
    selected={}
    scope=gate.plan['scope']
    for step in gate.steps.values():
        for pub in step.get('publications',[]):
            fid=pub['id']
            prev,contract=contracts[fid]
            need(fid not in selected and step.get('required',True) and prev['id'] in step['depends_on'],
                 'Attach a single mandatory publication review after its original evidence')
            need(gate.key(pub['prior'])==gate.key(Path(contract['scene']).with_name('figure.svg'))
                 and gate.key(pub['graph'])==gate.key(contract['mechanism']),
                 'Use the real prior geometry and source graph')
            a=pub['readers']
            need(set(a)==set(ROLES) and len({s.casefold() for s in a.values()})==2
                 and set(a.values())==set(step['required_reviewers']) and not step.get('deterministic_gate')
                 and not set(a.values()) & {step['owner'],prev['owner'],pub['author']},
                 'Need distinct scientific and visual readers')
            need(gate.key(pub['source']) in {gate.key(v['path']) for v in scope['protected_inputs']},
                 'Source must be protected')
            files={gate.path(v).resolve() for v in step['outputs']}
            base=gate.path(pub['study']).resolve()
            must={base/n for n in ('story.json','reading.json','intent.json','ink/measure.json',
                    'ink/blind.png','ink/grey.png','ink/prior-blind.png','proof/method.svg',
                    'proof/figure.pdf','proof/figure.png','proof/grey.png','proof/lettering.json',
                    'proof/editable.svg','proof/report.json')}
            need(pub.get('final'), 'A publication review requires a manuscript destination')
            if pub.get('final'):
                need(gate.key(pub['final']) in {gate.key(v) for v in scope['preservation']['outputs']}
                     and gate.key(pub['source'])==gate.key(scope['preservation']['source']),
                     'Publication must use the declared manuscript and target')
                must.update(gate.path(pub[k]).resolve() for k in ('layout','preview'))
                must.add(gate.path(pub['preview']).with_name('blank.pdf').resolve())
                need(gate.key(pub['final'])!=gate.key(pub['preview']) and any(
                     step['id'] in later.get('depends_on',[]) and later.get('required',True)
                     and gate.key(pub['final']) in {gate.key(x) for x in later.get('outputs',[])}
                     for later in gate.steps.values()), 'Patch only after reviewed proof')
            need(must<=files,'Register all proof files as outputs')
            selected[fid]=pub
    if gate.mode()=='manuscript_revision' and contracts:
        need({gate.key(p['final']) for p in selected.values()}==
             {gate.key(v) for v in scope['preservation']['outputs']},'Unreviewed manuscript destination')
        need(selected.keys()==contracts.keys() and all(p.get('final') for p in selected.values()),
             'Manuscript reflow requires a reviewed page proof for each active figure')
    return selected


def verify_stage(gate, step, report, who, independent):
    for pub in step.get('publications',[]):
        base = gate.path(pub['study'])
        source = gate.path(pub['source'])
        intent = read(base/'intent.json')
        name='without-'+intent['focus']+'.png'
        if getattr(gate,'flow',False):
            from .flow import audit,check_tiers
            if intent.get("flow"):check_tiers((base/"proof/editable.svg").read_text())
            audit(intent,read(gate.path(pub['graph'])),(base/'proof/method.svg').read_text(),
                  report['communication'][pub['id']] if independent else None)
        if getattr(gate,'narrative',False):
            from .narrative import gate_check
            gate_check(intent,read(gate.path(pub['graph'])),(base/'proof/method.svg').read_text(),
                       report['communication'][pub['id']] if independent else None,who)
        need((base/'ink'/name).resolve() in {gate.path(p).resolve() for p in step['outputs']},
             'Register the actual witness')
        if not independent:
            claims=match_study(source,base,read(gate.path(pub['graph'])),intent)
            proof,summary=probes((base/'proof/method.svg').read_text(),[intent['focus']],
                                 gate.path(pub['prior']).read_text())
            for key,data in proof.items():
                need((base/'ink'/key).read_bytes()==data,'Stale proof: '+key)
            measure=read(base/'ink/measure.json')
            need(all(measure[k]==v for k,v in summary.items()) and
                 measure['files']=={k:sha(base/'ink'/k) for k in proof} and
                 measure['svg']==sha(base/'proof/method.svg') and measure['baseline']==sha(gate.path(pub['prior'])),
                 'Stale measurements')
            if pub.get('redesign'):
                need(summary['shape_distance']>.02,'Only labels or colours changed; redesign requested')
            if pub.get('final'):
                layout = read(gate.path(pub['layout']))
                validate_placement(source,gate.path(pub['preview']),base/'proof/figure.pdf',layout)
                if getattr(gate,'composition',False):
                    from .composition import check_span
                    check_span(source,layout)
            continue
        role=next(k for k,v in pub['readers'].items() if v==who)
        row=report['communication'][pub['id']]
        if getattr(gate,'art_proof',False):
            from .logic_layout import check_read
            check_read(row, intent.get('flow'), print_read=getattr(gate, 'print_read', False))
        check_focus(row,intent)
        story=read(base/'story.json')
        need(pub['author']==story['design']['decision']['author'],'Plate author does not match plan')
        need(who.casefold() not in {story['design'][k][v].casefold() for k,v in
             (('critique','reader'),('decision','author'))},'Use fresh final readers')
        validate_read(row,role,who,pub['author'],sha(base/'ink/blind.png'),
                      sha(base/'ink'/name),[r['id'] for r in story['claims']])
        if getattr(gate,"studio",False):
            from .studio import check_review
            check_review(gate,row,role,base/"proof/method.svg")
            if getattr(gate,'design_contract',False) and intent.get('flow'):
                from .atelier import workflow_read
                svg=base/'proof/method.svg'
                workflow_read(row,role,svg.read_text(),svg)
        if pub.get('final'):
            concrete(row,('discussion','format','placement_risk'))
            need(row['preview_sha256']==sha(gate.path(pub['preview'])),'Read this exact proof')


def verify_canvas(gate,contract,report,who,role,author):
    if contract['figure_id'] in gate.publications:
        # This is only provenance. It cannot go to release without the new independent review.
        return
    plan=gate.path(contract['blueprint'])
    binding=read(plan)['explanation'].get('agent_story')
    if binding:
        story=read(plan.parent/binding['story']['path'])
        require_choice(story['design'])
    row=report['communication'][contract['figure_id']]
    svg=gate.path(contract['scene']).with_name('figure.svg')
    mechanism=read(gate.path(contract['mechanism']))
    claims=mechanism['contributions']
    if getattr(gate,'flow',False):
        from .flow import audit,scene_read
        if binding:
            from .flow import check_tiers
            art=plan.parent/binding['svg']['path']
            if story.get("flow"):check_tiers(art.with_name("editable.svg").read_text())
            audit(story,mechanism,art.read_text(),row)
            if getattr(gate,'narrative',False):
                from .narrative import gate_check
                gate_check(story,mechanism,art.read_text(),row,who)
        else:
            scene_read(row,mechanism)
    focus=row['focus']
    raw=svg.read_text()
    if getattr(gate,'art_proof',False):
        from .logic_layout import check_read,read_scene
        if binding:
            check_read(row, story.get('flow'), print_read=getattr(gate, 'print_read', False))
        from .review_contracts import nodes
        scene_path=gate.path(contract['scene'])
        scene=read(scene_path)
        objects=nodes(scene)
        if not binding:
            from .logic_layout import scene_layout
            scene_layout(row,scene)
        if any(o.get('type')=='image' and str(o.get('path',o.get('src',''))).lower().endswith('.png')
               for o in objects.values()):
            raw=read_scene(raw,scene_path,row)
    images,_=probes(raw,[focus])
    hashes=[hashlib.sha256(images[k]).hexdigest() for k in ('blind.png','without-'+focus+'.png')]
    validate_read(row,role,who,author,*hashes,[x['id'] for x in claims])
    if getattr(gate,"studio",False):
        from .studio import check_review
        check_review(gate,row,role,svg,geometry=raw)
        if getattr(gate,'design_contract',False) and binding and story.get('flow'):
            from .atelier import workflow_read
            workflow_read(row,role,raw,plan.parent/binding['svg']['path'])
