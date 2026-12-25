"""Separate native marks, source evidence and optional conceptual artwork.

Standard library only. File identities and declared roles are checkable here.
Source fidelity and whether a schematic can mislead still need an independent read.
"""
from __future__ import annotations

from pathlib import Path
import re

from .review_contracts import checked_ref, need, nodes, nonempty, read, sha


CONCEPTS = {"concept_icon", "concept_schematic"}
SUPPLIED = {"photograph", "screenshot", "accurate_depiction", "experimental_image", "supplied_artwork"}
IDENTITY = {"semantic_subject", "asset_kind", "allow_generation", "source_anchor", "source_sha256"}
PLAN_FIELDS = {"id", "parent", "purpose", "mechanism_node_ids", "style_id",
               "min_size_pt", "bbox_pt", "lock_bbox"}
SLOT_FIELDS = {"palette", "style", "target_dpi", "fallback_primitive"}
GENERATION_FIELDS = {"generation", "generated", "provider", "operation", "prompt",
                     "reference_image", "preparation_report", "image_gen"}
PLOT_MARKS = {"series", "points", "bars", "vectors", "groups", "group_bars", "shades"}
# These are common overt contradictions of a concept declaration. They supplement
# the positive kind/permission check and cannot classify arbitrary natural language.
EVIDENCE_REQUEST = re.compile(
    r"\b(?:photo(?:s|graph|graphs|realistic)?|screen[ -]?(?:shot|capture)s?|micrographs?|"
    r"(?:experimental|empirical|measured|real|actual) (?:data|results?|curves?|measurements?|images?)|"
    r"(?:exact|accurate|faithful) (?:reproduction|replica|depiction|reconstruction))\b"
    r"|照片|实拍|截图|截屏|显微图|实验(?:数据|结果|影像)|实测(?:数据|曲线|结果)|"
    r"真实(?:影像|数据|场景)|精确(?:还原|复现)|准确(?:还原|复现)", re.IGNORECASE)


def check_concept_text(text, key):
    need(nonempty(text) and not EVIDENCE_REQUEST.search(text),
         f"{key}: concept description is empty or requests source-only evidence")


def icon_treatment(medium='', inks=()):
    """Keep the approved pigments, never replay a competing material brief."""
    colors = list(dict.fromkeys(inks or re.findall(r'#[0-9a-fA-F]{6}\b', medium)))
    if not colors and re.search(r'\b(black ink|monochrome|gr[ae]yscale|black and white)\b|黑白|单色印刷', medium, re.I):
        colors = ['black', 'light gray', 'paper white']
    pigment = ('Use only these approved pigments: ' + ', '.join(colors) + '. '
               if colors else 'Use one or two soft low-saturation pastel fills. ')
    from .hybrid import style
    hexes=[c for c in colors if c.startswith('#')]
    if colors and not hexes:hexes=['#202428','#D3D6D8','#FFFFFF']
    if len(hexes)==1:hexes.append('#FFFFFF' if hexes[0].upper()!='#FFFFFF' else '#202428')
    return style(('Minimalist 2D flat vector icon, Filled Outline / Lineal Color style. '
            'Clean uniform black or dark outlines with rounded ends, simple geometric '
            'silhouettes, solid flat color fills, clear open gaps at print size. ' + pigment +
            'Give different concepts distinct silhouettes. Use negative space and one purposeful '
            'detail to show the action. Keep the identifying contour of a recurring subject. '
            'Avoid generic paper, gear and brain symbols unless the subject calls for them. '
            'Match outline weight, scale and palette across the set. Center each subject '
            'isolated on a pure white background. No gradients, no shadows, no text, '
            'no 3D, lighting, textures, emoji, mascots, arrows, logos or watermarks.'),hexes if len(hexes)>=2 else None)


