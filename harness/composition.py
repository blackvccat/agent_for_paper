"""Measure publication space, diagnose visual contrasts and bind individual reviews.

No inference of scientific intent from titles or field names. The agent supplies
the task, units and reference; the reader decides what the drawing conveys.
"""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
from itertools import combinations
from pathlib import Path
import re
from statistics import median

from .review_contracts import need, sha


def add_parser(commands):
    p = commands.add_parser("plan-layout", help="Measure columns and body lettering before composing a plate")
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--page", required=True, type=int, help="One-based manuscript page")
    p.add_argument("--height", type=float, help="Proposed final plate height in points")
    p.add_argument("--kind", choices=("main", "detail"), default="main")
    p = commands.add_parser("study-contrast", help="Inspect actual inks or compare reported measurements with a reference")
    p.add_argument("--svg", type=Path)
    p.add_argument("--csv", type=Path)
    for key in ("key", "value", "baseline", "lower", "upper", "unit"):
        p.add_argument("--"+key)
    p.add_argument("--order", action="append", help="Comparable reported field, in reading order")
    p.add_argument("--ascending", action="store_true", help="Lower values first for ordered readings")
    p.add_argument("--null", type=str, help="Explicit reference for intervals on the reported scale")


def measure(source, page, height=None, kind="main"):
    import fitz
    need(kind in ("main", "detail"), "Unknown figure role")
    rows, fonts = [], Counter()
    with fitz.open(source) as doc:
        need(1 <= page <= len(doc), "Page outside source")
        region = doc[page-1].rect
        need(height is None or 0 < height <= region.height, "Invalid physical height")
        sample = sorted({page, page-1, page+1, *range(1, 6)} & set(range(1, len(doc)+1)))
        for i in sample:
            pg = doc[i-1]
            if abs(pg.rect.width-region.width) > 1 or pg.rotation:
                continue
            for b in pg.get_text("dict", flags=0)["blocks"]:
                for line in b.get("lines", []):
                    if abs(line["dir"][1]) > .01:
                        continue
                    x, _, end, _ = line["bbox"]
                    if end-x < .18*region.width or sum(len(s["text"].strip()) for s in line["spans"]) < 16:
                        continue
                    rows.append((x, end, i))
                    for s in line["spans"]:
                        fonts[s["font"], round(s["size"], 2)] += len(s["text"].strip())
    # Cluster by actual line starts, then look for repeated ends. Require
    # simultaneous use on a shared page; alternating page margins are not columns.
    spans = []
    for start, freq in Counter(round(x) for x, _, _ in rows).most_common(12):
        if freq < 5:
            break
        group = [(x, y, i) for x, y, i in rows if round(x) == start]
        end, count = Counter(round(y, 1) for _, y, _ in group).most_common(1)[0]
        if count < 3:
            continue
        left = round(median(x for x, _, _ in group), 3)
        right = round(median(y for _, y, _ in group if round(y, 1) == end), 3)
        spans.append((left, right, count, {n for n, c in Counter(i for _, _, i in group).items() if c >= 3}))
    pairs = [(a,b) for a,b in combinations(sorted(spans), 2)
             if 2 <= b[0]-a[1] < region.width*.18 and a[3] & b[3]
             and b[1]-a[0] >= .56*region.width]
    dominant = max(spans, key=lambda s:s[2]) if spans else None
    if pairs:
        cols = list(max(pairs, key=lambda p: min(x[2] for x in p)))
    elif dominant and dominant[1]-dominant[0] >= .56*region.width:
        cols = [dominant]
    else:
        cols = []
    result = dict(source_sha256=sha(source), page=page, sample_pages=sample, role=kind,
                  body_font=[dict(name=f,pt=s) for (f,s),_ in fonts.most_common(2)],
                  columns=[dict(left=x,right=y,lines=c,width_pt=round(y-x,3)) for x,y,c,_ in cols],
                  status="pass" if cols else "unresolved", placement="unverified")
    if cols:
        a, b = cols[0][0], cols[-1 if kind=="main" else 0][1]
        result.update(edges_pt=[a,b], width_pt=round(b-a,3))
        if height:
            result["aspect"] = round((b-a)/height, 4)
    return result


