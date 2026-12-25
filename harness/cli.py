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


def _parser(command=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=json.loads(
        (ROOT / "module.json").read_text(encoding="utf-8")
    )["version"])
    commands = parser.add_subparsers(dest="command", required=True)
    from harness import figures
    figures.add_parser(commands)
    from harness import hybrid
    hybrid.add_parser(commands)
    # The ordinary desk never needs the legacy trial and production parsers.
    # Full discovery and root help still expose every command.
    if command == "figures":
        return parser
    spatial=commands.add_parser("compose-flow",help="Compare native method layouts offline at measured page width")
    spatial.add_argument("--source",type=Path,required=True)
    spatial.add_argument("--scene",type=Path,required=True)
    spatial.add_argument("--plan",type=Path,help="Bind mechanism studies to quoted facts and the pre-composition operation plan")
    spatial.add_argument("--reuse-art",type=Path,help="Reuse the same manuscript's palette, type roles and local contours from art.json")
    spatial.add_argument("--out",type=Path,required=True)
    spatial.add_argument("--pages")
    spatial.add_argument("--page",type=int)
    studies=commands.add_parser("visual-studies",help="Draw original visual reasoning exercises offline")
    studies.add_argument("--out",type=Path,required=True,help="A new PNG path")
    studies.add_argument("--only",nargs="+",metavar="KEY",help="Choose lens, relay, gap, timing, contact or join")
    trial=commands.add_parser("design",help="Run or verify an isolated Codex method-figure design trial")
    trial.add_argument("--out",type=Path,required=True)
    trial.add_argument("--source",type=Path)
    trial.add_argument("--page",type=int,help="Page to measure before drawing")
    trial.add_argument("--pages",help="Evidence pages separated by commas")
    trial.add_argument("--request",default="Read the manuscript. Independently design an original, publication-quality main method figure that can be understood without the caption.")
    trial.add_argument("--resume-render",type=Path,help="Resume a failed proof after an engine update using the exact CLI responses")
    trial.add_argument("--resume-selection",type=Path,help="Resume from an exact metered selection interrupted before canvas")
    trial.add_argument("--concept-art",action="store_true",help="Authorize one native image_gen commission for optional non-evidence artwork")
    trial.add_argument("--auto",action="store_true",help="Run one composition, one proof pass and independent dual reading")
    trial.add_argument("--resume-polish",type=Path,help="Replay the exact interrupted repair in a new directory after a compiler change")
    trial.add_argument("--polish",action="store_true",help="One bounded repair of a fully reviewed revision in --out, using the original two readers")
    trial.add_argument("--refine",action="store_true",help="One informed revision after a dual read, using the same readers")
    trial.add_argument("--verify",action="store_true",help="Offline replay, no model calls")
    from harness.relay import add_parser as relay_parser
    relay_parser(commands)
    from harness.production import add_parser as production_parser
    production_parser(commands)
    from harness.studio import add_parser as studio_parser
    studio_parser(commands)
    from harness.flow import add_parser as flow_parser
    flow_parser(commands)
    from harness.narrative import add_parser as narrative_parser
    narrative_parser(commands)
    from harness.composition import add_parser as composition_parser
    composition_parser(commands)
    from harness.art_proof import add_parser as art_parser
    art_parser(commands)
    from harness.logic_layout import add_parser as logic_parser
    logic_parser(commands)
    ink = commands.add_parser("ink-proof", help="Remove lettering, isolate a claim and compare prior geometry")
    ink.add_argument("--svg", type=Path, required=True)
    ink.add_argument("--before", type=Path)
    ink.add_argument("--focus", action="append", required=True)
    ink.add_argument("--out-dir", type=Path, required=True)
    session = commands.add_parser("session-usage", help="Measure a single root turn and its full local worker tree")
    session.add_argument("--sessions",type=Path,required=True)
    session.add_argument("--thread",required=True)
    session.add_argument("--turn",required=True)
    session.add_argument("--until")
    session.add_argument("--summary",action="store_true")
    batch = commands.add_parser("compact", help="Stage one standalone method figure with bounded output")
    batch.add_argument("action", choices=["start","status","draft","baseline","final","package","release"])
    batch.add_argument("--run", required=True, type=Path)
    batch.add_argument("--scene", type=Path)
    batch.add_argument("--slug")
    batch.add_argument("--pages")
    batch.add_argument("--scope")
    batch.add_argument("--size", type=float, nargs=2)
    batch.add_argument("--owner", default="author")
    batch.add_argument("--authorization")
    usage = commands.add_parser("usage", help="Measure root-turn usage from explicit local JSONL files")
    usage.add_argument("--log", type=Path, action="append", required=True)
    usage.add_argument("--root-turn-id", required=True)
    usage.add_argument("--phase-plan", type=Path, help="Split author usage at signed phase receipts")
    usage.add_argument("--author-thread", help="Exact author thread ID for the phase split")
    usage.add_argument("--since", type=float)
    usage.add_argument("--until", type=float)
    usage.add_argument("--summary", action="store_true")
    palette = commands.add_parser("audit-palette", help="Review structural color combinations, without inferring authorship")
    palette.add_argument("--scene", required=True, type=Path)
    palette.add_argument("--summary", action="store_true")
    proof = commands.add_parser("prepare-proof", help="Bind colors, measure, render and recheck a review candidate")
    proof.add_argument("--source", type=Path, required=True)
    proof.add_argument("--layout", type=Path, required=True)
    proof.add_argument("--scene", type=Path, required=True)
    proof.add_argument("--out-dir", type=Path, required=True)
    proof.add_argument("--export-pptx", action="store_true")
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
    style.add_argument("--venue",choices=("auto","acl","generic"),default="auto")
    style.add_argument("--profile", choices=("auto","modern","times","libertinus","stix","sans"),default="auto")
    style.add_argument("--engine", choices=("lualatex","mathtext"),default="lualatex")

    style.add_argument("--summary", action="store_true", help="Keep full style evidence in --out")

    smoke = commands.add_parser("smoke-test", help="Exercise the complete local toolchain on a new synthetic manuscript")
    smoke.add_argument("--out-dir", type=Path, required=True, help="New directory for synthetic inputs and diagnostics")
    verify = commands.add_parser("verify-render", help="Recheck scene, inputs, files, endpoints and PDF pixels")
    verify.add_argument("--scene", type=Path, required=True)
    verify.add_argument("--out-dir", type=Path, required=True)
    verify.add_argument("--source", type=Path, help="Require style and palette evidence from this manuscript")
    verify.add_argument("--pptx", type=Path, help="Require and verify an explicitly exported PPTX")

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
    render.add_argument("--reuse-draft", action="store_true",
                        help="With --fast only, reuse an unchanged local draft after checking every output")
    render.add_argument("--fast", action="store_true",
                        help="144 DPI draft with full geometry checks, no inspection sheets or PPTX. Use a separate directory")

    measure_cmd = commands.add_parser("measure-text", help="Preflight wrapped labels, real formula metrics and glyph floors")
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
    health.add_argument("--summary", action="store_true", help="Print counts and diagnostics without every fingerprint")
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
    pptx.add_argument("--figure", action="store_true",
                      help="Group native card layers and recover editable scientific text on a scaled canvas")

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
    read = commands.add_parser("read-method", help="Index supplied PDF prose and return only the requested blocks")
    read.add_argument("--source", type=Path, required=True)
    read.add_argument("--pages", required=True, help="1-based PDF pages, e.g. 2-4,7")
    read.add_argument("--out", type=Path)
    read.add_argument("--blocks", help="Comma-separated block IDs")
    read.add_argument("--summary", action="store_true")
    drafts = commands.add_parser("sketch-method", help="Compare three or four agent-drawn sketches")
    drafts.add_argument("--concepts", type=Path, required=True)
    drafts.add_argument("--out-dir", type=Path, required=True)
    choose = commands.add_parser("select-method", help="Bind a blind comparison and author decision to a story")
    for name in ("deck","critique","decision","story","out"):
        choose.add_argument("--"+name, type=Path, required=True)
    sheet = commands.add_parser("compose-page",help="Compose a figure sheet with short panel tags only")
    sheet.add_argument("--layout",type=Path,required=True)
    sheet.add_argument("--out-dir",type=Path,required=True)
    check_sheet = commands.add_parser("audit-page",help="Rebuild and compare the entire PDF and HTML sheet")
    check_sheet.add_argument("--pdf",type=Path,required=True)
    check_sheet.add_argument("--report",type=Path)
    letter = commands.add_parser("letter-method", help="Set native labels at final publication width")
    for name in ("source","svg","out-dir"):
        letter.add_argument("--"+name, type=Path, required=True)
    letter.add_argument("--width-pt",type=float,required=True)
    letter.add_argument("--minimum-pt",type=float)
    letter.add_argument("--label-pt",type=float)
    letter.add_argument("--hierarchy",action="store_true",help="Use label-display-* and label-key-* as measured type roles")
    letter.add_argument("--family",choices=("label","title"),default="label")
    authored = commands.add_parser("compose-method", help="Check an agent's own evidence-linked vector study and render")
    for name in ("source", "reading", "story", "svg", "out-dir"):
        authored.add_argument("--"+name, type=Path, required=True)
    authored.add_argument("--backend", choices=("mupdf","chrome"), default="mupdf")
    authored.add_argument("--lettering",type=Path,help="Replay lettering.json against the final SVG")
    authored.add_argument("--legacy-study", action="store_true", help="Inspect a v1 archive only")
    authored.add_argument("--summary", action="store_true")
    study = commands.add_parser("explore-method", help="Extract objects, compare visual encodings and render distinct layouts")
    study.add_argument("--source", type=Path)
    study.add_argument("--mechanism", type=Path)
    study.add_argument("--figure")
    study.add_argument("--width", type=float, default=540)
    study.add_argument("--height", type=float, default=310)
    study.add_argument("--limit", type=int, default=3, choices=(2,3))
    study.add_argument("--out-dir", type=Path, required=True)
    study.add_argument("--summary", action="store_true")
    for name, help_text in (("design-options", "Compare graph-derived compositions before layout"),
                            ("audit-method", "Audit final method, legend and evidence bindings")):
        design = commands.add_parser(name, help=help_text)
        if name == "design-options":
            design.add_argument("--mechanism", type=Path, required=True)
            design.add_argument("--study", type=Path, help="Use an exploration made with this mechanism and source")
            design.add_argument("--atlas", type=Path, help="Optional local reference index")
            design.add_argument("--limit", type=int, default=3, choices=(2, 3))
        else:
            design.add_argument("--scene", type=Path, required=True)
        design.add_argument("--out", type=Path)
        design.add_argument("--summary", action="store_true")
    blueprint = commands.add_parser("check-blueprint", help="Check mechanism realization, art direction and reserved semantic artwork")
    blueprint.add_argument("--blueprint", required=True, type=Path)
    blueprint.add_argument("--scene", type=Path)

    prep = commands.add_parser("prepare-asset", help="Remove white background, trim, and DPI-verify a local icon asset")
    prep.add_argument("--asset-kind", required=True, choices=("concept_icon", "concept_schematic"))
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

    tests = commands.add_parser("self-test", help="Run guard and harness tests on isolated fixtures")
    tests.add_argument("--summary", action="store_true", help="Print suite counts and failures, suppress passing logs")
    tests.add_argument("--log", type=Path, help="Save full diagnostics to a new file")
    tests.add_argument("--require-all", action="store_true", help="Fail on skipped tests or empty suites")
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


