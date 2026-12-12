#!/usr/bin/env python3
"""Local CLI for the paper-figure-in-place-patcher module."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROOT = Path(__file__).resolve().parents[1]
BACKENDS = ("auto", "rich-svg-pymupdf", "chrome-html")


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=json.loads(
        (ROOT / "module.json").read_text(encoding="utf-8")
    )["version"])
    commands = parser.add_subparsers(dest="command", required=True)
    color = commands.add_parser("match-color", help="Infer manuscript colors and optionally bind a semantic scene")
    color.add_argument("--source", type=Path, required=True)
    color.add_argument("--scene", type=Path)
    color.add_argument("--out", type=Path, required=True)
    color.add_argument("--type", choices=("auto","architecture","line","bar","categorical","sequential","diverging"), default="auto")
    color.add_argument("--mode", choices=("auto","mono","color"), default="auto")
    color.add_argument("--summary", action="store_true")
    style = commands.add_parser("match-style", help="Infer body and math styles from a local paper and optionally bind a new scene")
    style.add_argument("--source", type=Path, required=True)
    style.add_argument("--out", type=Path, required=True)
    style.add_argument("--scene", type=Path)
    style.add_argument("--profile", choices=("auto","modern","times","libertinus","stix","sans"),default="auto")
    style.add_argument("--engine", choices=("lualatex","mathtext"),default="lualatex")

    survey = commands.add_parser("survey", help="Find original captions and blank slots")
    survey.add_argument("--source", required=True, type=Path)
    survey.add_argument("--out-dir", required=True, type=Path)
    survey.add_argument("--padding-pt", type=float, default=2)

    render = commands.add_parser("render-scene", help="Export and measure an editable scene")
    render.add_argument("--scene", required=True, type=Path)
    render.add_argument("--out-dir", required=True, type=Path)
    render.add_argument("--backend", choices=BACKENDS, default="auto")
    render.add_argument("--export-pptx", nargs="?", const=True, type=Path,
                        metavar="OUTPUT", help="Also compile an editable PPTX (default: figure.pptx)")
    render.add_argument("--fast", action="store_true",
                        help="Fast iteration mode: skip debug_overlay, micro_crops and PPTX during layout tuning")

    measure_cmd = commands.add_parser("measure-text", help="Preflight MathText glyph floors, text sizes and box fit")
    for command in (render,measure_cmd):
        command.add_argument("--summary",action="store_true", help="Only print status, issues and compact runtime counts")
    measure_cmd.add_argument("--scene", required=True, type=Path)

    init_rev = commands.add_parser("init-review", help="Generate hash-bound self-check/review/semantic/visual scaffold")
    init_rev.add_argument("--plan", required=True, type=Path)
    init_rev.add_argument("--step", required=True)
    init_rev.add_argument("--role", required=True)
    init_rev.add_argument("--out", required=True, type=Path)
    init_rev.add_argument("--kind", choices=("self-check", "review", "semantic", "visual"), default="self-check")
    init_rev.add_argument("--figure-id")

    pkg = commands.add_parser("package-deliverables", help="Copy approved figures/sources/QA and generate placements.json")
    pkg.add_argument("--plan", required=True, type=Path)
    pkg.add_argument("--out-placements", required=True, type=Path)

    health = commands.add_parser("doctor", help="Probe runtimes and verify the module file index")
    health.add_argument("--json", action="store_true", help="Emit the machine-readable report")
    health.add_argument("--probe-chrome", action="store_true",
                        help="Actively run a headless Chrome PDF print probe (skipped by default to avoid sandbox crashes)")
    validate = commands.add_parser("validate-svg", help="Validate a self-contained static SVG")
    validate.add_argument("--svg", "--source", dest="svg", type=Path, required=True)
    validate.add_argument("--allow-raster", action="store_true")
    validate.add_argument("--report", type=Path)
    pptx = commands.add_parser("export-pptx", help="Compile SVG to editable native OOXML")
    pptx.add_argument("--svg", "--source", dest="svg", type=Path, required=True)
    pptx.add_argument("--output", type=Path, required=True)
    pptx.add_argument("--allow-raster", action="store_true",
                      help="Permit explicitly declared transparent icon <image> slots as native PPTX picture objects")
    pptx.add_argument("--report", type=Path)

    slots = commands.add_parser("list-slots", help="Extract semantic visual slots from a Scene IR JSON")
    slots.add_argument("--scene", required=True, type=Path)
    slots.add_argument("--out", type=Path)

    inventory = commands.add_parser("plan-beautification", help="Inventory all baseline visual elements before image generation")
    inventory.add_argument("--scene", required=True, type=Path)
    inventory.add_argument("--out", required=True, type=Path)
    comparison = commands.add_parser("compare-beautification", help="Create an unscaled before/after visual evidence sheet")
    comparison.add_argument("--before", required=True, type=Path)
    comparison.add_argument("--after", required=True, type=Path)
    comparison.add_argument("--output", required=True, type=Path)
    review = commands.add_parser("check-figure-review", help="Validate arrow semantics, complete inventory and beautification evidence")
    review.add_argument("--scene", required=True, type=Path)
    review.add_argument("--figure", required=True, type=Path)
    review.add_argument("--reviewer", required=True)
    review.add_argument("--semantic-review", type=Path)
    review.add_argument("--visual-review", type=Path)
    review.add_argument("--checks", nargs="+", help="Explicit contract checks (space- or comma-separated); requires a Plan role")
    review.add_argument("--role", help="Select only this Plan reviewer's assigned contract checks")
    review.add_argument("--plan", type=Path, help="Plan that binds reviewer identity, scope and figure paths")
    review.add_argument("--step", help="Plan step containing reviewer_checks and figure_reviews")

    mechanism = commands.add_parser("check-mechanism", help="Check coordinate-free source reconstruction and independent omission review")
    mechanism.add_argument("--mechanism", required=True, type=Path)
    mechanism.add_argument("--review", type=Path)
    mechanism.add_argument("--reviewer")
    blueprint = commands.add_parser("check-blueprint", help="Check mechanism realization, art direction and reserved semantic artwork")
    blueprint.add_argument("--blueprint", required=True, type=Path)
    blueprint.add_argument("--scene", type=Path)

    prep = commands.add_parser("prepare-asset", help="Remove white background, trim, and DPI-verify a local icon asset")
    prep.add_argument("--input", required=True, type=Path)
    prep.add_argument("--output", required=True, type=Path)
    prep.add_argument("--bbox", required=True, nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"))
    prep.add_argument("--min-dpi", type=float, default=300.0)
    prep.add_argument("--max-dpi", type=float, default=900.0)
    prep.add_argument("--bg-tolerance", type=int, default=28)
    prep.add_argument("--no-remove-bg", action="store_true")
    prep.add_argument("--report", type=Path)
    merge = commands.add_parser("merge-text", help="Insert positioned live text into a static SVG")
    merge.add_argument("--svg", "--source", dest="svg", type=Path, required=True)
    merge.add_argument("--manifest", "--text-manifest", dest="manifest", type=Path, required=True)
    merge.add_argument("--output", type=Path, required=True)
    merge.add_argument("--allow-raster", action="store_true")

    patch = commands.add_parser("patch-pdf", help="Incrementally add 1:1 figures to a new PDF")
    patch.add_argument("--source", required=True, type=Path)
    patch.add_argument("--placements", required=True, type=Path)
    patch.add_argument("--output", required=True, type=Path)

    audit = commands.add_parser("audit-preservation", help="Independently compare source and patched PDFs")
    audit.add_argument("--source", required=True, type=Path)
    audit.add_argument("--patched", required=True, type=Path)
    audit.add_argument("--placements", required=True, type=Path)
    audit.add_argument("--out-dir", required=True, type=Path)
    audit.add_argument("--task-id", required=True)
    audit.add_argument("--reviewer", required=True)

    commands.add_parser("self-test", help="Run guard and harness tests on isolated fixtures")
    return parser


def _figure_review_scope(args):
    """A narrow invocation may only assert the role assigned to this artifact."""
    from harness.review_contracts import CHECKS
    from harness.mechanism_contracts import ART_CHECKS, SCIENCE_CHECKS
    supported = CHECKS | ART_CHECKS | SCIENCE_CHECKS
    scoped = bool(args.checks or args.role)
    if not scoped:
        if args.plan or args.step:
            raise ValueError("Use --role or --checks with --plan and --step")
        return CHECKS, None
    if not args.plan or not args.step:
        raise ValueError("Scoped review requires --plan and --step to prevent role impersonation")
    plan_path = args.plan.resolve(strict=True)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    matches = [s for s in plan.get("steps", []) if s.get("id") == args.step]
    if len(matches) != 1:
        raise ValueError("Review step is absent or ambiguous in Plan")
    step = matches[0]
    role = args.role or args.reviewer
    if args.reviewer != role or role == step.get("owner") or role not in step.get("required_reviewers", []):
        raise ValueError("Reviewer must be the independent role assigned by Plan; role impersonation is forbidden")
    assigned = set(step.get("reviewer_checks", {}).get(role, []))
    if not assigned:
        raise ValueError("Plan does not explicitly assign reviewer_checks to this role")
    bound = any((plan_path.parent / row.get("scene", "")).resolve() == args.scene.resolve()
                and (plan_path.parent / row.get("figure", "")).resolve() == args.figure.resolve()
                for row in step.get("figure_reviews", []))
    if not bound:
        raise ValueError("Scene and figure must match this Plan step's bound figure_reviews")
    checks = {c for value in (args.checks or []) for c in value.split(",") if c} if args.checks else assigned & supported
    if not checks or not checks <= supported or not checks <= assigned:
        raise ValueError("Requested checks exceed this Plan role's assigned contract scope")
    # Bundle v2 expands semantic/art checks. Ensure its effective scope also
    # belongs to this role, rather than checking another person's report.
    effective = set(checks)
    scene = json.loads(args.scene.read_text(encoding="utf-8"))
    if scene.get("scientific_contract", {}).get("version") == 2:
        if "connector_semantics" in checks:
            effective |= SCIENCE_CHECKS
        if checks & (CHECKS - {"connector_semantics"}):
            effective |= ART_CHECKS
    if not effective <= assigned:
        raise ValueError("Implicit bundle checks exceed this Plan role's assigned scope")
    return checks, {"plan": str(plan_path), "step": args.step, "role": role,
                    "contract_checks": sorted(effective),
                    "manual_checks_not_validated_by_cli": sorted(assigned - supported)}


def _run(args):
    if args.command == "check-mechanism":
        from harness.mechanism_contracts import validate_mechanism, validate_mechanism_review
        if args.review:
            if not args.reviewer:
                raise ValueError("Independent mechanism review needs --reviewer")
            return validate_mechanism_review(args.mechanism, args.review, args.reviewer)
        m = validate_mechanism(args.mechanism)
        return {"status":"pass", "nodes":len(m["nodes"]), "dependencies":len(m["dependencies"]),
                "claim_boundary":"Source graph structure and identities only; independent source-first omission review still required."}
    if args.command == "check-blueprint":
        from harness.mechanism_contracts import validate_blueprint, validate_scene_contract
        b,m = validate_blueprint(args.blueprint)
        if args.scene:
            from harness.review_contracts import checked_ref, read
            spec = read(args.scene)
            checked_ref(spec.get("scientific_contract", {}).get("blueprint"), args.scene.parent, args.blueprint)
            validate_scene_contract(args.scene)
        return {"status":"pass", "dependencies":len(m["dependencies"]),
                "reserved_assets":len(b["art_direction"]["asset_slots"])}
    if args.command == "doctor":
        from harness.doctor import doctor

        return doctor(probe_live_chrome=args.probe_chrome)
    if args.command == "validate-svg":
        from harness.svg_validator import report_json, validate_svg

        _check_report_path(args.report, args.svg)
        report = validate_svg(args.svg, allow_raster=args.allow_raster)
        if args.report:
            report_json(args.report, report)
        return report
    if args.command == "export-pptx":
        from harness.pptx_exporter import export_pptx
        from harness.svg_validator import report_json

        _check_report_path(args.report, args.svg, args.output)
        report = export_pptx(args.svg, args.output, allow_raster=args.allow_raster)
        if args.report:
            report_json(args.report, report)
        return report
    if args.command == "list-slots":
        from harness.asset_slots import extract_asset_slots

        return extract_asset_slots(args.scene, out_path=args.out)
    if args.command == "plan-beautification":
        from harness.asset_slots import plan_beautification

        # A successfully created inventory is intentionally pending design review.
        result = plan_beautification(args.scene, args.out)
        return {"status": "pass", "inventory_status": result["status"], "items": len(result["inventory"]), "out": str(args.out)}
    if args.command == "compare-beautification":
        from harness.asset_slots import compare_beautification

        return compare_beautification(args.before, args.after, args.output)
    if args.command == "check-figure-review":
        from harness.review_contracts import CHECKS, validate_bundle

        checks, scope = _figure_review_scope(args)
        result = validate_bundle(args.scene, args.figure, args.reviewer, checks,
                                 args.semantic_review, args.visual_review)
        if scope:
            result["scope"] = scope
        return result
    if args.command == "prepare-asset":
        from harness.asset_slots import prepare_slot_asset

        _check_report_path(args.report, args.input, args.output)
        return prepare_slot_asset(
            args.input,
            args.output,
            args.bbox,
            min_dpi=args.min_dpi,
            max_dpi=args.max_dpi,
            remove_bg=not args.no_remove_bg,
            bg_tolerance=args.bg_tolerance,
            report_path=args.report,
        )
    if args.command == "merge-text":
        from harness.text_manifest import merge_text

        return merge_text(args.svg, args.manifest, args.output, allow_raster=args.allow_raster)
    if args.command == "survey":
        from harness.survey_pdf import survey_pdf

        survey = survey_pdf(args.source, args.out_dir, padding_pt=args.padding_pt)
        return {
            "status": "pass",
            "survey": str(args.out_dir / "survey.json"),
            "captions": len(survey["figures"]),
            "slots_requiring_review": sum(row["slot_status"] != "verified_blank" for row in survey["figures"]),
            "source_sha256": survey["source_sha256"],
        }
    if args.command == "match-color":
        from harness.scientific_color import bind, inspect_pdf, summary, validate
        evidence = inspect_pdf(args.source)
        if args.scene:
            if args.scene.resolve().parent != args.out.resolve().parent:
                raise ValueError("Keep source and output scenes in the same directory")
            data = bind(json.loads(args.scene.read_text(encoding="utf-8")), evidence, args.type, args.mode)
            checked = validate(data)
            report = checked if args.summary else data["color_profile"]
        else:
            data = evidence
            report = {k:v for k,v in evidence.items() if k != "candidates"} if args.summary else data
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        return {"status":"pass", "out":str(args.out), "color":report}
    if args.command == "match-style":
        from harness.scientific_typesetting import match,apply_style
        style=match(args.source,args.profile,args.engine)
        result=style
        if args.scene:
            if args.scene.resolve().parent!=args.out.resolve().parent:
                raise ValueError("Place the new scene beside its source to preserve relative references")
            result=apply_style(json.loads(args.scene.read_text(encoding="utf-8")),style)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open("x",encoding="utf-8") as stream:
            json.dump(result,stream,ensure_ascii=False,indent=2)
        return {"status":"pass","out":str(args.out),"typography":style}
    if args.command == "measure-text":
        from harness.workflow_helpers import measure_scene_typography

        result = measure_scene_typography(args.scene)
        if args.summary:
            result.pop('details',None)
            result['cache']=result.pop('typography',{}).get('formula_cache')
        return result
    if args.command == "init-review":
        from harness.workflow_helpers import init_review_scaffold

        return init_review_scaffold(args.plan, args.step, args.role, args.out,
                                    kind=args.kind, figure_id=args.figure_id)
    if args.command == "package-deliverables":
        from harness.workflow_helpers import package_deliverables

        return package_deliverables(args.plan, args.out_placements)
    if args.command == "render-scene":
        from harness.canvas_engine import render_scene

        geometry = render_scene(args.scene, args.out_dir, backend=args.backend,
                                export_pptx=args.export_pptx, fast=args.fast)
        if args.summary:
            return dict(status=geometry['status'],report=str(args.out_dir/'geometry_audit.json'),
                        violations=len(geometry['violations']), issues=geometry['violations'][:5],
                        pptx=geometry.get('pptx',{}).get('status'), fast=bool(args.fast),
                        cache=geometry.get('typography',{}).get('formula_cache'))
        return {"status": geometry["status"], "report": str(args.out_dir / "geometry_audit.json"),
                "violations": len(geometry.get("violations", [])), "backend": geometry["backend"],
                "fallback_reason": geometry["fallback_reason"], "pptx": geometry.get("pptx"),
                "fast": bool(args.fast)}
    if args.command == "patch-pdf":
        from harness.pdf_patcher import patch_pdf

        result = patch_pdf(args.source, args.placements, args.output)
        return {"status": "pass", **result}
    from harness.preservation_audit import audit_preservation

    report = audit_preservation(
        args.source, args.patched, args.placements, args.out_dir, args.task_id, args.reviewer
    )
    return {"status": report["status"], "report": str(args.out_dir / "preservation.json")}


def _check_report_path(report, *protected):
    if report and report.resolve() in {path.resolve() for path in protected}:
        raise ValueError("Report destination aliases an input or deliverable")


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.command == "self-test":
        scripts = (
            ROOT / "paper-figure-workflow/scripts/test_workflow_guard.py",
            ROOT / "harness/test_harness.py",
            ROOT / "harness/test_review_contracts.py",
            ROOT / "harness/test_mechanism_contracts.py",
            ROOT / "harness/test_typesetting.py",
            ROOT / "harness/test_color.py",
        )
        results = [subprocess.run([sys.executable, str(script)], cwd=ROOT).returncode for script in scripts]
        return 2 if any(results) else 0
    try:
        result = _run(args)
        print(json.dumps(result, ensure_ascii=False, default=str))
        return 0 if result["status"] == "pass" else 2
    except (ImportError, OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
        print(json.dumps({"status": "fail", "error": str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
