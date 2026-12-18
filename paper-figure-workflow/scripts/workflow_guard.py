#!/usr/bin/env python3
"""Plan/receipt gate for cooperative agents; this is not an OS sandbox.

All paths may be absolute or relative to the Plan's directory. Directory grants
are explicit {"path": ..., "kind": "directory"}, or existing directories.
Checks attest file identity and evidence completeness, not scientific truth.
"""
from __future__ import annotations

import argparse
from copy import copy, deepcopy
from contextlib import contextmanager
from functools import wraps
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from datetime import datetime, timezone
from uuid import uuid4


class GateError(ValueError):
    pass


STATES = {"planned", "in_progress", "review_pending", "passed", "failed"}
MODES = {"figures_only", "standalone_figures", "manuscript_revision", "workflow_maintenance"}
DELIVERABLE_PARTITIONS = {"patched_paper", "figures", "editable_sources", "qa_and_advisory"}
STEP_RUNTIME = {"status", "attempt", "begin", "finish", "review", "reviews", "evidence",
                "failure_history", "attempt_history", "reopen"}
ATTEMPT_RECORDS = {"begin", "finish", "review", "reviews", "evidence", "reopen"}
PRESERVATION_CHECKS = {
    "glyphs_fonts_positions_colors",
    "captions_line_numbers_tables_layout",
    "links_bookmarks_metadata_ids",
    "original_objects_streams",
    "outside_roi_pixels",
    "figure_placement",
}


def need(condition, message):
    if not condition:
        raise GateError(message)


def digest(path):
    p = Path(path)
    need(p.is_file(), f"Missing file: {p}")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp-" + uuid4().hex)
    try:
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    finally:
        if tmp.exists():
            tmp.unlink()


def mutation(method):
    """Serialize mutations and reload before updating the shared Plan."""
    @wraps(method)
    def locked(self, *args, **kwargs):
        with self.transaction():
            return method(self, *args, **kwargs)
    return locked


