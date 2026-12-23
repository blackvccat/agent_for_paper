"""Deterministic v3.5.0 workflow helpers: typography preflight, review scaffolding, and deliverable packaging."""
from __future__ import annotations

import hashlib
import json
import os
import unicodedata
from pathlib import Path, PureWindowsPath

from .review_contracts import inventory_nodes, need, nodes, read, requires_connector_readback, sha


def _rel(target: Path, base: Path) -> str:
    return Path(os.path.relpath(Path(target).resolve(), Path(base).resolve())).as_posix()


def _ref(target: Path, base: Path) -> dict:
    resolved = Path(target).resolve(strict=True)
    return {"path": _rel(resolved, base), "sha256": sha(resolved)}


def measure_scene_typography(scene_path):
    """Use the renderer's exact object tree, constraints, font metrics and wrapping."""
    from .canvas_engine import Scene, finite, inset, dimensions

    source = Path(scene_path).resolve(strict=True)
    canvas = Scene(read(source), source.parent)
    min_text, min_math = canvas.minima["text"], canvas.minima["math"]
    issues, measured, labels = [], [], []
    all_nodes = canvas.entries
    typesetter = canvas.typesetter
    for oid, obj in all_nodes.items():
        kind = obj.get("type")
        box = obj.get("bbox")
        bw, bh = float(box[2]) - float(box[0]), float(box[3]) - float(box[1])
        parent_id = obj.get("parent")
        if parent_id and parent_id in all_nodes:
            pb = all_nodes[parent_id]["bbox"]
            if box[0] < pb[0] - 1e-6 or box[1] < pb[1] - 1e-6 or box[2] > pb[2] + 1e-6 or box[3] > pb[3] + 1e-6:
                issues.append({
                    "id": oid,
                    "code": "child_outside_parent",
                    "detail": f"bbox {box} exceeds parent {parent_id} {pb}",
                })
        if kind == "math":
            inside = inset(box, finite(obj.get("padding", 0), "math padding"))
            bw, bh = dimensions(inside)
            if typesetter and typesetter.style["engine"] == "lualatex":
                from .scientific_typesetting import layout
                _, _, _, width, height, min_glyph = layout(typesetter.records[oid], inside, obj.get("align", "center"))
                sz = float(obj.get("font_size", 9.2))
            else:
                parsed, sz = canvas.mathtext_layout(obj)
                width, height = parsed.width, parsed.height
                min_glyph = min((float(g[1]) for g in parsed.glyphs), default=sz)
            rec = {"id": oid, "type": "math", "font_size": sz, "rendered_w": round(width, 2),
                   "rendered_h": round(height, 2), "box_w": round(bw, 2), "box_h": round(bh, 2),
                   "min_glyph_pt": round(min_glyph, 2)}
            measured.append(rec)
            if min_glyph + 0.015 < min_math:
                issues.append({
                    "id": oid,
                    "code": "math_glyph_below_minimum",
                    "detail": f"Math min glyph {min_glyph:.2f} pt < {min_math:g} pt (check nested subscripts or raise font_size)",
                })
            if width > bw + 0.5 or height > bh + 0.5:
                issues.append({
                    "id": oid,
                    "code": "math_overflow_predicted",
                    "detail": f"Formula ({width:.1f}x{height:.1f} pt) exceeds bbox ({bw:.1f}x{bh:.1f} pt)",
                })
        elif kind == "text":
            rect, sz, _, _, lines, width_of, spacing, _, _, _ = canvas.text_layout(obj)
            bw, bh = dimensions(rect)
            width = max(width_of(line) for line in lines)
            height = sz + (len(lines) - 1) * spacing
            labels.append(dict(id=oid, font_size=sz, lines=len(lines), rendered_w=round(width, 2),
                               line_block_h=round(height, 2), box_w=round(bw, 2), box_h=round(bh, 2)))
            if width > bw + .05 or height > bh + .5:
                issues.append({"id": oid, "code": "text_overflow_predicted",
                               "detail": f"{len(lines)} lines need {width:.2f}x{height:.2f} pt in {bw:.2f}x{bh:.2f} pt"})
            if sz + 0.015 < min_text:
                issues.append({
                    "id": oid,
                    "code": "text_below_minimum",
                    "detail": f"font_size {sz:.2f} pt < {min_text:g} pt",
                })
        elif kind == "mini_plot" and obj.get("plot_type") == "group_bars":
            if bh < 26.0:
                issues.append({
                    "id": oid,
                    "code": "group_bars_too_short",
                    "detail": f"group_bars height {bh:.1f} pt < 26.0 pt minimum",
                })

    return {
        "status": "pass" if not issues else "fail",
        "scene": str(source),
        "measured_math": len(measured), "measured_text": len(labels), "labels": labels,
        **({"typography":typesetter.info} if typesetter else {}),
        "issues": issues,
        "details": measured,
    }


