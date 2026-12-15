"""Cooperative short-context handoffs for compact jobs. No model calls or approvals.

A binding records the actual worker separately from the plan's logical owner.
As with workflow_guard, this checks protocol and files, not OS-level isolation.
"""
from datetime import datetime, timezone
import os
from pathlib import Path

from .compact import Job, COVER, SCI, VIS, RULES, read, write, sha, ref
from .workflow_helpers import _workflow_gate

SKETCH = "sketch-blind-reader"
STAGES = {"survey": "source", "mechanism": "source", "blueprint": "design",
          "canvas": "canvas", "approved_figures": "package", "release": "package"}
READERS = {"mechanism": (COVER,), "blueprint": (SKETCH,), "canvas": (SCI, VIS)}
FOLDERS = {COVER: "mechanism", SKETCH: "sketch", SCI: "science", VIS: "visual"}
AFTER_REVIEW = {"mechanism": "blueprint", "canvas": "approved_figures"}


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _worker(worker):
    actual = os.environ.get("CODEX_THREAD_ID")
    worker = worker or actual
    _need(isinstance(worker, str) and worker.strip() == worker and worker and
          not any(c.isspace() for c in worker), "Supply an actual worker ID")
    _need(not actual or worker == actual, "Worker differs from CODEX_THREAD_ID")
    return worker


def _plain(path):
    _need(path == path.resolve(), f"Unexpected path alias: {path}")
    return path


