"""Evidence-led method design. Structural checks never stand in for reading a figure."""
from __future__ import annotations

import re

from .mechanism_contracts import ids, keyed, strings
from .method_options import structure_key
from .review_contracts import need, nodes, nonempty

REVIEW = {
    "semantic": ("method_readback", "phase_and_legend", "formula_necessity", "evidence_origin"),
    "visual": ("composition_readback", "legend_at_print_size", "language_and_terms", "illustration_boundary"),
}


def review_explanation(report, kind):
    row = report.get("explanation_review")
    need(isinstance(row, dict), "Missing independent explanation review")
    strings(row, REVIEW[kind], kind + " explanation review")
    need(row.get("acceptable") is True, "Unresolved method design concerns")


def _structure(row, ns, ds):
    """Ignore styling, names and superficial rearrangements of identical groups."""
    strings(row, ("carrier", "risk"), row["id"])
    focus = ids(row.get("focus_node_ids"), ns, "candidate focus")
    groups = row.get("groups")
    need(isinstance(groups, list) and groups, "Missing candidate groups")
    edges, members = [], set()
    for group in groups:
        strings(group, ("role",), "structural group")
        keys = ids(group.get("node_ids"), ns, "group members")
        links = ids(group.get("dependency_ids"), ds, "group dependencies", allow_empty=True)
        need(all({ds[d]["source"], ds[d]["target"]} <= set(keys) for d in links),
             "Candidate group detaches a dependency from its endpoints")
        edges.extend(links)
        members.update(keys)
    need(members == set(ns), "Candidate omits mechanism nodes")
    ids(edges, ds, "candidate dependency partition", exact=True, allow_empty=True)
    return structure_key(focus, groups)


def require_method_search(explanation, mechanism):
    """Admission of new designs only. Older release verification stays read-only."""
    if explanation["purpose"] in {"overview","mechanism","comparison"}:
        if len(mechanism["nodes"]) <= 2 and nonempty(explanation.get("constraint")):
            return
        need("agent_story" in explanation, "New method blueprints require an audited sketch comparison")


def validate_explanation(blueprint, mechanism, blueprint_path):
    from .asset_policy import validate_asset_plan
    from .legend_policy import validate_legend_plan
    x = blueprint["explanation"]
    need(isinstance(x, dict) and x.get("schema_version") == 1, "Missing explanation v1")
    strings(x, ("question", "takeaway", "selection_reason"), "explanation")
    need(x.get("purpose") in {"overview", "mechanism", "comparison", "mathematical", "data", "reproduction"},
         "Specify the principal communication goal")
    ns = keyed(mechanism["nodes"], "nodes")
    ds = keyed(mechanism["dependencies"], "dependencies", allow_empty=True)
    ids(x.get("reading_path_ids"), keyed(mechanism["required_paths"], "paths"), "reader entry paths")
    lang = x.get("language")
    need(isinstance(lang, dict) and all(re.fullmatch(r"[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*", str(lang.get(k,"")))
                                      for k in ("source", "target")), "Use source and target language tags")
    need(lang.get("anchor") in keyed(mechanism["source_anchors"], "source anchors"), "Unverified manuscript language anchor")
    if lang["target"].lower() != lang["source"].lower():
        strings(lang, ("override_reason",), "Language override requires user instruction")
    options = keyed(x.get("candidates"), "composition candidates")
    if len(options) == 1:
        need((len(ns) <= 2 or x["purpose"] == "reproduction") and nonempty(x.get("constraint")),
             "Compare distinct structures or document a fixed reproduction/tiny graph constraint")
    limit = 4 if "agent_story" in x else 3
    need(len(options) <= limit and x.get("selected") in options, "Select a structural candidate")
    fingerprints = {_structure(row, ns, ds) for row in options.values()}
    need(len(fingerprints) == len(options), "Duplicate structure: changing names or colors is insufficient")
    formulas = x.get("formulae")
    need(isinstance(formulas, list), "Declare formulae explicitly, including [] when omitted")
    bindings = {r["id"]: r["scene_ids"] for r in blueprint["node_bindings"]}
    if "agent_story" in x:
        from .method_reading import check_binding
        result = check_binding(x["agent_story"], blueprint_path.parent, mechanism, bindings)
        need("design_sha256" in result and x["selected"]==result["selected"]
             and set(result["shortlist"])==set(options),
             "Bind the actual selected v2 drawing to the blueprint")
    validate_layout_choice(x, mechanism, bindings, blueprint_path.parent)
    for row in formulas:
        strings(row, ("object_id", "node_id", "source_anchor", "purpose", "loss_if_removed"), "Visible formula")
        key = row["node_id"]
        need(row["object_id"] in bindings.get(key, []) and row["source_anchor"] in ns[key]["source_anchors"],
             "Formula must match a visible node and its source anchor")
    ids([r["object_id"] for r in formulas], {o for group in bindings.values() for o in group},
        "formula objects", allow_empty=True)
    validate_asset_plan(blueprint, mechanism, blueprint_path)
    validate_legend_plan(blueprint, mechanism)