def type_area(source,layout):
    """Estimate vertical limits from occupied body lines, never from a TBD rectangle."""
    import fitz
    spans=[]
    with fitz.open(source) as doc:
        for n in layout['sample_pages']:
            p=doc[n-1]
            lines=[line['bbox'] for block in p.get_text('dict',flags=0)['blocks']
                   for line in block.get('lines',[]) if line['bbox'][2]-line['bbox'][0]>.19*p.rect.width]
            if len(lines)>12:
                spans.append(max(b[3] for b in lines)-min(b[1] for b in lines))
    return round(median(spans),2) if spans else None


def print_choices(layout,size,smallest,body,options=None):
    """Project labels and aspect ratio before choosing a column, a spread or a redraw."""
    cfg=options or {}
    cols=layout.get('columns',[])
    w,h=size
    minimum=cfg.get('minimum_pt',max(7,round(body*.72,2)))
    height=layout.get('type_height')
    available=cfg.get('available_pt') or (height-cfg.get('reserve_pt',body*8) if height else None)
    choices=[]
    widths=[('column',min(c['width_pt'] for c in cols))] if cols else []
    if len(cols)>1:widths.append(('spread',layout['width_pt']))
    # An approved reflow can differ from the original nominal column width.
    # A fixed slot is a measurement, not an invitation to enlarge the artwork.
    slot=cfg.get('slot_pt')
    if slot:
        available=slot[1]
        mode='spread' if len(cols)>1 and slot[0]>max(c['width_pt'] for c in cols)+1 else 'column'
        widths=[(mode,slot[0])]
    for mode,width in widths:
        scale=min(width/w,available/h) if slot else min(width/w,1.05)
        largest=cfg.get('largest_pt')
        within=largest is None or largest*scale<body
        pt=round(smallest*scale,2) if smallest else None
        y=round(h*scale,3)
        choices.append(dict(mode=mode,width_pt=round(w*scale,3),height_pt=y,
                            printed_pt=pt,usable=bool(available and y<=available and
                            (pt is None or pt>=minimum) and within),scale=round(scale,5)))
        if largest is not None:
            choices[-1].update(largest_printed_pt=largest*scale,below_body=within)
    order=choices if cfg.get('role','main')=='detail' else choices[::-1]
    chosen=next((c for c in order if c['usable'] and
                 (slot or c['mode']=='column' or c['width_pt']>=layout['width_pt']*.92)),None)
    return dict(available_pt=available,minimum_pt=minimum,options=choices,
                recommend=chosen['mode'] if chosen else 'recompose',placement='proof only')


