"""Redraw one previously signed plate without changing its manuscript layout.

Reuse and replay only unchanged upstream evidence. The new drawing, two
independent reads and the final auditor's observations are supplied externally.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .compact import RULES, cli, read, sha, write
from .communication import concrete, probes, verify_stage
from .review_contracts import need
from .workflow_helpers import _workflow_gate

PLAN = ".workflow/plan.json"
LAYOUT = "scratch/layout"
BASE = ("blank.pdf", "format.json", "layout.json")
READERS = {"science": "paper-reader", "visual": "layout-reader"}
AUDITOR = "paper-auditor"
BLIND = ("first_read", "lost_relation", "surviving_relation", "blind_sha256", "witness_sha256")
EXTRA = ("prior-native.json", "prior-native-blind.png")
UPSTREAM = ("survey", "mechanism", "blueprint", "canvas")


def _ref(path):
    return dict(path=str(path), sha256=sha(path))


def _separate(prior, new):
    need(prior != new and prior not in new.parents and new not in prior.parents,
         "Use non-overlapping manuscript runs")
    need(not new.exists() or (new.is_dir() and not any(new.iterdir())), "Use a fresh run directory")


def _one(items):
    need(len(items) == 1, "Expected one approved manuscript, one placement and one figure")
    return items[0]


def _source_chain(root, pub, qa):
    """Check that the signed reflow audit and placement really share one base."""
    folder = root / LAYOUT
    source = sha(root / "input/paper.pdf")
    blank = sha(folder / "blank.pdf")
    preview = sha(folder / "preview.pdf")
    layout, fmt, manifest, proof = (read(folder / name) for name in
                                     ("layout.json", "format.json", "placements.json", "finalcheck.json"))
    placement = _one(manifest["placements"])
    figure = sha(folder / "native/proof/figure.pdf")
    need(source == layout["source"] == proof["source_sha256"]
         and blank == layout["base"] == proof["base_sha"] == qa["source_sha256"] == manifest["source_sha256"]
         and preview == proof["pdf_hash"] == proof["candidate_sha256"] == _one(qa["outputs"])["sha256"]
         and figure == proof["fig"] == placement["figure_sha256"]
         and qa["placements_sha256"] == sha(folder / "placements.json"),
         "Approved source, blank, figure and placement chain disagree")
    need(pub["id"] == placement["figure_id"] and placement["figure_pdf"] == "native/proof/figure.pdf"
         and layout["target_roi"] == fmt["roi"] == placement["roi_pt"]
         and layout["anchor"] == fmt["page"] == placement["page"]
         and layout["caption_rect"] == fmt["caption_rect"]
         and layout["caption_text"] == proof["caption_readback"], "Unverified manuscript slot or caption")
    need(proof["status"] == "pass" and proof["ok"] and not proof["errors"]
         and not proof["empty_links"] and not proof["missing_names"] and not proof["invalid_destinations"]
         and proof["line_numbers"]["equal"]
         and all(proof[k]["source"] == proof[k]["candidate"] for k in ("glyphs", "links")),
         "Original text or reference preservation is unverified")


def _check_contract(gate):
    need(gate.mode() == "manuscript_revision" and len(gate.figure_ids()) == 1
         and tuple(gate.steps) == UPSTREAM + ("reflow", "patch", "release"),
         "Expected one signed manuscript_revision with approved canvas and reflow")
    reflow, patch = gate.steps["reflow"], gate.steps["patch"]
    pub = _one(reflow["publications"])
    need(pub["readers"] == READERS and pub["source"] == "../input/paper.pdf"
         and pub["study"] == "../scratch/layout/native" and pub["preview"] == "../scratch/layout/preview.pdf"
         and pub["layout"] == "../scratch/layout/format.json"
         and pub["final"] == _one(gate.plan["scope"]["preservation"]["outputs"])
         and Path(pub["final"]).parent == Path("../deliverables/patched_paper")
         and patch["required_reviewers"] == [AUDITOR]
         and gate.steps["release"]["depends_on"] == ["patch"]
         and all(gate.steps[s].get("required", True) for s in UPSTREAM + ("reflow", "patch")),
         "Incompatible publication paths or independent review contract")
    expected = {f"../{LAYOUT}/{name}" for name in (*BASE, "placements.json", "precheck.json",
                                                   "candidate.png", "native/proof/method.svg")}
    need(expected <= set(reflow["outputs"]) and f"../{LAYOUT}/finalcheck.json" in patch["outputs"],
         "Missing signed layout evidence")
    return pub


def _replay(old, gate, sid):
    step = old.steps[sid]

    def copied(record, field):
        ref = old.check_receipt(record)[field]
        original = old.path(ref["path"]).resolve()
        target = gate.base.parent / original.relative_to(old.base.parent)
        need(sha(target) == ref["sha256"] == sha(original), "Upstream approval changed")
        return target

    gate.begin(sid, step["owner"], [], [])
    gate.finish(sid, step["owner"], copied(step["finish"], "self_check"))
    for who, receipt in step.get("reviews", {}).items():
        gate.review(sid, who, copied(receipt, "report"))
    need(gate.steps[sid]["status"] == "passed", "Incomplete upstream approval")


def _state(gate, **extra):
    current = next((s for s in gate.steps.values() if s["status"] != "passed"), None)
    return dict(status="pass", task_id=gate.plan["task_id"], revision=gate.plan["revision"],
                step=current["id"] if current else "released", state=current["status"] if current else "released",
                plan=sha(gate.plan_path), **extra)


def prepare(prior: Path, new: Path, snapshot: Path, author: str):
    """Revalidate the archived release before creating any part of the new run."""
    prior, new, snapshot = prior.resolve(), new.resolve(), snapshot.resolve(strict=True)
    _separate(prior, new)
    old = _workflow_gate(prior / PLAN)
    pub = _check_contract(old)
    need(isinstance(author, str) and author.strip() and
         author.casefold() not in {*READERS.values(), AUDITOR}, "Assign an independent drawing author")
    release = old.path(_one(old.steps["release"]["evidence"])).resolve()
    audit = old.path(read(release)["preservation_report"]["path"]).resolve()
    origin = prior / LAYOUT
    protected = [snapshot, prior / PLAN, release, audit, old.path(pub["source"]).resolve(),
                 old.path(pub["graph"]).resolve(), old.path(pub["final"]).resolve()]
    protected.extend(origin / name for name in (*BASE, "placements.json", "preview.pdf", "finalcheck.json",
                                                "native/proof/method.svg", "native/proof/lettering.json",
                                                "native/story.json", "native/intent.json", "native/reading.json"))
    pins = [_ref(path) for path in protected]
    verified = old.verify_release(workflow_snapshot=snapshot)
    _source_chain(prior, pub, read(audit))
    need(old.plan == read(prior / PLAN) and pins == [_ref(path) for path in protected],
         "Prior manuscript changed during release verification")
    plan = deepcopy(old.plan)
    plan.pop("amendments", None)
    plan["revision"] += 1
    plan["workflow"] = _ref(RULES)
    plan["authorization"] = dict(source="Redraw only the approved plate. Preserve the manuscript, "
                                 "signed blank, caption, location and scientific graph.",
                                 prior_run=str(prior), prior_release=verified["sha256"])
    batch = new.parent.parent / "batch.json"
    if new.parent.name == "jobs" and batch.exists():
        pins.append(_ref(batch))
        plan["authorization"]["batch"] = str(batch)
    steps = {s["id"]: s for s in plan["steps"]}
    for sid, step in steps.items():
        for key in ("begin", "finish", "reviews", "review", "failure_history", "attempt_history",
                    "reopen", "evidence"):
            step.pop(key, None)
        if sid not in UPSTREAM:
            step.pop("attempt", None)
        step["status"] = "planned"
    reflow = steps["reflow"]
    reflow["publications"][0].update(author=author, redesign=True)
    outputs = reflow["outputs"]
    old_focus = _one([v for v in outputs if v.startswith("../scratch/layout/native/ink/without-")])
    outputs[outputs.index(old_focus)] = "../scratch/layout/native/ink/without-witness.png"
    outputs.extend(f"../{LAYOUT}/{name}" for name in EXTRA)
    plan["scope"]["protected_inputs"].extend(pins)
    for step in steps.values():
        for out in step["outputs"]:
            need(new in (new / ".workflow" / out).resolve().parents, "Outputs must stay inside the new run")

    def skip_layout(path, names):
        return ["layout"] if Path(path) == prior / "scratch" else []

    for part in ("input", "scratch", ".workflow/checks", "withdrawn"):
        if (prior / part).is_dir():
            shutil.copytree(prior / part, new / part, ignore=skip_layout)
    write(new / PLAN, plan)
    gate = _workflow_gate(new / PLAN)
    gate.validate()
    for sid in UPSTREAM:
        _replay(old, gate, sid)
    gate.begin("reflow", reflow["owner"], [], [])
    folder = new / LAYOUT
    folder.mkdir()
    for name in BASE:
        shutil.copyfile(origin / name, folder / name)
    return _state(gate, prior_release=verified["sha256"], prior_svg=gate.key(pub["prior"]),
                  native=str(folder / "native"), roi=read(folder / "format.json")["roi"])


def _open(new):
    root = new.resolve(strict=True)
    gate = _workflow_gate(root / PLAN)
    gate.validate()
    pub = _check_contract(gate)
    folder = root / LAYOUT
    prior = Path(gate.plan["authorization"]["prior_run"]) / LAYOUT
    need(gate.key(pub["study"]) == str(folder / "native") and folder.resolve() == folder
         and root in Path(gate.key(pub["final"])).parents, "Revision paths escape their run")
    for name in BASE:
        need(sha(folder / name) == sha(prior / name), "Signed blank, caption or layout changed")
    need(sha(gate.path(pub["graph"])) == sha(prior.parents[1] / ".workflow" / pub["graph"]),
         "Scientific scope changed, rebuild the graph")
    return gate, folder, prior, pub


def status(new: Path):
    """A compact read-only progress summary. Release verification remains separate."""
    gate, _, _, _ = _open(new)
    return _state(gate)


def _batch(gate):
    path = gate.plan["authorization"].get("batch")
    if not path:
        return None
    job = gate.base.parent
    manifest = Path(path)
    need(job.parent.name == "jobs" and manifest == job.parent.parent / "batch.json"
         and _ref(manifest) in gate.plan["scope"]["protected_inputs"], "Unbound production job")
    return manifest.parent


def _actor(gate, role):
    batch = _batch(gate)
    if not batch:
        return {}
    from .production import current, join
    join(batch, gate.base.parent.name, role)
    return dict(physical_thread=current())


def _check_threads(gate, folder, audit=False):
    """Check identities against the actual reports before a placement or release."""
    batch = _batch(gate)
    if not batch:
        return
    from .production import binding_record
    files = dict(design="reflow-self.json", **{k: f"reflow-{v}.json" for k, v in READERS.items()})
    if audit:
        files["audit"] = f"patch-{AUDITOR}.json"
    unit = gate.base.parent.name
    workers = binding_record(batch / "batch.json", unit, (*files, "sketch"))["workers"]
    for role, name in files.items():
        path = folder / name
        need(read(path).get("physical_thread") == workers[role], "Physical worker mismatch for " + role)
        step = gate.steps["patch" if role == "audit" else "reflow"]
        if role == "design":
            ref = gate.check_receipt(step["finish"])["self_check"]
        else:
            receipt = step.get("reviews", {}).get(READERS.get(role, AUDITOR))
            if not receipt:
                continue
            ref = gate.check_receipt(receipt)["report"]
        need(ref == _ref(path), "Worker report differs from its signed receipt")
    story = read(folder / "native/story.json")
    need(workers["sketch"] == story["design"]["critique"]["reader"], "Sketch worker mismatch")


def _observations(notes, keys):
    need(isinstance(notes, dict) and set(notes) == set(keys), "Supply all assigned observations")
    concrete(notes, keys)


def _report(gate, sid, who, notes, evidence, row=None):
    step = gate.steps[sid]
    keys = step["reviewer_checks"].get(who, step["required_checks"])
    _observations(notes, keys)
    report = dict(task_id=gate.plan["task_id"], step_id=sid, attempt=step["attempt"],
                  reviewer=who, status="pass", artifact_hashes=gate.outputs(step),
                  checks=[dict(id=k, status="pass",
                               evidence=[dict(_ref(f), summary=notes[k]) for f in evidence[k]])
                          for k in keys])
    if row is not None:
        report["communication"] = {_one(step["publications"])["id"]: row}
    return report


def _store(path, data):
    """Make interrupted submissions retryable without overwriting a different read."""
    if path.exists():
        need(read(path) == data, f"Conflicting report already exists: {path}")
    else:
        write(path, data)


def _replace(path, data):
    """Update a draft only before author sign-off, never follow an existing link."""
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        if isinstance(data, bytes):
            staged.write_bytes(data)
        else:
            write(staged, data)
        staged.replace(path)


def _compare_native(folder, prior):
    current = folder / "native/proof/method.svg"
    previous = prior / "native/proof/method.svg"
    images, summary = probes(current.read_text(encoding="utf8"), ["witness"],
                             previous.read_text(encoding="utf8"))
    need(summary["shape_distance"] > .02, "Redraw the previously published geometry")
    _replace(folder / EXTRA[1], images["prior-blind.png"])
    _replace(folder / EXTRA[0], dict(summary, previous=_ref(previous), current=_ref(current),
                                    previous_blind=_ref(folder / EXTRA[1])))


def _render(folder, destination):
    cli("patch-pdf", "--source", folder / "blank.pdf", "--placements", folder / "placements.json",
        "--output", destination)


def _audit(gate, folder, prior, pdf, preview):
    """Link the old original-to-layout proof to a new blank-to-output comparison."""
    import fitz
    audit = folder / ("preview-audit" if preview else "audit")
    need(audit.resolve() == audit, "Invalid audit directory")
    cli("audit-preservation", "--source", folder / "blank.pdf", "--patched", pdf,
        "--placements", folder / "placements.json", "--out-dir", audit,
        "--task-id", gate.plan["task_id"], "--reviewer", "audit-preservation")
    qa = read(audit / "preservation.json")
    output = _one(qa["outputs"])
    checks = {c["id"]: c["status"] for c in output["checks"]}
    need(qa["status"] == "pass" and qa["source_sha256"] == sha(folder / "blank.pdf")
         and qa["placements_sha256"] == sha(folder / "placements.json")
         and output["sha256"] == sha(pdf) and len(checks) == 6 and set(checks.values()) == {"pass"},
         "Incomplete six-property preservation evidence")
    if not preview:
        gate.preservation(audit / "preservation.json")
    layout = read(folder / "layout.json")
    previous = read(prior / "finalcheck.json")
    need(qa["source_sha256"] == previous["base_sha"] == sha(prior / "blank.pdf")
         and layout["source"] == previous["source_sha256"] == sha(folder.parents[1] / "input/paper.pdf"),
         "New placement does not extend the signed manuscript layout")
    with fitz.open(pdf) as article:
        page = article[layout["anchor"] - 1]
        png = page.get_pixmap(dpi=144, alpha=False).tobytes("png")
    _replace(folder / ("candidate.png" if preview else "page.png"), png)
    check = dict(status="pass", source_sha256=layout["source"], base_sha=qa["source_sha256"],
                 pdf_hash=output["sha256"], fig=sha(folder / "native/proof/figure.pdf"),
                 prior_release=gate.plan["authorization"]["prior_release"],
                 signed_source_to_prior=_ref(prior / "finalcheck.json"),
                 signed_preview_sha256=previous["pdf_hash"], unchanged_layout=_ref(folder / "layout.json"),
                 blank_to_candidate=_ref(audit / "preservation.json"), checks=checks)
    _replace(folder / ("precheck.json" if preview else "finalcheck.json"), check)


def seal(new: Path, author_notes: dict):
    gate, folder, prior, pub = _open(new)
    step = gate.steps["reflow"]
    need(step["status"] == "in_progress", "Reflow must be in progress")
    _observations(author_notes, step["required_checks"])
    worker = _actor(gate, "design")
    native = folder / "native"
    need(read(native / "intent.json")["focus"] == "witness"
         and read(native / "story.json")["design"]["decision"]["author"] == pub["author"],
         "Use the assigned author and declared witness")
    _compare_native(folder, prior)
    manifest = read(prior / "placements.json")
    _one(manifest["placements"])["figure_sha256"] = sha(native / "proof/figure.pdf")
    _replace(folder / "placements.json", manifest)
    preview = folder / "preview.pdf"
    with TemporaryDirectory(dir=folder) as tmp:
        draft = Path(tmp) / "preview.pdf"
        _render(folder, draft)
        draft.replace(preview)
    _audit(gate, folder, prior, preview, True)
    evidence = dict(evidence=[native / "story.json", folder / EXTRA[0]],
                    caption=[folder / "layout.json"], legibility=[preview, folder / "candidate.png"],
                    flow=[folder / "precheck.json", folder / "format.json"])
    owner = step["owner"]
    path = folder / "reflow-self.json"
    _replace(path, dict(_report(gate, "reflow", owner, author_notes, evidence), **worker))
    gate.finish("reflow", owner, path)
    return _state(gate, preview_sha256=sha(preview))


def submit(new: Path, role: str, row: dict):
    """Bind a complete independent read unchanged. Never update the shared plan here."""
    need(role in READERS and isinstance(row, dict), "Supply a science or visual read")
    gate, folder, _, pub = _open(new)
    step = gate.steps["reflow"]
    need(step["status"] == "review_pending", "Only submit after the author has sealed the proof")
    worker = _actor(gate, role)
    who = READERS[role]
    blind = folder / f"{role}-blind.json"
    first, second = step["reviewer_checks"][who]
    notes = {first: row["evidence" if role == "science" else "encoding"],
             second: row["discussion"] + " " + row["format"]}
    observations = {key: row[key] for key in BLIND}
    verify_stage(gate, step, {"communication": {pub["id"]: row}}, who, True)
    if "batch" in gate.plan["authorization"]:
        need(blind.is_file(), "Record the blind observations before reading the paper")
    _store(blind, observations)
    evidence = {first: [blind, folder / "native/proof/figure.pdf", gate.path(pub["source"]),
                        folder / "native/story.json", folder / EXTRA[1]],
                second: [folder / "preview.pdf", folder / "candidate.png", folder / "format.json"]}
    report = dict(_report(gate, "reflow", who, notes, evidence, row), **worker)
    need(report["artifact_hashes"] == gate.check_receipt(step["finish"])["artifact_hashes"],
         "The submitted proof differs from the sealed one")
    path = folder / f"reflow-{who}.json"
    _store(path, report)
    return _state(gate, role=role, report=_ref(path))


def _patch_files(folder, final):
    audit = folder / "audit"
    return dict(placement=[final, folder / "page.png", audit / "figure_placement.json"],
                continuity=[folder / "finalcheck.json", audit / "preservation.json",
                            audit / "outside_roi_pixels.json"],
                references=[audit / "links_bookmarks_metadata_ids.json", folder / "finalcheck.json"])


def patch(new: Path):
    gate, folder, prior, pub = _open(new)
    review = gate.steps["reflow"]
    step = gate.steps["patch"]
    need(review["status"] in ("review_pending", "passed") and step["status"] in ("planned", "in_progress"),
         "Expected both independent reads before patching")
    reports = {who: folder / f"reflow-{who}.json" for who in READERS.values()}
    need(all(p.is_file() for p in reports.values()), "Both independent reports required")
    _check_threads(gate, folder)
    hashes = gate.outputs(review)
    for who, path in reports.items():
        gate.report(path, review, who, True, hashes)
    for who, path in reports.items():
        if who not in gate.steps["reflow"].get("reviews", {}):
            gate.review("reflow", who, path)
    owner = step["owner"]
    if step["status"] == "planned":
        gate.begin("patch", owner, [], [])
    else:
        gate.step("patch", owner, owner=True)
    _check_threads(gate, folder)
    final = Path(gate.key(pub["final"]))
    if not final.exists():
        _render(folder, final)
    need(sha(final) == sha(folder / "preview.pdf"), "Formal output differs from the reviewed PDF")
    _audit(gate, folder, prior, final, False)
    notes = dict(placement="Official PDF matches the jointly reviewed preview byte for byte.",
                 continuity="Signed blank unchanged. Six checks passed, including outside pixels at 144 and 300 DPI.",
                 references="Links, annotations, bookmarks, metadata and IDs match the approved blank.")
    report = folder / "patch-self.json"
    _replace(report, _report(gate, "patch", owner, notes, _patch_files(folder, final)))
    gate.finish("patch", owner, report)
    return _state(gate, final=_ref(final))


def finish(new: Path, notes: dict):
    """Register an independent auditor's findings, release and replay the release."""
    gate, folder, _, pub = _open(new)
    step = gate.steps["patch"]
    need(step["status"] in ("review_pending", "passed"), "Awaiting audited patch")
    worker = _actor(gate, "audit")
    final = Path(gate.key(pub["final"]))
    qa = folder / "audit/preservation.json"
    gate.preservation(qa)
    report = folder / f"patch-{AUDITOR}.json"
    _store(report, dict(_report(gate, "patch", AUDITOR, notes, _patch_files(folder, final)), **worker))
    _check_threads(gate, folder, audit=True)
    if step["status"] == "review_pending":
        gate.review("patch", AUDITOR, report)
    _check_threads(gate, folder, audit=True)
    release = gate.steps["release"]
    if release["status"] == "planned":
        out = Path(gate.key(_one(release["outputs"])))
        need(not out.exists(), "Refusing to overwrite a release")
        out.parent.mkdir(parents=True, exist_ok=True)
        gate.release("release", gate.plan["plan_owner"], out, qa)
    return _state(gate, verified=gate.verify_release(), final=_ref(final))