def slot_kind(slot, key, *, plan=False):
    need(isinstance(slot, dict) and nonempty(slot.get("semantic_subject")),
         f"{key}: asset_slot requires a semantic_subject")
    kind = slot.get("asset_kind")
    need(nonempty(kind) and kind in CONCEPTS | SUPPLIED, f"{key}: unknown or missing asset_kind")
    need(slot.get("allow_generation") is (kind in CONCEPTS),
         f"{key}: explicit boolean allow_generation must agree with asset_kind")
    allowed = IDENTITY | (PLAN_FIELDS if plan else SLOT_FIELDS)
    need(set(slot) <= allowed, f"{key}: unsupported slot fields {sorted(set(slot) - allowed)}")
    if kind in CONCEPTS:
        need(not {"source_anchor", "source_sha256"} & slot.keys(),
             f"{key}: generation cannot be bound to scientific evidence")
        for field in ("semantic_subject", "style", "purpose"):
            if field in slot:
                check_concept_text(slot[field], key)
    else:
        need(nonempty(slot.get("source_anchor")) and nonempty(slot.get("source_sha256"))
             and not SLOT_FIELDS & slot.keys(), f"{key}: source-only slot needs original evidence, no generation options")
    return kind


def _source(row, key, node_ids, mechanism, folder):
    anchor = row.get("source_anchor")
    matches = [a for a in mechanism["source_anchors"] if a["id"] == anchor]
    need(nonempty(anchor) and len(matches) == 1 and nonempty(matches[0].get("locator")),
         f"{key}: unknown or unlocated source_anchor")
    need(any(n["id"] in node_ids and anchor in n["source_anchors"] for n in mechanism["nodes"]),
         f"{key}: source_anchor is unrelated to the represented mechanism")
    index = matches[0].get("source_index")
    need(type(index) is int and 0 <= index < len(mechanism["sources"]), f"{key}: invalid source_index")
    ref = mechanism["sources"][index]
    need(not GENERATION_FIELDS & ref.keys() and ref.get("sha256") == row.get("source_sha256"),
         f"{key}: expected the original mechanism source_sha256")
    return checked_ref(ref, folder)


def _slots(blueprint):
    rows = blueprint["art_direction"].get("asset_slots", [])
    need(isinstance(rows, list) and all(isinstance(r, dict) and nonempty(r.get("id")) for r in rows),
         "Invalid asset_slots")
    result = {r["id"]: r for r in rows}
    need(len(result) == len(rows), "Duplicate asset slot")
    return result


def validate_asset_plan(blueprint, mechanism, blueprint_path):
    """Check every blueprint slot before any prompt or rendering is considered."""
    if "explanation" not in blueprint:
        return {"status": "legacy"}
    need(isinstance(blueprint["explanation"], dict), "Invalid explanation")
    mp = checked_ref(blueprint.get("mechanism"), Path(blueprint_path).parent)
    need(read(mp) == mechanism, "Asset plan refers to another mechanism")
    bindings = {r["id"]: r["scene_ids"] for r in blueprint["node_bindings"]}
    concepts, supplied = [], []
    for key, slot in _slots(blueprint).items():
        kind = slot_kind(slot, key, plan=True)
        need(nonempty(slot.get("purpose")), f"{key}: missing asset purpose")
        owners = [n for n in slot.get("mechanism_node_ids", []) if key in bindings.get(n, [])]
        need(owners, f"{key}: asset slot must represent a bound mechanism")
        if kind in CONCEPTS:
            concepts.append(key)
        else:
            source = _source(slot, key, owners, mechanism, mp.parent)
            need(source.suffix.lower() in {".png", ".svg"}, f"{key}: canvas needs original PNG or static SVG")
            supplied.append(key)
    return {"status": "pass", "generation_slots": concepts, "evidence_slots": supplied}


def _plot(obj, blueprint, mechanism, folder):
    key, row = obj["id"], obj.get("plot_provenance")
    need(isinstance(row, dict) and row.get("kind") in ("schematic", "quantitative"),
         f"{key}: mini_plot needs explicit plot_provenance")
    if row["kind"] == "schematic":
        need(set(row) == {"kind", "reason"} and nonempty(row["reason"]),
             f"{key}: schematic needs a reason distinguishing it from measurements")
    else:
        need(set(row) == {"kind", "source_anchor", "source_sha256", "transform"} and nonempty(row["transform"]),
             f"{key}: quantitative plot needs source_anchor, source_sha256 and transform")
        owners = [n["id"] for n in blueprint["node_bindings"] if key in n["scene_ids"]]
        _source(row, key, owners, mechanism, folder)
        need(any(obj.get(k) for k in PLOT_MARKS),
             f"{key}: quantitative plot lacks native data marks")
    return row["kind"]