def fit_sources(root,targets,choices,out):
    """Write isolated TeX proposals. Never execute manuscript code or replace real content."""
    root=root.resolve(strict=True)
    files={}
    proposals={}
    def fragment_path(filename):
        rel=Path(filename)
        need(not rel.is_absolute() and '..' not in rel.parts and rel.suffix=='.tex','Local TeX fragments only')
        src=(root/rel).resolve(strict=True)
        need(root in src.parents and src.is_file(),'Source outside the project')
        if rel not in files:files[rel]=src.read_text(encoding='utf8')
        return rel,src
    for name,info in targets.items():
        rel,src=fragment_path(info['file'])
        slot=info['slot']
        need(slot.strip() and '\n' not in slot and '\\caption' not in slot and '\\label' not in slot,
             'Give only the placeholder line')
        tex=files[rel]
        matches=[m for m in re.finditer(r'\\begin\{(figure\*?)\}(?:\[[!htbpH]+\])?(.*?)\\end\{\1\}',tex,re.S)
                 if '\\label{'+info['label']+'}' in m[2] and slot in m[2]]
        need(len(matches)==1 and matches[0][2].count(slot)==1 and
             slot in (line.strip() for line in matches[0][2].splitlines()),
             'Locate one uniquely labelled float and an isolated placeholder')
        match=matches[0]
        estimates=choices[name]
        proposals[name]=dict(file=rel.as_posix(),label=info['label'],original=sha(src),**estimates)
        for opt in estimates['options']:
            mode=opt['mode']
            for variant in ([mode,'preferred'] if mode==estimates['recommend'] else [mode]):
                floatname='figure*' if mode=='spread' else 'figure'
                # TeX bp matches the PDF point. No artwork is installed by a fit proof.
                blank=(r'\noindent\makebox[\linewidth][c]{\begingroup\setlength{\fboxsep}{0pt}'
                       r'\setlength{\fboxrule}{0.3bp}\fbox{\rule{0pt}{'+
                       f"{opt['height_pt']-.6:.3f}bp"+r'}\rule{'+f"{opt['width_pt']-.6:.3f}bp"+
                       r'}{0pt}}\endgroup}')
                fragment=('\\begin{'+floatname+'}[t]'+match[2].replace(slot,blank)+'\\end{'+floatname+'}')
                edits=files.setdefault((variant,rel),[])
                need(all(match.end()<=a or match.start()>=b for a,b,_ in edits),'Duplicate float')
                if variant=='preferred' and 'before' in info:
                    # Float placement can move, never the sentence serving as the landmark.
                    ref=info['before']
                    alt,marker=fragment_path(ref['file'])
                    text=files[alt]
                    where=[m.start() for m in re.finditer('^'+re.escape(ref['line'])+'$',text,re.M)]
                    need(len(where)==1 and ref['line'].strip(),'Use one distinct source line for placement')
                    insertion=files.setdefault((variant,alt),[])
                    need(all(not a<where[0]<b for a,b,_ in insertion)
                         and (alt!=rel or not match.start()<=where[0]<match.end()),'Anchor inside a float')
                    insertion.append((where[0],where[0],fragment+'\n\n'))
                    proposals[name]['before']=dict(file=alt.as_posix(),line=ref['line'],original=sha(marker))
                    edits.append((match.start(),match.end(),''))
                else:edits.append((match.start(),match.end(),fragment))
    out.mkdir(parents=True,exist_ok=False)
    for key,edits in files.items():
        if isinstance(key,Path):continue
        variant,rel=key
        if variant=='preferred' and any(row['recommend']=='recompose' for row in proposals.values()):continue
        text=files[rel]
        for a,b,value in sorted(edits,reverse=True):text=text[:a]+value+text[b:]
        dest=out/variant/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(text,encoding='utf8')
    return proposals


def compare_proofs(fit,targets,documents,original):
    """Locate real caption and discussion fragments after reflow. A page number is not an anchor."""
    import fitz
    def norm(text):
        return re.sub(r'[\s\u00ad\-]+','',text.casefold())
    def pages(doc,phrase):
        phrase=norm(phrase)
        need(bool(phrase),'Choose exact caption and discussion fragments')
        return [i+1 for i,page in enumerate(doc) if phrase in page]
    trials={}
    with fitz.open(original) as paper:
        total=len(paper)
        original_body=[norm(page.get_text()) for page in paper]
    need(fit['source']==sha(original) and set(targets)==set(fit['plans']),'Use the matching fit trial')
    for key,path in documents.items():
        need(key in ('column','spread','preferred'),'Unknown trial layout')
        with fitz.open(path) as doc:
            body=[norm(p.get_text()) for p in doc]
            links=sum(len(p.get_links()) for p in doc)
        detail={}
        for name,t in targets.items():
            row=fit['plans'][name]
            mode=row['recommend'] if key=='preferred' else key
            opt=next((a for a in row['options'] if a['mode']==mode),None)
            cap=pages(body,t['caption'])
            discussion=pages(body,t['discussion'])
            need(pages(original_body,t['caption']) and pages(original_body,t['discussion']),
                 'Use fragments found in the authorized manuscript')
            offset=cap[0]-discussion[0] if len(cap)==len(discussion)==1 else None
            detail[name]=dict(caption=cap,discussion=discussion,offset=offset,
                              printed_pt=opt and opt['printed_pt'],legible=bool(opt and opt['usable']))
        trials[key]=dict(pdf=sha(path),pages=len(body),change=len(body)-total,links=links,figures=detail)
    def rank(key):
        row=trials[key]
        distances=[a['offset'] for a in row['figures'].values()]
        return (sum(abs(d) for d in distances),sum(d<0 for d in distances),abs(row['change']))
    usable=[k for k,t in trials.items() if all(v['legible'] and v['offset'] is not None
                                               for v in t['figures'].values())]
    return dict(original_pages=total,variants=trials,suggest=min(usable,key=rank) if usable else None,
                approved=False,scope='Blank layout trials only. Inspect page images before selection.')


