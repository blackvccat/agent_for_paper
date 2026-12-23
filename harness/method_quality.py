"""Method-figure review. Geometry supplies evidence, never a reader's score."""
from __future__ import annotations

import math
import re

MIN_SCORE = 8

# These evidence IDs are shared by blueprint planning and final inspection.
STRUCTURE_CHECKS = {
    "model_anchor": "Locate core mechanisms and model states inside the diagram. Trace any prompt replacement, injection or concatenation slot by slot. Separate rules and inference.",
    "port_convergence": "Trace each arrowhead to its input port. Verify all branches sharing a destination feed a common exit or junction, never just one sibling.",
    "frame_hierarchy": "Inspect the print and grayscale proof. L1 light dashed or borderless stages, L2 dark solid operators, L3 light grey or unboxed secondary groups. Reserve shadows for L2.",
    "example_binding": "Match every concrete example to its source symbol beside the actual item, including indices and units. Do not invent missing notation.",
}


def require_structure_checks(steps):
    """Extend only new method plans, preserving the original sealed review contracts."""
    for step in steps:
        if step['id'] not in ('blueprint','canvas'):
            continue
        checks=step['required_checks']
        checks.extend(k for k in STRUCTURE_CHECKS if k not in checks)
        for assigned in step.get('reviewer_checks',{}).values():
            if 'connector_semantics' in assigned:
                assigned.extend(k for k in ('model_anchor','port_convergence','example_binding') if k not in assigned)
            if 'art_direction' in assigned:
                assigned.extend(k for k in ('frame_hierarchy','port_convergence') if k not in assigned)


DIMENSIONS = {
    "accuracy": "scientific accuracy, evidence and exceptions",
    "flow": "main path, branch conditions and outputs",
    "mechanism": "internal operations and intermediate states",
    "inner_logic": "internal logic frames, scope, actual ports and joins",
    "narrative": "visual explanation without relying on prose",
    "artwork": "artwork, object continuity and visual hierarchy",
    "layout": "print size, spacing, alignment, contrast and typography",
    "notation": "notation, glyphs, case, indices, operators and units",
}
RUBRIC = (
    "Before reading labels, inspect the text-free proof and submit blind_read with data, architecture, direction as specific observations and recognizable as a boolean. Reject if any is unclear. "
    "For every method diagram independently add a scores object to its figure report. "
    "Use exactly these keys: " + ", ".join(k+" ("+v+")" for k,v in DIMENSIONS.items())+
    '. Each value is {"score": integer 1 to 10, "finding": "a distinct concrete visual observation"}. '
    "Score the image honestly. 1-3 absent or wrong, 4-5 ambiguous or incomplete, "
    "6-7 traceable but needs refinement, 8-9 precise at print size, 10 exemplary. "
    f"Any score below {MIN_SCORE}/10 requires revision. Do not round up or average across dimensions. "
    "Trace each compound frame from actual inputs through sibling operations and joins to its outputs. "
    "Flag a hidden critical step, a false serial edge or a formula substituting for a decision. "
    "Audit every stage for meaningful use of negative space, state changes, and aligned peers. "
    "Reject unillustrated steps that need visual explanation and filler that crowds logic. "
    "Read encode/decode direction and what is actually transformed. Check Q/M against the original definitions. "
    "Under narrative and artwork, name what the drawing explains without reading the prose. "
    "Check field conventions against the paper. Reject invented internals, decorative model icons "
    "standing in for transformations, and unsupported changes of shape, scale, or training status. "
    "Reject any applicable structural failure regardless of scores. " + " ".join(STRUCTURE_CHECKS.values())
)


