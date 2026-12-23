"""Typeset short native figure labels at the intended publication width."""
import hashlib
import json
import math
import re
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from xml.etree import ElementTree as ET

from .review_contracts import need
from .svg_validator import validate_svg_bytes


def match(source, *args, **kwargs):
    # Reading a receipt or auditing scene text must not load the typesetting engine.
    from .scientific_typesetting import match as match_style
    return match_style(source, *args, **kwargs)


_historical = ContextVar("historical_label_replay", default=False)


@contextmanager
def historical_label_replay():
    """Only for guard verification against a pinned, pre-policy workflow."""
    token = _historical.set(True)
    try:
        yield
    finally:
        _historical.reset(token)


def require_unlettered(svg):
    """No new labelled study can skip a measured, replayable lettering proof."""
    if not _historical.get():
        need(not any(el.get("id","").startswith("label-") or el.tag.split("}")[-1]=="text"
                     for el in ET.fromstring(svg).iter()),
             "Run letter-method and supply --lettering for editable method labels")


def _prose(text):
    """Count alone cannot distinguish a quoted sample or a proper name from prose."""
    if re.match(r"^(?:(?:if|when|unless|until|only if)\b|若|当.+时|仅当)", text, re.I):
        return False
    return re.search(
        r"^(?:note|example|explanation|说明|注|示例)\s*[:：]|"
        r"^(?:this|that|these|we|it|here|they)\s+\w+(?:\s+\w+|s\b)|"
        r"(?:^|\s)(?:is|are|was|were|helps|allows|improves|reduces|increases|"
        r"shows|illustrates|represents|indicates|means|uses|keeps|captures|"
        r"enables|removes|provides|ensures|yields|corresponds to|used to|so that)\s+\w+|"
        r"^(?:这里|此处|这是|这会|这使|例如|也就是|为了|用于|即为|图中|如图)|"
        r"(?:用于|用来|从而|以便|表示了|可以|有助于|意味着|越[高低大小]越)|"
        r"[\u3400-\u9fff][。！？]|(?:[a-z]{2,}\s+){2,}[a-z]{2,}[.!?]$",
        text, re.I)


def _gloss(text):
    """Only a candidate when paired with a nearby, more prominent heading."""
    if re.search(r"\b(?:example|illustration)\b|i\.e\.|e\.g\.|示例|举例|说明|解释", text, re.I):
        return True
    if re.search(r"\d|[=≤≥<>%±]|(?:^|\s)(?:if|when|unless|only|per)\b|仅|时$|条件", text, re.I):
        return False
    return (len(re.findall(r"[a-z]{2,}", text, re.I)) >= 3
            or len(re.findall(r"[\u3400-\u9fff]", text)) >= 7
            or re.search(r"^(?:for|via|with|by|from|same|more|less|without)\s+|^(?:通过|根据|基于|用来)", text, re.I))


def _position(row):
    """Compare text anchors and line centres, not a container's upper-left corner."""
    size = row.get("font_size", 10)
    strong = row.get("font_role") == "title" or row.get("weight") in ("bold", "700", 700)
    if "bbox" in row:
        left, top, right, bottom = row["bbox"]
        pad = row.get("padding", 0)
        align = row.get("align", "left")
        x = {"left": left+pad, "center": (left+right)/2, "right": right-pad}[align]
        y = (top+bottom)/2 if row.get("valign", "center") == "center" else top + pad + size/2
    else:
        x, y = row["anchor"]
    return x, y, size, strong


def require_direct_labels(rows, *, direct=(), samples=()):
    """Reject clear prose and subordinate glosses. Keep ambiguous cases for review."""
    if _historical.get():
        return
    groups = defaultdict(list)
    issues = {}
    for key, row in rows.items():
        text = " ".join(str(row.get("text", "")).split())
        if not text or key in samples:
            continue
        if _prose(text):
            issues[key] = "prose"
        if (row.get("bbox") or row.get("anchor")) and row.get("type", "text") == "text":
            groups[row.get("parent")].append((key, text, *_position(row)))
    for group in groups.values():
        for key, text, x, y, size, bold in group:
            if key in direct or key in issues:
                continue
            gloss = _gloss(text)
            for title, name, u, v, em, strong in group:
                if not (.55*em <= y-v <= 2.1*em and abs(x-u) <= .8*em):
                    continue
                if not (em >= 1.15*size or (strong and not bold and em >= size)):
                    continue
                if len(name) > 1 and any(c.isalpha() for c in name) and (gloss or name.casefold()==text.casefold()):
                    issues[key] = f"subtitle under {title}"
                    break
    if issues:
        details = ", ".join(f"{k} ({reason})" for k, reason in issues.items())
        raise ValueError("Remove explanatory text or directly label the necessary object, "
                         "operation or condition: " + details)