def scene_slots(scene):
    """Walk the renderer's nested groups and boxes, excluding mini_plot data groups."""
    slots = {}
    for key, obj in nodes(scene).items():
        if "asset_slot" not in obj:
            need(obj["type"] != "image", f"{key}: image without an asset_slot")
            need(not {"asset_kind", "allow_generation"} & obj.keys(),
                 f"{key}: declare artwork permission only inside asset_slot")
            continue
        need(obj["type"] in {"image", "icon", "box"}, f"{key}: native scientific marks cannot be generation slots")
        slot_kind(obj["asset_slot"], key)
        if obj["type"] == "image":
            need(not (PLOT_MARKS | {"objects", "plot_type"}) & obj.keys(),
                 f"{key}: image cannot stand in for native plots or nested objects")
        need(not (IDENTITY | GENERATION_FIELDS | {"plot_provenance"}) & obj.keys(),
             f"{key}: conflicting artwork identity outside asset_slot")
        slots[key] = obj
    return slots


def audit_assets(scene, scene_path, blueprint, mechanism):
    """Recheck current source bytes, slot roles and native plot declarations."""
    if "explanation" not in blueprint:
        return {"status": "legacy"}
    folder = Path(scene_path).parent
    contract = scene.get("scientific_contract", {})
    bp = checked_ref(contract.get("blueprint"), folder)
    need(read(bp) == blueprint, "Scene and asset plan differ")
    mp = checked_ref(contract.get("mechanism"), folder)
    checked_ref(blueprint.get("mechanism"), bp.parent, mp)
    report = validate_asset_plan(blueprint, mechanism, bp)
    planned, actual = _slots(blueprint), scene_slots(scene)
    need(set(planned) == set(actual), "Scene asset slots differ from the blueprint")
    sources = {ref["sha256"] for ref in mechanism["sources"]}
    for key, obj in actual.items():
        slot = obj["asset_slot"]
        need(all(slot.get(k) == planned[key].get(k) for k in IDENTITY)
             and obj.get("parent") == planned[key].get("parent"), f"{key}: slot identity differs from blueprint")
        if obj["type"] != "image":
            need(not {"path", "src"} & obj.keys(), f"{key}: placeholder cannot mount a file")
            continue
        path = obj.get("path", obj.get("src"))
        need(nonempty(path) and not {"path", "src"} <= obj.keys() and obj.get("fit", "contain") == "contain",
             f"{key}: image needs one local path and undistorted contain fit")
        image = (folder / path).resolve(strict=True)
        digest = sha(image)
        if slot["asset_kind"] in CONCEPTS:
            need(image.suffix.lower() == ".png" and digest not in sources,
                 f"{key}: conceptual PNG cannot reuse mechanism evidence")
        else:
            need(image.suffix.lower() in {".png", ".svg"} and digest == slot["source_sha256"],
                 f"{key}: source image bytes differ from the original")
    plots = {"schematic": [], "quantitative": []}
    for key, obj in nodes(scene).items():
        if obj["type"] == "mini_plot":
            need(not (GENERATION_FIELDS | IDENTITY | {"src", "path"}) & obj.keys(),
                 f"{key}: plots must use native marks, no generation or embedded files")
            plots[_plot(obj, blueprint, mechanism, mp.parent)].append(key)
        else:
            need("plot_provenance" not in obj, f"{key}: plot_provenance requires a native mini_plot")
    return {**report, "schematic_plots": plots["schematic"], "quantitative_plots": plots["quantitative"]}


def bound_assets(scene, scene_path, *, listing=False):
    """Resolve a current blueprint for list-slots or review. Legacy is read-only."""
    contract = scene.get("scientific_contract")
    if contract is None or (not listing and "blueprint" not in contract):
        return None
    folder = Path(scene_path).parent
    blueprint = read(checked_ref(contract.get("blueprint"), folder))
    if "explanation" not in blueprint:
        need(not listing, "Legacy blueprints do not authorize new image generation")
        return None
    need(contract.get("version") == 2, "Current asset slots need the scientific contract")
    mechanism = read(checked_ref(contract.get("mechanism"), folder))
    return {**audit_assets(scene, scene_path, blueprint, mechanism),
            "source_hashes": [r["sha256"] for r in mechanism["sources"]],
            "style_id": blueprint["art_direction"]["style_id"]}
