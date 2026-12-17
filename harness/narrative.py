"""Make a paper's causal account inspectable, without choosing any layout for the author."""
import hashlib
from pathlib import Path

from .communication import concrete
from .divergence import digest, raster, read, remove, vector
from .review_contracts import need
from .studio import write_fresh, encoded


def picture(raw):
    """Only pixels leave the author workspace. No captions, filenames or SVG metadata."""
    import fitz
    with fitz.open(stream=raw.encode(), filetype="svg") as doc:
        page=doc[0]
        need(10<=min(page.rect.width,page.rect.height) and max(page.rect.width,page.rect.height)<=2400,
             "Bad reading size")
        data=page.get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False).tobytes("png")
    return data


def fingerprint(raw):
    return hashlib.sha256(picture(raw)).hexdigest()


def check_depth(story, flow, mechanism, index):
    """Reuse the marks, source anchors and reader beats. No layout or topic taxonomy."""
    if not any(g.get("unfold") for g in flow.get("scopes",[])):return {}
    from .logic_layout import structure
    from .flow import graph
    links=graph(flow,mechanism)
    need(mechanism and mechanism.get("source_anchors"),"Expanded operations need manuscript evidence")
    coverage(story,flow,mechanism)
    primary={v["beat"] for v in story["coverage"].values() if v["depth"]=="main"}
    proof={}
    for name,g in structure(flow)["scopes"].items():
        if "inside" not in g:continue
        local=g["inside"]
        steps=set(local["edges"])
        grounded=set()
        cues={}
        for key in primary:
            beat=story["beats"][key]
            used=set(beat["steps"]) & steps
            if not used:continue
            grounded.update(used)
            nodes={n for k in used for n in (links[k]["from"],links[k]["to"])}
            # A label, a route, a frame or an optional illustration cannot
            # stand in for the state of an object. validate checked visibility.
            for n in nodes:
                local_marks={el.get("id") for el in index[n].iter()}
                for cue in set(beat["cues"]) & local_marks:
                    if cue.startswith(("label-","flow-")):continue
                    if any(v.tag.split("}")[-1] in ("path","rect","ellipse","line","polygon","polyline","circle")
                           and not v.get("id","").startswith("label-") for v in index[cue].iter()):
                        cues.setdefault(n,set()).add(cue)
        need(steps==grounded,"Ungrounded internal branch in "+name+": "+str(sorted(steps-grounded)))
        # Require an ordered pair, not two arbitrary marks in parallel lanes.
        adjacency={}
        for k in steps:
            edge=links[k]
            adjacency.setdefault(edge["from"],set()).add(edge["to"])
        def leads_to_mark(start):
            pending=[start]
            visited=set()
            while pending:
                node=pending.pop()
                if node in visited:continue
                visited.add(node)
                if node!=start and node in cues:return True
                pending.extend(adjacency.get(node,()))
            return False
        need(any(leads_to_mark(node) for node in cues),
             "Show observable states on the same internal path: "+name)
        proof[name]=dict(**local,marks={k:sorted(v) for k,v in sorted(cues.items())})
    return proof