def review_labels(lines):
    """Advisories for editorial judgement. Quoted examples and units may be needed."""
    long, repeated, words = [], [], 0
    seen = Counter()
    for key, text in lines.items():
        text = " ".join(text.split())
        count = len(text.split())
        words += count
        if count > 5 or len(re.findall(r"[\u3400-\u9fff]", text)) > 12 or re.search(r"[。！？]|[.!?]\s+[A-Z]",text):
            long.append(key)
        if count >= 2:
            seen[text.casefold()] += 1
            if seen[text.casefold()] > 1:
                repeated.append(key)
    return dict(labels=len(lines),space_delimited_words=words,review_for_caption=long,
                review_repeated_phrases=repeated)


def scale_policy(body_pt, minimum, size):
    # Project defaults only, not a claim about publishers' house rules.
    body_pt = body_pt or 10.0
    from .scientific_typesetting import figure_sizes
    recommended = figure_sizes(body_pt)['body']
    floor = recommended if minimum is None else minimum
    target = max(floor,recommended) if size is None else size
    need(all(math.isfinite(x) and x>0 for x in (target,floor)) and target>=floor,
         "Label size below the selected publication minimum")
    need(target < body_pt, "All figure labels must be strictly smaller than manuscript body")
    return floor,target


def compile_labels(data, style, width, minimum=None, size=None, family="label", hierarchy=False):
    from .scientific_typesetting import Lettering, face, font_path, sha
    need(validate_svg_bytes(data)["status"]=="pass", "Static native SVG required")
    tree=ET.fromstring(data)
    need(math.isfinite(width) and 20<=width<=1600, "Specify the final width in pt")
    view=[float(t) for t in tree.get("viewBox","").replace(","," ").split()]
    need(len(view)==4 and all(math.isfinite(x) for x in view) and min(view[2:])>0,
         "Missing valid viewBox")
    x0,y0,w,h=view
    factor=width/w
    need(20<=h*factor<=1600,"Check the final figure height")
    floor,target=scale_policy(style["body_pt"],minimum,size)
    from .scientific_typesetting import figure_sizes
    title=max(target,figure_sizes(style["body_pt"])["title"])
    unit=target/factor
    need(family in ("label","title"),"Select the matched label or title family")
    key=face(style[family])
    font=Lettering(key)
    roles={}
    authored_rows={}
    faces={key:font}
    tree.set("width",f"{width:.7f}pt")
    tree.set("height",f"{h*factor:.7f}pt")
    namespace=tree.tag.split("}")[0]+"}" if "}" in tree.tag else ""
    if namespace:
        ET.register_namespace("",namespace[1:-1])
    lines, boxes, paths, labels = {}, {}, {}, {}
    parents={child:p for p in tree.iter() for child in p}

    class Collector:
        def shape(self, node, owner, tag, **kw):
            box=kw["reference_bbox"]
            bounds.append(box)
            commands.append(kw["d"])

    for el in tree.iter(namespace+"text"):
        name=el.get("id","")
        need(name.startswith("label-") and len(name)>6 and name not in lines,
             "Use distinct label-* IDs for all text")
        ancestor=el
        authored = {}
        while ancestor is not None:
            need(ancestor.tag in {namespace+t for t in ("svg","g","text")}
                 and not ({"style","transform","clip-path","mask","opacity","display","visibility",
                           "fill-opacity","filter"} & set(ancestor.attrib))
                 and (ancestor is tree or ancestor.tag!=namespace+"svg"),
                 "Use direct, untransformed labels in canvas coordinates")
            for prop in ("font-size", "font-weight"):
                if prop in ancestor.attrib:
                    authored.setdefault(prop, ancestor.get(prop))
            ancestor=parents.get(ancestor)
        allowed={"id","x","y","fill","text-anchor","font-family","font-size","font-weight",
                 "textLength","lengthAdjust"}
        need(not len(el) and set(el.attrib)<=allowed and el.get("text-anchor","start") in {"start","middle","end"},
             "Use a plain, single-line text element")
        ink=el.get("fill","#202428")
        need(re.fullmatch(r"#[0-9a-fA-F]{6}",ink) and ink.lower()!="#ffffff",
             "Use a visible solid label colour")
        line=(el.text or "").strip()
        need(line and "\n" not in line and not re.search(r"[$=≈∑∏∫]|\\(?:frac|sum|sqrt)\b",line),
             "Use native math for equations; avoid empty or multiline labels")
        x,y=float(el.attrib["x"]),float(el.attrib["y"])
        need(math.isfinite(x) and math.isfinite(y),"Nonfinite label location")
        bounds,commands=[],[]
        use_key,em,bold=key,unit,False
        if hierarchy:
            display=name.startswith("label-display-")
            bold=display or name.startswith("label-key-")
            if bold:
                use_key=face(style["title" if display else family],True)
                em=title/factor if display else unit
                if use_key not in faces:
                    faces[use_key]=Lettering(use_key)
                roles[name]=dict(face=use_key,pt=em*factor,sha256=sha(font_path(use_key)))
        chosen=faces[use_key]
        chosen.paint(Collector(),None,name,line,em,x,y,el.get("text-anchor","start"),ink)
        left,top,right,bottom=[(min if i<2 else max)(b[i] for b in bounds) for i in range(4)]
        need(left>=x0 and top>=y0 and right<=x0+w and bottom<=y0+h,
             "Label outside publication frame: "+name)
        for other,(a,b,c,d) in boxes.items():
            need(min(right,c)<=max(left,a) or min(bottom,d)<=max(top,b),
                 "Overlapping labels: "+other+" / "+name)
        boxes[name]=[left,top,right,bottom]
        lines[name]=line
        paths[name]=" ".join(commands)
        # Capture the authored hierarchy before the common publication size replaces it.
        # Anchor distances stay in viewBox units. Replay checks the editable labels too.
        size = re.fullmatch(r"(\d+(?:\.\d+)?)(?:px|pt)?", authored.get("font-size",""))
        labels[name] = dict(text=line, parent=parents[el], anchor=(x,y),
                            weight=authored.get("font-weight"), font_size=float(size[1]) if size else unit)
        if hierarchy:
            authored_rows[name]=dict(labels[name])
            labels[name].update(font_size=em,weight="bold" if bold else "normal")
        el.text=line
        el.attrib.update({"font-family":chosen.name,"font-size":str(em),"font-weight":"bold" if bold else "normal",
                          "textLength":str(chosen.width(line,em)),"lengthAdjust":"spacingAndGlyphs","fill":ink})
    need(lines,"No editable labels to measure")
    if hierarchy:
        require_direct_labels(authored_rows)
    require_direct_labels(labels)
    editable=ET.tostring(tree,encoding="utf-8")
    for el in list(tree.iter(namespace+"text")):
        name,ink=el.get("id"),el.get("fill")
        el.clear()
        el.tag=namespace+"path"
        el.attrib.update(id=name,fill=ink,d=paths[name])
    svg=ET.tostring(tree,encoding="utf-8")
    need(validate_svg_bytes(svg)["status"]=="pass","Invalid outlined SVG")
    result=dict(version=1,source_sha256=style["source_sha256"],profile=style["profile"],
                fallback=style["fallback"],body_pt=style["body_pt"],width_pt=width,
                height_pt=h*factor,family=family,font=font.name,font_sha256=sha(font_path(key)),
                minimum_pt=floor,label_pt=target,**review_labels(lines),
                editable_sha256=hashlib.sha256(editable).hexdigest(),svg_sha256=hashlib.sha256(svg).hexdigest())
    if hierarchy:
        result.update(version=2,hierarchy=True,roles=roles)
    return editable,svg,result


