"""Source-first reconstruction, dependency realization and art-direction contracts.

Checks identities and explicit coverage. Whether source extraction is exhaustive and
the artwork communicates its science remains an independent reviewer's judgement.
"""
from __future__ import annotations

import math
from pathlib import Path

from .review_contracts import checked_ref, need, nodes, nonempty, read

SCIENCE_CHECKS = {"mechanism_completeness", "dependency_coverage"}
ART_CHECKS = {"art_direction", "visual_slot_fulfillment"}
KINDS = {"data", "operation", "parameter", "supervision", "objective", "output", "condition", "state", "entity"}
PHASES = {"training", "inference", "both", "schematic"}


def keyed(rows, name, allow_empty=False):
    need(isinstance(rows, list) and (allow_empty or rows), f"Missing {name}")
    need(all(isinstance(v, dict) and nonempty(v.get("id")) for v in rows), f"Invalid {name} ID")
    result = {v["id"]: v for v in rows}
    need(len(rows) == len(result), f"Duplicate {name} ID")
    return result


def ids(value, expected, name, exact=False, allow_empty=False):
    need(isinstance(value, list) and (allow_empty or value) and all(nonempty(v) for v in value)
         and len(value) == len(set(value)), f"Invalid {name}")
    need(set(value) == set(expected) if exact else set(value) <= set(expected), f"Incomplete or unknown {name}")
    return value


def strings(row, fields, context):
    for field in fields:
        need(nonempty(row.get(field)), f"{context}: missing {field}")


def validate_mechanism(path):
    path = Path(path).resolve(strict=True)
    m = read(path)
    need(m.get("schema_version") == 1 and m.get("status") == "ready", "Mechanism must be a ready v1 reconstruction")
    strings(m, ("figure_id", "purpose", "scope_boundary"), "Mechanism")
    # Layout cannot define the source-derived scientific graph.
    def coordinate_free(value):
        if isinstance(value, dict):
            need(not ({"bbox", "bbox_pt", "canvas_pt", "font_size", "groups", "connectors"} & set(value)),
                 "Mechanism reconstruction must precede coordinates and layout")
            for v in value.values(): coordinate_free(v)
        elif isinstance(value, list):
            for v in value: coordinate_free(v)
    coordinate_free(m)
    sources = m.get("sources")
    need(isinstance(sources, list) and sources, "Missing source documents")
    for source in sources: checked_ref(source, path.parent)
    anchors = keyed(m.get("source_anchors"), "source anchors")
    for a in anchors.values():
        need(type(a.get("source_index")) is int and 0 <= a["source_index"] < len(sources), "Invalid source anchor document")
        strings(a, ("locator", "statement"), a["id"])
    ns = keyed(m.get("nodes"), "mechanism nodes")
    ds = keyed(m.get("dependencies"), "mechanism dependencies")
    for n in ns.values():
        strings(n, ("label", "description"), n["id"])
        need(n.get("kind") in KINDS and type(n.get("critical")) is bool, "Node needs kind and explicit criticality")
        ids(n.get("source_anchors"), anchors, n["id"] + " source anchors")
    for d in ds.values():
        need(d.get("source") in ns and d.get("target") in ns and d["source"] != d["target"], "Unknown or self dependency endpoint")
        strings(d, ("action", "signal"), d["id"])
        need(d.get("phase") in PHASES and type(d.get("critical")) is bool, "Dependency needs phase and criticality")
        ids(d.get("source_anchors"), anchors, d["id"] + " source anchors")
    cs = keyed(m.get("contributions"), "contributions")
    ps = keyed(m.get("required_paths"), "required mechanism paths")
    covered_nodes, covered_deps = set(), set()
    for p in ps.values():
        strings(p, ("reason",), p["id"])
        need(p.get("contribution_id") in cs and p.get("phase") in PHASES, "Path needs a contribution and phase")
        walk, edges = p.get("node_ids"), p.get("dependency_ids")
        ids(edges, ds, p["id"] + " dependencies")
        need(isinstance(walk, list) and len(walk) == len(edges)+1 and all(v in ns for v in walk), "Invalid mechanism path nodes")
        for i, edge in enumerate(edges):
            d = ds[edge]
            need((d["source"], d["target"]) == (walk[i], walk[i+1]), "Disconnected or reversed required mechanism path")
            need(d["phase"] in {p["phase"], "both"}, "Required path mixes incompatible phases")
        covered_nodes.update(walk); covered_deps.update(edges)
    for c in cs.values():
        strings(c, ("statement",), c["id"])
        ids(c.get("source_anchors"), anchors, c["id"] + " source anchors")
        assigned = ids(c.get("required_path_ids"), ps, c["id"] + " required paths")
        need(all(ps[v]["contribution_id"] == c["id"] for v in assigned), "Contribution points to another contribution's path")
    need({v for c in cs.values() for v in c["required_path_ids"]} == set(ps), "Contribution hierarchy omits a required path")
    need({v["id"] for v in ns.values() if v["critical"]} <= covered_nodes, "Critical mechanism node missing from required paths")
    need({v["id"] for v in ds.values() if v["critical"]} <= covered_deps, "Critical dependency missing from required paths")
    need(m.get("unresolved_questions") == [], "Unresolved scientific evidence cannot enter layout")
    return m


