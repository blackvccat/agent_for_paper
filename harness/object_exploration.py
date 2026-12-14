"""Evidence -> reusable visual operations -> competing spatial partitions.

This is a planning layer. It does not create observed data, approve a mechanism,
or replace scene contracts. All proposals retain their enabling text.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normal(text):
    return " ".join(unicodedata.normalize("NFKC", re.sub(r"-\s*\n", "", text)).lower().split())


@dataclass(frozen=True)
class Cue:
    name: str
    entity: str
    test: str
    hazard: str


# Local evidence for a relation must accompany an object. No paper IDs, venues or filenames.
CUES = (
    Cue("neighbourhood", r"\bparticles?\b|nodes?|vertices|粒子|节点", r"message[- ]passing|neighbou?r|interaction|消息传递|邻域",
        "A local example does not establish direction or edge weights."),
    Cue("intervals", r"time[- ]series|waveforms?|signals?|时间序列|时序|波形", r"(?:patch(?:es|ing|ed)?|segment(?:s|ed|ing|ation)?|window(?:s|ed|ing)?)\b|分块|切片|窗口",
        "Window width, stride and trace values require evidence."),
    Cue("occlusion", r"image patches|image tokens|images?|图像块|图像", r"(?:mask(?:s|ed|ing)?|occlusion|occluded)\b|掩码|遮挡",
        "Mask geometry is illustrative, never an observed reconstruction."),
    Cue("matching", r"pairs?|text encoder|modalit\w+|模态|配对", r"(?:pairings?|match(?:ed|es|ing)?|align(?:ed|s|ment|ing)?|contrastive)\b|匹配|对齐|对比学习",
        "Show membership, not measured similarity."),
    Cue("ordering", r"items?|stocks?|documents?|candidates?|股票|候选|文档", r"(?:rank|reorder|sort)(?:ing|ings|ed|s)?\b|排序|重排",
        "Identity is not causality. Ties and grouping require source evidence."),
    Cue("directions", r"gradients?|vectors?|梯度|向量", r"angles?\b|cosine\b|夹角|余弦",
        "A direction drawing alone does not imply projection, addition or scaling."),
    Cue("sequence", r"tokens?|words?|sequences?|文本|词元|序列", r"(?:mask(?:ed|s|ing)?|context(?:s|ual|ualized|ualize|ualizing)?)\b|遮蔽|掩码|上下文",
        "Token order is conceptual. Do not synthesize text evidence."),
)
NEGATED = r"(?:not|without|never|no|doesn.t|avoid\w*|exclude\w*|instead of|rather than)\s+(?:\w+\s+){0,3}$|(?:未|无|不|并非)(?:采用|使用|进行|存在)?$"


def positive(pattern, text):
    return next((m for m in re.finditer(r'(?<![a-z])(?:'+pattern+r')', text)
                 if not re.search(NEGATED, text[max(0, m.start()-60):m.start()])), None)


def evidence_rows(facts, mechanism):
    if facts.get("caption"):
        yield {"origin":"caption", "page":facts.get("caption_page"), "quote":facts["caption"]}, 7
    if mechanism:
        for n in mechanism["nodes"]:
            yield {"origin":"node", "node_id":n["id"],
                   "quote":" ".join([n["label"], n.get("description","")])}, 5
        for e in mechanism["dependencies"]:
            yield {"origin":"dependency","dependency_id":e["id"],
                   "quote":e.get("action","")+" "+e.get("signal","")}, 4
    for r in facts.get("excerpts", []):
        yield dict(r, origin="passage"), 2


def choose(facts, mechanism=None):
    """Compare grounded carriers; weak ties are surfaced, not silently resolved."""
    rows = [(row, w, normal(row["quote"])) for row,w in evidence_rows(facts, mechanism)]
    hits = []
    if re.search(r"^.{0,42}(?:example results|qualitative results|quantitative results|experimental results|measured values|ablation|实验结果|实测结果)",normal(facts.get("caption",""))):
        rows=[]
    for cue in CUES:
        matches = []
        for i, (ref, w, line) in enumerate(rows):
            a,b = positive(cue.entity,line), positive(cue.test,line)
            if a and b and not (a.start()<b.end() and b.start()<a.end()) and abs(a.start()-b.start()) <= 620:
                matches.append((w, i, a.group(), b.group()))
        if matches:
            w, i, a, b = max(matches, key=lambda t:(t[0],len(t[2])))
            if facts.get("caption") and w < 7:
                continue  # Never transfer an unrelated operation into a figure-specific study.
            score = w*10 + min(6,len(matches)) + min(8,len(a)//2)
            hits.append(dict(carrier=cue.name,object=a,relation=b,score=score,
                             evidence=rows[i][0],risk=cue.hazard))
    hits.sort(key=lambda h:-h["score"])
    if not hits:
        if not facts["objects"]:
            raise ValueError("No grounded object. Supply a specific passage or reviewed mechanism.")
        n = facts["objects"][0]
        hits.append(dict(carrier="inventory",object=n["label"],relation=None,score=0,
                         evidence=n["evidence"][0],risk="No supported transformation. Compare source objects only."))
    return hits


@dataclass(frozen=True)
class Mark:
    carrier: str
    key: str
    title: str
    text: str
    # Intrinsic aspect, importance, independent supporting patterns
    aspect: float
    weight: float
    when: tuple = ()


# Operations are enabled independently, not bundled into per-paper storyboards.
M = Mark
MARKS = (
    M("occlusion","masked","Mask selected patches","White positions are masked.",1.2,1.2),
    M("occlusion","gather","Encode visible patches","Only the retained patches enter the encoder.",1.3,.9,
      (r"visible (?:image )?patches\b",r"encod(?:e|es|er|ing|ed)\b")),
    M("occlusion","insert","Insert mask tokens","Bars are encoded patches. Add hatched tokens after encoding.",1.2,1,
      (r"mask tokens?\b",r"after (?:the )?encod(?:er|ing)\b")),
    M("occlusion","reconstruct","Decode into pixels","Reconstruct pixels. The mosaic is the target only.",1.2,1.1,
      (r"reconstruct",r"pixel",r"decod")),
    M("neighbourhood","field","Represent the state","The ring locates one example neighbourhood.",1.1,2.25),
    M("neighbourhood","exchange","Pass messages","Local view of the same highlighted nodes.",1.85,1,
      (r"message[- ]passing|邻域|消息传递",)),
    M("neighbourhood","step","Update the state","Decode dynamics, then apply the fixed update.",2.05,1,
      (r"decod",r"dynamics",r"fixed update")),
    M("intervals","signals","Separate the channels","Each trace represents one channel.",3.9,1.3,
      (r"channel|通道",)),
    M("intervals","windows","Segment a series","Coloured brackets mark example windows.",4.7,1.5),
    M("intervals","clips","Read each patch as a token","Colours identify the same intervals.",3.5,1,
      (r"tokens?|词元",)),
    M("matching","pairs","Identify the pairs","Matching letters indicate paired examples.",2.3,1),
    M("matching","matrix","Compare across pairs","Dots mark correspondence, not measured scores.",1.3,1.35),
    M("ordering","items","Track identities","Letters identify example items.",2.55,1),
    M("ordering","permutation","Change the order","One possible permutation, without estimated ranks.",2.0,1.45),
    M("directions","basis","Locate the vectors","Two illustrative directions in a common plane.",1.6,1),
    M("directions","angle","Compare directions","The arc marks their relative angle.",1.3,1.2),
    M("sequence","items","Locate the tokens","Letters stand for positions in a sequence.",2.65,1),
    M("sequence","context","Inspect the context","Highlight one position in its context.",2.3,1),
)


def compile_views(facts, chosen):
    """Visual operations use only the selected evidence span."""
    text = normal(chosen["evidence"].get("quote",""))
    output = []
    for mark in MARKS:
        if mark.carrier != chosen["carrier"]:
            continue
        if mark.carrier=="occlusion" and re.search(
                r"mask(?:ed|ing)?\s+(?:only\s+)?after\s+(?:the\s+)?encod|"
                r"encod\w*\s+(?:before|prior to)\s+mask",text):
            continue
        gates = [positive(term,text) for term in mark.when]
        if not all(gates):
            continue
        r = dict(key=mark.key, title=mark.title, note=mark.text, aspect=mark.aspect, weight=mark.weight,
                 cues=[m.group() for m in gates])
        if mark.key == "field" and "particle" in text:
            r.update(title="Encode particle states" if positive("encod",text) else "Particle states",
                     note="The ring marks one particle and its neighbours.")
        if mark.key == "exchange" and positive(r"m rounds",text):
            r.update(note="M rounds on the latent graph. Detail of the highlighted neighbourhood.")
        if mark.key == "signals" and all(positive(p,text) for p in ("independent","share","transformer")):
            r.update(note="Shared Transformer, independent channels. Follow the top trace.")
        if mark.key == "windows" and positive("instance normalization",text):
            r.update(title="Normalize, then segment",note="Instance normalization per channel. Brackets mark illustrative windows.")
        if mark.key == "clips":
            r.update(note="Each colour follows the same window. Spacing is illustrative.")
        output.append(r)
    # Never generate foreign-language captions around an unsupported source.
    if len(output) < 2 or facts["language"] != "en":
        output = [dict(key="quote",title=n["label"],note="",aspect=2.0,weight=1.0,
                       cues=[n["label"]]) for n in facts["objects"][:4]]
    return output

def slots(rect):
    """Reserve text before scoring the area left for the actual illustration."""
    x,y,w,h = rect
    side = w >= 186 and w/h >= 1.55
    if side:
        c = min(155, w*.44)
        return [x+c+3,y+5,w-c-9,h-10], [x+5,y+7,c-12,h-12], "side"
    return [x+6,y+24,w-12,h-62], [x+5,y+4,w-10,h-7], "top"


def copy_metrics(v, box, orient):
    if v["key"]=="quote":
        return {}
    from .object_graphics import faces
    fonts=faces()
    w,h=box[2:]
    title=fonts["bold"].text_length(v["title"],fontsize=11.2)
    if 11.2*(w-13)/title<7.6:
        return None
    for size in (9.2,8.6,8.0):
        lines=[]
        for word in v["note"].split():
            if lines and fonts["body"].text_length(lines[-1]+" "+word,fontsize=size)<=w:
                lines[-1]+=" "+word
            else:
                lines.append(word)
        span=(len(lines)-1)*size*1.16
        if (orient=="side" and span+26<=h) or (orient=="top" and span+size<=32):
            return {"lines":lines,"size":size,"span":span}
    return None

def layouts(views, width=540, height=310, limit=3):
    """Enumerate partitions with different adjacency, hierarchy and reading order."""
    if (not 300 <= width <= 1200 or not 175 <= height <= 900
            or type(limit) is not int or limit not in (2,3)):
        raise ValueError("Need 300–1200 by 175–900 pt and 2–3 alternatives.")
    n = len(views)
    if not 2 <= n <= 6:
        raise ValueError("Need multiple evidenced views. Check the source before layout.")
    canvas = (10,37,width-20,height-46)
    def divide(rect,axis,weights):
        x,y,w,h=rect
        free=(h if axis else w)-10*(len(weights)-1)
        for weight in weights:
            size=free*weight/sum(weights)
            yield (x,y,w if axis else size,size if axis else h)
            if axis:
                y+=size+10
            else:
                x+=size+10

    possible = []
    def candidate(name,rects,grouping):
        rows, quality = [], []
        for v,rect in zip(views,rects):
            mark,copy,orient=slots(rect)
            _,_,a,b=mark
            if a<50 or b<29 or copy[2]<78:
                return
            metrics=copy_metrics(v,copy,orient)
            if metrics is None:
                return
            # Fit without stretching the mark. Penalize under-use and disproportionately
            # small views. A compact copy block can never buy a larger unreadable one.
            aspect=v["aspect"]
            occupied=min(a,b*aspect)*min(b,a/aspect)
            utility=math.sqrt(occupied/(width*height))
            quality.append(utility*v["weight"])
            rows.append(dict(key=v["key"],rect=list(rect),art=mark,copy=copy,orientation=orient,metrics=metrics))
        total=(sum(quality) + .32*min(quality))/sum(v["weight"] for v in views)
        possible.append(dict(id=name,partition=grouping,score=round(total,7),views=rows))

    for axis in (0,1):
        direction="rows" if axis else "columns"
        candidate(direction,list(divide(canvas,axis,[1]*n)),[list(range(n))])
        # Binary split, then perpendicular subdivision on either side. Enumerate
        # focal positions and split fractions independently of the paper or carrier.
        if n>=3:
            for cut in range(1,n):
                for percent in (35,45,50,55,65):
                    a,b=divide(canvas,axis,[percent,100-percent])
                    pattern="focus-start" if cut==1 else "focus-end" if cut==n-1 else "paired"
                    candidate(f"{direction}-{pattern}-{cut}-{percent}",
                              list(divide(a,1-axis,[1]*cut))+list(divide(b,1-axis,[1]*(n-cut))),
                              [list(range(cut)),list(range(cut,n))])
    best=[]
    for c in sorted(possible,key=lambda x:-x["score"]):
        # Deduplicate split ratios and geometric near-copies. For n>=3 even a
        # quarter-turn of the same straight strip is not a distinct partition.
        def footprint(row):
            return (row["id"].split("-")[0] if n==2 else "",row["partition"])
        if any(footprint(c)==footprint(b) for b in best):
            continue
        best.append(c)
        if len(best)==limit:
            break
    if len(best)<2:
        raise ValueError("Not enough distinct readable layouts at this size. Enlarge or simplify.")
    return best, len(possible)


def plan(facts, mechanism=None, *, width=540, height=310, limit=3):
    choices=choose(facts,mechanism)
    chosen=choices[0]
    views=compile_views(facts,chosen)
    comparisons, explored=layouts(views,width,height,limit)
    reasons=[]
    if views[0]["key"]=="quote":
        reasons.append("inspect source objects; no illustrated claim")
    if not facts.get("caption") and not mechanism:
        reasons.append("paper-level inference; verify the intended figure and passage")
    if len(choices)>1 and choices[0]["score"]-choices[1]["score"]<3:
        reasons.append("multiple plausible relations; verify focus")
    return dict(version=1,scope="planning-only",language=facts["language"],
                objects=facts["objects"],operations=facts.get("operations",[]), choices=choices,
                carrier="inventory" if views[0]["key"]=="quote" else chosen["carrier"],
                width_pt=width,height_pt=height,views=views,examined=explored,
                alternatives=comparisons,selected=comparisons[0]["id"],flags=reasons,
                selection="Maximize weighted fitted mark area, with a minimum-view term. Dimensions in points.",
                review_required=True)


def graph_plan(mechanism, **kwargs):
    from .object_extraction import extract
    return plan(extract(None,mechanism=mechanism),mechanism,**kwargs)


def explore(source, *, figure=None, mechanism=None, width=540, height=310, limit=3):
    from .object_extraction import extract
    from .mechanism_contracts import validate_mechanism
    if not source and not mechanism:
        raise ValueError("Supply a paper PDF or a supported mechanism.")
    m=validate_mechanism(mechanism) if mechanism else None
    if source and m and digest(source) not in [x["sha256"] for x in m["sources"]]:
        raise ValueError("The PDF is not a mechanism source.")
    if m and figure and str(m["figure_id"]).casefold()!=figure.casefold():
        raise ValueError("Mismatched mechanism and figure.")
    figure=figure or (m["figure_id"] if source and m else None)
    facts=extract(source,figure=figure,mechanism=m)
    report=plan(facts,m,width=width,height=height,limit=limit)
    report.update(source_sha256=digest(source) if source else None,
                  mechanism_sha256=digest(mechanism) if mechanism else None,figure=figure)
    return report


def export(plan_data, directory):
    """Publish only a complete, static exploration under a new name."""
    import tempfile
    from .object_graphics import render
    directory=Path(directory)
    if directory.exists():
        raise ValueError("Exploration output already exists. Use a new directory.")
    directory.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as work:
        stage=Path(work)/"result"
        stage.mkdir()
        render(plan_data,stage)
        report=dict(plan_data,files={f.name:digest(f) for f in sorted(stage.iterdir()) if f.is_file()})
        (stage/"exploration.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,
                                                        allow_nan=False)+"\n",encoding="utf-8")
        stage.rename(directory)
    return report


def fingerprint(report):
    data={key:val for key,val in report.items() if key!="files"}
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,
                                     separators=(",",":"),allow_nan=False).encode()).hexdigest()


def attach(options, mechanism, exploration=None):
    """Link an object study to graph proposals, not just to a command output file."""
    if exploration is None:
        try:
            exploration=graph_plan(mechanism)
        except ValueError as exc:
            options["object_search"]={"status":"needs_evidence","reason":str(exc)}
            return options
    code=fingerprint(exploration)
    options["object_search"]=exploration
    for candidate in options["candidates"]:
        candidate["search_sha256"]=code
    options["layout_choice"]={"layout":exploration["selected"],
                              "carrier":exploration["carrier"],
                              "search_sha256":code}
    return options