def run(args):
    out=args.out_dir
    need(not out.exists(),"Use a fresh lettering directory")
    editable,svg,report=compile_labels(args.svg.read_bytes(),match(args.source),args.width_pt,
                                       args.minimum_pt,args.label_pt,args.family,getattr(args,"hierarchy",False))
    out.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        folder=Path(tmp)/"labels"
        folder.mkdir()
        (folder/"editable.svg").write_bytes(editable)
        (folder/"method.svg").write_bytes(svg)
        (folder/"lettering.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
        folder.rename(out)
    return dict(status="pass",**{k:report[k] for k in ("labels","font","label_pt","width_pt",
               "review_for_caption","review_repeated_phrases","fallback")})


def replay(source, path, svg):
    need(path.name=="lettering.json","Use the original lettering.json report")
    report=json.loads(path.read_text(encoding="utf8"))
    need(report.get("body_pt"),"Unmeasured manuscript body: draft lettering only")
    editable=path.with_name("editable.svg").read_bytes()
    _,rebuild,verified=compile_labels(editable,match(source),report["width_pt"],report["minimum_pt"],
                                     report["label_pt"],report["family"],report.get("hierarchy",False))
    need(report==verified and svg==rebuild and hashlib.sha256(editable).hexdigest()==report["editable_sha256"],
         "Label proof does not match manuscript, measured text or final SVG")
    return verified