def validate_source_inventory(inventory_path, mechanism, base):
    inventory = read(inventory_path)
    need(inventory.get("schema_version") == 1, "Invalid independent source inventory")
    need(inventory.get("basis") == "source_before_author_graph", "Inventory must be reconstructed from source before the author's graph")
    strings(inventory, ("reviewer", "scope_observation"), "Source inventory")
    # Bind the same original documents without substituting a scene-derived list.
    source_refs = inventory.get("sources", [])
    need(len(source_refs) == len(mechanism["sources"]), "Source inventory omits source documents")
    for got, expected in zip(source_refs, mechanism["sources"]):
        actual = checked_ref(got, Path(inventory_path).parent)
        need(actual == checked_ref(expected, base), "Source inventory uses another source")
    obligations = keyed(inventory.get("obligations"), "source obligations")
    for row in obligations.values():
        strings(row, ("description", "source_locator"), row["id"])
        need(row.get("kind") in {"node", "dependency", "path"}, "Source obligation needs node/dependency/path kind")
    return inventory, obligations


def validate_obligations(report, report_base, mechanism, mechanism_base, reviewer):
    inventory_path = checked_ref(report.get("source_inventory"), report_base)
    inventory, obligations = validate_source_inventory(inventory_path, mechanism, mechanism_base)
    need(inventory["reviewer"] == reviewer, "Independent source inventory reviewer mismatch")
    rows = keyed(report.get("source_coverage"), "source-first omission review")
    need(set(rows) == set(obligations), "Omission review must cover independently discovered source obligations")
    node_set = {v["id"] for v in mechanism["nodes"]}
    dep_set = {v["id"] for v in mechanism["dependencies"]}
    path_set = {v["id"] for v in mechanism["required_paths"]}
    for key, row in rows.items():
        strings(row, ("observation",), key)
        if row.get("disposition") == "out_of_scope":
            strings(row, ("exclusion_reason",), key)
            need(row.get("changes_figure_claim") is False, "Cannot exclude logic necessary to the figure's claim")
            continue
        need(row.get("disposition") == "covered", "Missing or unresolved source obligation")
        kind = obligations[key]["kind"]
        for field, expected in (("node_ids", node_set), ("dependency_ids", dep_set), ("path_ids", path_set)):
            ids(row.get(field, []), expected, key + " " + field, allow_empty=True)
        need(row.get({"node":"node_ids", "dependency":"dependency_ids", "path":"path_ids"}[kind]),
             "Source obligation is only mentioned, not mapped to its required logical kind")
    for field in ("missing_logic", "unsupported_logic", "unresolved_questions"):
        need(report.get(field) == [], f"Unresolved {field} cannot pass scientific review")