def check_span(source, layout):
    """Check both physical edges. No cropping, stretching or automatic reflow."""
    plan = measure(source, layout["page"])
    left, _, right, _ = layout["roi"]
    if len(plan["columns"]) != 2:
        return plan
    x, y = plan["edges_pt"]
    if max(abs(left-x), abs(right-y)) <= 1.6:
        return plan
    from .communication import concrete
    import fitz
    ex = layout.get("span_exception", {})
    need(isinstance(ex,dict) and ex.get("reason") in
         {"protected","publisher","detail","legibility","fixed_slot"},
         "Compose a full-width main figure or document the actual constraint")
    concrete(ex, ("constraint","alternative","quote"))
    with fitz.open(source) as doc:
        n = ex.get("page")
        need(type(n) is int and 1 <= n <= len(doc) and ex["quote"] in doc[n-1].get_text(),
             "Locate the relevant paper evidence for the span decision")
    return plan


def quantitative(path, key, value, unit, baseline=None, lower=None, upper=None, null=None):
    """One row per identified observation. Intervals are on the value scale."""
    from .studio_data import table, number
    digest, rows = table(path)
    need(key and value and unit and unit.strip(), "Specify identity, reported value and units")
    need(bool(lower)==bool(upper)==(null is not None), "Intervals require both endpoints and an explicit reference")
    names = [n for n in (key,value,baseline,lower,upper) if n]
    need(len(set(names)) == len(names) and set(names)<=rows[0].keys(), "Use distinct source fields")
    def num(s):
        number(s)
        return Decimal(str(s))
    seen = set()
    changes, crossings, levels = [], [], []
    for r in rows:
        label = r[key]
        need(label and label not in seen, "Use a unique row identifier, including group if needed")
        seen.add(label)
        v = num(r[value])
        levels.append((v,label))
        if baseline:
            changes.append((v-num(r[baseline]),label))
        if lower:
            lo, hi = num(r[lower]), num(r[upper])
            need(lo <= hi, "Reversed limits at "+label)
            if lo <= num(null) <= hi:
                crossings.append(label)
    out = dict(source_sha256=digest, n=len(rows), unit=unit, fields=names,
               extent=[str(x[0]) for x in (min(levels),max(levels))])
    if baseline:
        out.update(difference=[value,baseline], positive=sum(v>0 for v,_ in changes),
                   negative=sum(v<0 for v,_ in changes), unchanged=sum(v==0 for v,_ in changes),
                   extremes=[dict(key=k,delta=str(d)) for d,k in (min(changes),max(changes))])
    if lower:
        out.update(reference=str(null), intervals_touching_reference=len(crossings), examples=crossings[:6])
    return out


def order_profile(path, key, fields, ascending=False, *, detail=False):
    """Stable order within equal reported values. Never infer differences at ties."""
    from .studio_data import table, number
    fingerprint, rows = table(path)
    need(key and len(fields)>=2 and len(set(fields))==len(fields) and key not in fields
         and set([key]+list(fields))<=rows[0].keys(), "Specify an identity and distinct comparable fields")
    labels = [r[key] for r in rows]
    need(all(labels) and len(set(labels))==len(labels), "Ambiguous observation identity")
    order = list(range(len(rows)))
    axes, moves, positions = [], [], None
    for field in fields:
        values = [number(r[field]) for r in rows]
        order = sorted(order,key=values.__getitem__,reverse=not ascending)
        groups = Counter(values)
        ranks, start = {}, 1
        for v in sorted(groups,reverse=not ascending):
            ranks[v] = (start,start+groups[v]-1)
            start += groups[v]
        current = [ranks[v] for v in values]
        if positions is not None:
            # Rank intervals, not the drawing order inside a tie, determine moves.
            changes = [max(0,a-d)-max(0,c-b) for (a,b),(c,d) in zip(positions,current)]
            moves.append(dict(fields=[axes[-1]["field"],field],
                              moved_up=sum(v>0 for v in changes), moved_down=sum(v<0 for v in changes),
                              examples=[dict(key=labels[i],minimum_shift=changes[i])
                                        for i in sorted(range(len(rows)),key=lambda i:-abs(changes[i]))[:3]
                                        if changes[i]]))
        item = dict(field=field,tied_groups=sum(n>1 for n in groups.values()),
                    leading_count=groups[values[order[0]]], leading_examples=[labels[i] for i in order[:min(3,groups[values[order[0]]])]])
        if detail:
            item.update(order=list(order),rank_intervals=current)
        axes.append(item)
        positions=current
    return dict(source_sha256=fingerprint,n=len(rows),ascending=ascending,axes=axes,changes=moves)