def _self_test(args):
    import re
    import time
    from contextlib import nullcontext
    suites = sorted((ROOT/"tests").glob("test_*.py"))
    if not suites:
        raise ValueError("Full tests require the source checkout. Use smoke-test in an installed plugin.")
    results = []
    if args.log:
        args.log.parent.mkdir(exist_ok=True, parents=True)
    with (args.log.open("x", encoding="utf-8") if args.log else nullcontext()) as log:
        for script in suites:
            start = time.monotonic()
            proc = subprocess.run([sys.executable, "-B", "-m", "unittest", "tests."+script.stem], cwd=ROOT, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", timeout=120)
            output = proc.stdout
            if log:
                log.write(f"\n--- {script.name} ---\n" + output)
                log.flush()
            if not args.summary:
                print(output, end="", file=sys.stderr)
            count = re.search(r"^Ran (\d+) tests? in ", output, re.M)
            skipped = re.search(r"^OK \(.*?skipped=(\d+)", output, re.M)
            total = int(count[1]) if count else 0
            omit = int(skipped[1]) if skipped else 0
            ok = (proc.returncode == 0 and total > 0 and re.search(r"^OK(?:$| \()", output, re.M)
                  and not (args.require_all and omit))
            row = dict(suite=script.stem, tests=total, skipped=omit, seconds=round(time.monotonic()-start, 3),
                       status="pass" if ok else "fail")
            if not ok:
                row["diagnostic"] = output[-1400:]
            results.append(row)
    return dict(status="pass" if all(r["status"] == "pass" for r in results) else "fail",
                tests=sum(r["tests"] for r in results), skipped=sum(r["skipped"] for r in results),
                log=str(args.log) if args.log else None, suites=results)


def _run(args):
    if args.command=="hybrid":
        from harness.hybrid import command
        return command(args)
    if args.command=="figures":
        from harness.figures import command
        return command(args)
    if args.command=="compose-flow":
        from harness.spatial import command
        return command(args)
    if args.command=="visual-studies":
        from harness.visual_studies import LESSONS,plate
        if args.out.suffix.lower()!='.png':raise ValueError('Choose a new .png file')
        keys=args.only or list(LESSONS)
        blob=plate(keys)
        args.out.parent.mkdir(exist_ok=True,parents=True)
        with args.out.open("xb") as output:output.write(blob)
        return dict(status='pass',out=str(args.out),exercises={k:LESSONS[k][1] for k in keys})
    if args.command=="design":
        from harness.design_run import run
        return run(args)
    if args.command=="production":
        from harness.production import command
        return command(args)
    if args.command=="relay":
        from harness.relay import command
        return command(args)
    if args.command=="logic-proof":
        from harness.logic_layout import command
        return command(args)
    if args.command=="art-proof":
        from harness.art_proof import command
        return command(args)
    if args.command in ("plan-layout","study-contrast"):
        from harness.composition import command
        return command(args)
    if args.command=="story-method":
        from harness.narrative import command
        return command(args)
    if args.command=="trace-method":
        from harness.flow import command
        return command(args)
    if args.command=="studio":
        from harness.studio import command
        return command(args)
    if args.command=="ink-proof":
        from harness.communication import probe
        return probe(args)
    if args.command=="session-usage":
        from harness.session_usage import summarize_sessions
        counts = summarize_sessions(args.sessions,args.thread,args.turn,args.until)
        if args.summary:
            counts.pop("turns",None)
            counts.pop("roles",None)
        return counts
    if args.command == "compact":
        from harness.compact import command
        return command(args)
    if args.command == "self-test":
        return _self_test(args)
    if args.command == "compose-page":
        from harness.delivery_page import compose
        return compose(args)
    if args.command == "audit-page":
        from harness.delivery_page import verify
        return verify(args.report or args.pdf.with_name("page.json"),args.pdf)
    if args.command == "letter-method":
        from harness.lettering import run
        return run(args)
    if args.command in {"sketch-method","select-method"}:
        from harness.divergence import sketch, select
        return sketch(args) if args.command=="sketch-method" else select(args)
    if args.command in {"read-method","compose-method"}:
        from harness.method_reading import reading, compile_study
        return reading(args) if args.command=="read-method" else compile_study(args)
    if args.command == "explore-method":
        from harness.object_exploration import explore, export
        data = explore(args.source, figure=args.figure, mechanism=args.mechanism,
                       width=args.width, height=args.height, limit=args.limit)
        report = export(data, args.out_dir)
        if not args.summary:
            return dict(status="pass", **report)
        return dict(status="pass", scope=data["scope"], carrier=data["carrier"],
                    subject=data["choices"][0]["object"], selected=data["selected"],
                    alternatives=len(data["alternatives"]), flags=data["flags"],
                    review_required=True)
    if args.command in {"design-options", "audit-method"}:
        from harness.mechanism_contracts import validate_mechanism, validate_scene_contract
        if args.command == "design-options":
            from harness.method_options import propose
            result = dict(status="pass", **propose(validate_mechanism(args.mechanism), atlas=args.atlas, limit=args.limit, bind_search=True))
            if args.study:
                from harness.object_exploration import attach, digest, explore, fingerprint
                from harness.review_contracts import checked_ref, reference
                mechanism = validate_mechanism(args.mechanism)
                study = json.loads(args.study.read_text(encoding="utf-8"))
                if digest(args.mechanism) != study.get("mechanism_sha256"):
                    raise ValueError("Run the study with the current mechanism")
                source = None
                if study.get("source_sha256"):
                    source = next((checked_ref(r, args.mechanism.parent) for r in mechanism["sources"]
                                   if r["sha256"] == study["source_sha256"]), None)
                    if not source:
                        raise ValueError("Unverified object study source")
                replay = explore(source, figure=study.get("figure"), mechanism=args.mechanism,
                                 width=study["width_pt"],height=study["height_pt"],limit=len(study["alternatives"]))
                if fingerprint(replay) != fingerprint(study):
                    raise ValueError("Changed search or geometry")
                attach(result,mechanism,study)
                import os
                base = args.out.parent if args.out else Path.cwd()
                paths = {"study":args.study,"mechanism":args.mechanism}
                if source:
                    paths["source"] = source
                result["layout_choice"].update({k:dict(reference(v),path=os.path.relpath(v,base)) for k,v in paths.items()})
            short = dict(status="pass", layout=result.get("layout_choice"), main_path=result["main_path_id"],
                         candidates=[v["id"] for v in result["candidates"]], paths=len(result["required_paths"]))
        else:
            result = {}
            validate_scene_contract(args.scene, final=True, method_report=result)
            if not result:
                raise ValueError("Legacy blueprint lacks a method explanation")
            short = {key: result[key] for key in ("status", "selected", "expression", "independent_review_required")}
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("x", encoding="utf-8") as stream:
                json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
        return short if args.summary else result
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
        if "explanation" not in b:
            raise ValueError("New blueprints require an explanation plan. Use verify-release for historical work.")
        from harness.method_design import require_method_search
        require_method_search(b["explanation"],m)
        if args.scene:
            from harness.review_contracts import checked_ref, read
            spec = read(args.scene)
            checked_ref(spec.get("scientific_contract", {}).get("blueprint"), args.scene.parent, args.blueprint)
            validate_scene_contract(args.scene)
        return {"status":"pass", "dependencies":len(m["dependencies"]),
                "reserved_assets":len(b["art_direction"]["asset_slots"])}
    if args.command == "usage":
        from harness.workflow_usage import summarize_usage
        r = summarize_usage(args.log,args.root_turn_id,args.since,args.until,args.phase_plan,args.author_thread)
        if args.summary:
            r["thread_count"] = len(r.pop("threads",{}))
        return r
    if args.command == "audit-palette":
        from harness.editorial_color import audit_palette
        report = audit_palette(json.loads(args.scene.read_text(encoding="utf8")))
        if args.summary:
            report.pop("marks", None)
        return report
    if args.command == "prepare-proof":
        from harness.workflow_quality import prepare_proof
        return prepare_proof(args.source,args.layout,args.scene,args.out_dir,args.export_pptx)
    if args.command == "smoke-test":
        from harness.workflow_quality import smoke_test
        return smoke_test(args.out_dir)
    if args.command == "verify-render":
        from harness.workflow_quality import verify_render
        return verify_render(args.scene, args.out_dir, args.source, args.pptx)
    if args.command == "doctor":
        from harness.doctor import doctor

        result = doctor(probe_live_chrome=args.probe_chrome)
        if args.summary:
            integrity = result["file_integrity"]
            return dict(status=result["status"], version=result["module_version"], python=result["python"]["version"],
                        verified=integrity["verified"], backends=result["available_backends"],
                        lualatex=bool(result["scientific_typography"]["lualatex"]),
                        error_count=len(result["errors"]) + len(integrity["errors"]),
                        errors=(result["errors"] + integrity["errors"])[:5],
                        unavailable=[k for k, v in result["packages"].items() if not v.get("available")])
        return result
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
        if args.figure:
            from harness.editable_figure import export_figure
            report = export_figure(args.svg, args.output, allow_raster=args.allow_raster)
        else:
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
            report_path=args.report, asset_kind=args.asset_kind,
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
            "textless_pages": survey.get("textless_pages", []),
            "slots_requiring_review": sum(row["slot_status"] != "verified_blank" for row in survey["figures"]),
            "source_sha256": survey["source_sha256"],
        }
    if args.command == "match-color":
        from harness.scientific_color import bind, inspect_pdf, summary, validate
        layout = json.loads(args.scene.read_text(encoding="utf-8")) if args.scene else {}
        evidence = inspect_pdf(args.source, layout.get("color_intent",{}).get("regions"))
        if args.scene:
            if args.scene.resolve().parent != args.out.resolve().parent:
                raise ValueError("Keep source and output scenes in the same directory")
            data = bind(layout, evidence, args.type, args.mode)
            checked = validate(data)
            report = checked if args.summary else data["color_profile"]
        else:
            data = evidence
            report = {k:v for k,v in evidence.items() if k not in ("candidates","samples")} if args.summary else data
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        return {"status":"pass", "out":str(args.out), "color":report}
    if args.command == "match-style":
        from harness.scientific_typesetting import match,apply_style
        style=match(args.source,args.profile,args.engine,args.venue)
        result=style
        if args.scene:
            if args.scene.resolve().parent!=args.out.resolve().parent:
                raise ValueError("Place the new scene beside its source to preserve relative references")
            result=apply_style(json.loads(args.scene.read_text(encoding="utf-8")),style)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        with args.out.open("x",encoding="utf-8") as stream:
            json.dump(result,stream,ensure_ascii=False,indent=2)
        if args.summary:
            style = {k:style.get(k) for k in ("profile","engine","math","body_pt","fallback","math_inferred_from_body","venue","text_basis","figure_body_pt","figure_title_pt","caption_pt") if k in style}
        return {"status":"pass","out":str(args.out),"typography":style}
    if args.command == "measure-text":
        from harness.workflow_helpers import measure_scene_typography

        result = measure_scene_typography(args.scene)
        if args.summary:
            result.pop("details", None)
            result.pop("labels", None)
            result["issue_count"] = len(result["issues"])
            result["issues"] = result["issues"][:5]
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
                                export_pptx=args.export_pptx, fast=args.fast, reuse_draft=args.reuse_draft)
        if args.summary:
            return dict(status=geometry['status'],report=str(args.out_dir/'geometry_audit.json'),
                        violations=len(geometry['violations']), issues=geometry['violations'][:5],
                        pptx=geometry.get('pptx',{}).get('status'), fast=bool(args.fast), dpi=geometry['dpi'],
                        endpoints=len(geometry['connector_metrics']['endpoint_contacts']), reused=geometry.get('reused_draft', False),
                        cache=geometry.get('typography',{}).get('formula_cache'))
        return {"status": geometry["status"], "report": str(args.out_dir / "geometry_audit.json"),
                "violations": len(geometry.get("violations", [])), "backend": geometry["backend"],
                "fallback_reason": geometry["fallback_reason"], "pptx": geometry.get("pptx"),
                "fast": bool(args.fast), "reused":geometry.get("reused_draft",False)}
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
    argv = sys.argv[1:] if argv is None else list(argv)
    args = _parser(argv[0] if argv else None).parse_args(argv)
    try:
        result = _run(args)
        print(json.dumps(result, ensure_ascii=False, default=str))
        if args.command=="story-method":
            return 0 if result["status"] in {"pass","isolated","recorded","read"} else 2
        return 0 if result["status"] in {"pass","available"} or (args.command in ("session-usage","production") and result["status"]=="complete") else 2
    except (ImportError, OSError, ValueError, RuntimeError, TypeError, KeyError, IndexError, AttributeError, ArithmeticError) as error:
        print(json.dumps({"status": "fail", "error": str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
