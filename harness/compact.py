"""Bounded local batches for one source-derived, standalone vector method figure.

Keep decisions, evidence and review authorship external. Never infer an approval.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "paper-figure-workflow/SKILL.md"
GATE = ROOT / "paper-figure-workflow/scripts/workflow_guard.py"
CLI = ROOT / "harness/cli.py"
SCI = "science-blind-reader"
VIS = "visual-geometry-reviewer"
COVER = "science-mechanism-reviewer"
STORY = ("reading.json story.json proof/method.svg proof/lettering.json proof/editable.svg "
         "proof/report.json proof/figure.png proof/figure.pdf proof/grey.png").split()
QA = ("geometry_audit.json color_profile.json svg_validation.json semantic_review.json "
      "visual_review.json before_after.png").split()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ref(path, base):
    return dict(path=os.path.relpath(path, base), sha256=sha(path))


def invoke(program, *args):
    proc = subprocess.run([sys.executable, "-B", str(program), *map(str, args)],
                          capture_output=True, text=True)
    if proc.returncode:
        raise ValueError(f"{program.name} {args[0]}: " + (proc.stdout + proc.stderr).strip()[-850:])
    return json.loads(proc.stdout)


def cli(*args):
    return invoke(CLI, *args)


def plan_for(run, name, pages, scope, dimensions, owner, authorization):
    if not re.fullmatch("[a-z][a-z0-9_-]{0,60}", name) or name in ("survey", "reviews", "logs", "replay", "drafts"):
        raise ValueError("Use a unique lower-case slug")
    if not all(isinstance(v, str) and v.strip() for v in (scope, owner, authorization)):
        raise ValueError("Supply the scope, owner and authorization")
    if not re.fullmatch(r"[1-9]\d*(?:-[1-9]\d*)?(?:,[1-9]\d*(?:-[1-9]\d*)?)*", pages):
        raise ValueError("Invalid PDF page selection")
    if len(dimensions) != 2 or any(type(x) not in (int, float) or not 0 < x < 10000 for x in dimensions):
        raise ValueError("Specify the actual width and height in points")
    base = run / ".workflow"
    src = run / "input/paper.pdf"
    f = "../scratch/" + name + "/"
    review = "../scratch/reviews/"
    root = "../deliverables/"
    edit, qa = root + "editable_sources/", root + "qa_and_advisory/"
    grants = ["receipts", "checks", "../scratch", "../withdrawn", edit, qa, root+"figures"]
    identity = ref(src, base)
    protected = [identity, dict(path=f+"evidence/original.pdf", sha256=identity["sha256"])]
    contract = dict(mode="standalone_figures", protected_inputs=protected, blocked_figures=[],
                    allowed_delete_paths=[], preservation={"source":identity["path"]}, deliverables_root=root,
                    allowed_write_paths=["plan.json","run_state.json","changes.json"] +
                    [dict(path=p,kind="directory") for p in grants])
    graph = dict(figure_id=name, mechanism=f+"mechanism.json")
    design = dict(**graph, blueprint=f+"blueprint.json")
    plate = dict(**design, scene=f+"scene.json", figure=f+"figure.png",
                 baseline_scene=f+"baseline.scene.json", before_figure=f+"before.png")
    figure = dict(id=name, scope=scope, triage="method_derivable", canvas_pt=list(dimensions),
                  safe_margin_pt=8, min_text_pt=8, min_math_pt=6, source_locators=["PDF pp. "+pages],
                  fact_map=f+"facts.json", mechanism=graph["mechanism"], blueprint=design["blueprint"])
    sci = "blind_read caption_alignment connector_semantics mechanism_completeness dependency_coverage"
    art = ("pdf_geometry cross_figure_style icon_enrichment visual_inventory "
           "beautification_comparison art_direction visual_slot_fulfillment")
    steps = []

    def add(key, outputs, checks, **fields):
        steps.append(dict(id=key, owner=owner, status="planned", outputs=outputs, required_checks=checks.split(),
                          depends_on=[steps[-1]["id"]] if steps else [], **fields))

    add("survey", ["../scratch/survey/"+x+".json" for x in "doctor survey style color reading".split()],
        "source_fingerprint verified_slots triage tools", deterministic_gate=True)
    add("mechanism", [figure["fact_map"], graph["mechanism"]],
        "source_reconstruction mechanism_completeness dependency_coverage",
        required_reviewers=[COVER], mechanism_reviews=[graph])
    add("blueprint", [design["blueprint"], review+"sketch/critique.json"] +
        [f+"story/"+x for x in STORY + ["concepts.json","board/board.png","board/deck.json","decision.json","evidence.json"]],
        "semantic_layout art_direction visual_slot_reservation", deterministic_gate=True, blueprint_contracts=[design])
    add("canvas", [f+x for x in QA + ("scene.json figure.svg figure.pdf figure.png debug_overlay.png "
         "micro_crops.png baseline.scene.json before.png inventory.json source_inventory.json").split()],
        sci+" "+art, required_reviewers=[SCI,VIS], reviewer_checks={SCI:sci.split(), VIS:art.split()},
        figure_reviews=[plate])
    add("approved_figures", [root+"figures/"+name+"."+x for x in ("svg","pdf","png")] +
        [edit+name+".scene.json","../scratch/placements.json",edit+"mechanism.json",edit+"blueprint.json",
         edit+"evidence/original.pdf"] + [edit+"story/"+x for x in STORY] +
        [qa+x for x in QA+["mechanism_review.json","source_inventory.json","independent-science.json",
                           "independent-visual.json","facts.json","audit-notes.json"]],
        "active_figure_hashes approved_slot_and_scale", deterministic_gate=True)
    add("release", [qa+"release.json"], "current_delivery")
    from .method_quality import require_structure_checks
    require_structure_checks(steps)
    return dict(schema_version=1,task_id=run.name,revision=1,workflow_profile="fast",plan_owner=owner,
                authorization=dict(source=authorization),workflow=ref(RULES,base),scope=contract,
                figures=[figure],figure_review_contract_version=2,steps=steps,
                tools=dict(entry="harness/cli.py",runtime=read(ROOT/"module.json")["version"],pages=pages))


def start(run, name, pages, scope, dimensions, owner, authorization):
    run = Path(run).resolve(strict=True)
    if (run/"input").is_symlink() or {p.name for p in run.iterdir()} != {"input"}:
        raise ValueError("Need a clean run with only input/paper.pdf")
    plan = plan_for(run,name,pages,scope,dimensions,owner,authorization)
    write(run/".workflow/plan.json", plan)
    copy = run/"scratch"/name/"evidence/original.pdf"
    copy.parent.mkdir(parents=True)
    shutil.copyfile(run/"input/paper.pdf", copy)
    job = Job(run)
    job.gate("check-plan")
    job.begin("survey")
    return job


class Job:
    def __init__(self, run):
        self.run = Path(run).resolve(strict=True)
        self.w, self.s, self.d = (self.run / x for x in (".workflow","scratch","deliverables"))
        self.plan = self.w/"plan.json"
        plan = read(self.plan)
        self.owner = plan["plan_owner"]
        self.name = plan["figures"][0]["id"]
        if plan["scope"]["mode"] != "standalone_figures" or len(plan["figures"]) != 1:
            raise ValueError("Batch requires one standalone figure")
        if not re.fullmatch("[a-z][a-z0-9_-]{0,60}", self.name):
            raise ValueError("Invalid slug")
        self.src = self.run/"input/paper.pdf"
        self.f = self.s/self.name
        self.t = self.f/"story"
        self.r = self.s/"reviews"

    def gate(self, *args):
        return invoke(GATE, "--plan", self.plan, *args)

    def step(self, key):
        return next(s for s in read(self.plan)["steps"] if s["id"] == key)

    def require(self, key, status="in_progress"):
        if self.step(key)["status"] != status:
            raise ValueError(f"Expected {key} {status}")

    def state(self):
        p = read(self.plan)
        stages = {s["id"]:s["status"] for s in p["steps"]}
        key = next((s for s in stages if stages[s]!="passed"), "released")
        return dict(status="pass",task_id=p["task_id"],revision=p["revision"],step=key,
                    state=stages.get(key,"released"),plan=sha(self.plan),rules=sha(RULES),source=sha(self.src))

    def checkpoint(self):
        state = self.state()
        with tempfile.NamedTemporaryFile(mode="w",dir=self.w,delete=False,encoding="utf8") as tmp:
            json.dump(dict(state,outputs={s["id"]:s["outputs"] for s in read(self.plan)["steps"]}),tmp)
        os.replace(tmp.name,self.w/"run_state.json")
        return state

    def begin(self, key):
        self.gate("begin","--agent",self.owner,"--step",key)
        return self.checkpoint()

    def survey(self):
        self.require("survey")
        folder = self.s/"survey"
        write(folder/"doctor.json", cli("doctor","--json"))
        survey = cli("survey","--source",self.src,"--out-dir",folder)
        for cmd, f in [("match-style","style"),("match-color","color")]:
            cli(cmd,"--source",self.src,"--out",folder/(f+".json"),"--summary")
        cli("read-method","--source",self.src,"--out",folder/"reading.json",
            "--pages",read(self.plan)["tools"]["pages"],"--summary")
        return dict(self.state(),survey=survey)

    def scaffold(self, key, role, kind, out):
        args = ["init-review","--plan",self.plan,"--step",key,"--role",role,"--kind",kind,"--out",out]
        if kind in ("semantic","visual"):
            args += ["--figure-id",self.name]
        cli(*args)
        return read(out)

    def report(self, key, role, out, observations, verdict):
        """Each observation is (status, exact evidence file or list, author's own assessment)."""
        if verdict not in ("pass","fail"):
            raise ValueError("Decision required")
        author = role == self.owner
        local = self.f if author and key=="canvas" else out.parent
        step = self.step(key)
        expected = step.get("reviewer_checks",{}).get(role,step["required_checks"])
        if set(observations)!=set(expected):
            raise ValueError("Missing or extra checks: "+str(set(observations)^set(expected)))
        payload = self.scaffold(key,role,"self-check" if author else "review",out)
        for row in payload["checks"]:
            decision, paths, text = observations[row["id"]]
            if decision not in ("pass","fail") or not text.strip() or not paths:
                raise ValueError("Missing decision or evidence")
            row.update(status=decision,evidence=[dict(ref(v,self.w),summary=text)
                       for v in (paths if isinstance(paths,(tuple,list)) else [paths])])
        if key=="mechanism":
            payload["mechanism_reviews"]=[dict(mechanism=step["mechanism_reviews"][0]["mechanism"],
                review=os.path.relpath(local/"mechanism_review.json",self.w))]
        if key=="canvas":
            row = payload["figure_reviews"][0]
            if not author and (local/"communication.json").is_file():
                payload["communication"]={step["figure_reviews"][0]["figure_id"]:read(local/"communication.json")}
            for kind,reader in (("semantic",SCI),("visual",VIS)):
                if author or role==reader:
                    row[kind+"_review"] = os.path.relpath(local/(kind+"_review.json"), self.w)
        payload["status"]=verdict
        out.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf8")
        return out

    def finish(self, key, observations, verdict):
        self.require(key)
        out = self.w/"checks"/(key+"-"+str(self.step(key).get("attempt",1))+".json")
        self.report(key,self.owner,out,observations,verdict)
        if verdict=="pass":
            self.gate("finish","--step",key,"--agent",self.owner,"--self-check",out)
        else:
            self.gate("fail","--step",key,"--agent",self.owner,"--report",out)
        return self.checkpoint()

    def accept(self, key, reports):
        self.require(key,"review_pending")
        for role,path in reports.items():
            self.gate("review","--agent",role,"--step",key,"--report",path)
        return self.checkpoint()

    def render(self, raw, mode="draft"):
        self.require("canvas")
        if mode not in ("draft","baseline","final"):
            raise ValueError("Invalid render mode")
        f = self.f
        with tempfile.TemporaryDirectory(dir=self.s) as tmp:
            if Path(raw).resolve(strict=True).parent != f:
                raise ValueError("Create the raw scene in the figure directory to preserve its references")
            style = f/(Path(tmp).name+".style.json")
            scene = f/(Path(tmp).name+".json")
            try:
                cli("match-style","--source",self.src,"--scene",raw,"--out",style,"--summary")
                cli("match-color","--source",self.src,"--scene",style,"--out",scene,"--summary")
                cli("measure-text","--scene",scene,"--summary")
                draft = mode=="draft"
                out = f if mode=="final" else self.s/"drafts"/mode
                if mode=="baseline" and any((f/x).exists() for x in ("before.png","baseline.scene.json")):
                    raise ValueError("Baseline already frozen")
                if mode=="final" and not (f/"before.png").is_file():
                    raise ValueError("Inspect and freeze the baseline first")
                if not draft:
                    scene = scene.replace(f/("baseline.scene.json" if mode=="baseline" else "scene.json"))
                cli("render-scene","--scene",scene,"--out-dir",out,"--summary",*(["--fast"] if draft else []))
                if not draft:
                    cli("verify-render","--scene",scene,"--out-dir",out,"--source",self.src)
                if mode=="baseline":
                    shutil.copyfile(out/"figure.png", f/"before.png")
                    cli("plan-beautification","--scene",scene,"--out",f/"inventory.json")
                if mode=="final":
                    cli("compare-beautification","--before",f/"before.png","--after",f/"figure.png",
                        "--output",f/"before_after.png")
                return dict(status="pass",mode=mode,proof=str(out/"figure.png"),sha256=sha(out/"figure.png"))
            finally:
                style.unlink(missing_ok=True)
                if scene.name == Path(tmp).name+".json":
                    scene.unlink(missing_ok=True)

    def package(self):
        self.require("approved_figures")
        result = cli("package-deliverables","--plan",self.plan,"--out-placements",self.s/"placements.json")
        edit, qa = self.d/"editable_sources", self.d/"qa_and_advisory"
        scene = edit/(self.name+".scene.json")
        replay = self.s/"replay"
        cli("render-scene","--scene",scene,"--out-dir",replay,"--summary")
        cli("verify-render","--scene",scene,"--out-dir",replay,"--source",edit/"evidence/original.pdf")
        png = self.d/"figures"/(self.name+".png")
        if sha(replay/"figure.png") != sha(png):
            raise ValueError("Replayed plate differs")
        def signed(record):
            path = self.w/record["path"]
            if sha(path) != record["sha256"]:
                raise ValueError("Receipt changed")
            return read(path)
        def deliver(source, dest, signed_digest):
            if sha(source)!=signed_digest or (dest.exists() and sha(dest)!=signed_digest):
                raise ValueError("Unsigned or changed extra file")
            if not dest.exists():
                shutil.copyfile(source, dest)
        for role,kind,suffix in ((SCI,"semantic","science"), (VIS,"visual","visual")):
            report = signed(signed(self.step("canvas")["reviews"][role])["report"])
            source = (self.w/report["figure_reviews"][0][kind+"_review"]).resolve()
            evidence = {(self.w/e["path"]).resolve(): e["sha256"] for c in report["checks"] for e in c["evidence"]}
            deliver(source,qa/("independent-"+suffix+".json"),evidence[source])
        facts = self.f/"facts.json"
        deliver(facts,qa/"facts.json",signed(self.step("mechanism")["finish"])["artifact_hashes"][str(facts)])
        audit = dict(source=sha(self.src),figure=self.name,replay_png_sha256=sha(png),
                     scene_sha256=sha(scene),mode="standalone_figures",figures=result["figures"])
        write(qa/"audit-notes.json",audit)
        return dict(status="pass",**audit)

    def release(self):
        self.require("approved_figures","passed")
        self.gate("release","--step","release","--agent",self.owner,"--out",self.step("release")["outputs"][0])
        self.gate("verify-release")
        return self.checkpoint()


def command(args):
    if args.action == "start":
        job = start(args.run,args.slug,args.pages,args.scope,args.size,args.owner,args.authorization)
        return job.survey()
    job = Job(args.run)
    if args.action == "status":
        return job.state()
    job.gate("check-plan")
    if args.action == "package":
        return job.package()
    if args.action == "release":
        return job.release()
    return job.render(args.scene,args.action)




def inventory(job, directory, reviewer, scope, obligations):
    """Save the reviewer's original source reading before graph access."""
    rows = [dict(id=key,kind=kind,source_locator=loc,description=desc)
            for key,(kind,loc,desc) in obligations.items()]
    if not rows or any(o["kind"] not in ("node","dependency","path") for o in rows):
        raise ValueError("Provide original source obligations")
    out = directory/"source_inventory.json"
    write(out,dict(schema_version=1,basis="source_before_author_graph",reviewer=reviewer,
                   sources=[ref(job.f/"evidence/original.pdf",directory)],
                   scope_observation=scope,obligations=rows))
    return out


def graph(job, purpose, boundary, anchors, nodes, edges, contributions, paths):
    """Expand author-supplied evidence and logical paths, never infer scientific edges."""
    from .mechanism_contracts import validate_mechanism
    job.require("mechanism")
    if read(job.f/"source_inventory.json")["reviewer"] != job.owner:
        raise ValueError("Save author's source inventory before graph construction")
    data = dict(schema_version=1,status="ready",figure_id=job.name,purpose=purpose,
                scope_boundary=boundary,sources=[ref(job.f/"evidence/original.pdf",job.f)],
                source_anchors=[dict(id=i,source_index=0,locator=l,statement=s)
                                for i,(l,s) in anchors.items()],
                nodes=[dict(id=i,kind=k,label=l,description=d,source_anchors=a,critical=True)
                       for i,(k,l,d,a) in nodes.items()],
                dependencies=[dict(id=i,source=u,target=v,action=act,signal=s,phase=p,
                                   source_anchors=a,critical=True)
                              for i,(u,v,act,s,p,a) in edges.items()],
                contributions=[dict(id=i,statement=s,source_anchors=a,required_path_ids=ps)
                               for i,(s,a,ps) in contributions.items()],
                required_paths=[dict(id=i,contribution_id=c,phase=p,node_ids=ns,
                                     dependency_ids=ds,reason=r)
                                for i,(c,p,ns,ds,r) in paths.items()],
                unresolved_questions=[])
    target = job.f/"mechanism.json"
    with tempfile.TemporaryDirectory(dir=job.s) as tmp:
        draft = job.f/(Path(tmp).name+".graph.json")
        write(draft,data)
        try:
            validate_mechanism(draft)
            write(target,data)
        finally:
            draft.unlink(missing_ok=True)
    return target


def crosswalk(source_inventory, directory, reviewer, mapping):
    """Relate already written obligations to reviewer-supplied targets and observations."""
    data = read(source_inventory)
    kinds = {item["id"]:item["kind"] for item in data["obligations"]}
    if reviewer != data["reviewer"] or set(mapping)!=set(kinds):
        raise ValueError("Reviewer or coverage mismatch")
    coverage = []
    for key,(targets,obs) in mapping.items():
        if not obs.strip() or not isinstance(targets,list) or not targets:
            raise ValueError("Explicit source mapping and observation required")
        coverage.append(dict(id=key,disposition="covered",observation=obs,
                             **{kinds[key]+"_ids":targets}))
    return dict(source_inventory=ref(source_inventory,directory),source_coverage=coverage)


def mechanism_report(job, directory, reviewer, source_inventory, mapping, verdict, *,
                     missing, unsupported, unresolved):
    """Record an explicit decision. Unresolved issues require a failed report."""
    detail = crosswalk(source_inventory,directory,reviewer,mapping)
    report = directory/"mechanism_review.json"
    if verdict not in ("pass","fail") or (verdict=="pass" and (missing or unsupported or unresolved)):
        raise ValueError("Incompatible verdict or unresolved issues")
    write(report,dict(schema_version=1,status=verdict,reviewer=reviewer,
                      mechanism=ref(job.f/"mechanism.json",directory),missing_logic=missing,
                      unsupported_logic=unsupported,unresolved_questions=unresolved,**detail))
    if verdict=="pass":
        cli("check-mechanism","--mechanism",job.f/"mechanism.json",
            "--review",report,"--reviewer",reviewer)
    return report


def blueprint(job, story_binding, bindings, dependencies, art, treatments, choices,
              language, legend, *, purpose, formulae):
    """Join the actual design study to an independently authored scene mapping."""
    from .mechanism_contracts import validate_blueprint
    job.require("blueprint")
    mech = job.f/"mechanism.json"
    source, story = read(mech), read(job.t/"story.json")
    options = []
    for key,(carrier,risk,focus,groups) in choices.items():
        options.append(dict(id=key,carrier=carrier,risk=risk,focus_node_ids=focus,
                            groups=[dict(role=r,node_ids=ns,dependency_ids=ds) for r,ns,ds in groups]))
    direction = dict(art,focus_contribution_ids=[c["id"] for c in source["contributions"]],
                     visual_treatments=[dict(id=i,mode=mode,reason=r) for i,(mode,r) in treatments.items()])
    direction.setdefault("asset_slots",[])
    explanation = dict(schema_version=1,purpose=purpose,question=story["question"],takeaway=story["answer"],
                       language=language,reading_path_ids=[p["id"] for p in source["required_paths"]],
                       candidates=options,selected=story["selected"],selection_reason=story["selection_reason"],
                       formulae=formulae,legend=legend,agent_story=story_binding)
    data = dict(schema_version=2,figure_id=job.name,mechanism=ref(mech,job.f),
                node_bindings=[dict(id=i,scene_ids=ids) for i,ids in bindings.items()],
                dependency_bindings=[dict(id=i,**v) for i,v in dependencies.items()],
                art_direction=direction,explanation=explanation)
    target = job.f/"blueprint.json"
    with tempfile.TemporaryDirectory(dir=job.s) as tmp:
        draft = job.f/(Path(tmp).name+".blueprint.json")
        write(draft,data)
        try:
            validate_blueprint(draft)
            write(target,data)
        finally:
            draft.unlink(missing_ok=True)
    return target


def inspect_bundle(job, role, directory):
    """Recheck the actual signed role inputs without emitting the full template."""
    core = ["check-figure-review","--scene",job.f/"scene.json","--figure",job.f/"figure.png",
            "--reviewer",role]
    if role != job.owner:
        core.extend(["--plan",job.plan,"--step","canvas","--role",role])
    for kind, assigned in (("semantic",SCI),("visual",VIS)):
        if role in (assigned,job.owner):
            core.extend(["--"+kind+"-review",directory/(kind+"_review.json")])
    return cli(*core)