def validate(story, flow, mechanism, raw):
    """The author supplies the science and visual argument. Never infer either from keywords."""
    from .flow import graph
    from PIL import ImageChops
    need(isinstance(story,dict),"State the visual argument before review")
    concrete(story,("question","thread","alternative","selection","counterexample"))
    links=graph(flow,mechanism)
    beats=story.get("beats")
    need(isinstance(beats,dict) and beats and story.get("pivot") in beats,"Identify the pivotal change")
    tree=vector(raw)
    index={e.get("id"):e for e in tree.iter() if e.get("id")}
    paper=raster(tree,850)
    seen=set()
    sources={}
    covered=set()
    critical=beats[story['pivot']]
    differences={}
    for key,b in beats.items():
        concrete(b,("change","why"))
        ids=b.get("steps")
        need(isinstance(ids,list) and ids and len(ids)==len(set(ids)) and set(ids)<=links.keys(),
             "Account for actual arrows in "+key)
        # A beat may cover a fork or a join, but not unrelated portions of the drawing.
        nodes={links[ids[0]]["from"]}
        pending=set(ids)
        while pending:
            touched={i for i in pending if nodes.intersection((links[i]['from'],links[i]['to']))}
            need(touched,"Unrelated steps in "+key)
            for i in touched:nodes.update((links[i]["from"],links[i]["to"]))
            pending-=touched
        seen.update(ids)
        cues=b.get("cues")
        need(isinstance(cues,list) and cues and len(set(cues))==len(cues) and set(cues)<=index.keys(),
             "Missing visual evidence in "+key)
        parts={e.get("id") for n in nodes for e in index[n].iter()}|{'flow-'+i for i in ids}
        parts.update(links[i].get('guard') for i in ids)
        need(set(cues)<=parts and not nodes.intersection(cues),"Point to the local change, not a panel")
        for cue in cues:
            if cue not in differences:
                diff=ImageChops.difference(paper,raster(remove(tree,cue),850)).convert('L')
                differences[cue]=sum(diff.histogram()[22:])
            need(differences[cue]>=5,"Invisible cue "+cue)
        if b is critical:
            need(any(not c.startswith(('label-','flow-')) and any(e.tag.split('}')[-1] in
                 ('path','circle','rect','line','polygon','ellipse','polyline','image')
                 and not e.get("id","").startswith("label-") for e in index[c].iter()) for c in cues),
                 "Show the decisive change in the objects themselves")
        if mechanism is not None:
            sources[key]=[d['id'] for d in mechanism['dependencies'] if set(flow['dependencies'][d['id']]) & set(ids)]
            covered.update(sources[key])
    need(seen==set(links),"An unaccounted operation, outcome or feedback path remains")
    if mechanism is not None:
        need(covered=={d['id']for d in mechanism['dependencies']},"Incomplete evidence coverage")
    need(len({b['change'].strip().casefold() for b in beats.values()})==len(beats),"Repeated change description")
    depth=check_depth(story,flow,mechanism,index)
    return dict(beats=len(beats),dependencies=sources,cues=len(differences),picture_sha256=fingerprint(raw),
                **({"inside":depth} if depth else {}),
                narrative_sha256=digest(story),scope="mechanical evidence only")


def coverage(story,flow,mechanism):
    """A scope decision must survive simplification, even for evidence outside the arrows."""
    anchors={v['id'] for v in mechanism.get('source_anchors',[])}
    if not anchors:return {}
    detail=story.get('coverage',{})
    need(set(detail)==anchors,'Missing or unknown source anchor in the scope decision')
    decisions={a:set()for a in anchors}
    for d in mechanism['dependencies']:
        for a in d.get('source_anchors',[]):
            need(a in anchors,'Missing source for this dependency')
            decisions[a].update(flow['dependencies'][d['id']])
    result={}
    for a,row in detail.items():
        concrete(row,('rule','risk'))
        key=row.get('beat')
        need(key in story['beats'],'The rule needs an observable location')
        beat=story['beats'][key]
        need(not decisions[a] or set(beat['steps']) & decisions[a],
             'Rule mapped to an unrelated operation: '+a)
        need(row.get('cue') in beat['cues'],'Rule points outside its visual evidence')
        need(row.get('depth') in ('main','expanded','outside'),'State the scope of the drawing')
        if row['depth']!='main':
            concrete(row,('boundary',))
            need(row.get('essential') is False,'A decisive reading cannot depend on an appendix')
        else:
            need(type(row.get('essential')) is bool,'Judge the importance using the paper')
        result[a]=row['depth']
    need(any(row['essential'] for row in detail.values()),'Identify what the reader must be able to infer')
    return result


def recall(first):
    """Free response, recorded before the reader learns the author's decomposition."""
    need(isinstance(first,dict) and set(first)=={'observations','uncertainty'},"Record an unaided reading")
    concrete(first,('uncertainty',))
    rows=first['observations']
    need(isinstance(rows,list) and rows,"Retell the method from the illustration")
    for row in rows:concrete(row,('claim','seen'))
    need(len({r['claim'].strip().casefold()for r in rows})==len(rows),"Repeated observations")
    return rows


def assess(first, answers, story, raw, reader):
    need(first.get('reader')==reader and first.get('picture_sha256')==fingerprint(raw),
         "The reader or the picture has changed")
    rows=recall(first['recall'])
    need(answers.get('first_sha256')==digest(first) and answers.get('narrative_sha256')==digest(story),
         "Lock the first reading and author intent before reconciliation")
    grades=answers.get('grades',{})
    need(grades.keys()>=story['beats'].keys(),"Score each change, including missing ones")
    # Author intent is a lower bound. A reader can add missing operations even
    # when every planned transition was legible. Existing proofs still replay.
    omitted=answers.get('omissions',[])
    need(isinstance(omitted,list) and all(isinstance(s,str) and s.strip() for s in omitted),
         "Name missing source operations")
    missing=list(omitted)
    used=set()
    for key,grade in grades.items():
        value=grade.get('result')
        need(value in ('clear','partial','wrong','absent'),"Unknown result")
        concrete(grade,('reason',))
        refs=grade.get('observations')
        need(isinstance(refs,list) and all(type(i)is int and 0<=i<len(rows) for i in refs)
             and (bool(refs) or value=='absent'),"Cite only real first-pass observations")
        used.update(refs)
        if value!='clear':missing.append(key)
    need(answers.get('decision') in ('accept','revise'),"Explicit reader decision required")
    return dict(clear=len(grades)+len(omitted)-len(missing),total=len(grades)+len(omitted),unresolved=missing,
                accepted=not missing and answers['decision']=='accept' and used==set(range(len(rows))))


