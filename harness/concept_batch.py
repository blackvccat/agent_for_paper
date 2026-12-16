"""Two author submissions around an independent sketch read. Never choose a layout or write a review."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape, quoteattr

from .compact import SCI, VIS, cli, read, ref, sha, write
from .divergence import digest
from .method_reading import clean, index, required
from .review_contracts import need, nonempty


def svg(width, height, *parts):
    """Join authored SVG fragments in a point-sized canvas, without imposing a layout."""
    need(all(type(v) in (int, float) and 0 < v < float("inf") for v in (width, height)),
         "Specify positive finite SVG dimensions")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}pt" height="{height}pt" '
            f'viewBox="0 0 {width} {height}">' + "".join(parts) + "</svg>")


def group(name, *parts):
    return f'<g id={quoteattr(name)}>' + "".join(parts) + "</g>"


def label(name, x, y, text, *, anchor="start", fill="#202428"):
    """Use a short name without the label- prefix. Coordinates are baselines."""
    return (f'<text id={quoteattr("label-"+name)} x={quoteattr(str(x))} y={quoteattr(str(y))} '
            f'text-anchor={quoteattr(anchor)} fill={quoteattr(fill)}>{escape(text)}</text>')


def _ids(values, field):
    need(isinstance(values, list) and values and all(map(nonempty, values))
         and len(set(values)) == len(values), "Expected distinct IDs in " + field)


def _inputs(job):
    job.require("blueprint")
    source, reading = job.f/"evidence/original.pdf", job.s/"survey/reading.json"
    plan = read(job.plan)
    expected = {p["sha256"] for p in plan["scope"]["protected_inputs"]
                if (job.w/p["path"]).resolve() == job.src}
    need(job.t.resolve() == job.t and source.resolve() == source and reading.resolve() == reading,
         "Use local study files without links")
    need({sha(job.src), sha(source), read(reading)["source_sha256"]} == expected,
         "Changed source or reading index")
    return source, reading, plan["figures"][0]


def _handoff(job):
    return dict(board=job.t/"board/board.png", template=job.t/"board/critique.template.json",
                critique=job.r/"sketch/critique.json")


def before_selection(job, factory=None, *, composing=False):
    if getattr(job, 'relay', None) is None:
        return
    need(not any((job.f / filename).exists() for filename in
                 ("figure.svg", "figure.pdf", "figure.png", "scene.json", "native/proof/method.svg")),
         "Premature artwork before independent selection")
    if composing:
        need(callable(factory), "Relay requires a deferred SVG factory after select-method")


def board(job, claim_ids, concepts):
    """Submit 6–10 concepts. Each shortlisted row adds svg (XML string) and marks (claim → group).
    Give only the three returned paths to the independent sketch reader.
    """
    before_selection(job)
    source, reading, _ = _inputs(job)
    handoff = _handoff(job)
    need(not job.t.exists() and not handoff["critique"].exists(), "Use a fresh study and sketch read")
    _ids(claim_ids, "claim_ids")
    ideas = index(concepts, "concepts")
    need(6 <= len(ideas) <= 10, "Explore 6–10 distinct ideas")
    rows = []
    with TemporaryDirectory(dir=job.f) as tmp:
        study = Path(tmp)/"story"
        study.mkdir()
        shutil.copyfile(reading, study/"reading.json")
        for i, item in enumerate(ideas.values()):
            row = item.copy()
            _ids(row.get("focus"), "focus")
            need("sketch" not in row and ("svg" in row) == ("marks" in row),
                 "Supply inline svg and marks together on each shortlisted idea")
            if "svg" in row:
                marks = row["marks"]
                need(isinstance(marks, dict) and marks and all(map(nonempty, marks.values())),
                     "Map claims to visible SVG IDs")
                required(row, "svg")
                row["sketch"] = f"sketch-{i+1}.svg"
                (study/row["sketch"]).write_text(row.pop("svg"), encoding="utf8")
            rows.append(row)
        write(study/"concepts.json", dict(version=1, source_sha256=sha(source),
                                          claim_ids=claim_ids, concepts=rows))
        cli("sketch-method", "--concepts", study/"concepts.json", "--out-dir", study/"board")
        study.rename(job.t)
    return handoff


def _review(job):
    path = _handoff(job)["critique"]
    need(path.is_file() and path.resolve() == path, "Need the independent sketch critique")
    critique = read(path)
    required(critique, "reader", "board_sha256")
    need(clean(critique["reader"]).casefold() not in
         {clean(role).casefold() for role in (job.owner, SCI, VIS)}, "Need an independent sketch reader")
    deck = read(job.t/"board/deck.json")
    need(critique["board_sha256"] == deck["board_sha256"], "Read the current board")
    # Check that the loose author files still represent the same submission as the frozen deck.
    proposal = read(job.t/"concepts.json")
    drafts = []
    for i, row in enumerate(proposal["concepts"]):
        if "sketch" in row:
            name = row.pop("sketch")
            need(name == f"sketch-{i+1}.svg", "Unexpected sketch path")
            drafts.append(dict(id=row["id"], marks=row.pop("marks"),
                               svg=(job.t/name).read_text(encoding="utf8")))
    need(digest(dict(proposal, drafts=drafts, board_sha256=deck["board_sha256"])) == deck["deck_sha256"],
         "Concepts or drawings changed after sketching")
    return deck, critique


def _bind(fields, **pins):
    need(isinstance(fields, dict), "Expected author fields")
    for name, value in pins.items():
        need(fields.get(name, value) == value, "Conflicting " + name)
    return dict(fields, **pins)


def compose(job, decision, evidence, svg_text, realization):
    """Submit the author's comparison, evidence, live SVG and claim → scene links.
    Return explanation.agent_story relative to the planned blueprint. Relay requires a zero-argument
    SVG factory to defer final drawing until selection passes.
    """
    before_selection(job, svg_text, composing=True)
    source, reading, figure = _inputs(job)
    study = job.t
    targets = ("decision.json", "evidence.json", "story.json", "proof")
    need(not any((study/p).exists() or (study/p).is_symlink() for p in targets),
         "Use a fresh selection and proof")
    need(sha(study/"reading.json") == sha(reading), "Changed reading index")
    deck, critique = _review(job)
    decision = _bind(decision, author=job.owner, deck_sha256=deck["deck_sha256"],
                     critique_sha256=digest(critique))
    evidence = _bind(evidence, source_sha256=sha(source))
    need(not {"version", "design", "alternatives", "selected", "selection_reason"} & evidence.keys(),
         "Let select-method bind the selection")
    claims = index(evidence.get("claims"), "claims")
    need(isinstance(realization, dict) and set(deck["claim_ids"]) == claims.keys() == realization.keys(),
         "Map every sketch claim to the scene")
    nodes = index(read(job.f/"mechanism.json")["nodes"], "mechanism nodes")
    for link in realization.values():
        need(isinstance(link, dict) and nonempty(link.get("node_id")) and link["node_id"] in nodes,
             "Unknown mechanism node")
        _ids(link.get("scene_ids"), "scene_ids")
    with TemporaryDirectory(dir=study) as tmp:
        work = Path(tmp)
        write(work/"decision.json", decision)
        write(work/"evidence.json", evidence)
        cli("select-method", "--deck", study/"board/deck.json", "--critique", _handoff(job)["critique"],
            "--decision", work/"decision.json", "--story", work/"evidence.json", "--out", work/"story.json")
        artwork = svg_text() if callable(svg_text) else svg_text
        need(nonempty(artwork), "Supply a native SVG string with editable labels")
        (work/"source.svg").write_text(artwork, encoding="utf8")
        cli("letter-method", "--source", source, "--svg", work/"source.svg", "--width-pt",
            figure["canvas_pt"][0], "--minimum-pt", figure["min_text_pt"], "--out-dir", work/"typeset")
        cli("compose-method", "--source", source, "--reading", study/"reading.json", "--story",
            work/"story.json", "--svg", work/"typeset/method.svg", "--lettering", work/"typeset/lettering.json",
            "--out-dir", work/"proof", "--summary")
        for name in targets:
            (work/name).rename(study/name)
    paths = dict(source=source, reading=study/"reading.json", story=study/"story.json",
                 svg=study/"proof/method.svg", report=study/"proof/report.json")
    return dict(realization=realization, **{k: ref(p, job.f) for k, p in paths.items()})



def brief(job, blocks=None, limit=3600):
    """Read-only design packet. Compact views never replace reading the actual source."""
    import json
    source, reading, figure = _inputs(job)
    graph_file = job.f/"mechanism.json"
    mechanism = read(graph_file)
    prose = read(reading)["blocks"]
    need(isinstance(limit, int) and 200 <= limit <= 12000, "Use a bounded source window")
    if blocks is not None:
        _ids(blocks,"blocks")
        need(set(blocks) <= prose.keys(), "Unknown source block")
        selected = {k:prose[k]["text"] for k in blocks}
        need(sum(len(s) for s in selected.values()) <= limit,
             "Requested text too long. Split by original block IDs")
        return dict(status="pass", text=selected)
    def collapse(rows, fields):
        return {r["id"]:[r[field] for field in fields] for r in rows}
    missing = []
    locators = {}
    size = 0
    for key,b in prose.items():
        line = b["text"][:55]
        if size+len(key)+len(line) <= limit:
            locators[key]=line
            size+=len(key)+len(line)
        else:
            missing.append(key)
    data = dict(status="pass",author=job.owner,figure=job.name,
                dimensions=figure["canvas_pt"],scope=figure["scope"],
                min_text_pt=figure["min_text_pt"],source=sha(source),
                graph=sha(graph_file),purpose=mechanism["purpose"],
                boundary=mechanism["scope_boundary"],
                anchors=collapse(mechanism["source_anchors"],("locator","statement")),
                nodes=collapse(mechanism["nodes"],("kind","label","source_anchors")),
                edges=collapse(mechanism["dependencies"],("source","target","action","phase")),
                paths=collapse(mechanism["required_paths"],("node_ids","dependency_ids")),
                blocks=locators,other_block_ids=missing)
    if len(json.dumps(data,ensure_ascii=False)) > 15500:
        return dict(status="pass",scope=figure["scope"],dimensions=figure["canvas_pt"],
                    graph=sha(graph_file),node_count=len(mechanism["nodes"]),
                    boundary="Large graph. Read individual required paths and original anchors locally.")
    return data


def lock_design(job, decision, evidence, draw, realization, *, bindings, dependencies, art,
                treatments, choices, language, legend, purpose, formulae):
    """One author call for selection, editable lettering, proof and validated blueprint.

    No judgment, group membership or topology is supplied by the module. A corrected
    layout may reuse the same proof only with identical inputs and blind read.
    """
    from .compact import blueprint
    job.require("blueprint")
    proof = job.t/"proof"
    if proof.exists():
        source, reading, _ = _inputs(job)
        deck, critique = _review(job)
        choice = _bind(decision,author=job.owner,deck_sha256=deck["deck_sha256"],
                       critique_sha256=digest(critique))
        need(read(job.t/"decision.json")==choice and read(job.t/"evidence.json")==
             _bind(evidence,source_sha256=sha(source)), "Do not reuse another selection")
        need(sha(reading)==sha(job.t/"reading.json"),"Reading changed")
        # Selection and proof are sealed. Never regenerate or overwrite the accepted study.
        artwork = draw() if callable(draw) else draw
        from .lettering import compile_labels, match
        metrics=read(proof/'lettering.json')
        editable,_,_=compile_labels(artwork.encode('utf8'),match(source),metrics['width_pt'],
                                    metrics['minimum_pt'],metrics['label_pt'],metrics['family'])
        need(editable==(proof/"editable.svg").read_bytes(),
             "Artwork changed. Reopen the study before reusing it")
        paths=dict(source=source,reading=job.t/"reading.json",story=job.t/"story.json",
                   svg=proof/"method.svg",report=proof/"report.json")
        binding=dict(realization=realization,**{k:ref(p,job.f) for k,p in paths.items()})
    else:
        binding=compose(job,decision,evidence,draw,realization)
    return blueprint(job,binding,bindings,dependencies,art,treatments,choices,
                     language,legend,purpose=purpose,formulae=formulae)