class Relay:
    def __init__(self, run):
        self.j = Job(run)
        self.ledger = self.j.w / "receipts/relay"
        _plain(self.j.plan)
        _plain(self.ledger)

    def _check(self, g):
        g.validate()
        p = g.plan
        _need(p["workflow_profile"] == "fast" and tuple(g.steps) == tuple(STAGES)
              and g.path(p["workflow"]["path"]).resolve() == RULES
              and p["plan_owner"] == self.j.owner and self.j.owner not in FOLDERS
              and p["figures"][0]["id"] == self.j.name, "Expected compact fast plan")
        previous, current = [], None
        for key, s in g.steps.items():
            assigned = READERS[key] if key in AFTER_REVIEW else ()
            _need(s["owner"] == self.j.owner and s["depends_on"] == previous
                  and tuple(s.get("required_reviewers", ())) == assigned
                  and bool(s.get("deterministic_gate")) == (key in ("survey", "blueprint", "approved_figures")),
                  "Unexpected relay contract: " + key)
            previous = [key]
            if current:
                _need(s["status"] == "planned", "Out-of-order plan state")
            elif s["status"] != "passed":
                current = key
        return current

    def _entries(self):
        records, last = [], None
        for number, path in enumerate(sorted(_plain(self.ledger).glob("*.json")), 1):
            digest = sha(_plain(path))
            record = read(path)
            _need(path.name == f"{number:06d}-{digest}.json" and record["previous"] == last,
                  "Broken relay binding history")
            records.append(record)
            last = digest
        return records, last

    def _append(self, g, **record):
        # Caller holds the same transaction lock as guard mutations.
        rows, previous = self._entries()
        dest = self.ledger / f"{len(rows)+1:06d}.json"
        g.write_allowed(dest)
        write(dest, dict(record, previous=previous, task_id=g.plan["task_id"],
                         revision=g.plan["revision"], plan_sha256=sha(self.j.plan),
                         recorded_at=datetime.now(timezone.utc).isoformat()))
        dest.rename(dest.with_name(f"{len(rows)+1:06d}-{sha(dest)}.json"))

    def _slot(self, g, key, role):
        # A single author handles survey+mechanism. A reopened mechanism
        # or rejected predecessor requires a fresh worker for that attempt.
        steps = [k for k, stage in STAGES.items() if stage == STAGES[key]] if role == self.j.owner else [key]
        predecessor = g.steps[steps[0]]["depends_on"]
        return dict(stage=STAGES[key], role=role, steps=steps,
                    attempts={k: g.steps[k].get("attempt", 1) for k in predecessor+steps})

    def _binding(self, g, key, role):
        slot = self._slot(g, key, role)
        return next((row for row in self._entries()[0] if row["event"] == "bind"
                     and row["revision"] == g.plan["revision"]
                     and all(row[k] == v for k, v in slot.items())), None)

    def _packet(self, g, key, roles):
        state = g.steps[key]["status"] if key else "released"
        return dict(status="pass", task_id=g.plan["task_id"], revision=g.plan["revision"],
                    stage=STAGES.get(key, "released"), step=key, state=state, roles=list(roles),
                    plan=sha(self.j.plan), rules=g.plan["workflow"]["sha256"], source=sha(self.j.src))

    def _inputs(self, key, role):
        j = self.j
        board = j.t/"board"
        if role == SKETCH:
            paths = [board/"board.png", board/"critique.template.json"]
        elif role == COVER:
            paths = [j.src]
        elif role in (SCI, VIS):
            paths = [j.f/"figure.png"]
        else:
            paths = {"source": [j.src, j.s/"survey/reading.json"],
                     "design": [j.s/"survey/reading.json", j.f/"facts.json", j.f/"mechanism.json"],
                     "canvas": [j.f/"mechanism.json", j.f/"blueprint.json", j.t/"proof/figure.png"],
                     "package": [j.plan]}[STAGES[key]]
        return [str(_plain(p).relative_to(j.run)) for p in paths]

    def next(self):
        g = _workflow_gate(self.j.plan)
        key = self._check(g)
        roles = []
        if key:
            state = g.steps[key]["status"]
            _need(state != "failed", "Failed step requires guard reopen: " + key)
            if state != "review_pending":
                roles.append(self.j.owner)
            if key == "mechanism" and state in ("in_progress", "review_pending"):
                roles.append(COVER)
            if key == "blueprint" and state == "in_progress" and (self.j.t/"board/board.png").is_file():
                roles.append(SKETCH)
            if key == "canvas" and state == "review_pending":
                roles.extend((SCI, VIS))
        result = self._packet(g, key, roles)
        result["unbound"] = [r for r in roles if not self._binding(g, key, r)]
        return result

    def bind(self, role, worker=None, stage=None):
        worker = _worker(worker)
        g = _workflow_gate(self.j.plan)
        key = self._check(g)
        if key == "canvas" and g.steps[key]["status"] == "planned" and role == self.j.owner:
            _need(stage in (None, "canvas"), "Unexpected handoff")
            self.advance()
        with g.transaction():
            key = self._check(g)
            _need(key and g.steps[key]["status"] != "failed", "No available handoff")
            state = g.steps[key]["status"]
            reserve = role == self.j.owner and key in AFTER_REVIEW and state == "review_pending"
            if reserve:
                key = AFTER_REVIEW[key]
                _need(stage == STAGES[key], "Specify the next author stage before advance")
            elif role == self.j.owner:
                _need(state == "in_progress", "Call advance after predecessor finish")
            else:
                _need(role in READERS.get(key, ()) and state in
                      ({COVER: {"in_progress", "review_pending"}, SKETCH: {"in_progress"}}.get(role, {"review_pending"})),
                      "Reader not assigned to the active step")
            _need(stage in (None, STAGES[key]), "Unexpected stage")
            _need(worker not in {self.j.owner, *FOLDERS}, "Use a physical worker ID")
            bound = self._binding(g, key, role)
            if bound:
                _need(bound["worker"] == worker, "Role already bound")
            else:
                _need(not any(row["worker"] == worker for row in self._entries()[0]),
                      "Each stage and reader requires a fresh worker")
                extra = {}
                if role in FOLDERS:
                    folder = _plain(self.j.r/FOLDERS[role])
                    target = folder/("critique.json" if role == SKETCH else "review.json")
                    _need(not target.exists(), "Archive prior reader files before assignment")
                    if role == SKETCH:
                        extra["board"] = sha(_plain(self.j.t/"board/board.png"))
            run = self.j.run
            if run.parent.name=="jobs" and (run.parent.parent/"batch.json").exists():
                from .production import join
                name = {COVER:"cover",SKETCH:"sketch",SCI:"science",VIS:"visual"}.get(role,STAGES[key])
                join(run.parent.parent,run.name,name)
            if not bound:
                self._append(g, event="bind", worker=worker, **self._slot(g, key, role), **extra)
            packet = self._packet(g, key, [role])
            return dict(packet, role=role, worker=worker, read=[] if reserve else self._inputs(key, role),
                        write=("scratch/reviews/"+FOLDERS[role] if role in FOLDERS else
                               None if reserve else ".workflow/plan.json#"+key+"/outputs"))

    def _assigned(self, g, worker):
        key = self._check(g)
        _need(key and g.steps[key]["status"] in ("in_progress", "review_pending", "planned"),
              "No active stage for this worker")
        for role in (self.j.owner,) + READERS.get(key, ()):
            row = self._binding(g, key, role)
            if row and row["worker"] == worker:
                state = g.steps[key]["status"]
                _need((role == self.j.owner and (state == "in_progress" or key in ("mechanism", "release") and state == "planned"))
                      or (role != self.j.owner and state in ("in_progress", "review_pending")),
                      "Worker has no active assignment")
                return key, role
        raise ValueError("Bind this worker to the current stage first")

    def job(self, worker=None):
        worker = _worker(worker)
        self._assigned(_workflow_gate(self.j.plan), worker)
        return _BoundJob(self, worker)

    def _reviews(self, g, key):
        """Check both reports before the first receipt. Resume a partial commit."""
        step = g.steps[key]
        reports, waiting = {}, []
        rows, _ = self._entries()
        for role in READERS[key]:
            bound = self._binding(g, key, role)
            path = _plain(self.j.r/FOLDERS[role]/"review.json")
            signed = [r for r in rows if r["event"] == "report" and bound and r["worker"] == bound["worker"]]
            if not signed:
                _need(not path.exists(), "Unbound report: " + role)
                waiting.append(role)
                continue
            _need(len(signed) == 1 and signed[0]["report"] == ref(path, self.j.w),
                  "Changed worker report: " + role)
            _need(read(path)["status"] == "pass", "Rejected report requires guard fail/reopen: " + role)
            reports[role] = path
        if waiting:
            return None
        artifacts = g.outputs(step)
        g.verify_finished(step, artifacts)
        for role, path in reports.items():
            g.report(path, step, role, True, artifacts)
            if role in step.get("reviews", {}):
                receipt = g.verify_review(step, step["reviews"][role], artifacts, role)
                _need(receipt["report"]["sha256"] == sha(path), "Mismatched existing review")
        return {role: path for role, path in reports.items() if role not in step.get("reviews", {})}

    def advance(self):
        g = _workflow_gate(self.j.plan)
        key = self._check(g)
        if key in AFTER_REVIEW and g.steps[key]["status"] == "review_pending":
            reports = self._reviews(g, key)
            if reports is None:
                return self.next()
            self.j.accept(key, reports)
            self.j.require(key, "passed")
            key = AFTER_REVIEW[key]
        if key in ("blueprint", "canvas", "approved_figures") and self.j.step(key)["status"] == "planned":
            self.j.begin(key)
        return self.next()