def init_review_scaffold(plan_path, step_id, role, out_path, kind="self-check", figure_id=None):
    """Generate a hash-bound, relative-path-verified review/self-check skeleton with pending judgments.

    Eliminates manual SHA-256 computation, relative-path typos, and missing IDs while keeping every
    substantive scientific/visual judgment strictly pending until filled by the author or reviewer.
    """
    plan_file = Path(plan_path).resolve(strict=True)
    plan_dir = plan_file.parent
    plan = read(plan_file)
    matches = [s for s in plan.get("steps", []) if s.get("id") == step_id]
    need(len(matches) == 1, f"Unknown or duplicate step_id: {step_id}")
    step = matches[0]
    need(not Path(out_path).is_symlink() and not Path(out_path).exists(),
         "Review output already exists. Use a new path to preserve completed observations.")
    out_file = Path(out_path).resolve()
    out_dir = out_file.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    if kind in {"self-check", "review"}:
        artifact_hashes = {}
        for rel_out in step.get("outputs", []):
            p = (plan_dir / rel_out).resolve()
            artifact_hashes[rel_out] = sha(p) if p.is_file() else "<MISSING_OUTPUT>"
        if kind == "review" and step.get("reviewer_checks", {}).get(role):
            check_ids = list(step["reviewer_checks"][role])
        else:
            check_ids = list(step.get("required_checks", []))
        payload = {
            "task_id": plan["task_id"],
            "step_id": step_id,
            "attempt": step.get("attempt", 1),
            "status": "pending",
            "artifact_hashes": artifact_hashes,
            "reviewer": role,
            "checks": [
                {
                    "id": cid,
                    "status": "pending",
                    "evidence": [
                        {
                            "path": "<REPLACE_WITH_PLAN_RELATIVE_EVIDENCE_PATH>",
                            "sha256": "<REPLACE_WITH_SHA256>",
                            "summary": "<REPLACE_WITH_ACTUAL_OBSERVATION>",
                        }
                    ],
                }
                for cid in check_ids
            ],
        }
        if step.get("mechanism_reviews"):
            payload["mechanism_reviews"] = [
                {"mechanism": row["mechanism"], "review": "<REPLACE_WITH_MECHANISM_REVIEW_PATH>"}
                for row in step["mechanism_reviews"]
            ]
        if step.get("figure_reviews"):
            payload["figure_reviews"] = [
                {
                    "scene": row["scene"],
                    "figure": row["figure"],
                    **({"semantic_review": "<REPLACE_WITH_SEMANTIC_REVIEW_PATH>"}
                       if kind == "self-check" or "connector_semantics" in check_ids else {}),
                    **({"visual_review": "<REPLACE_WITH_VISUAL_REVIEW_PATH>"}
                       if kind == "self-check" or "visual_inventory" in check_ids else {}),
                }
                for row in step["figure_reviews"]
            ]
    elif kind in {"semantic", "visual"}:
        contracts = step.get("figure_reviews", [])
        need(contracts, f"Step {step_id} has no figure_reviews contracts")
        if figure_id:
            selected = [c for c in contracts if c.get("figure_id") == figure_id]
            need(len(selected) == 1, f"Figure contract not found: {figure_id}")
            contract = selected[0]
        else:
            need(len(contracts) == 1, "Pass --figure-id when step has multiple figures")
            contract = contracts[0]
        scene_path = (plan_dir / contract["scene"]).resolve(strict=True)
        fig_path = (plan_dir / contract["figure"]).resolve(strict=True)
        scene = read(scene_path)
        if kind == "semantic":
            payload = {
                "schema_version": 1,
                "status": "pending",
                "reviewer": role,
                "final_scene": _ref(scene_path, out_dir),
                "final_figure": _ref(fig_path, out_dir),
                "blind_read_summary": "",
                "arrows": [
                    {
                        "id": c["id"],
                        "read_source": "",
                        "read_target": "",
                        "read_action": "",
                        "read_signal": "",
                        "phase": "",
                        "visual_evidence": "",
                        "source_verification": "",
                        "unambiguous": False,
                        "matches_source": False,
                        **({"read_reverse_action": ""} if c.get("bidirectional") else {}),
                    }
                    for c in scene.get("connectors", [])
                ],
            }
            if contract.get("mechanism"):
                mech_path = (plan_dir / contract["mechanism"]).resolve(strict=True)
                mech = read(mech_path)
                payload.update({
                    "mechanism": _ref(mech_path, out_dir),
                    "source_inventory": {"path": "<REPLACE_WITH_INDEPENDENT_SOURCE_INVENTORY>", "sha256": "<SHA256>"},
                    "source_coverage": [],
                    "missing_logic": [],
                    "unsupported_logic": [],
                    "unresolved_questions": [],
                    "mechanism_coverage": [
                        {"id": n["id"], "visual_evidence": "", "source_verification": "", "complete": False}
                        for n in mech.get("nodes", [])
                    ],
                    "dependency_coverage": [
                        {"id": d["id"], "visual_evidence": "", "source_verification": "", "complete": False}
                        for d in mech.get("dependencies", [])
                    ],
                    "path_readback": [
                        {"id": p["id"], "visual_evidence": "", "source_verification": "", "complete": False}
                        for p in mech.get("required_paths", [])
                    ],
                })
        else:
            base_scene_path = (plan_dir / contract["baseline_scene"]).resolve(strict=True)
            before_path = (plan_dir / contract["before_figure"]).resolve(strict=True)
            base_scene = read(base_scene_path)
            comp_candidate = fig_path.parent / "before_after.png"
            old_map, new_map = inventory_nodes(base_scene), inventory_nodes(scene)
            all_ids = sorted(set(old_map) | set(new_map))
            inv_rows = []
            changed_ids = []
            for eid in all_ids:
                if eid in old_map and eid in new_map:
                    action = "retain" if old_map[eid] == new_map[eid] else "redraw"
                elif eid in new_map:
                    action = "add"
                else:
                    action = "remove"
                if action != "retain":
                    changed_ids.append(eid)
                inv_rows.append({
                    "id": eid,
                    "type": (new_map.get(eid) or old_map[eid])["type"],
                    "action": action,
                    "semantic_purpose": "",
                    "reason": "",
                })
            group_ids = sorted({g["id"] for g in base_scene.get("groups", [])} | {g["id"] for g in scene.get("groups", [])})
            payload = {
                "schema_version": 1,
                "status": "pending",
                "reviewer": role,
                "baseline_scene": _ref(base_scene_path, out_dir),
                "before_figure": _ref(before_path, out_dir),
                "final_scene": _ref(scene_path, out_dir),
                "final_figure": _ref(fig_path, out_dir),
                "comparison": _ref(comp_candidate, out_dir) if comp_candidate.is_file() else {"path": "<before_after.png>", "sha256": "<SHA256>"},
                "inventory": inv_rows,
                "style_contract": {
                    "id": "",
                    "palette": [],
                    "linework": "",
                    "corners": "",
                    "rendering": "",
                },
                "generations": [],
                "comparisons": [
                    {"id": cid, "before_observation": "", "after_observation": "", "benefit": "", "result": "pending"}
                    for cid in ["overview", *changed_ids]
                ],
                "panel_assessments": [
                    {"id": gid, "observation": "", "no_regression": False}
                    for gid in (group_ids or ["overview"])
                ],
                "limited_change_justification": "",
                "inspected": [],
            }
            if requires_connector_readback(scene):
                audit_candidate = fig_path.parent / "geometry_audit.json"
                crops_candidate = fig_path.parent / "micro_crops.png"
                payload["connector_inspection_manifest"] = (
                    _ref(audit_candidate, out_dir) if audit_candidate.is_file() else {"path": "<geometry_audit.json>", "sha256": "<SHA256>"}
                )
                payload["connector_readback"] = [
                    {
                        "id": c["id"],
                        "source_contact": f"{c['from']['id']}: ",
                        "target_contact": f"{c['to']['id']}: ",
                        "signal_ownership": "",
                        "crossing_readback": "",
                        "frame_separation": "",
                        "local_png": _ref(crops_candidate, out_dir) if crops_candidate.is_file() else {"path": "<micro_crops.png>", "sha256": "<SHA256>"},
                        "acceptable": False,
                    }
                    for c in scene.get("connectors", [])
                ]
            if contract.get("blueprint"):
                bp_path = (plan_dir / contract["blueprint"]).resolve(strict=True)
                bp = read(bp_path)
                mech_path = (bp_path.parent / bp["mechanism"]["path"]).resolve(strict=True)
                mech = read(mech_path)
                payload["style_contract"]["id"] = bp.get("art_direction", {}).get("style_id", "")
                payload["blueprint"] = _ref(bp_path, out_dir)
                payload["art_assessments"] = [
                    {"id": dim, "observation": "", "evidence": "", "acceptable": False}
                    for dim in ("hierarchy", "mechanism_visuals", "composition", "icon_integration", "print_readability")
                ]
                payload["visual_treatment_review"] = [
                    {"id": n["id"], "observation": "", "adequate": False}
                    for n in mech.get("nodes", [])
                ]
        if contract.get("mechanism"):
            from .method_quality import DIMENSIONS
            payload["scores"]={key:dict(score=None,finding="") for key in DIMENSIONS}
        if contract.get("blueprint") and "explanation" in read(plan_dir / contract["blueprint"]):
            from .method_design import REVIEW
            payload["explanation_review"] = {**{key: "" for key in REVIEW[kind]}, "acceptable": False}
    else:
        raise ValueError(f"Unsupported review scaffold kind: {kind!r}")

    with out_file.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return {"status": "pass", "kind": kind, "out": str(out_file), "sha256": sha(out_file)}