def gate_check(spec, mechanism, raw, row=None, reader=None):
    flow=spec.get('flow')
    if not flow:return  # flow.audit separately restricts exemption to comparisons
    story=flow.get('narrative')
    validate(story,flow,mechanism,raw)
    coverage(story,flow,mechanism)
    if row is not None:
        trace=row.get('trace',{})
        outcome=assess(trace.get('first',{}),trace.get('reconciliation',{}),story,raw,reader)
        need(outcome['accepted'],"Blind read incomplete, disputed or vetoed. Redraw before approval.")


def add_parser(commands):
    p=commands.add_parser('story-method',help='Check a visual narrative or isolate a caption-free reading')
    sub=p.add_subparsers(dest='action',required=True)
    for name in ('check','isolate','record','grade'):
        cmd=sub.add_parser(name)
        def option(key):
            cmd.add_argument('--'+key,required=True,type=str if key=='reader' else Path)
        if name!='record':option('svg')
        if name in ('check','grade'):option('flow');option('mechanism')
        if name=='record':option('image');option('recall')
        if name in ('record','grade'):option('reader')
        if name=='grade':option('first');option('assessment')
        if name in ('isolate','record'):option('out-dir')


def command(args):
    if args.action=='record':
        data=read(args.recall)
        recall(data)
        packet=dict(reader=args.reader,picture_sha256=hashlib.sha256(args.image.read_bytes()).hexdigest(),recall=data)
        write_fresh(args.out_dir,{'first.json':encoded(packet)})
        return dict(status='recorded',first_sha256=digest(packet))
    raw=args.svg.read_text(encoding='utf8')
    if args.action=='isolate':
        write_fresh(args.out_dir,{'figure.png':picture(raw)})
        return dict(status='isolated',picture_sha256=fingerprint(raw))
    from .flow import check
    flow=read(args.flow);mechanism=read(args.mechanism)
    report=check(raw,flow,mechanism)
    story=flow.get('narrative')
    info=validate(story,flow,mechanism,raw)
    if args.action=='check':return dict(report,**info,coverage=coverage(story,flow,mechanism))
    outcome=assess(read(args.first),read(args.assessment),story,raw,args.reader)
    return dict(status='read' if outcome['accepted'] else 'revise',**outcome)


def source_read(first, figures, pages):
    """Independent open-set assessment. Readers discover the denominator, including absent facts."""
    import re
    from .method_reading import clean
    def norm(s):
        return re.sub(r'[\s\u00ad-]+','',clean(s)).casefold()
    need(len(first)==len(figures)>0,'Review every picture')
    reports=[]
    for idx,(recall,report) in enumerate(zip(first,figures),1):
        seen=recall.get('seen')
        need(isinstance(seen,list) and seen and all(isinstance(x,str) and x.strip() for x in seen),
             'No sealed observations')
        needs=report.get('requirements')
        missing=report.get('omissions')
        need(isinstance(needs,list) and needs and isinstance(missing,list) and
             report.get('decision') in ('accept','revise'),'Independent source inventory required')
        gaps=list(missing)
        for row in needs:
            pg=str(row['page'])
            quote=norm(row['quote'])
            refs=row['refs']
            if pg not in pages or len(quote)<5 or quote not in norm(pages[pg]):
                gaps.append('Check source p.'+pg+': '+row['rule'])
            if row['result']!='clear' or not refs or not all(
                    type(i) is int and 1<=i<=len(seen) for i in refs):
                gaps.append(row['rule'])
        reports.append(dict(figure=idx,required=len(needs),gaps=gaps,art=report['art'],fix=report['fix'],
                            accepted=not gaps and report['decision']=='accept'))
    return dict(accepted=all(a['accepted'] for a in reports),figures=reports)