class _BoundJob(Job):
    def __init__(self, relay, worker):
        super().__init__(relay.j.run)
        self.relay, self.worker = relay, worker

    def _check_role(self, key, role):
        _need(self.relay._assigned(_workflow_gate(self.plan), _worker(self.worker)) == (key, role),
              "Wrong worker, step or role")

    def require(self, key, status="in_progress"):
        self._check_role("release" if key == "approved_figures" and status == "passed" else key, self.owner)
        super().require(key, status)

    def gate(self, action, *args):
        _need(action in ("begin", "fail", "finish", "release", "verify-release"),
              "Use Relay.advance for independent registration")
        if action != "verify-release":
            key = args[args.index("--step")+1]
            self._check_role(key, self.owner)
            _need(action != "begin" or key == "mechanism" and self.step(key)["status"] == "planned",
                  "Use Relay.advance for handoffs")
        return super().gate(action, *args)

    def scaffold(self, key, role, kind, out):
        self._check_role(key, role)
        folder = self.f if role == self.owner and kind in ("semantic", "visual") else self.w/"checks"
        if role != self.owner:
            _need(role != SKETCH and kind in ("review", {SCI:"semantic", VIS:"visual"}.get(role)),
                  "Wrong review kind")
            folder = self.r/FOLDERS[role]
        _need(_plain(Path(out)).parent == folder, "Outside assigned evidence directory")
        return super().scaffold(key, role, kind, out)

    def report(self, key, role, out, observations, verdict):
        self._check_role(key, role)
        if role == self.owner:
            if key == "blueprint":
                reader = self.relay._binding(_workflow_gate(self.plan), key, SKETCH)
                critique = read(_plain(self.r/"sketch/critique.json"))
                _need(reader and critique["reader"] in (SKETCH, reader["worker"]) and
                      reader["board"] == critique["board_sha256"] == sha(self.t/"board/board.png"),
                      "Missing independent critique of this board")
            return super().report(key, role, out, observations, verdict)
        _need(role != SKETCH and self.step(key)["status"] == "review_pending"
              and _plain(Path(out)) == self.r/FOLDERS[role]/"review.json",
              "Independent report requires the submitted candidate and assigned path")
        path = super().report(key, role, out, observations, verdict)
        g = _workflow_gate(self.plan)
        with g.transaction():
            _need(self.relay._assigned(g, self.worker) == (key, role), "Expired reader assignment")
            self.relay._append(g, event="report", step=key, role=role, worker=self.worker, report=ref(path, self.w))
        return path


def add_parser(commands):
    parser = commands.add_parser("relay", help="Dispatch fresh workers or register complete independent reviews")
    parser.add_argument("action", choices=("next", "bind", "advance", "brief"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--role")
    parser.add_argument("--worker")
    parser.add_argument("--stage", choices=sorted(set(STAGES.values())))


def command(args):
    relay = Relay(args.run)
    if args.action == "bind":
        return relay.bind(args.role, args.worker, args.stage)
    _need(not (args.role or args.worker or args.stage), "Worker options require bind")
    if args.action == "brief":
        from .concept_batch import brief
        return brief(relay.job())
    return relay.advance() if args.action == "advance" else relay.next()
