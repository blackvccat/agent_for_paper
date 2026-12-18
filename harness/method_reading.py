"""Evidence plumbing for an agent-authored method figure. This module has no drawing vocabulary."""
import hashlib
import json
import re
import tempfile
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET

from .review_contracts import need, checked_ref
from .lettering import require_unlettered
from .svg_validator import validate_svg_bytes


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clean(text):
    text = unicodedata.normalize("NFKC", text)
    return " ".join(re.sub(r"(?<=[a-z])-\s*\n(?=[a-z])", "", text).split())


def method_text(page):
    """Discard only sustained, aligned runs of small, isolated outer line numbers."""
    from collections import defaultdict
    candidates=defaultdict(list)
    lines=[]
    w=page.rect.width
    for block in page.get_text('dict',flags=0)['blocks']:
        for line in block.get('lines',[]):
            spans=line['spans']
            text=''.join(s['text'] for s in spans)
            x,y,u,v=line['bbox']
            digits=text.strip()
            if (len(spans)==1 and spans[0]['size']<=9 and re.fullmatch('[0-9]{1,5}',digits)
                    and (u<w*.085 or x>w*.915)):
                side='left' if u<w*.085 else 'right'
                candidates[(side,spans[0]['font'],round(spans[0]['size'],1))].append(
                    (y,len(lines),int(digits),x,u))
            lines.append(text)
    margins=set()
    for items in candidates.values():
        run=[]
        for item in sorted(items):
            if run and not (item[2]==run[-1][2]+1 and 5<item[0]-run[-1][0]<40
                    and min(abs(item[k]-run[-1][k]) for k in (3,4))<3):
                run=[]
            run.append(item)
            if len(run)==6:margins.update(a[1] for a in run)
            if len(run)>6:margins.add(item[1])
    if not margins:return clean(page.get_text())
    return clean('\n'.join(s for i,s in enumerate(lines) if i not in margins))


def read_pages(source, pages):
    import fitz
    with fitz.open(source) as doc:
        need(doc.is_pdf and not doc.needs_pass, "Supply an accessible source PDF")
        indices = set()
        for part in pages.split(","):
            match = re.fullmatch(r"(\d+)(?:-(\d+))?", part.strip())
            need(match is not None, "Use PDF pages, for example 2-4,7")
            start = int(match[1])
            stop = int(match[2] or start)
            need(1 <= start <= stop <= len(doc), "Page range outside PDF")
            indices.update(range(start, stop+1))
        blocks = {}
        for page in sorted(indices):
            for x0,y0,x1,y1,t,i,kind in doc[page-1].get_text("blocks"):
                if kind == 0 and clean(t):
                    blocks[f"p{page}b{i}"] = dict(page=page, rect=[round(n,2) for n in (x0,y0,x1,y1)],
                                                   text=clean(t))
    need(blocks, "No text layer on these pages. Verify a transcription against the original.")
    return dict(version=1, source_sha256=sha(source), pages=pages, blocks=blocks)


def reading(args):
    data = read_pages(args.source, args.pages)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf8") as file:
            json.dump(data,file,ensure_ascii=False,indent=2)
    answer = dict(status="pass", source_sha256=data["source_sha256"], blocks=len(data["blocks"]))
    if args.blocks:
        keys = args.blocks.split(",")
        need(all(key in data["blocks"] for key in keys), "Unknown page/block ID")
        answer["passages"] = {key:data["blocks"][key]["text"] for key in keys}
    elif not args.summary:
        answer["index"] = {key:b["text"][:65] for key,b in data["blocks"].items()}
    return answer


def index(rows, what):
    need(isinstance(rows,list) and rows and all(isinstance(r,dict) and isinstance(r.get("id"),str)
         and r["id"].strip() for r in rows), "Missing " + what)
    mapped = {r["id"]:r for r in rows}
    need(len(mapped)==len(rows), "Duplicate "+what)
    return mapped