def design_questions(part):
    """Open prompts, not a name-to-icon lookup. Work even without a known family."""
    edges = part.get("ports", {})
    prompts = [
        "Follow one concrete object through the operation. What stays fixed, and which part changes?",
        "Show a minimal counterexample beside the original. What visible difference changes the result?",
        "Borrow a spatial relation from another field. Which implied quantity or connection would be false?",
        "Try removing this graphic. Would a symbol, direct label or exact operator communicate more clearly?",
    ]
    # A free desk may have no formal ports. Derive questions from relations,
    # never infer the operation from a model name or choose a graphic for it.
    relations = part.get("relations", [])
    if isinstance(relations, str):
        relations = [relations]
    actions = set(re.findall(r"[\w]+", " ".join(relations).casefold()))
    directions = (
        ("align pair compare 对齐 对比 配对", "What can share coordinates? Try an aligned pair and a single object with the changed field exposed."),
        ("merge join fuse combine 汇合 融合", "Could a reader distinguish combination, concatenation, averaging and a choice at this join?"),
        ("split branch filter select rank 分支 筛选 排序", "Track the same candidate before and after selection. Can the reader locate both the retained and excluded cases?"),
        ("restore update loop repeat iterate 回写 迭代 恢复", "Contrast a changed location with a sequence of states. Would either imply an unsupported time interval or number of passes?"),
        ("upscale downsample upsample scale zoom 局部 缩放 采样", "Which axes actually change? Compare a local footprint with aligned views at known scales."),
        ("share shared parallel freeze 并行 共享 冻结", "How can one identity persist across distinct uses without implying a transfer of data or a weight update?"),
        ("mask remove replace substitute 遮蔽 替换 删除", "Which location still exists? Compare an empty slot, a neutral replacement and true removal."),
    )
    for terms, question in directions:
        if actions.intersection(terms.split()):
            prompts.append(question)
    if relations:
        prompts.append("Invent a representation of "+", ".join(relations)+
                       " outside the examples. What must remain unchanged: "+
                       str(part.get("invariant") or "identify it from the evidence")+"?")
    if len(edges.get("inputs", [])) > 1:
        prompts.append("Distinguish a joint input from alternatives or a control signal. Where does each arrive?")
    if len(edges.get("outputs", [])) > 1:
        prompts.append("Contrast simultaneous outputs with a conditional split. Which destination is excluded?")
    if part.get("variants") or part.get("states"):
        prompts.append("Could aligned states reveal the change without suggesting an extra time step?")
    return dict(problem=part.get("purpose"), invariant=part.get("invariant"),
                ports=edges, questions=prompts)


def representation_audit(modules, artist=None):
    """Collect local decisions at references time, bind them to the print proof later."""
    plans, gaps = {}, []
    if not modules:
        return plans, ["Describe the visible change in each method module before approval"]
    for name, part in modules.items():
        plan = part.get("visual_plan")
        if not isinstance(plan, dict):
            gaps.append("Missing visual_plan for "+name)
            continue
        plans[name] = plan
        for key in ("family", "phrase", "depict", "retain", "avoid", "why"):
            if not isinstance(plan.get(key), str) or not plan[key].strip():
                gaps.append(f"Explain visual_plan.{key} for {name}")
        if plan.get("phrase") == plan.get("depict"):
            gaps.append("Describe a visible change instead of repeating the phrase for "+name)
        alternatives = plan.get("alternatives")
        normalize = lambda s: " ".join(s.split()).casefold() if isinstance(s, str) else ""
        seen = {normalize(plan.get("depict"))}
        if not isinstance(alternatives, list) or len(alternatives) < 2:
            gaps.append("Compare the chosen representation with two different proposals for "+name)
        else:
            for candidate in alternatives:
                idea = normalize(candidate.get("depict")) if isinstance(candidate, dict) else ""
                if not idea or idea in seen or not normalize(candidate.get("risk")):
                    gaps.append("Give distinct alternatives with misreading risks for "+name)
                seen.add(idea)
        frames = plan.get("frames")
        if not isinstance(frames, list) or not frames or not all(isinstance(k, str) and k.strip() for k in frames):
            gaps.append("Name the visible frames for "+name)
            continue
        assets = [k for k, idea in part.get("appearances", {}).items() if idea.get("allow_generation") is True]
        reason = part.get("native_reason")
        if not assets and not (isinstance(reason, str) and reason.strip()):
            gaps.append("Consider removable art or justify native geometry for "+name)
        if artist is None:
            continue
        scopes = artist.get("scopes", {})
        for frame in frames:
            if frame not in scopes:
                gaps.append(f"Unknown visual_plan frame {frame} in {name}")
        for asset in assets:
            # A mounted book in a different branch cannot attest to this operation.
            for site in artist.get("objects_in_use", []):
                if site["material"] != asset:
                    continue
                frame = site.get("in_frame")
                while frame in scopes and frame not in frames:
                    frame = scopes[frame].get("parent")
                if frame in scopes and frame in frames:
                    break
            else:
                fallback = plan.get("fallback", {})
                note = fallback.get(asset) if isinstance(fallback, dict) else None
                if not isinstance(note, str) or not note.strip():
                    gaps.append(f"Place {asset} within {name} or record its trial and fallback")
    return plans, gaps