def validate_mechanism_review(mechanism_path, report_path, reviewer):
    m = validate_mechanism(mechanism_path)
    p = Path(report_path).resolve(strict=True); r = read(p)
    need(r.get("schema_version") == 1 and r.get("status") == "pass" and r.get("reviewer") == reviewer,
         "Mechanism review must be an identified PASS")
    checked_ref(r.get("mechanism"), p.parent, mechanism_path)
    validate_obligations(r, p.parent, m, Path(mechanism_path).parent, reviewer)
    return {"status":"pass", "source_obligations":len(r["source_coverage"]), "dependencies":len(m["dependencies"])}


def bbox(value):
    need(isinstance(value, list) and len(value) == 4 and all(type(v) in (int,float) and math.isfinite(v) for v in value)
         and value[2] > value[0] and value[3] > value[1], "Invalid reserved visual slot bbox")
    return value


def check_binding_ids(node_bindings, dependency_bindings):
    """Catch object/connector namespace collisions before the canvas worker starts.

    A visual object may participate in several logical bindings. A connector can
    also realize two directions. Neither authorizes two different scene types
    with the same ID.
    """
    objects = {item for row in node_bindings for item in row["scene_ids"]}
    links = set()
    for row in dependency_bindings:
        if row["representation"] == "connector":
            links.update(row["connector_ids"])
        else:
            objects.add(row["container_id"])
            objects.update(row["label_ids"])
    duplicates = sorted(links & objects)
    need(not duplicates, "Object and connector IDs must be distinct: " + ", ".join(duplicates[:10]))


def validate_blueprint(path):
    path = Path(path).resolve(strict=True); b = read(path)
    need(b.get("schema_version") == 2, "Layout needs a v2 scientific/art blueprint")
    mp = checked_ref(b.get("mechanism"), path.parent); m = validate_mechanism(mp)
    need(b.get("figure_id") == m["figure_id"], "Blueprint targets another figure")
    ns = {v["id"] for v in m["nodes"]}; ds = {v["id"] for v in m["dependencies"]}
    nb = keyed(b.get("node_bindings"), "node bindings"); db = keyed(b.get("dependency_bindings"), "dependency bindings")
    need(set(nb) == ns and set(db) == ds, "Blueprint omits a source mechanism or dependency")
    for row in nb.values():
        need(isinstance(row.get("scene_ids"), list) and row["scene_ids"] and all(nonempty(v) for v in row["scene_ids"]), "Node has no planned visible realization")
    for row in db.values():
        need(row.get("representation") in {"connector", "internal_operation"}, "Dependency cannot be replaced by a detached note")
        strings(row, ("reason",), row["id"])
        field = "connector_ids" if row["representation"] == "connector" else "label_ids"
        need(isinstance(row.get(field), list) and row[field] and all(nonempty(v) for v in row[field]), "Dependency lacks explicit visible relation")
        if row["representation"] == "connector":
            directions=row.get("connector_directions",["forward"]*len(row["connector_ids"]))
            need(isinstance(directions,list) and len(directions)==len(row["connector_ids"])
                 and all(v in {"forward","reverse"} for v in directions), "Invalid directed connector binding")
        if row["representation"] == "internal_operation": strings(row, ("container_id",), row["id"])
    check_binding_ids(nb.values(), db.values())
    a = b.get("art_direction", {})
    strings(a, ("visual_thesis", "layout_rationale", "hierarchy", "negative_space", "style_id", "palette_reason"), "Art direction")
    ids(a.get("focus_contribution_ids"), {v["id"] for v in m["contributions"]}, "art focus contributions", exact=True)
    ids(a.get("reading_order"), ns, "reading order")
    treatments = keyed(a.get("visual_treatments"), "pre-layout visual treatments")
    need(set(treatments) == ns, "Visual planning must consider all mechanisms, not only existing icon slots")
    slots = keyed(a.get("asset_slots", []), "reserved semantic asset slots", allow_empty=True)
    for row in treatments.values():
        need(row.get("mode") in {"asset_slot", "native_schematic", "text"}, "Unresolved visual treatment")
        strings(row, ("reason",), row["id"])
        if row["mode"] == "asset_slot": ids(row.get("slot_ids"), slots, row["id"] + " slots")
    for slot in slots.values():
        strings(slot, ("parent", "semantic_subject", "purpose"), slot["id"])
        need(slot.get("style_id") == a["style_id"], "Reserved artwork has a different art direction")
        ids(slot.get("mechanism_node_ids"), ns, slot["id"] + " mechanism identity")
        minimum = slot.get("min_size_pt")
        need(isinstance(minimum,list) and len(minimum)==2 and all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in minimum), "Slot needs planned readable print size")
        if slot.get("bbox_pt") is not None:
            rect = bbox(slot.get("bbox_pt"))
            need(rect[2]-rect[0] >= minimum[0] and rect[3]-rect[1] >= minimum[1], "Artwork space was squeezed below its planned print size")
        need(any(treatments[n]["mode"] == "asset_slot" and slot["id"] in treatments[n]["slot_ids"] for n in slot["mechanism_node_ids"]), "Reserved slot is decorative, not assigned to a mechanism")
    for c in m["contributions"]:
        path_nodes = {n for p in m["required_paths"] if p["id"] in c["required_path_ids"] for n in p["node_ids"]}
        need(any(treatments[n]["mode"] != "text" for n in path_nodes), "Core contribution reduced to text-only boxes")
    if "explanation" in b:
        from .method_design import validate_explanation
        validate_explanation(b, m, path)
    return b, m