def check_scene_labels(objects, explanation, blueprint=None, mechanism=None, connectors=()):
    from .lettering import require_direct_labels
    rows = {key:obj for key,obj in objects.items() if obj["type"] in {"text","panel_label","badge"}}
    for key, obj in objects.items():
        if obj["type"] == "encoder_block" and obj.get("label"):
            rows[key] = dict(text=obj["label"])
        if obj["type"] in {"group_panel","box"} and obj.get("badge"):
            badge = obj["badge"]
            rows[key+":badge"] = badge if isinstance(badge,dict) else dict(text=badge)
    for route in connectors:
        label = route.get("label")
        if label:
            rows[route["id"]+":label"] = label if isinstance(label,dict) else dict(text=label)

    # Only protect an actual bound name or sole operation, not every item in a node.
    # A redundant subtitle often shares a binding with a formula or diagram.
    direct, samples = set(), set()
    for entry in explanation.get("legend", {}).get("entries", []):
        direct.add(entry["label_id"])
        direct.update(tick["label_id"] for tick in entry.get("ticks", []))
    if blueprint and mechanism:
        names = {n["id"]:n for n in mechanism["nodes"]}
        anchors = {a["id"]:a["statement"] for a in mechanism["source_anchors"]}
        for binding in blueprint["node_bindings"]:
            node = names[binding["id"]]
            for key in binding["scene_ids"]:
                text = rows.get(key, {}).get("text","").strip()
                if text and text.casefold() == node["label"].strip().casefold():
                    direct.add(key)
                if text and node["kind"] == "data" and any(
                        text in anchors[a] for a in node["source_anchors"]):
                    samples.add(key)
        for binding in blueprint["dependency_bindings"]:
            labels = binding.get("label_ids", [])
            if binding["representation"] == "internal_operation" and len(labels)==1:
                direct.add(labels[0])
    require_direct_labels(rows, direct=direct, samples=samples)