def score_gaps(scores):
    """Fail closed on missing, duplicated, non-integral or weak assessments."""
    if not isinstance(scores, dict):
        return ["Missing method scores"]
    gaps = ["Unknown score "+str(k) for k in scores if k not in DIMENSIONS]
    seen = set()
    for key in DIMENSIONS:
        record = scores.get(key)
        if not isinstance(record, dict):
            gaps.append("Missing score "+key)
            continue
        value = record.get("score")
        if type(value) is not int or not 1 <= value <= 10:
            gaps.append("Invalid score "+key)
        elif value < MIN_SCORE:
            gaps.append(f"{key} {value}/10 requires revision")
        note = record.get("finding")
        note = " ".join(note.split()).casefold() if isinstance(note, str) else ""
        if not note or note in seen:
            gaps.append("Missing or repeated observation for "+key)
        seen.add(note)
    return gaps


def chain_audit(graph, scopes, reviewer):
    """Match each authored local path against actual directed edges and nesting."""
    edges = {(r["start"], r["end"]) for r in reviewer.get("walk", []) if r["connections"]}
    for step in reviewer.get("local_steps", []):
        edges.add(tuple(port.split(".")[0] for port in step["ports"]))
    gaps, checked = [], {}
    chains = graph.get("chains", {})
    simple = graph.get("atomic_reason")
    if simple and (not isinstance(simple, str) or not simple.strip() or chains):
        gaps.append("Use either compound paths or one reason for a genuinely atomic diagram")
    if not isinstance(chains, dict) or not (chains or simple):
        return {}, ["Map compound logic.chains to visible child frames or justify an atomic diagram"]

    def inside(child, parent):
        while child in scopes:
            child = scopes[child]["parent"]
            if child == parent:
                return True
        return False

    for parent in scopes:
        if parent not in chains and any(scopes.get(u, {}).get("parent") == parent and
                                        scopes.get(v, {}).get("parent") == parent for u, v in edges):
            gaps.append("Declare the internal transfers for "+parent)
    for parent, paths in chains.items():
        if parent not in scopes or not isinstance(paths, list) or not paths:
            gaps.append("Missing parent or paths in "+parent)
            continue
        used = set()
        for path in paths:
            if (not isinstance(path, list) or len(path) < 2 or
                    not all(isinstance(n, str) and inside(n, parent) for n in path)):
                gaps.append("Expected separate child frames within "+parent)
                continue
            for u, v in zip(path, path[1:]):
                if u == v or inside(u, v) or inside(v, u) or (u, v) not in edges:
                    gaps.append(f"Missing independent child transfer in {parent}: {u} -> {v}")
                used.add((u, v))
        # All internal branches at this level must be accounted for. Deeper
        # operations may be described by their own nested parent.
        for u, v in sorted(edges-used):
            if (inside(u, parent) and inside(v, parent) and
                    not any(inside(u, p) and inside(v, p) for p in chains if inside(p, parent))):
                gaps.append(f"Unmapped branch in {parent}: {u} -> {v}")
        checked[parent] = paths
    return checked, gaps


def inspect_method(graph, roles, labels, body, slot=None):
    """Use real typeset labels (including native math), geometry and final fit."""
    review, artist = roles["reviewer"], roles["artist"]
    paths, gaps = chain_audit(graph, artist.get("scopes", {}), review)
    w, h = artist["print_pt"]
    factor = min(slot[0]/w, slot[1]/h) if slot else 1.
    sizes = sorted({pt for _, pt, _ in labels})
    if type(body) not in (float, int) or not math.isfinite(body) or body <= 0 or not sizes:
        gaps.append("Measure manuscript body and all printed text before acceptance")
    elif any(not math.isfinite(pt) or pt <= 0 or max(1., factor)*pt >= body for pt in sizes):
        gaps.append("Every label and structural title must print strictly below manuscript body")
    if len(sizes) > 2:
        gaps.append("Use one body size and at most one structural title size")
    if slot and roles["copyeditor"].get("fit", {}).get("recommend", "recompose") == "recompose":
        gaps.append("Recompose for the approved slot")
    # Literal names can contain underscores. Flag ambiguous tokens for a
    # reader, never silently rewrite a case-sensitive identifier.
    flags = []
    literals = graph.get("literal_labels", {})
    for text, _, _ in labels:
        plain = re.sub(r'\$[^$]*\$', '', text)
        if re.search(r'(?<!\w)[QM](?!\w)|[_^]|\\[a-zA-Z]+|[≤≥∑∏∅α-ω]', plain):
            flags.append(text)
            if re.search(r'(?<!\w)[QM](?![A-Za-z0-9])|\\[a-zA-Z]+|[A-Za-z]\^', plain):
                reason = literals.get(text)
                if not isinstance(reason, str) or not reason.strip():
                    gaps.append("Use native math or explain an exact literal in logic.literal_labels: "+text)
        if any(ch in text for ch in ('\ufffd', '\u25a1', '\x00')):
            gaps.append("Check damaged scientific glyph in "+text)
    return dict(chains=paths, atomic_reason=graph.get("atomic_reason"), body_pt=body,
                native_pt=sizes, print_scale=factor, printed_pt=[x*factor for x in sizes],
                check_notation=sorted(set(flags)), gaps=gaps)