def required(row, *keys):
    for key in keys:
        need(isinstance(row.get(key),str) and row[key].strip(), "Missing "+key)


def validate(data, story, svg):
    """Evidence is checked for existence, never treated as proof of entailment."""
    need(story.get("version") in (1,2) and story.get("source_sha256")==data["source_sha256"],
         "Story refers to another source")
    required(story,"question","answer","scope","language","omissions","selection_reason")
    choices = index(story.get("alternatives"),"proposed readings")
    need(len(choices)>=2 and story.get("selected") in choices, "Compare distinct explanations")
    for c in choices.values():
        required(c,"entry","visual_relation","risk")
    need(len({clean(c["visual_relation"]).casefold() for c in choices.values()})==len(choices),
         "Reworded headings do not establish a new visual relation")
    anchors = index(story.get("evidence"),"source passages")
    for anchor in anchors.values():
        required(anchor,"block","quote","section")
        b = data["blocks"].get(anchor["block"])
        q = clean(anchor["quote"])
        need(b and len(q)>=12 and q in b["text"],"Missing quotation in cited block: "+anchor["id"])
        need(anchor.get("role") in ("body","caption"), "Declare prose or caption")
        if anchor["role"]=="body":
            need(not re.match(r"^(?:Fig(?:ure)?\.?|Table|图|表)\s*\d",b["text"],re.I),
                 "Caption alone cannot serve as method prose")
    need(validate_svg_bytes(svg)["status"]=="pass","Need a static vector-only SVG")
    tree = ET.fromstring(svg)
    ink = {}
    def visit(el, hidden=False):
        tag = el.tag.split("}")[-1]
        style = dict(el.attrib)
        for part in style.get("style","").split(";"):
            if ":" in part:
                key,value=part.split(":",1)
                style[key.strip()]=value.strip().lower()
        hidden = (hidden or tag in {"defs","clipPath","mask","symbol","pattern"}
                  or style.get("display")=="none" or style.get("visibility") in {"hidden","collapse"}
                  or re.fullmatch(r"0+(?:\.0+)?%?",style.get("opacity","1")))
        visible = not hidden and tag in {"path","rect","circle","line","ellipse","polygon","polyline","text"}
        for child in el:
            visible = visit(child,hidden) or visible
        if visible and el.get("id"):
            ink[el.get("id")] = el
        return visible
    visit(tree)
    claims = index(story.get("claims"),"method obligations")
    touched = set()
    for c in claims.values():
        required(c,"subject","change","condition","cannot_infer")
        ids = c.get("evidence")
        need(isinstance(ids,list) and ids and set(ids)<=anchors.keys(), "Missing claim evidence")
        body = {anchors[i]["block"] for i in ids if anchors[i]["role"]=="body"}
        need(body,"A method claim needs body evidence")
        touched.update(body)
        need(isinstance(c.get("ink_ids"),list) and c["ink_ids"] and set(c["ink_ids"])<=ink.keys(),
             "Missing visible illustration group: "+c["id"])
    need(len(touched)>=2,"Check the method over at least two distinct prose blocks")
    summary = dict(claims=list(claims),body_blocks=sorted(touched),selected=story["selected"])
    if story["version"]==2:
        from .divergence import replay
        need(isinstance(story.get("design"),dict), "Missing sketch comparison")
        summary.update(replay(story,svg))
    else:
        need("design" not in story, "Use version 2 to validate design evidence")
    return summary