def descendant(objects, child, parent):
    seen = set()
    while child in objects and child not in seen:
        if child == parent: return True
        seen.add(child); child = objects[child].get("parent")
    return False


def validate_scene_contract(scene_path, final=False, *, method_report=None):
    scene_path = Path(scene_path).resolve(strict=True); scene = read(scene_path)
    contract = scene.get("scientific_contract", {})
    need(contract.get("version") == 2, "Final figure needs the source-first v2 scientific contract")
    need(scene.get("style_policy", "publication_flat" if "theme" in scene else "legacy") == "publication_flat",
         "Scientific v2 scene requires publication_flat; legacy policy cannot downgrade final safeguards")
    if scene.get("style_policy", "publication_flat" if "theme" in scene else "legacy") == "publication_flat":
        need(scene.get("enforce_stage_envelope", True) is True,
             "Scientific publication scene cannot disable the Stage envelope")
        backtrack = scene.get("max_connector_backtrack_pt", 12.0)
        crossings = scene.get("max_crossings_per_connector", 4)
        need(type(backtrack) in {int, float} and math.isfinite(backtrack) and 0 <= backtrack <= 12,
             "Scientific publication backtrack limit may only tighten the 12 pt maximum")
        need(type(crossings) is int and 0 <= crossings <= 4,
             "Scientific publication crossing limit may only tighten the maximum of 4")
    from .themes import load_theme
    theme = load_theme(scene.get("theme", "acl_compact"))
    ceilings = {"max_group_radius_pt": min(2.5, theme["max_group_radius_pt"]),
                "max_box_radius_pt": min(3, theme["max_box_radius_pt"]),
                "max_connector_bends": 2, "max_head_ratio": .35, "max_bidirectional_head_ratio": .48}
    floors = {"min_parallel_gap_pt": 6, "min_bend_segment_pt": 8, "min_connector_length_pt": 12,
              "min_staircase_offset_pt": 18, "min_arrowhead_pt": 2.5, "min_math_pt": 6, "min_text_pt": 8}
    for key, bound in {**ceilings, **floors}.items():
        value = scene.get(key, bound)
        need(type(value) in {float, int} and math.isfinite(value)
             and (key != "max_connector_bends" or type(value) is int)
             and (0 <= value <= bound if key in ceilings else value >= bound),
             f"Scientific publication cannot weaken {key} ({bound})")
    for route in scene.get("connectors", []):
        if "max_bends" in route:
            need(type(route["max_bends"]) is int and 0 <= route["max_bends"] <= scene.get("max_connector_bends", 2),
                 f"{route['id']} cannot relax the maximum bend count")
    if final and "typography" in scene and any(o["type"] == "math" for o in nodes(scene).values()):
        need(scene["typography"].get("engine") == "lualatex", "MathText is draft-only for bound scientific formulas")
    bp = checked_ref(contract.get("blueprint"), scene_path.parent); b,m = validate_blueprint(bp)
    mp = checked_ref(contract.get("mechanism"), scene_path.parent)
    need(mp == checked_ref(b["mechanism"], bp.parent), "Scene and blueprint use different mechanism graphs")
    objects = nodes(scene); connectors = {v["id"]:v for v in scene.get("connectors", [])}
    nb = {v["id"]:v["scene_ids"] for v in b["node_bindings"]}
    for key, mapped in nb.items(): ids(mapped, objects, key + " visible objects")
    used_directions = set()
    for d in m["dependencies"]:
        binding = next(v for v in b["dependency_bindings"] if v["id"] == d["id"])
        if binding["representation"] == "connector":
            chain = ids(binding["connector_ids"], connectors, d["id"] + " realized connectors")
            frontier = set(nb[d["source"]])
            directions=binding.get("connector_directions",["forward"]*len(chain))
            for cid,direction in zip(chain,directions):
                c = connectors[cid]; sem = c.get("semantics", {})
                source, target = sem.get("source_object"), sem.get("target_object")
                if direction == "reverse":
                    need(c.get("bidirectional") and nonempty(sem.get("reverse_action")), "Reverse binding needs an explicit bidirectional scientific relation")
                    source,target=target,source
                need(source in frontier, f"{d['id']}: disconnected dependency realization")
                need(sem.get("phase") in {d["phase"], "both"}, "Dependency realization changes phase")
                used_directions.add((cid,direction))
                frontier = {target}
            need(bool(frontier & set(nb[d["target"]])), f"{d['id']}: dependency does not reach its scientific target")
        else:
            container = binding["container_id"]
            need(container in objects and objects[container]["type"] in {"box", "group_panel", "encoder_block", "operator"}, "Internal operation needs an actual visible computation container")
            obj = objects[container]
            need(obj.get("opacity",1) > 0 and not (obj.get("fill") == "none" and obj.get("stroke") == "none"), "Internal operation cannot use an invisible anchor container")
            labels = ids(binding["label_ids"], objects, d["id"] + " operation labels")
            need(all(objects[v]["type"] in {"text","math"} and nonempty(objects[v].get("text",objects[v].get("latex"))) for v in labels), "Internal dependency needs explicit visible operation text/formula")
            need(all(descendant(objects,v,container) for v in [*nb[d["source"]], *nb[d["target"]], *labels]), "Detached notes cannot stand in for an internal dependency")
    expected_directions={(cid,direction) for cid,c in connectors.items()
                         for direction in (["forward","reverse"] if c.get("bidirectional") else ["forward"])}
    need(used_directions == expected_directions, "Scientific connector direction has no source-derived dependency binding")
    for t in b["art_direction"]["visual_treatments"]:
        if t["mode"] == "native_schematic":
            visuals = {"mini_plot","tensor_stack","encoder_block","operator","icon"}
            if "explanation" not in b or b["explanation"]["purpose"] == "mathematical":
                visuals.add("math")
            need(any(objects[v]["type"] in visuals for v in nb[t["id"]]),
                 "A plain text box is not a native mechanism schematic. Map an actual visual operation.")
    for slot in b["art_direction"]["asset_slots"]:
        need(slot["id"] in objects, "Reserved semantic artwork was omitted")
        obj=objects[slot["id"]]
        actual = bbox(obj.get("bbox"))
        minimum = slot["min_size_pt"]
        size_ok = (actual[2] - actual[0] >= minimum[0] - 1e-6) and (actual[3] - actual[1] >= minimum[1] - 1e-6)
        lock_ok = (not slot.get("lock_bbox")) or (slot.get("bbox_pt") is None) or (actual == slot["bbox_pt"])
        need(obj.get("parent") == slot["parent"] and size_ok and lock_ok,
             "Reserved artwork moved, shrank below min_size_pt, or changed parent without a blueprint revision")
        need(obj.get("asset_slot",{}).get("semantic_subject") == slot["semantic_subject"], "Artwork lost its reserved semantic purpose")
        need(obj.get("type") == "image" if final else obj.get("type") in {"image","icon","box"}, "Reserved generated artwork is still a placeholder")
        need(any(slot["id"] in nb[n] for n in slot["mechanism_node_ids"]), "Artwork is not bound to its actual scientific entity")
    if "explanation" in b:
        from .method_design import audit_method
        assessment = audit_method(scene, scene_path, b, m)
        if method_report is not None:
            method_report.update(assessment)
    else:
        from .method_design import check_scene_labels
        check_scene_labels(objects, {}, b, m, scene.get("connectors", []))
    return scene, b, m