def review_gaps(editorial):
    quality = editorial.get("method_quality")
    if quality is None:
        return ["Revise this earlier method study to run current quality checks"]
    gaps = list(quality["gaps"])
    if editorial["copyeditor"].get("collisions"):
        gaps.append("Resolve overlapping printed labels")
    return gaps


def assessed(result, checks, methods):
    """Combine independent source coverage and print evidence, per reader."""
    for index, (row, check) in enumerate(zip(result["figures"], checks)):
        if index in methods:
            row["scores"] = check.get("scores")
            row["gaps"].extend(score_gaps(row["scores"]) + blind_gaps(check) + methods[index])
            row["accepted"] = row["accepted"] and not row["gaps"]
    result["accepted"] = all(r["accepted"] for r in result["figures"])
    return result


def check_pair(files, image, source, issues):
    """Offline check of two already sealed assessments. No approval or author score."""
    from .production import read
    from .review_contracts import sha, need
    need(len(files) == 2, "Provide both independent score reports")
    identity = sha(image), sha(source)
    readers = {}
    for path in files:
        record = read(path)
        name = record.get("reviewer")
        need(isinstance(name, str) and name.strip() and name.strip() not in readers,
             "Two distinct named readers required")
        need((record.get("image_sha256"),record.get("source_sha256")) == identity,
             "Scores must match the actual figure and manuscript")
        gaps = score_gaps(record.get("scores")) + blind_gaps(record)
        if record.get("decision") != "accept":
            gaps.append("No acceptance by this reader")
        readers[name.strip()] = dict(gaps=gaps,report_sha256=sha(path))
    clear = not issues and not any(reader["gaps"] for reader in readers.values())
    return dict(status="pass" if clear else "fail", approved=False,
                score_check="pass" if clear else "revise", method_gaps=issues, readers=readers)