def compile_study(args):
    import fitz
    data = json.loads(args.reading.read_text(encoding="utf8"))
    need(read_pages(args.source,data["pages"])==data,"Reading no longer matches the source")
    story = json.loads(args.story.read_text(encoding="utf8"))
    need(story.get("version")==2 or getattr(args,"legacy_study",True),
         "Run sketch-method and select-method first. For v1 archives only, use --legacy-study")
    svg = args.svg.read_bytes()
    summary = validate(data,story,svg)
    typography = getattr(args,"lettering",None)
    if typography is None and args.svg.name=="method.svg" and args.svg.with_name("lettering.json").is_file():
        typography=args.svg.with_name("lettering.json")
    if typography:
        from .lettering import replay
        summary["lettering"]=replay(args.source,typography,svg)
    else:
        require_unlettered(svg)
    target=args.out_dir
    need(not target.exists(),"Use a fresh proof directory")
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        work=Path(folder)/"proof"
        work.mkdir()
        with fitz.open(stream=svg,filetype="svg") as original:
            width,height=original[0].rect.width,original[0].rect.height
            need(20<=width<=1600 and 20<=height<=1600,"Invalid illustration size")
            if args.backend=="chrome":
                from .render_backends import chrome_pdf
                pdf=chrome_pdf(svg,width,height)
            else:
                pdf=original.convert_to_pdf()
        if typography:
            for item in ("lettering.json","editable.svg"):
                (work/item).write_bytes(typography.with_name(item).read_bytes())
        (work/"figure.pdf").write_bytes(pdf)
        with fitz.open(work/"figure.pdf") as doc:
            need(len(doc)==1 and not doc[0].get_images() and doc[0].get_bboxlog(),
                 "Unexpected blank or raster output")
            for name,dpi,cs in (("figure.png",210,fitz.csRGB),("grey.png",144,fitz.csGRAY)):
                doc[0].get_pixmap(dpi=dpi,colorspace=cs,alpha=False).save(work/name)
        result=dict(status="pass",scope="agent-designed study",independent_review_required=True,
                    source_sha256=sha(args.source),story_sha256=sha(args.story),svg_sha256=sha(args.svg),
                    reading_sha256=sha(args.reading),backend=args.backend,**summary)
        result["outputs"]={f.name:sha(f) for f in sorted(work.iterdir())}
        # This input is bound by svg_sha256, separate from the derived proof outputs.
        (work/"method.svg").write_bytes(svg)
        (work/"report.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf8")
        work.rename(target)
    if args.summary:
        return {k:result[k] for k in ("status","scope","selected","claims","body_blocks","independent_review_required")}
    return result


def check_binding(binding, base, mechanism, nodes):
    """Allow unrestricted agent proposals to enter a new blueprint without using heuristic carriers."""
    paths={key:checked_ref(binding.get(key),base) for key in ("source","story","reading","svg","report")}
    need(sha(paths["source"]) in {s["sha256"] for s in mechanism["sources"]},
         "Method source is outside the approved mechanism")
    def load(key):
        return json.loads(paths[key].read_text(encoding="utf8"))
    data,story,report=load("reading"),load("story"),load("report")
    need(read_pages(paths["source"],data["pages"])==data,"Evidence changed")
    svg = paths["svg"].read_bytes()
    summary=validate(data,story,svg)
    need(all(report.get(k)==v for k,v in summary.items()) and
         all(report.get(k+"_sha256")==sha(paths[k]) for k in ("source","story","reading","svg")),
         "Proof and authored method disagree")
    if "lettering" in report:
        from .lettering import replay
        for item in ("lettering.json","editable.svg"):
            checked_ref(dict(path=item,sha256=report["outputs"][item]),paths["report"].parent)
        need(report["lettering"]==replay(paths["source"],paths["report"].with_name("lettering.json"),
                                        svg),"Lettering changed")
    else:
        require_unlettered(svg)
    for f in ("figure.pdf","figure.png","grey.png"):
        checked_ref(dict(path=f,sha256=report["outputs"][f]),paths["report"].parent)
    links=binding.get("realization",{})
    need(set(links)==set(summary["claims"]),"Every authored claim needs a scene mapping")
    for claim,link in links.items():
        target=link.get("node_id")
        need(target in nodes and isinstance(link.get("scene_ids"),list) and link["scene_ids"]
             and set(link["scene_ids"])<=set(nodes[target]),"Unknown realization for "+claim)
    return summary