def _workflow_gate(plan_path):
    import importlib.util
    script = Path(__file__).resolve().parents[1] / "paper-figure-workflow/scripts/workflow_guard.py"
    spec = importlib.util.spec_from_file_location("package_workflow_guard", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Gate(plan_path)


def package_deliverables(plan_path, placements_out):
    """Verify current approvals before planning or writing any delivery bytes."""
    gate = _workflow_gate(Path(plan_path).resolve(strict=True))
    with gate.transaction():
        gate.validate()
        canvas = [s for s in gate.steps.values() if s.get("figure_reviews")]
        need(canvas, "Plan has no figure_reviews step to package")
        verified, approved_artifacts, science_records = set(), {}, {}
        def verify(step):
            if step["id"] in verified:
                return
            for dependency in step.get("depends_on", []):
                verify(gate.steps[dependency])
            checked = gate.verify_passed(step)
            approved_artifacts.update(checked.get("artifact_hashes", {}))
            if step.get("mechanism_reviews"):
                # Only the independently signed source inventory belongs in QA.
                from .review_contracts import checked_ref
                for report in checked.get("reviews", {}).values():
                    outer = read(checked_ref(report, gate.base))
                    for row in outer["mechanism_reviews"]:
                        proof = gate.path(row["review"]).resolve(strict=True)
                        inventory = checked_ref(read(proof)["source_inventory"], proof.parent)
                        science_records.setdefault(gate.key(row["mechanism"]), []).append((proof, inventory))
            verified.add(step["id"])
        for step in canvas:
            verify(step)
        return _package_approved(gate, canvas, placements_out, approved_artifacts, science_records)


def _story_dependencies(binding, blueprint, scene_root, approved_artifacts):
    """Resolve only the inputs and proof files consumed by method_reading.check_binding."""
    from .review_contracts import checked_ref

    def resolve(ref, base, *, original=False):
        raw = ref.get("path") if isinstance(ref, dict) else None
        need(isinstance(raw, str) and raw.strip() and not PureWindowsPath(raw).anchor
             and "\\" not in raw, "Method study needs portable relative paths")
        path = (base / raw).resolve()
        need(scene_root in path.parents and Path(raw) == Path(os.path.relpath(path, base)),
             f"Method study path escapes the scene or follows a link: {raw}")
        path = checked_ref(ref, base)
        # The source is pinned by the independently checked mechanism. The
        # generated artifacts must also belong to a passed upstream step.
        need(original or approved_artifacts.get(str(path)) == ref["sha256"],
             f"Missing signed method study artifact: {path}")
        return path

    need(isinstance(binding, dict), "Invalid method study binding")
    files = {key: resolve(binding.get(key), blueprint.parent, original=key == "source")
             for key in ("source", "reading", "story", "svg", "report")}
    report = read(files["report"])
    outputs = report.get("outputs")
    expected = {"figure.pdf", "figure.png", "grey.png"}
    if "lettering" in report:
        expected.update(("lettering.json", "editable.svg"))
    need(report.get("status") == "pass" and isinstance(outputs, dict) and set(outputs) == expected,
         "Incomplete or unexpected method proof outputs")
    need(all(report.get(key + "_sha256") == binding[key]["sha256"]
             for key in ("source", "reading", "story", "svg")), "Method proof inputs disagree with blueprint")
    proofs = [resolve({"path": name, "sha256": digest}, files["report"].parent)
              for name, digest in outputs.items()]
    return [*files.values(), *proofs]


def _package_approved(gate, canvas_steps, placements_out, approved_artifacts, science_records=None):
    from .mechanism_contracts import validate_scene_contract

    plan_file, plan_dir, plan = gate.plan_path, gate.base, gate.plan
    deliv_root = plan_dir / plan["scope"].get("deliverables_root", "../deliverables")
    need(not deliv_root.is_symlink(), "Deliverables root must not be a link")
    deliv_root = deliv_root.resolve()
    fig_dir = deliv_root / "figures"
    src_dir = deliv_root / "editable_sources"
    qa_dir = deliv_root / "qa_and_advisory"
    placements_path = Path(placements_out).resolve()
    gate.write_allowed(placements_path)
    operations, digests = {}, {}
    def signed(source):
        path = Path(source).resolve(strict=True)
        return approved_artifacts.get(str(path)) == sha(path)
    def safe(root, path):
        target = Path(path).resolve()
        need(target != root and root in target.parents, f"Package path escapes delivery partition: {target}")
        need(target == Path(os.path.abspath(path)), f"Package target follows a link: {path}")
        return target
    def schedule(source, target):
        source, target = Path(source).resolve(strict=True), safe(deliv_root, target)
        gate.write_allowed(target)
        relative = target.relative_to(deliv_root)
        need(not ({"scratch", "withdrawn"} & set(relative.parts))
             and not target.name.endswith(("debug_overlay.png", "micro_crops.png")),
             "Scratch inspection artifacts cannot enter formal deliverables")
        need(source != target and target != placements_path, "Package destination aliases an input or placement manifest")
        digest = sha(source)
        need(target not in digests or digests[target] == digest, f"Package files collide: {target}")
        operations[target], digests[target] = source, digest
    figures_by_id = {f["id"]: f for f in plan.get("figures", [])}
    contracts = [c for step in canvas_steps for c in step["figure_reviews"]]
    multi_figure = len(contracts) > 1
    slugs, copied_scenes, placements = set(), [], []
    source_pdf = (plan_dir / plan["scope"]["preservation"]["source"]).resolve(strict=True) if plan["scope"].get("preservation", {}).get("source") else None
    for contract in contracts:
        fid = contract["figure_id"]
        slug = fid.lower().replace(" ", "-")
        import re
        need(re.fullmatch(r"[a-z0-9][a-z0-9._-]*", slug) and slug not in slugs,
             "Unsafe or colliding figure ID in package")
        slugs.add(slug)
        source_tree = src_dir / slug if multi_figure else src_dir
        qa_tree = qa_dir / slug if multi_figure else qa_dir
        scene_src = (plan_dir / contract["scene"]).resolve(strict=True)
        fig_png_src = (plan_dir / contract["figure"]).resolve(strict=True)
        work_dir = scene_src.parent
        scene_data = read(scene_src)
        scientific = scene_data.get("scientific_contract", {}).get("version") == 2
        if scientific:
            from .workflow_quality import verify_render
            need(fig_png_src.name == "figure.png", "Package must use the verified figure.png")
            verify_render(scene_src, fig_png_src.parent, source_pdf)
            for name in ("geometry_audit.json", "svg_validation.json"):
                need(signed(fig_png_src.parent / name), f"Missing signed render evidence: {name}")
        for ext in (".svg", ".pdf", ".png"):
            source = fig_png_src.with_suffix(ext)
            need(source.is_file(), f"Missing formal {ext} for {fid}")
            need(signed(source), f"Formal figure sibling lacks a current signed artifact hash: {source}")
            schedule(source, fig_dir / f"{slug}{ext}")
        dst_scene = source_tree / f"{slug}.scene.json"
        schedule(scene_src, dst_scene)
        pptx_src = fig_png_src.with_suffix(".pptx")
        if pptx_src.is_file() and signed(pptx_src):
            schedule(pptx_src, source_tree / f"{slug}.pptx")
        for obj in nodes(scene_data).values():
            raw = obj.get("path", obj.get("src"))
            if obj.get("type") == "image" and isinstance(raw, str):
                schedule((work_dir / raw).resolve(strict=True), safe(source_tree, source_tree / raw))
        if contract.get("mechanism"):
            mech_src = (plan_dir / contract["mechanism"]).resolve(strict=True)
            mech_dst = safe(source_tree, source_tree / scene_data["scientific_contract"]["mechanism"]["path"])
            schedule(mech_src, mech_dst)
            reviews = (science_records or {}).get(str(mech_src), [])
            for index, (proof, inventory) in enumerate(reviews, start=1):
                destination = qa_tree if len(reviews) == 1 else qa_tree / f"review-{index}"
                schedule(proof, destination / "mechanism_review.json")
                schedule(inventory, destination / "source_inventory.json")
            for source in read(mech_src).get("sources", []):
                schedule((mech_src.parent / source["path"]).resolve(strict=True),
                         safe(source_tree, mech_dst.parent / source["path"]))
        if contract.get("blueprint"):
            bp_src = (plan_dir / contract["blueprint"]).resolve(strict=True)
            bp_dst = safe(source_tree, source_tree / scene_data["scientific_contract"]["blueprint"]["path"])
            schedule(bp_src, bp_dst)
            explanation = read(bp_src).get("explanation", {})
            if "agent_story" in explanation:
                need(scientific and signed(bp_src) and bp_src == work_dir / bp_dst.relative_to(source_tree),
                     "Method study requires a signed blueprint inside the scene tree")
                for dependency in _story_dependencies(explanation["agent_story"], bp_src, work_dir, approved_artifacts):
                    schedule(dependency, safe(source_tree, source_tree / dependency.relative_to(work_dir)))
        if scene_data.get("scientific_contract", {}).get("version") == 2:
            copied_scenes.append(dst_scene)
        if "color_profile" in scene_data:
            from .scientific_color import validate as validate_color
            validate_color(scene_data)
            color_file = fig_png_src.parent / "color_profile.json"
            need(not source_pdf or scene_data["color_profile"]["evidence"]["source_sha256"] == sha(source_pdf),
                 "Palette evidence does not match original PDF")
            need(color_file.is_file() and signed(color_file) and read(color_file) == scene_data["color_profile"],
                 "Missing or mismatched signed color_profile.json")
        for name in ("color_profile.json", "geometry_audit.json", "svg_validation.json", "semantic_review.json",
                     "visual_review.json", "before_after.png"):
            if name == "color_profile.json" and "color_profile" not in scene_data:
                continue
            source = (fig_png_src.parent if name in {"geometry_audit.json", "svg_validation.json",
                                                    "color_profile.json"} else work_dir) / name
            if source.is_file() and signed(source):
                schedule(source, qa_tree / name)
        meta = figures_by_id.get(fid)
        if meta and meta.get("roi_pt"):
            dst_pdf = fig_dir / f"{slug}.pdf"
            placements.append({"figure_id":fid,"page":meta["page"],"roi_pt":meta["roi_pt"],
                               "figure_pdf":_rel(dst_pdf,placements_path.parent),"figure_sha256":digests[dst_pdf]})
    # No directory or file is written until every approval and destination has
    # been checked. Relative source trees and per-figure QA remain collision-free.
    protected = {source_pdf, *operations.values()}
    need(placements_path not in protected and placements_path not in operations,
         "Placement manifest aliases a source or packaged artifact")
    from .workflow_quality import replace_file
    need(not protected.intersection(operations), "Package target aliases a different source")
    targets = [*operations, placements_path]
    # A copied tree must remain unambiguous on case-insensitive filesystems.
    portable = {Path(unicodedata.normalize("NFC", str(path)).casefold()) for path in targets}
    need(len(portable) == len(targets) and not any(parent in portable for path in portable for parent in path.parents),
         "Package files collide by name or use a file as a directory")
    for path in targets:
        need(all(not parent.exists() or parent.is_dir() for parent in path.parents),
             f"Package destination is blocked by a file: {path}")
        need(not path.exists() or (path.is_file() and path.stat().st_nlink == 1),
             f"Refusing to overwrite a linked or non-regular package target: {path}")
    for target, source in operations.items():
        need(sha(source) == digests[target], f"Approved input changed while packaging: {source}")
        target.parent.mkdir(parents=True, exist_ok=True)
        replace_file(source, target)
        need(sha(target) == digests[target], f"Packaged bytes differ: {target}")
    for scene in copied_scenes:
        validate_scene_contract(scene, final=True)
    placements_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"source_sha256":sha(source_pdf) if source_pdf else None,
                "coordinates":"Visible-page upper-left origin and points","placements":placements}
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=placements_path.parent) as tmp:
        prepared = Path(tmp) / "placements.json"
        prepared.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        replace_file(prepared, placements_path)
    return {"status":"pass","copied_count":len(operations),"placements":str(placements_path),
            "placements_sha256":sha(placements_path),"figures":[c["figure_id"] for c in contracts]}
