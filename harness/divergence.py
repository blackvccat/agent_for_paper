"""Audit a human/agent design search. No paper, motif or layout lookup."""
import hashlib
import io
import json
import re
import tempfile
from copy import deepcopy
from pathlib import Path
from itertools import combinations
from xml.etree import ElementTree as ET

from .method_reading import clean, index, required, sha
from .review_contracts import need
from .svg_validator import validate_svg_bytes


def digest(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def vector(svg):
    need(isinstance(svg, str) and len(svg.encode()) <= 2_000_000
         and validate_svg_bytes(svg.encode())["status"] == "pass",
         "Use a compact static native SVG")
    return ET.fromstring(svg)


def raster(tree, size=420):
    import fitz
    from PIL import Image
    with fitz.open(stream=ET.tostring(tree), filetype="svg") as doc:
        page = doc[0]
        w, h = page.rect.width, page.rect.height
        need(10 <= min(w,h) and max(w,h) <= 2400, "Bad SVG extent")
        z = size/max(w,h)
        pix = page.get_pixmap(matrix=fitz.Matrix(z,z), alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def remove(tree, identifier):
    result = deepcopy(tree)
    for parent in result.iter():
        for el in parent:
            if el.get("id") == identifier:
                parent.remove(el)
                return result
    raise ValueError("Missing drawing group: "+identifier)


def shapes(tree):
    """Wireframe without typography, ornament paint or canvas padding."""
    out = deepcopy(tree)
    for parent in list(out.iter()):
        for el in list(parent):
            tag = el.tag.split("}")[-1]
            if tag in ("text","title","desc") or el.get("id","").startswith("label-"):
                parent.remove(el)
    for el in out.iter():
        tag = el.tag.split("}")[-1]
        if tag in {"path","rect","line","polygon","polyline","ellipse","circle"}:
            el.attrib.pop("style", None)
            el.attrib.update({"stroke":"black","fill":"none","stroke-width":"1.6"})
    return out


def signature(tree, mark=None):
    from PIL import ImageChops, ImageOps
    if mark is not None:
        # A named but invisible/off-page/occluded group is not evidence.
        need(isinstance(mark,str) and mark, "Missing feature id")
        diff = ImageChops.difference(raster(tree),raster(remove(tree,mark)))
        need(sum(diff.convert("L").histogram()[9:]) >= 30, "Invisible feature: "+mark)
    outline = shapes(tree)
    img = raster(outline)
    if mark is None:
        mask = ImageOps.invert(img.convert("L"))
    else:
        mask = ImageChops.difference(img, raster(remove(outline,mark))).convert("L")
    mask = mask.point(lambda v: 255 if v > 35 else 0)
    bounds = mask.getbbox()
    need(bounds and sum(mask.histogram()[1:]) >= 24, "Insufficient non-text geometry")
    normal = mask.crop(bounds).resize((96,96)).point(lambda v: 255 if v>42 else 0)
    need(normal.getbbox(), "Feature too small to compare")
    return normal


def distance(a, b):
    from PIL import ImageChops
    union = ImageChops.lighter(a,b).histogram()[255]
    return ImageChops.difference(a,b).histogram()[255] / max(1,union)


def transfer_loss(a,b):
    """Ignore one-pixel registration error at proof scale, in both directions."""
    from PIL import ImageChops, ImageFilter
    def lost(x,y):
        uncovered = ImageChops.subtract(x,y.filter(ImageFilter.MaxFilter(3)))
        return uncovered.histogram()[255]/max(1,x.histogram()[255])
    return max(lost(a,b),lost(b,a))


def compare(deck):
    need(deck.get("version")==1 and re.fullmatch("[a-f0-9]{64}",deck.get("source_sha256","")),
         "Unbound sketch deck")
    claims = deck.get("claim_ids")
    need(isinstance(claims,list) and claims and len(claims)==len(set(claims)), "List the claim ids")
    ideas = index(deck.get("concepts"),"concepts")
    need(6 <= len(ideas) <= 10, "Explore 6–10 distinct ideas")
    for row in ideas.values():
        required(row,"entry","visual_relation","risk","question","shortlist_reason")
        need(isinstance(row.get("focus"),list) and row["focus"] and set(row["focus"])<=set(claims),
             "Unknown focus claim")
    for field in ("question","visual_relation"):
        need(len({clean(r[field]).casefold() for r in ideas.values()})==len(ideas),
             "Duplicate concept "+field)
    drafts = index(deck.get("drafts"), "sketches")
    need(list(drafts)==[k for k in ideas if k in drafts],"Keep sketches in idea order")
    need(3 <= len(drafts) <= 4 and drafts.keys() <= ideas.keys(), "Draw 3–4 shortlisted ideas")
    images, masks, features = {}, {}, {}
    for name,d in drafts.items():
        tree = vector(d.get("svg"))
        images[name] = raster(tree)
        marks = d.get("marks")
        need(isinstance(marks,dict) and marks and set(marks)<=set(ideas[name]["focus"]),
             "Link sketch features to focus claims")
        features[name] = {key:signature(tree,mark) for key,mark in marks.items()}
        masks[name] = signature(tree)
    return images, features, outline_gaps(masks)


def outline_gaps(masks):
    gaps = []
    for a,b in combinations(masks,2):
        # Reject simple rotations/reflections as well as label/colour-only edits.
        from PIL import ImageOps
        gap = min(distance(masks[a],p.rotate(angle)) for p in
                  (masks[b],ImageOps.mirror(masks[b])) for angle in (0,90,180,270))
        need(gap >= .18, "Too similar after stripping labels and colour: "+a+" / "+b)
        gaps.append(round(gap,3))
    return gaps


def board(images):
    from PIL import Image,ImageDraw
    cols = 3 if len(images)==3 else 2
    height = max(x.height for x in images.values()) + 34
    sheet = Image.new("RGB", (cols*442, height*(len(images)//cols)), "white")
    pen = ImageDraw.Draw(sheet)
    for i,img in enumerate(images.values()):
        x,y = i%cols*442,i//cols*height
        pen.text((x+12,y+5),chr(65+i),fill="#202020")
        sheet.paste(img,(x+(442-img.width)//2,y+22+(height-34-img.height)//2))
    stream = io.BytesIO()
    sheet.save(stream,"PNG")
    return stream.getvalue()


def sketch(args):
    deck = read(args.concepts)
    drafts = []
    for row in deck["concepts"]:
        if "sketch" in row:
            path = (args.concepts.parent / row.pop("sketch")).resolve()
            need(path.is_relative_to(args.concepts.parent.resolve()) and path.suffix==".svg",
                 "Keep sketches inside the study")
            drafts.append(dict(id=row["id"],svg=path.read_text(encoding="utf8"),marks=row.pop("marks")))
    deck["drafts"] = drafts
    images, _, gaps = compare(deck)
    png = board(images)
    deck["board_sha256"] = hashlib.sha256(png).hexdigest()
    deck["deck_sha256"] = digest(deck)
    target = args.out_dir
    need(not target.exists(),"Use a fresh board directory")
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)/"out"
        work.mkdir()
        (work/"deck.json").write_text(json.dumps(deck,ensure_ascii=False),encoding="utf8")
        (work/"board.png").write_bytes(png)
        template = dict(board_sha256=deck["board_sha256"],reader="",
                        observations=[dict(id=chr(65+i),first_read="",without_labels="",risk="")
                                      for i in range(len(images))])
        (work/"critique.template.json").write_text(json.dumps(template,indent=2),encoding="utf8")
        work.rename(target)
    return dict(status="pass",sketches=len(images),outline_distances=gaps,
                board_sha256=deck["board_sha256"],deck_sha256=deck["deck_sha256"])


def selection(design, story):
    deck, critique, choice = (design[k] for k in ("deck","critique","decision"))
    key = digest({k:v for k,v in deck.items() if k!="deck_sha256"})
    need(deck["deck_sha256"]==key==choice["deck_sha256"],"Sketches changed after review")
    need(critique["board_sha256"]==deck["board_sha256"] and
         choice["critique_sha256"]==digest(critique),"Review does not match this comparison")
    claims = index(story.get("claims"),"story claims")
    need(story["source_sha256"]==deck["source_sha256"] and set(deck["claim_ids"])==set(claims),
         "Sketch evidence mismatch")
    images, features, _ = compare(deck)
    reads = index(critique.get("observations"),"blind observations")
    trade = index(choice.get("tradeoffs"),"author comparison")
    need(set(reads)=={chr(65+i) for i in range(len(images))} and trade.keys()==images.keys(),
         "Review every sketch")
    required(critique,"reader")
    required(choice,"author","reason","correction")
    need(clean(critique["reader"]).casefold()!=clean(choice["author"]).casefold(),
         "The author cannot provide the blind read")
    for r in reads.values():
        required(r,"first_read","risk","without_labels")
    for r in trade.values():
        required(r,"gain","cost")
    for rows,field in ((reads,"first_read"),(trade,"gain")):
        need(len({clean(r[field]).casefold() for r in rows.values()})==len(images),
             "Assess each drawing individually")
    links = choice.get("transfers")
    need(isinstance(links,list) and links and choice["primary"] in images,"Select a drawn concept")
    if critique.get("preference")=="none" or any("verdict" in v for v in reads.values()):
        from .communication import require_choice
        require_choice(design)
    kept = {t["from"] for t in links}
    need(choice["primary"] in kept and len(kept)<=2 and len({t["to"] for t in links})==len(links),
         "Retain distinct features from the primary and at most one other drawing")
    for t in links:
        required(t,"from","claim","to","why")
        need(t["claim"] in features.get(t["from"],{}) and t["to"] in claims[t["claim"]]["ink_ids"],
             "Transfer must match source and destination claim")
    return images, features


def fields(design):
    d = design["decision"]
    ids = {r["id"] for r in design["deck"]["drafts"]}
    return dict(selected=d["primary"], selection_reason=d["reason"],
                alternatives=[r for r in design["deck"]["concepts"] if r["id"] in ids])


def select(args):
    story = read(args.story)
    deck, critique, choice = map(read, (args.deck,args.critique,args.decision))
    if "critique_sha256" not in choice:
        choice["critique_sha256"] = digest(critique)
    need(sha(args.deck.with_name("board.png"))==deck["board_sha256"],"Changed review board")
    design = dict(deck=deck,critique=critique,decision=choice)
    images, _ = selection(design,story)
    need(hashlib.sha256(board(images)).hexdigest()==deck["board_sha256"],"Rebuild board in this environment")
    story.update(version=2,design=design,**fields(design))
    with args.out.open("x",encoding="utf8") as f:
        json.dump(story,f,ensure_ascii=False,indent=2)
    return dict(status="pass",selected=story["selected"],story_sha256=sha(args.out))


def replay(story, svg):
    design = story["design"]
    _,features = selection(design,story)
    need(all(story[k]==v for k,v in fields(design).items()),"Proof overrides the selection")
    differences = []
    for t in design["decision"]["transfers"]:
        gap = transfer_loss(features[t["from"]][t["claim"]],signature(ET.fromstring(svg),t["to"]))
        need(gap <= .16, "Selected visual feature lost: "+t["to"])
        differences.append(round(gap,3))
    return dict(design_sha256=digest(design),transfers=len(differences),
                shortlist=[r["id"] for r in story["alternatives"]])