def validate_final_completeness(scene_path, report_path, reviewer):
    scene,b,m=validate_scene_contract(scene_path, final=True)
    p=Path(report_path).resolve(strict=True);r=read(p)
    if "explanation" in b:
        from .method_design import review_explanation
        review_explanation(r, "semantic")
    checked_ref(r.get("mechanism"),p.parent, checked_ref(scene["scientific_contract"]["mechanism"],Path(scene_path).parent))
    validate_obligations(r,p.parent,m,checked_ref(scene["scientific_contract"]["mechanism"],Path(scene_path).parent).parent,reviewer)
    for field, expected in (("mechanism_coverage",m["nodes"]),("dependency_coverage",m["dependencies"]),("path_readback",m["required_paths"])):
        rows=keyed(r.get(field),field)
        need(set(rows)=={v["id"] for v in expected}, f"Final review omits source-derived {field}")
        for row in rows.values():
            strings(row,("visual_evidence","source_verification"),row["id"])
            need(row.get("complete") is True, "Missing or ambiguous critical logic cannot pass")
    return {"status":"pass","mechanisms":len(m["nodes"]),"dependencies":len(m["dependencies"]),"required_paths":len(m["required_paths"])}


def validate_art_review(scene_path, report_path):
    scene,b,m=validate_scene_contract(scene_path, final=True)
    p=Path(report_path).resolve(strict=True);r=read(p)
    checked_ref(r.get("blueprint"),p.parent,checked_ref(scene["scientific_contract"]["blueprint"],Path(scene_path).parent))
    if "explanation" in b:
        from .method_design import review_explanation
        review_explanation(r, "visual")
    rows=keyed(r.get("art_assessments"),"whole-figure art assessments")
    need(set(rows)=={"hierarchy","mechanism_visuals","composition","icon_integration","print_readability"}, "Art review must judge the whole figure, not just an icon count")
    for row in rows.values():
        strings(row,("observation","evidence"),row["id"])
        need(row.get("acceptable") is True,"Unresolved art-direction weakness")
    treatments=keyed(r.get("visual_treatment_review"),"visual treatment review")
    need(set(treatments)=={v["id"] for v in m["nodes"]},"Visual reviewer omitted planned mechanism treatments")
    for row in treatments.values():
        strings(row,("observation",),row["id"]);need(row.get("adequate") is True,"Planned visual expression is insufficient")
    return {"status":"pass","reserved_assets":len(b["art_direction"]["asset_slots"]),"art_dimensions":len(rows)}
