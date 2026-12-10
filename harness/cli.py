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

        return validate_bundle(args.scene, args.figure, args.reviewer, CHECKS,
                               args.semantic_review, args.visual_review)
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
    if args.command == "render-scene":
        from harness.canvas_engine import render_scene

        geometry = render_scene(args.scene, args.out_dir, backend=args.backend, export_pptx=args.export_pptx)
        return {"status": geometry["status"], "report": str(args.out_dir / "geometry_audit.json"),
                "violations": len(geometry.get("violations", [])), "backend": geometry["backend"],
                "fallback_reason": geometry["fallback_reason"], "pptx": geometry.get("pptx")}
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
