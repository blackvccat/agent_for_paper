"""Hash-bound figure review contracts. Standard library only; humans judge meaning and aesthetics."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import zlib

CHECKS = {"connector_semantics", "visual_inventory", "beautification_comparison", "icon_enrichment"}
HELPERS = {"text", "math", "divider", "badge", "panel_label"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def nodes(scene):
    """Flatten the same nested groups and boxes that Scene.register renders."""
    result = {}
    def collect(container, parent=None):
        for key in ("groups", "objects"):
            for raw in container.get(key, []):
                row = {**raw, "type": "group_panel"} if key == "groups" else raw
                oid = row["id"]
                need(oid not in result, "Duplicate scene object ID")
                if parent is not None:
                    need(row.get("parent", parent) == parent, f"Conflicting parent on {oid}")
                    row = {**row, "parent": parent}
                result[oid] = row
                if row["type"] in {"box", "group_panel"}:
                    collect(row, oid)
    collect(scene)
    return result


def inventory_nodes(scene):
    # Native labels stay vectors, but text/math serving as actual semantic nodes still need inventory.
    endpoints = set()
    for c in scene.get("connectors", []):
        endpoints.update(c.get(end, {}).get("id") for end in ("from", "to"))
        endpoints.update(c.get("semantics", {}).get(key) for key in ("source_object", "target_object"))
    return {k: v for k, v in nodes(scene).items() if v["type"] not in HELPERS or k in endpoints or v.get("asset_slot")}


def reference(path):
    path = Path(path).resolve(strict=True)
    return {"path": str(path), "sha256": sha(path)}


def checked_ref(value, base, expected=None):
    need(isinstance(value, dict) and nonempty(value.get("path")), "Missing artifact reference")
    path = (Path(base) / value["path"]).resolve(strict=True)
    need(path.is_file() and path.stat().st_size > 0 and sha(path) == value.get("sha256"),
         f"Stale or empty review evidence: {path}")
    need(expected is None or path == Path(expected).resolve(), f"Review targets another artifact: {path}")
    return path


def decode_png(path, *, size_only=False, accelerate=True):
    """Decode 8-bit RGB/RGBA PNG evidence, checking chunks, CRC, filters and complete image data."""
    data = Path(path).read_bytes()
    need(data[:8] == b"\x89PNG\r\n\x1a\n", "Expected complete PNG evidence")
    pos, header, payload, ended = 8, None, [], False
    while pos + 12 <= len(data):
        size = struct.unpack(">I", data[pos:pos+4])[0]
        kind = data[pos+4:pos+8]
        end = pos + 12 + size
        need(end <= len(data), "Truncated PNG evidence")
        body = data[pos+8:pos+8+size]
        need((zlib.crc32(kind + body) & 0xffffffff) == struct.unpack(">I", data[end-4:end])[0], "PNG CRC mismatch")
        if header is None:
            need(kind == b"IHDR" and size == 13, "Missing PNG IHDR")
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IHDR":
            need(False, "Duplicate PNG IHDR")
        if kind == b"IDAT":
            payload.append(body)
        if kind == b"IEND":
            need(size == 0 and end == len(data), "Invalid PNG end")
            ended = True
            break
        pos = end
    need(header and payload and ended, "Incomplete PNG evidence")
    w, h, bits, color, compression, filtering, interlace = header
    need(0 < w*h <= 100_000_000 and bits == 8 and color in {2, 6} and (compression, filtering, interlace) == (0, 0, 0),
         "Use non-interlaced 8-bit RGB/RGBA PNG review evidence")
    bpp = 3 if color == 2 else 4
    stride = w*bpp
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(b"".join(payload), (stride+1)*h + 1)
    except zlib.error as error:
        raise ValueError("Invalid PNG compressed image data") from error
    need(decoder.eof and not decoder.unused_data and len(raw) == (stride+1)*h, "Invalid PNG image data")
    # Every filter byte, CRC and stream length is checked even when only size
    # is requested. No per-pixel Paeth loop is needed for an inspection sheet.
    need(all(mode < 5 for mode in raw[::stride+1]), "Invalid PNG filter")
    if size_only:
        return w, h
    if accelerate:
        try:
            from PIL import Image
        except ImportError:
            pass  # The guard also runs with just the standard library.
        else:
            import io
            with Image.open(io.BytesIO(data)) as im:
                need(im.format == "PNG" and im.size == (w,h) and im.mode in {"RGB","RGBA"},
                     "Inconsistent PNG dimensions or color mode")
                pixels = im.convert("RGB").tobytes()
            width = w * 3
            return w, h, [pixels[i:i+width] for i in range(0, len(pixels), width)]
    previous, rows = bytearray(stride), []
    for y in range(h):
        off = y*(stride+1)
        mode, row = raw[off], bytearray(raw[off+1:off+1+stride])
        need(mode in {0, 1, 2, 3, 4}, "Invalid PNG filter")
        if mode == 2:
            row = bytearray((a+b) & 255 for a, b in zip(row, previous))
        elif mode:
            for x in range(stride):
                left = row[x-bpp] if x >= bpp else 0
                above, upper_left = previous[x], previous[x-bpp] if x >= bpp else 0
                if mode == 1:
                    prediction = left
                elif mode == 3:
                    prediction = (left+above)//2
                else:
                    p = left + above - upper_left
                    distances = (abs(p-left), abs(p-above), abs(p-upper_left))
                    prediction = (left, above, upper_left)[distances.index(min(distances))]
                row[x] = (row[x]+prediction) & 255
        previous = row
        rows.append(bytes(row) if bpp == 3 else b"".join(row[x:x+3] for x in range(0, stride, bpp)))
    return w, h, rows


def png_size(path):
    return decode_png(path, size_only=True)


def semantic_contract(scene):
    """Structural coverage only; never substitutes for independent arrow-by-arrow blind reading."""
    objects = nodes(scene)
    connectors = scene.get("connectors", [])
    need(len({c["id"] for c in connectors}) == len(connectors), "Duplicate connector ID")
    for c in connectors:
        name = c["id"]
        sem = c.get("semantics", {})
        for field in ("source_object", "target_object", "action", "signal", "phase", "source_locator"):
            need(nonempty(sem.get(field)), f"{name}: missing arrow semantics {field}")
        need(sem["phase"] in {"training", "inference", "both", "schematic"}, f"{name}: invalid phase")
        for end, key in (("from", "source_object"), ("to", "target_object")):
            logical, actual = sem[key], c[end]["id"]
            need(logical in objects and actual in objects, f"{name}: nonexistent semantic endpoint")
            # Every group-boundary arrow needs a visible relation label, even for genuine whole-group flows.
            if actual != logical or objects[actual]["type"] == "group_panel":
                need(nonempty(sem.get(end + "_container_reason")), f"{name}: container endpoint lacks justification")
                label = objects.get(sem.get("label_id"), {})
                need(label.get("type") in {"text", "math"} and nonempty(label.get("text", label.get("latex"))),
                     f"{name}: container endpoint needs a visible relation label")
                parent, seen = logical, set()
                while parent != actual and parent in objects and parent not in seen:
                    seen.add(parent)
                    parent = objects[parent].get("parent")
                need(parent == actual, f"{name}: semantic endpoint is outside its attached container")
        if c.get("bidirectional"):
            need(nonempty(sem.get("reverse_action")), f"{name}: missing reverse arrow meaning")
    return {"status": "pass", "connector_count": len(connectors), "claim_boundary": "Declared endpoints and evidence coverage; independent visual interpretation is still required."}


def _review(path, scene, figure, reviewer):
    path = Path(path).resolve(strict=True)
    r = read(path)
    need(r.get("schema_version") == 1 and r.get("status") == "pass", "Figure review is not a v1 PASS report")
    need(r.get("reviewer") == reviewer, "Figure review reviewer mismatch")
    checked_ref(r.get("final_scene"), path.parent, scene)
    checked_ref(r.get("final_figure"), path.parent, figure)
    return r, path.parent


def validate_semantic_review(scene_path, figure_path, report_path, reviewer):
    r, _ = _review(report_path, scene_path, figure_path, reviewer)
    scene = read(scene_path)
    semantic_contract(scene)
    rows = r.get("arrows", [])
    by_id = {v.get("id"): v for v in rows}
    expected = {v["id"]: v for v in scene.get("connectors", [])}
    need(len(by_id) == len(rows) and set(by_id) == set(expected), "Arrow blind read must cover every connector exactly once")
    need(nonempty(r.get("blind_read_summary")), "Missing image-only blind read")
    for key, c in expected.items():
        row, sem = by_id[key], c["semantics"]
        need(row.get("read_source") == sem["source_object"] and row.get("read_target") == sem["target_object"],
             f"{key}: blind-read endpoints disagree with the scene")
        for field in ("read_action", "read_signal", "visual_evidence", "source_verification"):
            need(nonempty(row.get(field)), f"{key}: missing semantic observation {field}")
        need(row.get("phase") == sem["phase"] and row.get("unambiguous") is True and row.get("matches_source") is True,
             f"{key}: ambiguous, incorrect-phase or unsupported arrow cannot pass")
        if c.get("bidirectional"):
            need(nonempty(row.get("read_reverse_action")), f"{key}: reverse direction was not blind-read")
    return {"status": "pass", "arrows_reviewed": len(rows)}


def requires_connector_readback(scene):
    return scene.get("scientific_contract", {}).get("version") == 2 or scene.get("connector_review_contract") == 1


def _connector_readback(scene, figure, report, base):
    """Bind complete human contact/ownership observations to this exact render."""
    final = read(scene)
    if not requires_connector_readback(final):
        return
    expected = {c["id"]: c for c in final.get("connectors", [])}
    manifest_path = checked_ref(report.get("connector_inspection_manifest"), base)
    manifest = read(manifest_path)
    need(manifest.get("status") == "pass" and manifest.get("scene_sha256") == sha(scene)
         and manifest.get("artifact_sha256", {}).get("figure.png") == sha(figure),
         "Stale or failing connector inspection manifest: current scene and figure required")
    if final.get("scientific_contract", {}).get("version") == 2:
        need(manifest.get("schema_version") == 2 and manifest.get("fast_mode") is False
             and manifest.get("dpi", 0) >= 300 and manifest.get("violations") == [],
             "Final scientific review requires complete non-fast geometry evidence")
        need(Path(figure).resolve() == (manifest_path.parent / "figure.png").resolve(),
             "Review preview and geometry manifest must be from the same render")
        if "asset_sha256" in manifest:
            from .workflow_quality import asset_hashes
            need(asset_hashes(scene, final) == manifest["asset_sha256"], "Reviewed input assets changed")
            if "color_profile" in final:
                color = checked_ref({"path": "color_profile.json",
                                     "sha256":manifest["artifact_sha256"].get("color_profile.json")},manifest_path.parent)
                need(read(color) == final["color_profile"], "Color report and reviewed scene differ")
            slides = manifest_path.parent / "figure.pptx"
            if slides.exists():
                need(sha(slides) == manifest["artifact_sha256"].get("figure.pptx")
                     == manifest.get("pptx",{}).get("sha256"), "Unbound or changed presentation")
        for name in ("figure.pdf", "figure.svg", "figure.png", "debug_overlay.png", "micro_crops.png", "svg_validation.json"):
            checked_ref({"path": name, "sha256": manifest.get("artifact_sha256", {}).get(name)}, manifest_path.parent)
        need(read(manifest_path.parent / "svg_validation.json").get("status") == "pass",
             "Final scientific review needs passing SVG validation")
        styles = manifest.get("connector_metrics", {}).get("rendered_signal_styles", {})
        need(set(styles) == set(expected) and all(v.get("status") == "pass" for v in styles.values()),
             "Final scientific geometry omits or fails rendered signal-style evidence")
    contacts = manifest.get("connector_metrics", {}).get("endpoint_contacts", [])
    pairs = [(c.get("connector_id"),c.get("endpoint")) for c in contacts]
    need(len(pairs) == len(set(pairs)) and set(pairs) == {(cid,end) for cid in expected for end in ("from","to")}
         and all(c.get("status") == "pass" for c in contacts),
         "Connector inspection manifest omits, duplicates or fails an endpoint")
    indices = [c.get("crop_index") for c in contacts]
    need(set(indices) == set(range(1,len(contacts)+1)), "Connector endpoint crop indices incomplete")
    need(all(c.get("object_id") == expected[c["connector_id"]][c["endpoint"]]["id"] for c in contacts),
         "Connector inspection manifest endpoint identities disagree with scene")
    rows = report.get("connector_readback", [])
    by_id = {r.get("id"):r for r in rows}
    need(len(rows) == len(by_id) and set(by_id) == set(expected), "Connector readback omits or duplicates a connector")
    inspected_pngs = set()
    for cid, connector in expected.items():
        row = by_id[cid]
        need(row.get("acceptable") is True, f"{cid}: unresolved connector observation")
        for field in ("source_contact","target_contact","signal_ownership","crossing_readback","frame_separation"):
            value = row.get(field)
            need(nonempty(value) and len(value.strip()) >= 12,
                 f"{cid}: specific physical observation required for {field}")
        need(connector["from"]["id"] in row["source_contact"] and connector["to"]["id"] in row["target_contact"],
             f"{cid}: contact observations must name the actual endpoint objects")
        png_path = checked_ref(row.get("local_png"),base)
        if png_path not in inspected_pngs:
            png_size(png_path)
            inspected_pngs.add(png_path)
        need(sha(png_path) == manifest.get("artifact_sha256",{}).get("micro_crops.png"),
             f"{cid}: local PNG must be the current endpoint inspection sheet")


def _check_concept_proof(policy, obj, generation, base, proof_path, proof):
    """New artwork must not consume the raw sources as input or reference."""
    if policy is None:
        return
    from .asset_policy import check_concept_text
    key = obj["id"]
    need(key in policy["generation_slots"], f"{key}: source evidence cannot use generation proof")
    need(generation["style_id"] == policy["style_id"] and proof.get("asset_kind") == obj["asset_slot"]["asset_kind"],
         f"{key}: preparation or generation differs from the planned concept")
    check_concept_text(generation["prompt"], key)
    raw = checked_ref({"path": proof.get("source"), "sha256": proof.get("source_sha256")}, proof_path.parent)
    need(sha(raw) not in policy["source_hashes"], f"{key}: source evidence cannot be matted as a concept")
    if generation["operation"] == "edit":
        ref = checked_ref(generation["reference_image"], base)
        need(sha(ref) not in policy["source_hashes"], f"{key}: editing original evidence is forbidden")
    else:
        need("reference_image" not in generation, f"{key}: undeclared reference image for generation")


def _retained_generations(report, base, old, new, items, scene_path, policy):
    """Reuse exact, unchanged image slots through their original generation proof."""
    retained = set()
    for row in report.get("retained_generations", []):
        key = row.get("id")
        need(key in old and key in new and key not in retained and old[key] == new[key]
             and new[key].get("type") == "image" and items[key]["action"] == "retain",
             "Retained generation must bind one unchanged image slot; new/redrawn images need new generation evidence")
        retained.add(key)
        source_path = checked_ref(row.get("source_review"), base)
        source = read(source_path)
        source_base = source_path.parent
        need(source.get("status") == "pass" and nonempty(source.get("reviewer")), "Retained generation source review is not accepted")
        source_scene = checked_ref(source.get("final_scene"), source_base)
        checked_ref(source.get("final_figure"), source_base)
        source_node = nodes(read(source_scene)).get(key, {})
        need(source_node.get("type") == "image" and source_node.get("bbox") == new[key]["bbox"]
             and source_node.get("asset_slot") == new[key].get("asset_slot")
             and source_node.get("fit", "contain") == new[key].get("fit", "contain"),
             "Retained generation source slot differs from the current slot")
        matches = [g for g in source.get("generations", []) if g.get("id") == key]
        need(len(matches) == 1, "Retained generation source lacks one original generation for this image")
        generation = matches[0]
        need(generation.get("provider") == "builtin_image_gen" and generation.get("operation") in {"generate", "edit"}
             and nonempty(generation.get("prompt")) and generation.get("style_id") == source.get("style_contract", {}).get("id"),
             "Retained generation requires original built-in provider, prompt and style identity")
        original_asset = checked_ref(generation.get("asset"), source_base,
                                     source_scene.parent / source_node.get("path", source_node.get("src", "")))
        current_asset = (Path(scene_path).parent / new[key].get("path", new[key].get("src", ""))).resolve(strict=True)
        need(current_asset.suffix.lower() == ".png" and sha(current_asset) == sha(original_asset),
             "Retained generation asset bytes differ from the original proof")
        if generation["operation"] == "edit":
            checked_ref(generation.get("reference_image"), source_base)
        proof_path = checked_ref(generation.get("preparation_report"), source_base)
        proof = read(proof_path)
        _check_concept_proof(policy, new[key], generation, source_base, proof_path, proof)
        need(proof.get("status") == "pass" and proof.get("sha256") == sha(current_asset)
             and proof.get("effective_dpi", 0) >= 300 and proof.get("bbox_pt") == new[key]["bbox"],
             "Retained generation preparation proof is stale, changed-slot or below 300 DPI")
        pw,ph = png_size(current_asset)
        x0,y0,x1,y1 = new[key]["bbox"]
        need(x1 > x0 and y1 > y0 and new[key].get("fit", "contain") in {"contain", "stretch"}, "Invalid retained asset fit")
        actual_dpi = (max if new[key].get("fit", "contain") == "contain" else min)(pw/(x1-x0),ph/(y1-y0))*72
        need(actual_dpi >= 300, "Actual retained asset DPI is below 300")
    return retained


def validate_visual_review(scene_path, figure_path, report_path, reviewer):
    r, base = _review(report_path, scene_path, figure_path, reviewer)
    final = read(scene_path)
    _connector_readback(scene_path, figure_path, r, base)
    from .asset_policy import bound_assets
    policy = bound_assets(final, scene_path)
    if policy:
        from .workflow_quality import asset_hashes
        rendered = read(checked_ref(r.get("connector_inspection_manifest"), base))
        need(rendered.get("asset_sha256") == asset_hashes(scene_path, final), "Missing or changed visual asset hashes")
    baseline_path = checked_ref(r.get("baseline_scene"), base)
    before = checked_ref(r.get("before_figure"), base)
    comparison = checked_ref(r.get("comparison"), base)
    need(baseline_path != Path(scene_path).resolve(), "Baseline must be an immutable separate scene snapshot")
    need(before != Path(figure_path).resolve() and not before.samefile(figure_path), "Before preview must be an immutable separate snapshot")
    baseline = read(baseline_path)
    need(baseline.get("canvas_pt") == final.get("canvas_pt"), "Before/after physical canvas sizes differ")
    w, h, after_pixels = decode_png(figure_path)
    bw, bh, before_pixels = decode_png(before)
    cw, ch, comparison_pixels = decode_png(comparison)
    need((bw, bh) == (w, h) and (cw, ch) == (2*w + 24, h + 32),
         "Before/after comparison must use equal-size, unscaled views")
    need(all(comparison_pixels[y+32][:w*3] == before_pixels[y] and
             comparison_pixels[y+32][(w+24)*3:] == after_pixels[y] for y in range(h)),
         "Comparison pixels do not contain the actual before/after images")
    old, new = inventory_nodes(baseline), inventory_nodes(final)
    rows = r.get("inventory", [])
    items = {v.get("id"): v for v in rows}
    need(len(items) == len(rows) and set(items) == set(old) | set(new), "Visual inventory omits or duplicates figure elements")
    changed = []
    candidates = set()
    for key, row in items.items():
        action = row.get("action")
        need(action in {"retain", "redraw", "add", "remove"}, f"{key}: unresolved inventory decision")
        need(nonempty(row.get("reason")) and nonempty(row.get("semantic_purpose")), f"{key}: inventory decision needs a specific reason and purpose")
        valid = {"retain": key in old and key in new, "redraw": key in old and key in new,
                 "add": key not in old and key in new, "remove": key in old and key not in new}
        need(valid[action], f"{key}: inventory action disagrees with baseline/final objects")
        if action != "retain":
            changed.append(key)
        # Existing non-text visual elements cannot be changed while being labelled 'retain'.
        if action == "retain":
            need(old[key] == new[key], f"{key}: changed visual element falsely marked retained")
            if policy and new[key]["type"] == "image":
                path = new[key].get("path", new[key].get("src"))
                need(sha(baseline_path.parent / path) == sha(Path(scene_path).parent / path),
                     f"{key}: retained image differs from the baseline bytes")
        for candidate in row.get("candidate_additions", []):
            cid = candidate.get("id")
            need(nonempty(cid) and cid not in candidates and nonempty(candidate.get("reason")), "New-element candidate needs a unique ID and a resolution reason")
            candidates.add(cid)
            need(candidate.get("decision") in {"implement", "decline"}, f"{cid}: unresolved new-element candidate")
            if candidate["decision"] == "implement":
                need(cid in items and items[cid]["action"] in {"add", "redraw"}, f"{cid}: planned candidate was not implemented")
    style = r.get("style_contract", {})
    generations = r.get("generations", [])
    if policy:
        expected = set(policy["generation_slots"])
        need(all(new[key]["type"] == "image" for key in expected | set(policy["evidence_slots"])),
             "Final artwork still contains a placeholder")
        proofs = [*generations, *r.get("retained_generations", [])]
        need(len(proofs) == len(expected) and {g.get("id") for g in proofs} == expected,
             "Generation evidence must cover each concept exactly once and exclude source images")
    if not policy or generations:
        need(nonempty(style.get("id")) and isinstance(style.get("palette"), list) and style["palette"],
             "Missing shared image-generation style contract")
        for field in ("linework", "corners", "rendering"):
            need(nonempty(style.get(field)), f"Missing unified icon style: {field}")
    generated = set()
    for g in generations:
        key = g.get("id")
        need(key in new and key in changed and key not in generated, "Generated asset must bind to one resolved changed element")
        generated.add(key)
        need(g.get("provider") == "builtin_image_gen" and g.get("operation") in {"generate", "edit"}, "Use built-in image generation for semantic asset enrichment")
        need(g.get("style_id") == style["id"] and nonempty(g.get("prompt")), "Generated asset lacks shared style or exact prompt")
        need(new[key].get("type") == "image", "Generated semantic artwork must occupy a declared image slot")
        asset = checked_ref(g.get("asset"), base, Path(scene_path).parent / new[key].get("path", new[key].get("src", "")))
        need(asset.suffix.lower() == ".png", "Expected cleaned PNG slot asset")
        if g["operation"] == "edit":
            checked_ref(g.get("reference_image"), base)
        proof_path = checked_ref(g.get("preparation_report"), base)
        proof = read(proof_path)
        _check_concept_proof(policy, new[key], g, base, proof_path, proof)
        need(proof.get("status") == "pass" and proof.get("sha256") == sha(asset) and proof.get("effective_dpi", 0) >= 300,
             "Generated asset preparation evidence is stale or below 300 DPI")
        bbox = new[key]["bbox"]
        need(proof.get("bbox_pt") == bbox, "Asset preparation bbox differs from the final slot")
        pw, ph = png_size(asset)
        sw, sh = bbox[2]-bbox[0], bbox[3]-bbox[1]
        need(sw > 0 and sh > 0 and new[key].get("fit", "contain") in {"contain", "stretch"}, "Invalid final asset fit")
        actual_dpi = (max if new[key].get("fit", "contain") == "contain" else min)(pw/sw, ph/sh)*72
        need(actual_dpi >= 300, "Actual final asset DPI is below 300")
    retained = _retained_generations(r, base, old, new, items, scene_path, policy)
    if not policy:  # Preserve validation of pre-3.10 reports.
        exemption = {}
        if not generations and retained:
            need({key for key in new if new[key].get("type") == "image"} <= retained,
                 "Every unchanged image needs retained generation proof when no new generation is performed")
        if not generations and not retained:
            exemption = r.get("exemption", {})
            need(exemption.get("kind") in {"pure_quantitative_or_math", "imagegen_unavailable"} and nonempty(exemption.get("reason")),
                 "Image generation cannot be silently skipped")
            if exemption["kind"] == "imagegen_unavailable":
                checked_ref(exemption.get("failure_evidence"), base)
        expected_images = {key for key in changed if key in new and new[key].get("type") == "image"}
        expected_icons = {key for key in changed if key in new and new[key].get("type") == "icon"}
        need(expected_images <= generated and (expected_icons <= generated or exemption.get("kind") == "imagegen_unavailable"),
             "A new/redrawn icon lacks image-generation evidence")
    comparisons = r.get("comparisons", [])
    compared = {v.get("id"): v for v in comparisons}
    need(len(compared) == len(comparisons) and set(compared) == {"overview", *changed}, "Comparison must cover the whole figure and each changed element")
    for key, row in compared.items():
        need(row.get("result") in {"improved", "preserved"}, f"{key}: worsening/unresolved beautification cannot pass")
        for field in ("before_observation", "after_observation", "benefit"):
            need(nonempty(row.get(field)), f"{key}: missing before/after benefit evidence")
    if changed:
        need(sha(before) != sha(figure_path) and compared["overview"]["result"] == "improved", "Beautification requires observed overall improvement")
    panels = {v["id"] for v in baseline.get("groups", []) + final.get("groups", [])} or {"overview"}
    assessed = r.get("panel_assessments", [])
    need(len(assessed) == len(panels) and {v.get("id") for v in assessed} == panels, "Every panel needs a whole-figure impact review")
    for row in assessed:
        need(row.get("no_regression") is True and nonempty(row.get("observation")), "Panel readability/style regression is unresolved")
    if len(changed) <= 1 and generations:
        need(nonempty(r.get("limited_change_justification")), "One small asset is insufficient without a full-inventory sufficiency justification")
    need({"before", "after", "comparison", "print_size"} <= set(r.get("inspected", [])), "Missing before/after and print-size visual inspection")
    return {"status": "pass", "inventory_items": len(items), "changed_items": len(changed), "generated_assets": len(generations), "retained_assets": len(retained),
            **({"source_assets": len(policy["evidence_slots"])} if policy else {}),
            "claim_boundary": "Coverage, identities and observations checked; independent reviewer judges visual improvement."}


def validate_bundle(scene, figure, reviewer, checks, semantic_review=None, visual_review=None):
    from .mechanism_contracts import (ART_CHECKS, SCIENCE_CHECKS, validate_art_review,
                                      validate_final_completeness)
    checks = set(checks)
    results = {}
    if "connector_semantics" in checks:
        need(semantic_review is not None, "Missing per-arrow semantic review")
        results["connector_semantics"] = validate_semantic_review(scene, figure, semantic_review, reviewer)
    if set(checks) & (CHECKS - {"connector_semantics"}):
        need(visual_review is not None, "Missing comprehensive visual review and before/after comparison")
        results["beautification"] = validate_visual_review(scene, figure, visual_review, reviewer)
    if read(scene).get("scientific_contract", {}).get("version") == 2:
        if "connector_semantics" in checks:
            checks.update(SCIENCE_CHECKS)
        if set(checks) & (CHECKS - {"connector_semantics"}):
            checks.update(ART_CHECKS)
    if checks & SCIENCE_CHECKS:
        need(semantic_review is not None, "Missing source-first completeness review")
        _review(semantic_review, scene, figure, reviewer)
        results["source_completeness"] = validate_final_completeness(scene, semantic_review, reviewer)
    if checks & ART_CHECKS:
        need(visual_review is not None, "Missing whole-figure art review")
        visual, base = _review(visual_review, scene, figure, reviewer)
        if "beautification" not in results:
            _connector_readback(scene, figure, visual, base)
        results["art_direction"] = validate_art_review(scene, visual_review)
    if read(scene).get("scientific_contract", {}).get("version") == 2:
        from .method_quality import score_gaps
        for path in (semantic_review, visual_review):
            if path:
                gaps = score_gaps(read(path).get("scores"))
                need(not gaps, "Method quality: "+" | ".join(gaps))
    return {"status": "pass", "checks": results}