def audit_expression(objects, x, *, blueprint=None, mechanism=None, connectors=()):
    # Count symbolic labels too, but distinguish them from full equations.
    labels = {k:o for k,o in objects.items() if o["type"] in
              {"text", "math", "panel_label", "badge", "operator", "encoder_block"}}
    math_ids = {k for k,o in labels.items() if o["type"] == "math"}
    prose = {k: str(o.get("text", "")) for k,o in labels.items() if k not in math_ids}
    raw = [k for k,t in prose.items() if re.search(r"\$[^$]+\$|\\(?:frac|sum|begin|mathrm|sqrt)\b|[≈∑∏∫]|\b[a-zA-Z]\s*=\s*[a-zA-Z]\b", t)]
    need(not raw, f"Use native math for equation-like text: {raw}")
    ids([f["object_id"] for f in x["formulae"]], math_ids, "visible formula coverage", exact=True, allow_empty=True)
    equations = sorted(k for k in math_ids if re.search(r"[=≈∑∏∫]|\\(?:frac|sum|prod|int|approx|to|mapsto|geq|leq)\b",
                                                        labels[k].get("latex", "")))
    from .lettering import review_labels
    check_scene_labels(objects, x, blueprint, mechanism, connectors)
    editorial = review_labels(prose)
    flags = []
    if editorial["review_for_caption"]:
        flags.append("review_explanation_in_labels")
    if editorial["review_repeated_phrases"]:
        flags.append("review_repeated_labels")
    if x["purpose"] != "mathematical" and equations and 3*len(equations) >= len(labels):
        flags.append("review_equation_dominance")
    lang = x["language"]["target"].lower().split("-")[0]
    words = " ".join(prose.values())
    if ((lang == "en" and re.search(r"[\u3400-\u9fff]", words)) or
            (lang == "zh" and not re.search(r"[\u3400-\u9fff]", words))):
        flags.append("review_language_mix")
    return dict(math_objects=len(math_ids), equation_like=len(equations), labels=len(labels),
                flags=flags, lettering=editorial, target_language=x["language"]["target"])


def audit_method(scene, scene_path, blueprint, mechanism):
    from .asset_policy import audit_assets
    from .legend_policy import audit_legend
    need("explanation" in blueprint, "Legacy blueprint lacks a method explanation")
    x = blueprint["explanation"]
    return dict(status="pass", selected=x["selected"], reading_path_ids=x["reading_path_ids"],
                layout_choice=x.get("layout_choice"), candidates=len(x["candidates"]),
                expression=audit_expression(nodes(scene), x, blueprint=blueprint, mechanism=mechanism,
                                            connectors=scene.get("connectors", [])),
                assets=audit_assets(scene, scene_path, blueprint, mechanism),
                legend=audit_legend(scene, blueprint), independent_review_required=True)


def validate_layout_choice(x, mechanism, bindings, base):
    """Replay the evidence/geometry decision for new proposals. Permit old v1 records."""
    from .object_exploration import explore, fingerprint, graph_plan
    from .review_contracts import checked_ref
    markers=[row.get("search_sha256") for row in x["candidates"]]
    choice=x.get("layout_choice")
    if choice is None and not any(markers):
        return
    need(isinstance(choice,dict),"New proposals need an object layout choice")
    if "study" in choice:
        import json
        file=checked_ref(choice["study"],base)
        study=json.loads(file.read_text(encoding="utf-8"))
        source=checked_ref(choice["source"],base) if "source" in choice else None
        graph=checked_ref(choice["mechanism"],base)
        need(json.loads(graph.read_text(encoding="utf-8"))==mechanism,"Layout mechanism changed")
        replay=explore(source,figure=study.get("figure"),mechanism=graph,
                       width=study["width_pt"],height=study["height_pt"],limit=len(study["alternatives"]))
        need(fingerprint(study)==fingerprint(replay),"Stale object evidence or placement")
        for name in ("figure.pdf","figure.svg","figure.png","grey.png","alternatives.png"):
            checked_ref(dict(path=name,sha256=study["files"].get(name)),file.parent)
    else:
        replay=graph_plan(mechanism)
    code=fingerprint(replay)
    need(all(v==code for v in markers) and choice.get("search_sha256")==code,"Stale object search")
    need(choice.get("layout") in {r["id"] for r in replay["alternatives"]},"Unknown layout")
    need(choice.get("carrier")==replay["carrier"],"Unverified visual carrier")
    strings(choice,("rationale",),"Explain the realized choice or justified deviation")
    ids(choice.get("node_ids"),bindings,"realized object nodes")
    targets={o for key in choice["node_ids"] for o in bindings[key]}
    ids(choice.get("scene_ids"),targets,"visible object marks")