def frame_audit(graph, artist, reviewer, labels):
    """Audit actual printed sites. A free window is a prompt to review, not a quota."""
    scopes = artist.get("scopes", {})
    entries = graph.get("frame_review", {})
    if not isinstance(entries, dict):
        return {}, ["logic.frame_review must be keyed by printed frame ID"]
    gaps, report = [], {}
    for key in sorted(set(entries)-set(scopes)):
        gaps.append("Review refers to absent frame "+key)
    children = {k: [] for k in scopes}
    for key, scope in scopes.items():
        parent = scope.get("parent")
        if parent in children:
            children[parent].append(key)
    edges = [(e["start"], e["end"]) for e in reviewer.get("walk", []) if e["connections"]]
    edges.extend(tuple(p.split(".")[0] for p in e["ports"]) for e in reviewer.get("local_steps", []))
    touched = {k for pair in edges for k in pair}
    sites = artist.get("objects_in_use", [])
    art = artist.get("art", [])
    def note(d, k):
        return isinstance(d.get(k), str) and bool(d[k].strip())
    if len(sites)!=len(art) or any(s.get("in_frame") not in scopes for s in sites):
        gaps.append("Every illustrated object must be assigned to a visible frame")
    if not scopes and not graph.get("atomic_reason"):
        gaps.append("No visible operation frames")
    for key, scope in scopes.items():
        record = entries.get(key)
        if not isinstance(record, dict):
            record = {}
        kids = children[key]
        if not note(record, "operation") or not note(record, "space"):
            gaps.append(f"Explain the operation and printed whitespace in {key}")
        if kids:
            if len(kids) < 2:
                gaps.append("Split or remove the single-child group "+key)
            # Each peer should share a boundary or centre with another operation.
            # An intentionally staggered layout needs its own explicit explanation.
            def guides(child):
                a,b,c,d = scopes[child]["bounds"]
                return a,a+c/2,a+c,b,b+d/2,b+d
            if not note(record,"stagger_reason"):
                for child in kids:
                    if not any(abs(u-v)<=1 for other in kids if child!=other
                               for u,v in zip(guides(child),guides(other))):
                        gaps.append("No aligned sibling for "+child)
            # Parallel branches may have only incoming and outgoing external edges.
            external_only = not any(u in kids and v in kids for u, v in edges)
            if external_only and not note(record, "parallel"):
                gaps.append("Describe independent sibling paths in "+key)
            for child in kids:
                if child not in touched and not any(k in touched for k in children[child]):
                    gaps.append("No printed transfer for "+child)
            if not note(record, "alignment"):
                gaps.append("Check sibling baselines and ports in "+key)
        elif key not in touched and not graph.get("atomic_reason"):
            gaps.append("Unconnected operation "+key)
        x,y,w,h = scope["bounds"]
        occupied = []
        for _,_,(l,t,r,b) in labels:
            if l<x+w and t<y+h and r>x and b>y:
                occupied.append((l,t,r,b))
        for child in kids:
            a,b,c,d = scopes[child]["bounds"]
            occupied.append((a,b,a+c,b+d))
        used = []
        for site, image in zip(sites, art):
            if site.get("in_frame") != key:
                continue
            a,b,c,d = image["at"]
            if any(min(r,a+c)-max(l,a)>.5 and min(bottom,b+d)-max(t,b)>.5
                   for l,t,r,bottom in occupied):
                gaps.append("Art overlaps type, a child or another object in "+key)
            occupied.append((a,b,a+c,b+d))
            if c < 0 or d < 0 or a<x-.01 or b<y-.01 or a+c>x+w+.01 or b+d>y+h+.01:
                gaps.append("Illustration outside its frame in "+key)
            used.append(site["material"])
        if not kids and not used and not note(record,"native_reason"):
            gaps.append("Add a visual or justify exact native content in "+key)
        # Conservative coarse candidates; native marks and routes still need visual inspection.
        candidate = next(([u,v,18,16] for v in range(math.ceil(y+2),math.floor(y+h-18)+1,3)
                          for u in range(math.ceil(x+2),math.floor(x+w-20)+1,3)
                          if not any(l<u+19 and r>u-1 and t<v+17 and b>v-1
                                     for l,t,r,b in occupied)), None)
        report[key] = dict(children=kids, materials=used, review=record, inspect_pt=candidate)
    if not sites and not (note(graph,"native_reason") and all(
            note(entry["review"],"native_reason") for entry in report.values() if not entry["children"])):
        gaps.append("Missing mounted ImageGen subjects for method artwork")
    for name, part in (artist.get("modules") or {}).items():
        plan = part.get("visual_plan") or {}
        frames = plan.get("frames", [])
        if not isinstance(frames,list):
            continue
        subjects = set()
        for site in sites:
            node = site["in_frame"]
            while node in scopes:
                if node in frames:
                    subjects.add(site["material"])
                    break
                node = scopes[node].get("parent")
        if not subjects and not note(part,"native_reason"):
            gaps.append("Missing ImageGen treatment for module "+name)
    return report, gaps


def primitive_gaps(mapping, required):
    """Evaluate module coverage before rendering. Only readers judge scientific meaning."""
    if not isinstance(mapping, dict) or not mapping:
        return ['Provide the visual primitive map before drawing']
    issues = []
    for key in sorted(set(required) - set(mapping)):
        issues.append('Unmapped operation: '+key)
    for key, row in mapping.items():
        if not isinstance(row,dict):
            issues.append('Missing primitive entry: '+key)
            continue
        fields = ('source','primitive','input','output','operator','color_role')
        for field in fields:
            if not isinstance(row.get(field),str) or not row[field].strip():
                issues.append(key+' needs '+field)
        if row.get('input') == row.get('output') and not row.get('invariant'):
            issues.append(key+' must explain the preserved state')
        if str(row.get('primitive')).strip().lower() in ('icon','box','label','decoration','图标','方框','装饰'):
            issues.append(key+' needs a data-bearing primitive')
    return issues


def blind_gaps(record):
    evidence = record.get('blind_read')
    if not isinstance(evidence,dict) or evidence.get('recognizable') is not True:
        return ['Rebuild and repeat the label-free reading']
    return ['Missing blind observation: '+k for k in ('data','architecture','direction')
            if not isinstance(evidence.get(k),str) or not evidence[k].strip()]


def stage_card_gaps(scopes, groups, atomic=False):
    """Check rendered containment separately from semantic primitive coverage."""
    from collections import Counter
    counts = Counter(row.get('parent') for row in scopes.values())
    stages = set(groups) | {k for k,v in scopes.items() if v.get('role')=='group'}
    if not stages and not atomic and not any(counts[k]>=2 for k in scopes):
        return ['Restore stage frames with nested operation cards']
    return ['Stage requires at least two visible operation cards: '+k
            for k in sorted(stages) if k not in scopes or counts[k]<2]