def inks(path):
    """Find colour distinctions likely to collapse on the actual grey proof."""
    from .divergence import vector
    from PIL import ImageColor
    tree = vector(path.read_text())
    colors = Counter(c.upper() for e in tree.iter() for c in (e.get("fill",""), e.get("stroke",""))
                     if re.fullmatch(r"#[0-9a-fA-F]{6}",c))
    grey = {c:ImageColor.getcolor(c,"L") for c,_ in colors.most_common(24)}
    pairs = sorted((abs(grey[a]-grey[b]),a,b) for a,b in combinations(grey,2))
    return dict(svg_sha256=sha(path), explicit_inks=len(colors), grey_levels=grey,
                closest_pairs=pairs[:5], coverage="Explicit RGB attributes only. Check the rendered proof for overlap and opacity.")


def command(args):
    if args.command == "plan-layout":
        from .method_quality import STRUCTURE_CHECKS
        plan=measure(args.source,args.page,args.height,args.kind)
        plan['method_layout_checks']=dict(STRUCTURE_CHECKS)
        return plan
    need(args.csv or args.svg, "Supply a data table or a plate")
    out = {"status":"pass"}
    if args.order:
        need(args.csv and not any((args.value,args.baseline,args.lower,args.upper,args.null)),
             "Use ordered fields separately from differences and intervals")
        out["order"] = order_profile(args.csv,args.key,args.order,args.ascending)
    elif args.csv:
        out["readings"] = quantitative(args.csv,args.key,args.value,args.unit,args.baseline,
                                       args.lower,args.upper,args.null)
    if args.svg:
        out["inks"] = inks(args.svg)
    return out


FACETS = ("layout","logic","method","composition","aesthetics","typography","palette")


def verify_facets(art, raw, measured):
    from .communication import concrete
    from .divergence import vector
    from .studio import visible
    checks = art.get("facets")
    need(isinstance(checks,dict), "Provide independent print observations")
    names = FACETS + (("chart",) if measured else ())
    notes, marks = {}, set()
    for name in names:
        facet = checks.get(name)
        need(isinstance(facet,dict) and isinstance(facet.get("mark"),str) and facet["mark"].strip(),
             "Point to a visible mark for "+name)
        notes[name] = facet.get("finding")
        marks.add(facet["mark"])
    concrete(notes,names)
    if measured:
        concrete(checks["chart"], ("reference","uncertainty","alternative","finding"))
    tree = vector(raw)
    ids = {e.get("id") for e in tree.iter() if e is not tree}
    need(marks <= ids, "Observation cites missing visual evidence")
    for mark in sorted(marks):
        visible(tree,mark)


def check_alternative(raw, study, other_raw, other_study, csv):
    """A second data reading must change the measured marks themselves."""
    from .divergence import vector
    from .studio import verify_data
    for name in ("paper_sha256","question","width_pt"):
        need(study.get(name)==other_study.get(name), "Keep the same question, source and width")
    need(study["data"]["kind"]==other_study["data"]["kind"], "Different observation grain")
    need(study.get("question") and study.get("width_pt"), "Unspecified comparison")
    def mapping(spec):
        # Offsets, ink, line weights and new labels do not change the question.
        ignored = {"id","ink","weight","color","stroke","opacity","radius","fill","size","sx","sy"}
        return sorted(tuple(sorted((k,str(v)) for k,v in layer.items() if k not in ignored))
                      for layer in spec["data"]["layers"])
    need(mapping(study) != mapping(other_study), "Use another encoding or data mapping")
    def geometry(svg):
        tree = vector(svg)
        fields = {"x","y","x1","y1","x2","y2","cx","cy","r","width","height","points","d","rx","ry"}
        shapes = sorted((child.tag,tuple(sorted((k,v) for k,v in child.items() if k in fields)))
                        for layer in tree if layer.get("id","").startswith("plot-") for child in layer)
        return (tree.get("width"),tree.get("viewBox").replace(","," ").split()[2]),shapes
    a,marks = geometry(raw)
    b,other = geometry(other_raw)
    need(a == b and marks and other and marks != other,
         "Show another reading at the same width. A recolour or caption change is insufficient")
    verify_data(other_raw,other_study,csv)