class Gate:
    def __init__(self, plan_path):
        self.plan_path = Path(plan_path).absolute()
        self.base = self.plan_path.parent
        self.receipts = self.base / "receipts"
        self.set_plan(load_json(self.plan_path))

    def set_plan(self, plan):
        self.plan = plan
        self.steps = {s["id"]: s for s in plan.get("steps", [])}

    @contextmanager
    def transaction(self):
        # Lock the directory on POSIX: replacing the Plan doesn't replace the lock.
        # Windows byte-range locks need a stable file instead.
        if os.name == "nt":
            import msvcrt
            lock = self.receipts / ".guard.lock"
            self.write_allowed(lock)
            self.receipts.mkdir(parents=True, exist_ok=True)
            with lock.open("a+b") as stream:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    self.set_plan(load_json(self.plan_path))
                    yield
                finally:
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            descriptor = os.open(self.base, os.O_RDONLY)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX)
                self.set_plan(load_json(self.plan_path))
                yield
            finally:
                os.close(descriptor)

    def path(self, value):
        p = Path(value)
        return p.absolute() if p.is_absolute() else (self.base / p).absolute()

    def key(self, value):
        return str(self.path(value).resolve())

    def artifact_keys(self, hashes):
        result = {self.key(path): sha for path, sha in hashes.items()}
        need(len(result) == len(hashes), "Duplicate artifact paths")
        return result

    def allowed(self, value, grants):
        target = self.path(value).resolve()
        for grant in grants:
            if isinstance(grant, str):
                p = self.path(grant)
                directory = p.is_dir()
            else:
                p = self.path(grant["path"])
                directory = grant.get("kind") == "directory"
            real = p.resolve()
            if target == real or (directory and real in target.parents):
                return True
        return False

    def required(self, step):
        return step.get("required_checks", step.get("acceptance", []))

    def mode(self):
        return self.plan["scope"].get("mode", "figures_only")

    def figure_ids(self):
        figures = self.plan.get("figures", [])
        need(isinstance(figures, list) and all(isinstance(row, dict) for row in figures),
             "Plan figures must be a list of records")
        ids = [row.get("id", row.get("figure_id")) for row in figures]
        need(all(isinstance(value, str) and value.strip() for value in ids)
             and len(set(ids)) == len(ids), "Plan figure IDs must be unique and nonempty")
        return set(ids)

    def blocked_figures(self):
        rows = self.plan["scope"].get("blocked_figures", [])
        need(isinstance(rows, list), "blocked_figures must be a list")
        need(not rows or self.mode() == "figures_only", "blocked_figures requires figures_only")
        ids = set()
        for row in rows:
            need(isinstance(row, dict) and isinstance(row.get("figure_id"), str) and row["figure_id"].strip()
                 and row.get("status") == "blocked_missing_data" and str(row.get("reason", "")).strip(),
                 "Blocked figure needs figure_id, status blocked_missing_data and reason")
            need(row["figure_id"] not in ids, "Duplicate blocked figure")
            ids.add(row["figure_id"])
        if "figures" in self.plan:
            need(ids <= self.figure_ids(), "Blocked figure is absent from Plan figures")
        return rows

    def validate(self, verify_workflow=True, *, workflow_snapshot=None):
        p = self.plan
        need(p.get("schema_version") == 1, "Unsupported schema_version")
        revision = p.get("revision", 1)
        need(type(revision) is int and revision >= 1, "Invalid Plan revision")
        need(isinstance(p.get("task_id"), str) and p["task_id"].strip(), "task_id required")
        need(p.get("plan_owner"), "plan_owner required")
        need(isinstance(p.get("scope"), dict) and self.mode() in MODES, "Unsupported scope mode")
        profile = p.get("workflow_profile", "strict")
        need(profile in {"strict", "fast"}, "Unsupported workflow_profile; expected strict or fast")
        need(len(self.steps) == len(p.get("steps", [])) and self.steps, "Step IDs must be unique and nonempty")
        need(p.get("authorization", {}).get("source"), "User authorization source required")
        flow = p.get("workflow", {})
        need(flow.get("path") and flow.get("sha256"), "Pinned workflow path/hash required")
        if verify_workflow:
            need(digest(self.path(flow["path"])) == flow["sha256"], "Workflow changed; amend Plan and revalidate affected steps")
        protected = p["scope"].get("protected_inputs", [])
        need(protected, "protected_inputs must explicitly preserve the baseline")
        for item in protected:
            need(digest(self.path(item["path"])) == item["sha256"], f"Protected input changed: {item['path']}")
        self.blocked_figures()
        for sid, s in self.steps.items():
            need(re.fullmatch(r"[A-Za-z0-9_-]+", sid) is not None, f"Unsafe step ID: {sid}")
            need(s.get("owner") and s.get("status") in STATES, f"Invalid owner/state: {sid}")
            need(isinstance(s.get("outputs", []), list), f"outputs must be an array: {sid}")
            need(self.required(s), f"Acceptance checks required: {sid}")
            attempt = s.get("attempt", 1)
            need(type(attempt) is int and attempt >= 1, f"Invalid attempt: {sid}")
            required_reviewers = s.get("required_reviewers")
            if required_reviewers is not None:
                need(isinstance(required_reviewers, list) and required_reviewers
                     and all(isinstance(v, str) and v.strip() and v != s["owner"] for v in required_reviewers)
                     and len(set(required_reviewers)) == len(required_reviewers),
                     f"Required reviewers must be unique, nonempty and independent: {sid}")
            review_checks = s.get("reviewer_checks", {})
            need(isinstance(review_checks, dict) and set(review_checks) <= set(required_reviewers or []),
                 f"Reviewer checks require assigned required reviewers: {sid}")
            for names in review_checks.values():
                need(isinstance(names, list) and names and set(names) <= set(self.required(s)),
                     f"Reviewer check IDs must be required acceptance checks: {sid}")
            if required_reviewers:
                covered = {c for agent in required_reviewers for c in review_checks.get(agent, self.required(s))}
                need(set(self.required(s)) == covered, f"Required checks lack independent reviewer coverage: {sid}")
            if s.get("deterministic_gate"):
                need(s.get("deterministic_gate") is True, f"deterministic_gate must be boolean true: {sid}")
                need(profile == "fast", f"deterministic_gate requires workflow_profile 'fast': {sid}")
                need(not s.get("mechanism_reviews") and not s.get("figure_reviews")
                     and sid not in {"mechanism", "canvas", "release"},
                     f"Scientific mechanism and final figure reviews require independent reviewers: {sid}")
                need(not required_reviewers, f"deterministic_gate step cannot also require independent reviewers: {sid}")
            if s.get("figure_reviews"):
                required_new = {"connector_semantics", "visual_inventory", "beautification_comparison", "icon_enrichment"}
                need(isinstance(s["figure_reviews"], list) and required_new <= set(self.required(s)),
                     f"Figure review contract lacks required checks: {sid}")
                need(len(required_reviewers or []) >= 2,
                     f"Final figure needs two independent science and visual reviewers: {sid}")
                science_checks = {"connector_semantics"}
                visual_checks = {"visual_inventory", "beautification_comparison", "icon_enrichment"}
                if self.plan.get("figure_review_contract_version", 1) >= 2:
                    science_checks |= {"mechanism_completeness", "dependency_coverage"}
                    visual_checks |= {"art_direction", "visual_slot_fulfillment"}
                    need((science_checks | visual_checks) <= set(self.required(s)),
                         "Canvas lacks source completeness or whole-figure art checks")
                assigned = {r: set(review_checks.get(r, self.required(s))) for r in required_reviewers}
                need(any(a != b and science_checks <= assigned[a] and visual_checks <= assigned[b]
                         for a in required_reviewers for b in required_reviewers),
                     f"Final figure needs distinct science and visual check coverage: {sid}")
                scenes = []
                for row in s["figure_reviews"]:
                    need(isinstance(row, dict) and row.get("scene") and row.get("figure"), "Figure review needs scene and final PNG paths")
                    scenes.append(self.key(row["scene"]))
                    need(all(self.key(row[key]) in {self.key(v) for v in s.get("outputs", [])} for key in ("scene", "figure")),
                         "Reviewed scene/figure must be declared step outputs")
                need(len(scenes) == len(set(scenes)), "Duplicate figure review scene")
            for dep in s.get("depends_on", []):
                need(dep in self.steps and dep != sid, f"Invalid dependency: {sid}/{dep}")
            for out in s.get("outputs", []):
                self.write_allowed(out)
            for out in s.get("deletes", []):
                self.delete_allowed(out)
        visiting, visited = set(), set()
        def visit(sid):
            need(sid not in visiting, "Dependency cycle")
            if sid in visited:
                return
            visiting.add(sid)
            for dep in self.steps[sid].get("depends_on", []):
                visit(dep)
            visiting.remove(sid)
            visited.add(sid)
        for sid in self.steps:
            visit(sid)
        version = p.get("figure_review_contract_version")
        need(version is None or (type(version) is int and version in {1, 2}), "Unsupported figure review contract version")
        rules = Path(workflow_snapshot) if workflow_snapshot is not None else self.path(p["workflow"]["path"])
        if workflow_snapshot is not None:
            need(digest(rules) == flow["sha256"], "Archived rules do not match the originally signed workflow")
        workflow_text = rules.read_text(encoding="utf-8")
        header = workflow_text.split("---", 2)[1] if workflow_text.startswith("---") else ""
        strict_pages = bool(re.search(r"^\s+delivery_page_contract:\s*1\s*$", header, re.M))
        for stage in self.steps.values():
            pages=stage.get("delivery_pages",[])
            outputs={self.path(x).resolve() for x in stage.get("outputs",[])}
            if not pages and not strict_pages:
                continue
            need(isinstance(pages,list) and len(set(pages))==len(pages),"Invalid page manifest list")
            tracked=set()
            for entry in pages:
                path=self.path(entry).resolve()
                need(path.name=="page.json","Expected page.json from compose-page")
                tracked.update(path.with_name(n) for n in ("page.json","comparison.pdf","comparison.html","page.png"))
            need(tracked<=outputs, "Declare every reviewed page, preview and manifest as outputs")
            need(not any(path.name.lower() in {"comparison.pdf","comparison.html"} and path not in tracked
                         for path in outputs), "Comparison outputs require whole-page evidence")
            if pages:
                reviewers=stage.get("required_reviewers",[])
                need(len(reviewers)>=2 and not stage.get("deterministic_gate")
                     and all("whole_page" in stage.get("reviewer_checks",{}).get(a,self.required(stage))
                             for a in reviewers), "Whole-page check requires two independent readers")
        self.print_read = bool(re.search(r"^\s+print_read_contract:\s*1\s*$", header, re.M))
        self.design_contract = bool(re.search(r"^\s+design_contract:\s*1\s*$", header, re.M))
        self.art_proof = bool(re.search(r"^\s+art_proof_contract:\s*1\s*$", header, re.M))
        self.composition = bool(re.search(r"^\s+composition_contract:\s*1\s*$", header, re.M))
        self.narrative = bool(re.search(r"^\s+narrative_contract:\s*1\s*$", header, re.M))
        self.flow = bool(re.search(r"^\s+flow_contract:\s*1\s*$", header, re.M))
        self.studio = bool(re.search(r"^\s+studio_contract:\s*1\s*$", header, re.M))
        self.communicate = bool(re.search(r"^\s+communication_contract:\s*1\s*$", header, re.M))
        self.publications = {}
        if self.communicate:
            root = str(Path(__file__).resolve().parents[2])
            if root not in sys.path:
                sys.path.insert(0, root)
            try:
                from harness.communication import declared
                self.publications = declared(self)
            except (ImportError, KeyError, TypeError, ValueError, OSError, AttributeError) as error:
                raise GateError(f"Communication plan failed: {error}") from error
        self.require_explanation = bool(re.search(r"^\s+explanation_contract:\s*1\s*$", header, re.M))
        mandated = re.search(r"^\s+figure_review_contract_version:\s*([12])\s*$", header, re.M)
        if mandated and self.mode() in {"figures_only", "standalone_figures", "manuscript_revision"}:
            need(version == int(mandated[1]), f"Current workflow requires figure_review_contract_version: {mandated[1]}; amend legacy work before continuing")
        if version in {1, 2} and self.mode() in {"figures_only", "standalone_figures", "manuscript_revision"}:
            all_blocked = bool(p.get("figures")) and len(self.blocked_figures()) == len(p["figures"])
            survey_only = not p.get("figures") and set(self.steps) <= {"doctor", "survey"}
            need(all_blocked or survey_only or any(s.get("figure_reviews") for s in self.steps.values()), "New figure plans require semantic and comprehensive visual review contracts")
            if p.get("figures") and not all_blocked:
                active = self.figure_ids() - {v["figure_id"] for v in self.blocked_figures()}
                ids = [v.get("figure_id") for s in self.steps.values() for v in s.get("figure_reviews", [])]
                need(len(ids) == len(set(ids)) and set(ids) == active, "Every active figure requires its own unique review contract")
                if version == 2:
                    self.validate_planning_order(active)
        return p

    def validate_planning_order(self, active):
        """A canvas cannot stand in for an independently approved source graph."""
        fast_mode = self.plan.get("workflow_profile", "strict") == "fast"
        def producers(field, artifact, checks, allow_deterministic=False):
            result = {}
            for sid, step in self.steps.items():
                for row in step.get(field, []):
                    need(row.get("figure_id") in active and row["figure_id"] not in result,
                         f"Missing/duplicate active figure in {field}")
                    need(row.get(artifact) and self.key(row[artifact]) in {self.key(v) for v in step.get("outputs", [])},
                         f"{artifact} must be a declared step output")
                    has_gate = bool(step.get("required_reviewers")) or (allow_deterministic and fast_mode and step.get("deterministic_gate") is True)
                    need(set(checks) <= set(self.required(step)) and has_gate,
                         f"{field} needs independent required checks")
                    result[row["figure_id"]] = (sid, row)
            need(set(result) == active, f"Every figure needs source-first {field}")
            return result
        ms = producers("mechanism_reviews", "mechanism", {"source_reconstruction", "mechanism_completeness", "dependency_coverage"})
        bs = producers("blueprint_contracts", "blueprint", {"semantic_layout", "art_direction", "visual_slot_reservation"}, allow_deterministic=True)
        def ancestors(sid):
            found=set(); todo=list(self.steps[sid].get("depends_on", []))
            while todo:
                item=todo.pop()
                if item not in found:
                    found.add(item); todo.extend(self.steps[item].get("depends_on", []))
            return found
        for fid, (sid, b) in bs.items():
            source_sid, mechanism = ms[fid]
            need(source_sid != sid and source_sid in ancestors(sid), "Mechanism review must pass before layout/art blueprint begins")
            need(self.key(b.get("mechanism", "")) == self.key(mechanism["mechanism"]), "Blueprint changed its source mechanism")
        for sid, step in self.steps.items():
            for row in step.get("figure_reviews", []):
                fid=row["figure_id"]; design_sid,b=bs[fid]
                need(design_sid != sid and design_sid in ancestors(sid), "Approved semantic/art blueprint must precede canvas")
                need(all(self.key(row.get(k,"")) == self.key(b[k]) for k in ("mechanism","blueprint")), "Canvas must bind its approved mechanism and blueprint")
                need({"mechanism_completeness","dependency_coverage","art_direction","visual_slot_fulfillment"} <= set(self.required(step)), "Canvas lacks source completeness or whole-figure art checks")

    def write_allowed(self, value):
        target = self.path(value).resolve()
        for item in self.plan["scope"].get("protected_inputs", []):
            protected = self.path(item["path"]).resolve()
            alias = target.exists() and protected.exists() and target.samefile(protected)
            need(not alias and target != protected and target not in protected.parents, f"Cannot write protected input or its ancestor: {value}")
        need(self.allowed(value, self.plan["scope"].get("allowed_write_paths", [])), f"Write outside allowlist: {value}")

    def delete_allowed(self, value):
        target = self.path(value).resolve()
        for item in self.plan["scope"].get("protected_inputs", []):
            protected = self.path(item["path"]).resolve()
            alias = target.exists() and protected.exists() and target.samefile(protected)
            need(not alias and target != protected and target not in protected.parents, f"Cannot delete protected input or its ancestor: {value}")
        need(self.allowed(value, self.plan["scope"].get("allowed_delete_paths", [])), f"Delete outside allowlist: {value}")

    def step(self, sid, agent=None, owner=False):
        need(sid in self.steps, f"Unknown step: {sid}")
        s = self.steps[sid]
        if owner:
            need(s["owner"] == agent, f"Agent is not step owner: {sid}")
        for dep in s.get("depends_on", []):
            need(self.steps[dep]["status"] == "passed", f"Dependency not passed: {sid}/{dep}")
            self.verify_passed(self.steps[dep])
        return s

    def contract(self, step):
        fields = {k: v for k, v in step.items() if k not in STEP_RUNTIME}
        stable = {"task_id": self.plan["task_id"], "workflow": self.plan["workflow"], "scope": self.plan["scope"], "authorization": self.plan["authorization"], "step": fields}
        reserved = {"schema_version", "task_id", "plan_owner", "bootstrap", "workflow", "scope",
                    "authorization", "steps", "revision", "amendments"}
        details = {k: v for k, v in self.plan.items() if k not in reserved}
        if step.get("id") in {"doctor", "survey"}:
            # Preflight survey binds source/workflow/scope, not downstream measured figures added by amend.
            details = {k: v for k, v in details.items() if k not in {"figures", "tools"}}
        if details:
            stable["plan_details"] = details
        return hashlib.sha256(json.dumps(stable, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def receipt(self, sid, event, data):
        # The gate may only write its Plan and receipt ledger inside allowed paths.
        self.write_allowed(self.plan_path)
        target = self.receipts / (sid + "-" + event + "-" + uuid4().hex + ".json")
        self.write_allowed(target)
        obj = {"task_id": self.plan["task_id"], "step_id": sid, "event": event, "recorded_at": datetime.now(timezone.utc).isoformat(), **data}
        save_json(target, obj)
        return {"path": str(target), "sha256": digest(target)}

    def check_receipt(self, record):
        need(record and digest(self.path(record["path"])) == record["sha256"], "Receipt missing or modified")
        return load_json(self.path(record["path"]))

    def step_receipt(self, record, step, event):
        receipt = self.check_receipt(record)
        need(receipt.get("task_id") == self.plan["task_id"] and receipt.get("step_id") == step["id"]
             and receipt.get("event") == event and receipt.get("attempt", 1) == step.get("attempt", 1),
             f"Receipt task, step, event or attempt mismatch: {step['id']}/{event}")
        return receipt

    def assigned_reviewers(self, step):
        if step.get("required_reviewers"):
            return set(step["required_reviewers"])
        assigned = set(step.get("reviewers", []))
        assigned.update(s["owner"] for s in self.steps.values() if step["id"] in s.get("review_targets", []))
        return assigned

    def independent_reviewer(self, step, agent):
        need(agent != step["owner"], "Independent review cannot be author self-review")
        assigned = self.assigned_reviewers(step)
        need(not assigned or agent in assigned, "Reviewer is not assigned by the Plan")

    def outputs(self, step):
        out = {}
        for value in step.get("outputs", []):
            self.write_allowed(value)
            out[self.key(value)] = digest(self.path(value))
        return out

    def evidence(self, check):
        values = check.get("evidence")
        need(isinstance(values, list) and values, f"Check has no evidence: {check.get('id')}")
        for e in values:
            need(isinstance(e, dict) and e.get("path") and e.get("sha256") and str(e.get("summary", "")).strip(), "Evidence needs path, sha256 and specific summary")
            target = self.path(e["path"])
            need(target.is_file() and target.stat().st_size > 0, f"Evidence empty/missing: {target}")
            need(digest(target) == e["sha256"], f"Evidence changed: {target}")

    def report_identity(self, report_path, step, agent):
        r = load_json(self.path(report_path))
        need(r.get("task_id") == self.plan["task_id"] and r.get("step_id") == step["id"], "Report task/step mismatch")
        need(r.get("reviewer") == agent, "Report reviewer must match declared agent")
        got_attempt = r.get("attempt", 1)
        need(type(got_attempt) is int and got_attempt == step.get("attempt", 1), "Report attempt does not match current attempt")
        return r

    def report(self, report_path, step, agent, independent, artifacts):
        r = self.report_identity(report_path, step, agent)
        if independent:
            self.independent_reviewer(step, agent)
            required = step.get("reviewer_checks", {}).get(agent, self.required(step))
        else:
            need(agent == step["owner"], "Self-check must be by step owner")
            required = self.required(step)
        need(r.get("status") == "pass", "Report is not pass")
        got = self.artifact_keys(r.get("artifact_hashes", {}))
        need(got == artifacts, "Report artifact hashes do not match the current step outputs")
        checks = r.get("checks", [])
        need(isinstance(checks, list) and checks, "Empty all-PASS report rejected")
        ids = [c.get("id") for c in checks]
        need(len(ids) == len(set(ids)) and all(ids), "Check IDs must be unique")
        need(set(required) <= set(ids), "Missing required acceptance checks")
        for c in checks:
            need(c.get("status") in {"pass", "not_applicable"}, "FAIL/PENDING check cannot be released")
            if c["status"] == "not_applicable":
                need(c["id"] in step.get("allow_not_applicable", []) and str(c.get("reason", "")).strip(), "N/A needs an explicit Plan allowance and reason")
            self.evidence(c)
        if self.communicate and step.get("publications"):
            try:
                from harness.communication import verify_stage
                verify_stage(self, step, r, agent, independent)
            except (KeyError, ValueError, TypeError, OSError, AttributeError, IndexError, RuntimeError, StopIteration) as error:
                raise GateError(f"Publication proof failed: {error}") from error
        self.scene_output_coverage(step)
        self.delivery_page_reports(step,checks)
        self.planning_reports(step, r, agent)
        self.figure_review_reports(s=step, report=r, reviewer=agent, required=required)
        return r

    def delivery_page_reports(self, step, checks):
        pages=step.get("delivery_pages")
        if not pages:
            return
        check=next((row for row in checks if row["id"]=="whole_page"),{})
        need(check.get("status")=="pass","Review the visible page as a whole")
        seen={self.path(row["path"]).resolve() for row in check["evidence"]}
        root=Path(__file__).resolve().parents[2]
        if str(root) not in sys.path:
            sys.path.insert(0,str(root))
        try:
            from harness.delivery_page import verify
            for entry in pages:
                path=self.path(entry).resolve()
                need({path.with_name(n) for n in ("comparison.pdf","comparison.html")}<=seen,
                     "Inspect and cite both the final PDF and HTML sheet")
                verify(path)
        except (ImportError, OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
            raise GateError(f"Delivery page check failed: {error}") from error

    def planning_reports(self, step, report, reviewer):
        if not (step.get("mechanism_reviews") or step.get("blueprint_contracts")):
            return
        root = Path(__file__).resolve().parents[2]
        if str(root) not in sys.path: sys.path.insert(0, str(root))
        from harness.mechanism_contracts import validate_mechanism_review, validate_blueprint
        from harness.review_contracts import checked_ref
        proofs = {(self.key(e["path"]),e["sha256"]) for c in report["checks"] for e in c["evidence"]}
        bound = {self.key(v["mechanism"]):v for v in report.get("mechanism_reviews", [])}
        need(len(bound) == len(report.get("mechanism_reviews",[])) == len(step.get("mechanism_reviews",[])), "Missing source-first mechanism review report")
        try:
            protected={self.key(v["path"]):v["sha256"] for v in self.plan["scope"]["protected_inputs"]}
            for contract in step.get("mechanism_reviews", []):
                row=bound.get(self.key(contract["mechanism"]),{})
                need(row.get("review") and (self.key(row["review"]),digest(self.path(row["review"]))) in proofs, "Mechanism review must be hash-bound in evidence")
                validate_mechanism_review(self.path(contract["mechanism"]),self.path(row["review"]),reviewer)
                mechanism=load_json(self.path(contract["mechanism"]))
                need(mechanism["figure_id"] == contract["figure_id"], "Source mechanism targets another Plan figure")
                for source in mechanism["sources"]:
                    path=checked_ref(source,self.path(contract["mechanism"]).parent)
                    need(protected.get(str(path)) == source["sha256"], "Mechanism source is not a protected original evidence file")
            for contract in step.get("blueprint_contracts", []):
                b,_=validate_blueprint(self.path(contract["blueprint"]))
                if self.require_explanation:
                    need("explanation" in b, "Current workflow requires an explanation design in the blueprint")
                need(b["figure_id"] == contract["figure_id"], "Art blueprint targets another Plan figure")
                checked_ref(b["mechanism"], self.path(contract["blueprint"]).parent,self.path(contract["mechanism"]))
        except (ValueError,OSError,KeyError,TypeError) as error:
            raise GateError(f"Source-first planning contract failed: {error}") from error

    def scene_output_coverage(self, step):
        if self.plan.get("figure_review_contract_version") not in {1,2} or self.mode() == "workflow_maintenance":
            return
        own = {self.key(row[key]) for row in step.get("figure_reviews", [])
               for key in ("scene", "baseline_scene") if row.get(key)}
        approved = {digest(self.path(row["scene"])) for s in self.steps.values() if s["status"] == "passed"
                    for row in s.get("figure_reviews", [])}
        for value in step.get("outputs", []):
            path = self.path(value)
            if path.suffix.lower() != ".json":
                continue
            data = load_json(path)
            if isinstance(data, dict) and "canvas_pt" in data and ("objects" in data or "groups" in data):
                need(self.key(value) in own or digest(path) in approved,
                     f"Scientific scene output has no approved figure review: {value}")

    def figure_review_reports(self, s, report, reviewer, required):
        contracts = s.get("figure_reviews", [])
        if not contracts:
            return
        root = Path(__file__).resolve().parents[2]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from harness.review_contracts import validate_bundle
        from harness.mechanism_contracts import ART_CHECKS, SCIENCE_CHECKS, validate_scene_contract

        rows = report.get("figure_reviews", [])
        need(isinstance(rows, list) and len(rows) == len(contracts), "Missing structured per-figure reviews")
        bound = {self.key(v["scene"]): v for v in rows}
        need(len(bound) == len(rows) and set(bound) == {self.key(v["scene"]) for v in contracts}, "Figure review scene set mismatch")
        for contract in contracts:
            row = bound[self.key(contract["scene"])]
            need(self.key(row.get("figure", "")) == self.key(contract["figure"]), "Figure review PNG mismatch")
            evidence = {(self.key(e["path"]), e["sha256"]) for c in report["checks"] for e in c["evidence"]}
            if contract.get("format") == "plate":
                from harness.figures import verify_plate
                try:
                    verify_plate(self, s, contract, row, reviewer, evidence)
                except (ValueError, TypeError, KeyError, OSError) as error:
                    raise GateError(f"Plate review failed: {error}") from error
                continue
            proof_fields = []
            if "connector_semantics" in required or set(required) & SCIENCE_CHECKS:
                proof_fields.append("semantic_review")
            if set(required) & ({"visual_inventory", "beautification_comparison", "icon_enrichment"} | ART_CHECKS):
                proof_fields.append("visual_review")
            for field in proof_fields:
                need(row.get(field) and (self.key(row[field]), digest(self.path(row[field]))) in evidence,
                     f"Structured {field} must be hash-bound in check evidence")
            try:
                if self.plan.get("figure_review_contract_version") == 2:
                    if self.communicate and reviewer != s["owner"]:
                        from harness.communication import verify_canvas
                        try:
                            need(len(proof_fields)==1, "Separate scientific and visual readers required")
                            role = "science" if proof_fields[0]=="semantic_review" else "visual"
                            verify_canvas(self, contract, report, reviewer, role, s["owner"])
                        except (KeyError, ValueError, TypeError, OSError, AttributeError) as error:
                            raise GateError(f"Independent ink read failed: {error}") from error
                    scene,_,mechanism=validate_scene_contract(self.path(contract["scene"]),final=True)
                    need(mechanism["figure_id"] == contract["figure_id"], "Final scene targets another Plan figure")
                    for key in ("mechanism","blueprint"):
                        checked = scene["scientific_contract"][key]
                        need((self.path(contract["scene"]).parent / checked["path"]).resolve() == self.path(contract[key]).resolve(), "Final scene substituted its approved source planning contract")
                if row.get("visual_review"):
                    visual_path = self.path(row["visual_review"])
                    visual = load_json(visual_path)
                    for key, report_key in (("baseline_scene", "baseline_scene"), ("before_figure", "before_figure")):
                        if contract.get(key):
                            proof = visual.get(report_key, {})
                            need(proof.get("path") and (visual_path.parent / proof["path"]).resolve() == self.path(contract[key]).resolve(),
                                 f"Visual review must use the declared {key}")
                validate_bundle(self.path(contract["scene"]), self.path(contract["figure"]), reviewer, required,
                                self.path(row["semantic_review"]) if row.get("semantic_review") else None,
                                self.path(row["visual_review"]) if row.get("visual_review") else None)
            except (ValueError, OSError, KeyError, TypeError) as error:
                raise GateError(f"Figure review contract failed: {error}") from error

    def preflight(self, s, writes, deletes):
        proposed = writes or s.get("outputs", [])
        for value in proposed:
            self.write_allowed(value)
            need(self.allowed(value, s.get("outputs", [])), f"Write not assigned to this step: {value}")
        for value in deletes:
            self.delete_allowed(value)
            need(self.allowed(value, s.get("deletes", [])), f"Delete not assigned to this step: {value}")
        return {"writes": [self.key(v) for v in proposed], "deletes": [self.key(v) for v in deletes]}

    def begin_attempt(self, s, agent, preflight):
        s.setdefault("attempt", 1)
        s["begin"] = self.receipt(s["id"], "begin", {"agent": agent, "attempt": s["attempt"],
                                                    "contract_sha256": self.contract(s), **preflight})
        s["status"] = "in_progress"

    @mutation
    def begin(self, sid, agent, writes, deletes):
        self.validate()
        s = self.step(sid, agent, owner=True)
        need(s["status"] in {"planned", "in_progress"}, "Step cannot begin in current state")
        # A retry before finish is a new preflight, not permission to enlarge scope.
        self.begin_attempt(s, agent, self.preflight(s, writes, deletes))
        save_json(self.plan_path, self.plan)
        return s["begin"]

    @mutation
    def finish(self, sid, agent, self_check):
        self.validate()
        s = self.step(sid, agent, owner=True)
        need(s["status"] == "in_progress", "Step is not in progress")
        begin = self.step_receipt(s.get("begin"), s, "begin")
        need(begin["contract_sha256"] == self.contract(s), "Plan contract changed since begin; explicit revalidation required")
        for value in s.get("outputs", []):
            need(self.key(value) in {self.key(v) for v in begin["writes"]}, "Output was not preflighted")
        for value in s.get("deletes", []):
            need(self.key(value) in {self.key(v) for v in begin["deletes"]} and not self.path(value).exists() and not self.path(value).is_symlink(), "Planned deletion not preflighted/completed")
        artifacts = self.outputs(s)
        self.report(self_check, s, agent, False, artifacts)
        extra = {"gate_mode": "deterministic_cli"} if s.get("deterministic_gate") else {}
        s["finish"] = self.receipt(sid, "finish", {"agent": agent, "attempt": s.get("attempt", 1), "contract_sha256": self.contract(s), "artifact_hashes": artifacts, "self_check": {"path": self.key(self_check), "sha256": digest(self.path(self_check))}, **extra})
        s["status"] = "passed" if s.get("deterministic_gate") else "review_pending"
        save_json(self.plan_path, self.plan)
        return s["finish"]

    def verify_finished(self, s, artifacts):
        finish = self.step_receipt(s.get("finish"), s, "finish")
        need(finish["contract_sha256"] == self.contract(s), "Plan contract changed since finish")
        need(artifacts == self.artifact_keys(finish["artifact_hashes"]), "Artifacts changed since self-check")
        self.check_receipt(finish["self_check"])
        self.report(finish["self_check"]["path"], s, s["owner"], False, artifacts)
        return finish

    def verify_review(self, s, record, artifacts, agent=None):
        review = self.step_receipt(record, s, "review")
        need(agent is None or review["agent"] == agent, "Reviewer receipt identity mismatch")
        need(review["contract_sha256"] == self.contract(s), f"Stale Plan contract: {s['id']}")
        need(artifacts == self.artifact_keys(review["artifact_hashes"]), f"Stale artifact hash: {s['id']}")
        self.check_receipt(review["report"])
        self.report(review["report"]["path"], s, review["agent"], True, artifacts)
        return review

    @mutation
    def review(self, sid, agent, report_path):
        self.validate()
        s = self.step(sid)
        need(s["status"] == "review_pending", "Step has not entered review_pending")
        artifacts = self.outputs(s)
        self.verify_finished(s, artifacts)
        self.report(report_path, s, agent, True, artifacts)
        required = s.get("required_reviewers")
        if required:
            reviews = s.setdefault("reviews", {})
            need(agent not in reviews, "Reviewer already signed the current attempt")
            need(set(reviews) <= set(required), "Unexpected reviewer receipt")
            for reviewer, record in reviews.items():
                self.verify_review(s, record, artifacts, reviewer)
        record = self.receipt(sid, "review", {"agent": agent, "attempt": s.get("attempt", 1), "contract_sha256": self.contract(s), "report": {"path": self.key(report_path), "sha256": digest(self.path(report_path))}, "artifact_hashes": artifacts})
        if required:
            reviews[agent] = record
            if set(reviews) == set(required):
                s["status"] = "passed"
        else:
            s["review"] = record
            s["status"] = "passed"
        save_json(self.plan_path, self.plan)
        return record

    @mutation
    def fail(self, sid, agent, report_path):
        self.validate()
        s = self.step(sid)
        need(s["status"] in {"in_progress", "review_pending"}, "Step cannot fail in current state")
        if agent != s["owner"]:
            self.independent_reviewer(s, agent)
        marker = "begin" if s["status"] == "in_progress" else "finish"
        prior = self.step_receipt(s.get(marker), s, marker)
        need(prior["contract_sha256"] == self.contract(s), "Plan contract changed before failure report")
        report = self.report_identity(report_path, s, agent)
        need(report.get("status") == "fail", "Failure report needs status fail")
        checks = report.get("checks", [])
        need(isinstance(checks, list) and checks, "Failure report needs a failed check")
        ids = [c.get("id") for c in checks]
        need(all(ids) and len(set(ids)) == len(ids), "Check IDs must be unique")
        failed = [c for c in checks if c.get("status") == "fail"]
        need(failed, "Failure report needs a failed check")
        for check in failed:
            self.evidence(check)
        for path, sha in self.artifact_keys(report.get("artifact_hashes", {})).items():
            need(path in {self.key(v) for v in s.get("outputs", [])} and digest(path) == sha,
                 "Failure report artifact hash is stale or outside this step")
        record = self.receipt(sid, "fail", {"agent": agent, "attempt": s.get("attempt", 1),
                                           "previous_status": s["status"], "contract_sha256": self.contract(s),
                                           "report": {"path": self.key(report_path), "sha256": digest(self.path(report_path))},
                                           "report_snapshot": report})
        s.setdefault("failure_history", []).append(record)
        s["status"] = "failed"
        save_json(self.plan_path, self.plan)
        return record

    def archive_attempt(self, step, reason, event):
        current = {field: step.pop(field) for field in sorted(ATTEMPT_RECORDS) if field in step}
        if step["status"] != "planned" or current:
            step.setdefault("attempt_history", []).append({"attempt": step.get("attempt", 1),
                                                           "status": step["status"],
                                                           "reason": reason, "event": event, **current})
            step["attempt"] = step.get("attempt", 1) + 1

    def verify_failure_history(self, step):
        for record in step.get("failure_history", []):
            receipt = self.check_receipt(record)
            need(receipt.get("task_id") == self.plan["task_id"] and receipt.get("step_id") == step["id"]
                 and receipt.get("event") == "fail" and 1 <= receipt.get("attempt", 0) <= step.get("attempt", 1),
                 f"Invalid failure receipt in history: {step['id']}")

    @mutation
    def reopen(self, sid, agent, reason=None, writes=(), deletes=()):
        self.validate()
        s = self.step(sid, agent, owner=True)
        need(s["status"] in {"failed", "review_pending"}, "Step cannot reopen in current state")
        if s["status"] == "failed":
            need(s.get("failure_history"), "Failed step is missing its failure receipt")
        self.verify_failure_history(s)
        if s["status"] == "review_pending":
            self.step_receipt(s.get("finish"), s, "finish")
        preflight = self.preflight(s, writes, deletes)
        reason = reason or "Repeat the step after failed or incomplete review"
        previous = s["status"]
        self.archive_attempt(s, reason, "reopen")
        s["reopen"] = self.receipt(sid, "reopen", {"agent": agent, "attempt": s["attempt"],
                                                  "previous_status": previous, "reason": reason,
                                                  "failure_history": s.get("failure_history", [])})
        self.begin_attempt(s, agent, preflight)
        save_json(self.plan_path, self.plan)
        return {"attempt": s["attempt"], "receipt": s["reopen"], "preflight": s["begin"]}

    @mutation
    def amend(self, agent, reason, invalidate, changes=None, refresh_workflow=False):
        self.validate(verify_workflow=False)
        self.write_allowed(self.plan_path)
        need(agent == self.plan["plan_owner"], "Only Plan owner may amend")
        need(isinstance(reason, str) and reason.strip(), "Amendment reason required")
        changes = {} if changes is None else changes
        locked_fields = {"schema_version", "task_id", "plan_owner", "revision", "amendments", "bootstrap"}
        need(isinstance(changes, dict) and not (locked_fields & set(changes)), "Amendment changes Plan identity or runtime")
        candidate = copy(self)
        candidate.set_plan(deepcopy(self.plan))
        updates = changes.get("steps", {})
        need(isinstance(updates, dict), "Amendment steps must be keyed by step ID")
        for key, value in changes.items():
            if key == "steps":
                continue
            if key in {"scope", "workflow", "authorization"}:
                need(isinstance(value, dict), f"Amendment {key} must be an object")
                candidate.plan[key].update(value)
            else:
                candidate.plan[key] = deepcopy(value)
        for sid, values in updates.items():
            need(isinstance(values, dict) and not (set(values) & (STEP_RUNTIME | {"id"})),
                 f"Amendment cannot edit step identity or runtime: {sid}")
            if sid in candidate.steps:
                candidate.steps[sid].update(values)
            else:
                step = {"id": sid, "status": "planned", **values}
                candidate.plan["steps"].append(step)
                candidate.steps[sid] = step
        if refresh_workflow:
            flow = candidate.plan["workflow"]
            flow["sha256"] = digest(candidate.path(flow["path"]))
        protected = {(self.key(v["path"]), v["sha256"]) for v in self.plan["scope"]["protected_inputs"]}
        revised = {(candidate.key(v["path"]), v["sha256"]) for v in candidate.plan["scope"]["protected_inputs"]}
        need(protected <= revised, "Amendment cannot remove or replace a protected baseline")
        candidate.validate()
        candidate.write_allowed(candidate.plan_path)
        need(invalidate and set(invalidate) <= set(candidate.steps), "Amendment must name valid steps to invalidate")
        affected = set(invalidate) | (set(candidate.steps) - set(self.steps))
        for sid, step in self.steps.items():
            revised_step = candidate.steps[sid]
            if (self.contract(step) != candidate.contract(revised_step)
                    or self.assigned_reviewers(step) != candidate.assigned_reviewers(revised_step)):
                affected.add(sid)
        while True:
            downstream = {sid for sid, step in candidate.steps.items()
                          if affected.intersection(step.get("depends_on", []))}
            if downstream <= affected:
                break
            affected.update(downstream)
        for sid in sorted(affected):
            step = candidate.steps[sid]
            candidate.archive_attempt(step, reason, "amend")
            step["status"] = "planned"
        revision = self.plan.get("revision", 1) + 1
        candidate.plan["revision"] = revision
        data = {"agent": agent, "reason": reason, "previous_revision": revision - 1, "revision": revision,
                "requested": sorted(set(invalidate)), "invalidated": sorted(affected),
                "previous_workflow": self.plan["workflow"], "workflow": candidate.plan["workflow"],
                "changes": changes}
        record = self.receipt("plan", "amend", data)
        candidate.plan.setdefault("amendments", []).append(record)
        save_json(self.plan_path, candidate.plan)
        self.set_plan(candidate.plan)
        return {**data, "receipt": record}

    def verify_passed(self, s):
        if not hasattr(self, "communicate"):
            self.validate()
        need(s["status"] == "passed", f"Required step not passed: {s['id']}")
        # Narrow installation-only bootstrap: read-only, artifact-free inventory.
        if (self.mode() == "workflow_maintenance" and self.plan.get("bootstrap") and s["id"] == "inventory" and not s.get("depends_on") and not s.get("outputs") and not s.get("deletes") and not s.get("review") and not s.get("reviews")):
            need(s.get("evidence"), "Bootstrap inventory requires existing evidence")
            for value in s["evidence"]:
                need(self.path(value).is_file() and self.path(value).stat().st_size, "Missing bootstrap inventory evidence")
            return {"step_id": s["id"], "kind": "maintenance_bootstrap_inventory", "evidence": {self.key(v): digest(self.path(v)) for v in s["evidence"]}}
        self.verify_failure_history(s)
        f = self.step_receipt(s.get("finish"), s, "finish")
        need(f["contract_sha256"] == self.contract(s), f"Stale Plan contract: {s['id']}")
        artifacts = self.outputs(s)
        need(artifacts == self.artifact_keys(f["artifact_hashes"]), f"Stale artifact hash: {s['id']}")
        self.check_receipt(f["self_check"])
        self.report(f["self_check"]["path"], s, s["owner"], False, artifacts)
        if s.get("deterministic_gate"):
            need(f.get("gate_mode") == "deterministic_cli", f"Missing deterministic CLI gate receipt: {s['id']}")
            return {"step_id": s["id"], "artifact_hashes": artifacts, "gate_mode": "deterministic_cli", "self_check": f["self_check"]}
        required = s.get("required_reviewers")
        if required:
            reviews = s.get("reviews", {})
            need(set(reviews) == set(required), f"Required reviewers have not all signed: {s['id']}")
            reports = {agent: self.verify_review(s, reviews[agent], artifacts, agent)["report"] for agent in required}
            return {"step_id": s["id"], "artifact_hashes": artifacts, "reviews": reports}
        rev = self.verify_review(s, s.get("review"), artifacts)
        return {"step_id": s["id"], "artifact_hashes": artifacts, "reviewer": rev["agent"], "review": rev["report"]}

    def deliverables(self, checked, release_path):
        publications = {item["id"]: item for step in self.steps.values()
                        for item in step.get("publications", [])}
        root_value = self.plan["scope"].get("deliverables_root")
        root = self.path(root_value) if root_value else self.base.parent / "deliverables"
        if not root_value and not root.exists():
            need(not publications, "Missing manuscript delivery directory")
            return None
        need(not root.is_symlink() and (not root.exists() or root.is_dir()), "Deliverables root must be a real directory")
        root = root.resolve()
        released = {Path(path) for step in checked for path in step.get("artifact_hashes", {})}
        released.add(Path(self.key(release_path)))
        official = set()
        if root.exists():
            for folder in root.iterdir():
                if folder.name == ".DS_Store":
                    continue
                need(folder.name in DELIVERABLE_PARTITIONS and not folder.is_symlink() and folder.is_dir(),
                     f"Unexpected deliverable partition: {folder}")
                for item in folder.rglob("*"):
                    if item.name == ".DS_Store":
                        continue
                    relative = item.relative_to(root)
                    excluded = {"scratch", "withdrawn"} & set(relative.parts)
                    need(not item.is_symlink() and not excluded and not item.name.endswith(("debug_overlay.png", "micro_crops.png")),
                         f"Draft, withdrawn or linked artifact under deliverables: {item}")
                    if item.is_dir():
                        continue
                    need(item.is_file() and item in released, f"Unreviewed deliverable file: {item}")
                    official.add(item)
        final_receipt = Path(self.key(release_path))
        if root in final_receipt.parents:
            need(final_receipt.relative_to(root).parts[0] == "qa_and_advisory"
                 and len(final_receipt.relative_to(root).parts) > 1, "Release receipt belongs in qa_and_advisory")
            official.add(final_receipt)
        patched = {path for path in official if path.relative_to(root).parts[0] == "patched_paper"}
        if publications:
            expected = {Path(self.key(p["final"])) for p in publications.values()}
            need(patched == expected, "Deliver only the reviewed manuscript destinations")
        if self.plan.get("figure_review_contract_version") in {1,2}:
            approved = {suffix: set() for suffix in (".json", ".png", ".pdf", ".svg", ".pptx")}
            planning = {"mechanism":set(), "blueprint":set()}
            for s in self.steps.values():
                if s.get("status") != "passed":
                    continue
                for row in s.get("mechanism_reviews",[]):
                    planning["mechanism"].add(digest(self.path(row["mechanism"])))
                for row in s.get("blueprint_contracts",[]):
                    planning["blueprint"].add(digest(self.path(row["blueprint"])))
                declared = {self.key(v) for v in s.get("outputs", [])}
                for row in s.get("figure_reviews", []):
                    if row.get("figure_id") in publications:
                        proof = self.path(publications[row["figure_id"]]["study"]) / "proof"
                        for name in ("figure.pdf", "figure.png", "method.svg"):
                            approved[Path(name).suffix].add(digest(proof / name))
                        continue
                    approved[".json"].add(digest(self.path(row["scene"])))
                    for suffix in (".png", ".pdf", ".svg", ".pptx"):
                        sibling = self.path(row["figure"]).with_suffix(suffix)
                        if self.key(sibling) in declared:
                            approved[suffix].add(digest(sibling))
            for path in official:
                partition = path.relative_to(root).parts[0]
                suffix = path.suffix.lower()
                scientific = partition == "figures" and suffix in {".png", ".pdf", ".svg"}
                scientific |= partition == "editable_sources" and suffix == ".pptx"
                if partition == "editable_sources" and suffix == ".json":
                    data = load_json(path)
                    scientific |= isinstance(data, dict) and "canvas_pt" in data and ("objects" in data or "groups" in data)
                    if self.plan.get("figure_review_contract_version") == 2 and isinstance(data,dict):
                        if "nodes" in data and "dependencies" in data:
                            need(digest(path) in planning["mechanism"], f"Formal mechanism is not a copy of an approved source graph: {path}")
                        if "node_bindings" in data and "dependency_bindings" in data:
                            need(digest(path) in planning["blueprint"], f"Formal blueprint is not a copy of an approved art blueprint: {path}")
                        if scientific:
                            root_module=Path(__file__).resolve().parents[2]
                            if str(root_module) not in sys.path: sys.path.insert(0,str(root_module))
                            from harness.mechanism_contracts import validate_scene_contract
                            try:
                                validate_scene_contract(path,final=True)
                            except (ValueError,OSError,KeyError,TypeError) as error:
                                raise GateError(f"Formal scene source references are invalid: {error}") from error
                if scientific:
                    need(digest(path) in approved[suffix], f"Formal figure/editable source is not a copy of an approved figure: {path}")
        need(all(path.suffix.lower() == ".pdf" for path in patched), "patched_paper may contain only audited PDF files")
        if self.mode() == "standalone_figures":
            need(not patched, "standalone_figures cannot publish a patched manuscript")
        return {"root": str(root), "paths": {str(path): digest(path) for path in sorted(official - {final_receipt})},
                "patched_paper": patched}

    def preservation(self, record, official=None):
        scope = self.plan["scope"]
        revised = self.mode()=="manuscript_revision" and bool(getattr(self, "publications", {}))
        if self.mode() != "figures_only" and not revised:
            return []
        profile = scope.get("preservation", {})
        source = self.path(profile.get("source", ""))
        outputs = profile.get("outputs", [])
        protected = {self.path(v["path"]).resolve(): v["sha256"] for v in scope["protected_inputs"]}
        if official is not None:
            need(official["patched_paper"] == {Path(self.key(path)) for path in outputs},
                 "Published patched PDFs must exactly match preservation outputs")
        if not outputs:
            blocked = {row["figure_id"] for row in self.blocked_figures()}
            if blocked and blocked == self.figure_ids() and official is not None:
                need(source.is_file() and source.resolve() in protected, "Manuscript source must be a protected input")
                return []
        need(source.is_file() and outputs and record, "figures_only requires manuscript source, output list and independent preservation report")
        need(source.resolve() in protected, "Manuscript source must be a protected input")
        r = load_json(self.path(record))
        need(r.get("task_id") == self.plan["task_id"] and r.get("status") == "pass", "Preservation report task/status mismatch")
        if revised:
            # A reflow has two independent comparisons: original to manuscript and
            # the blank reviewed page to the final placement. Bind both byte chains.
            inputs = {self.key(v) for stage in self.steps.values() if stage.get("publications")
                      for v in stage["outputs"]}
            bases = {self.path(p["preview"]).with_name("blank.pdf").resolve()
                     for p in self.publications.values()}
            need(len(bases)==1, "Audit each reflow base in a separate plan")
            base = bases.pop()
            need(str(base) in inputs and base.read_bytes().startswith(source.read_bytes()),
                 "Audited blank must preserve the protected source prefix")
            source = base
        need(r.get("source_sha256") == digest(source), "Preservation source hash mismatch")
        rows = r.get("outputs", [])
        expected = {self.key(v) for v in outputs}
        need(len(rows) == len(outputs) == len(expected) and {self.key(v.get("path", "")) for v in rows} == expected,
             "Preservation output set mismatch")
        active = None
        if official is not None and "figures" in self.plan:
            active = self.figure_ids() - {row["figure_id"] for row in self.blocked_figures()}
        installed = set()
        result = []
        for row in rows:
            key = self.key(row["path"])
            need(row.get("sha256") == digest(key), "Preservation output hash is stale")
            authors = {s["owner"] for s in self.steps.values() if key in {self.key(v) for v in s.get("outputs", [])}}
            need(authors and r.get("reviewer") not in authors and r.get("reviewer"), "Preservation review must be independent of manuscript producer")
            checks = row.get("checks", [])
            ids = {v.get("id") for v in checks}
            need(len(ids) == len(checks) and PRESERVATION_CHECKS <= ids,
                 "Preservation evidence omits protected manuscript properties or duplicates checks")
            for c in checks:
                need(c.get("status") == "pass", "Preservation FAIL/PENDING/N/A is not acceptable")
                self.evidence(c)
            if profile.get("incremental_pdf") or official is not None:
                need(Path(key).read_bytes().startswith(source.read_bytes()), "Original PDF byte prefix is not preserved")
            entry = {"path": key, "sha256": row["sha256"], "reviewer": r["reviewer"]}
            if active is not None:
                figures = row.get("figure_ids")
                need(isinstance(figures, list) and figures and all(isinstance(v, str) for v in figures)
                     and len(set(figures)) == len(figures), "Preservation requires unique audited figure_ids for each patched PDF")
                need(set(figures) <= active, "Preservation includes blocked or undeclared figures")
                installed.update(figures)
                entry["figure_ids"] = figures
            result.append(entry)
        if active is not None:
            need(installed == active, "Preservation misses one or more active Plan figures")
        return result

    def _release_payload(self, sid, agent, out, preservation_report):
        # Never allow a release node to bypass an unrelated required work branch.
        checked = [self.verify_passed(v) for k, v in self.steps.items() if k != sid and v.get("required", True)]
        for pub in self.publications.values():
            if pub.get("final"):
                need(digest(self.path(pub["preview"]))==digest(self.path(pub["final"])),
                     "Published PDF differs from the reviewed manuscript")
        official = self.deliverables(checked, out)
        preservation = self.preservation(preservation_report, official)
        obj = {"status": "pass", "task_id": self.plan["task_id"], "released_by": agent, "workflow": self.plan["workflow"], "plan_revision": self.plan.get("revision"), "checked_steps": checked, "preservation": preservation, "claim_boundary": "Receipt/identity/evidence gate, not OS sandbox or independent proof of scientific truth."}
        if self.communicate and self.plan.get("authorization",{}).get("batch"):
            try:
                from harness.production import release_binding
                obj["production"] = release_binding(self)
            except (OSError,KeyError,TypeError,ValueError) as error:
                raise GateError(f"Production identity check failed: {error}") from error
        obj["blocked_figures"] = self.blocked_figures()
        if official is not None:
            obj["deliverables"] = official["paths"]
        if preservation_report:
            obj["preservation_report"] = {"path": self.key(preservation_report), "sha256": digest(self.path(preservation_report))}
        return obj

    def verify_release(self, sid="release", workflow_snapshot=None):
        """Read-only audit against current artifacts, reviews, plan and protected inputs."""
        self.validate(verify_workflow=workflow_snapshot is None, workflow_snapshot=workflow_snapshot)
        need(sid in self.steps, "Unknown release step")
        step = self.steps[sid]
        evidence = step.get("evidence", [])
        need(step["status"] == "passed" and len(evidence) == 1, "Missing passed release")
        out = evidence[0]
        need(self.key(out) in {self.key(v) for v in step["outputs"]}, "Unassigned release receipt")
        receipt = load_json(self.path(out))
        need(isinstance(receipt, dict), "Invalid release receipt")
        proof = receipt.get("preservation_report", {}).get("path")
        # Only read-only replay of byte-pinned pre-3.15 rules has the old label contract.
        archived = Path(workflow_snapshot).read_text(encoding="utf8") if workflow_snapshot else ""
        if re.search(r'(?m)^  version: "3\.(?:[0-9]|1[0-4])\.\d+-harness"$', archived):
            root = Path(__file__).resolve().parents[2]
            if str(root) not in sys.path:
                sys.path.insert(0, str(root))
            from harness.lettering import historical_label_replay
            with historical_label_replay():
                expected = self._release_payload(sid, self.plan["plan_owner"], out, proof)
        else:
            expected = self._release_payload(sid, self.plan["plan_owner"], out, proof)
        need(expected == receipt, "Release receipt no longer matches the current Plan and evidence")
        return {"task_id": self.plan["task_id"], "revision": self.plan.get("revision", 1),
                "workflow_evidence": "pinned_snapshot" if workflow_snapshot else "current",
                "checked_steps": len(expected["checked_steps"]), "sha256": digest(self.path(out)),
                "deliverables": len(expected.get("deliverables", {})), "blocked_figures": expected["blocked_figures"]}

    @mutation
    def release(self, sid, agent, out, preservation_report=None):
        self.validate()
        self.write_allowed(self.plan_path)
        need(agent == self.plan["plan_owner"], "Only Plan owner may release")
        s = self.step(sid, agent, owner=True)
        need(s["status"] in {"planned", "in_progress"}, "Release step already finalized or invalid")
        need(self.key(out) in {self.key(v) for v in s.get("outputs", [])}, "Release receipt must be an assigned output")
        self.write_allowed(out)
        obj = self._release_payload(sid, agent, out, preservation_report)
        save_json(self.path(out), obj)
        s["status"] = "passed"
        s["evidence"] = [self.key(out)]
        save_json(self.plan_path, self.plan)
        return {"path": self.key(out), "sha256": digest(self.path(out))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check-plan")
    verify = sub.add_parser("verify-release", help="Recompute the released evidence without re-signing")
    verify.add_argument("--step", default="release")
    verify.add_argument("--workflow-snapshot", help="An archived byte-identical copy of the pinned rules, for historical verification only")
    amend = sub.add_parser("amend")
    amend.add_argument("--agent", required=True)
    amend.add_argument("--reason", required=True)
    amend.add_argument("--invalidate", action="append", required=True)
    amend.add_argument("--changes")
    amend.add_argument("--refresh-workflow", action="store_true")
    for name in ["begin", "finish", "review", "fail", "reopen", "release"]:
        q = sub.add_parser(name)
        q.add_argument("--step", required=True)
        q.add_argument("--agent", required=True)
        if name in {"begin", "reopen"}:
            q.add_argument("--write", action="append", default=[])
            q.add_argument("--delete", action="append", default=[])
            if name == "reopen":
                q.add_argument("--reason")
        elif name == "finish":
            q.add_argument("--self-check", required=True)
        elif name in {"review", "fail"}:
            q.add_argument("--report", required=True)
        else:
            q.add_argument("--out", required=True)
            q.add_argument("--preservation-report")
    a = parser.parse_args(argv)
    try:
        g = Gate(a.plan)
        if a.command == "check-plan":
            g.validate()
            result = {"task_id": g.plan["task_id"], "steps": len(g.steps), "claim_boundary": "Schema, workflow pin, scope paths and protected input identities only; does not approve artifacts."}
        elif a.command == "verify-release":
            result = g.verify_release(a.step, a.workflow_snapshot)
        elif a.command == "begin":
            result = g.begin(a.step, a.agent, a.write, a.delete)
        elif a.command == "reopen":
            result = g.reopen(a.step, a.agent, a.reason, a.write, a.delete)
        elif a.command == "finish":
            result = g.finish(a.step, a.agent, a.self_check)
        elif a.command == "review":
            result = g.review(a.step, a.agent, a.report)
        elif a.command == "fail":
            result = g.fail(a.step, a.agent, a.report)
        elif a.command == "amend":
            result = g.amend(a.agent, a.reason, a.invalidate, load_json(g.path(a.changes)) if a.changes else None,
                             a.refresh_workflow)
        else:
            result = g.release(a.step, a.agent, a.out, a.preservation_report)
        print(json.dumps({"status": "pass", "result": result}, ensure_ascii=False))
        return 0
    except (GateError, KeyError, TypeError, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"status": "fail", "error": str(e)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
