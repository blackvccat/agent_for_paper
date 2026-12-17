"""Production Relay Revision Compact regression cases."""
import fitz
import json
import os
import shutil
import sys
import tempfile
import unittest
from harness import production as p
from harness import revision as rv
from harness.compact import COVER, SCI, VIS, Job, read, sha, start, write
from harness.compact import start, read, sha, SCI, VIS, COVER, STORY
from harness.relay import Relay, SKETCH, FOLDERS, _workflow_gate
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
from unittest.mock import patch
from uuid import uuid4

class Cold(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d=Path(t.name)
        self.root=str(uuid4())
        self.cfg=dict(thread=self.root,turn='trial',items={'a':{},'b':{}},mode='redraw',engine='pin')
        p.store(self.d/'batch.json',self.cfg)
        self.info=dict(thread=self.root,parent=None,fork=False,turns=[('trial','trial')],
                       first=25000,peak=28000,total=25000,calls=1)

    def child(self):
        return dict(self.info,parent=self.root,thread=str(uuid4()),turns=[('child','trial')])

    def test_first_turn_only(self):
        p.check_live(self.info)
        for diff in [dict(fork=True),dict(first=41000),dict(parent='not-root'),
                     dict(turns=[('old','old'),('now','now')]),dict(calls=60),dict(peak=99000),dict(total=1300000)]:
            self.assertRaises(ValueError,p.check_live,dict(self.info,**diff))
        for diff in [dict(parent='dev'),dict(turns=[('worker','dev')]),dict(peak=82000),dict(calls=34)]:
            self.assertRaises(ValueError,p.check_live,dict(self.child(),**diff),self.cfg)

    def test_dispatch_without_history(self):
        f=self.d/(self.root+'.jsonl')
        def msg(name,**extra):
            return json.dumps(dict(type='response_item',payload=dict(type='function_call',name='spawn_agent',
                   arguments=json.dumps(dict(task_name=name,message='x'*2200,**extra)))))+'\n'
        f.write_text(msg('cold',fork_turns='none')+msg('inherited'))
        self.assertEqual(p.spawn_mode(self.d,self.root,'/root/cold'),'none')
        self.assertEqual(p.spawn_mode(self.d,self.root,'/root/inherited'),'all')
        self.assertEqual(p.spawn_mode(self.d,self.root,'/root/other'),'unknown')

    def test_desktop_dispatch_uses_distinct_physical_root(self):
        f=self.d/(self.root+'.jsonl')
        header=dict(type='session_meta',payload=dict(id=self.root,source='vscode',
                    thread_source='agent_created_thread'))
        a=dict(turn_trigger='app_tool_create_thread',turn_id='b',root_turn_id='a',parent_turn_id='a')
        start=dict(type='event_msg',payload=dict(type='task_started',turn_id='b',root_turn_id='a',turn_attribution=a))
        def validate():
            f.write_text(''.join(json.dumps(v)+'\n' for v in (header,start)))
            p.check_live(p.usage_live(self.d,self.root))
        validate()
        for field in ('turn_trigger','parent_turn_id','turn_id','root_turn_id','initiating_agent_path'):
            old=a.get(field)
            a[field]='bad'
            self.assertRaises(ValueError,validate)
            a[field]=old
        header['payload']['parent_thread_id']='a'
        self.assertRaises(ValueError,validate)

    def test_live_file(self):
        header=dict(type='session_meta',payload=dict(id=self.root,source='cli'))
        start=dict(type='event_msg',payload=dict(type='task_started',turn_id='x',root_turn_id='x'))
        usage=dict(type='token_usage_record',payload=dict(thread_id=self.root,response_id='response',
                   usage=dict(input_tokens=1024,total_tokens=1300,cached_input_tokens=1000)))
        f=self.d/(self.root+'.jsonl')
        f.write_text(''.join(json.dumps(v)+'\n' for v in (header,start,usage,usage)))
        r=p.usage_live(self.d,self.root)
        self.assertEqual((r['calls'],r['peak'],r['total']),(1,1024,1300))
        p.check_live(r)
        f.write_text(f.read_text()+json.dumps(start)+'\n')
        self.assertRaises(ValueError,p.check_live,p.usage_live(self.d,self.root))

    def test_role_and_paper_separation(self):
        worker=self.child()
        p._register(self.d,self.cfg,worker,'design','a')
        for role,unit in [('design','b'),('science','a')]:
            self.assertRaises(ValueError,p._register,self.d,self.cfg,worker,role,unit)
        self.assertRaises(ValueError,p._register,self.d,self.cfg,self.child(),'design','a')
        self.assertRaises(FileNotFoundError,p.binding_record,self.d/'batch.json','a',('design','science'))
        other=self.child()
        for unit in ('a','b'):
            p._register(self.d,self.cfg,other,'science',unit)
        r=p.binding_record(self.d/'batch.json','a',('design','science'))
        self.assertEqual(len(set(r['workers'].values())),2)

    def test_retired_role_cannot_return(self):
        worker=self.child()
        p.store(self.d/'handoffs'/'a'/('design-'+worker['thread']+'.json'),{})
        self.assertRaises(ValueError,p._register,self.d,self.cfg,worker,'design','a')

    def test_dev_gap_reported_separately(self):
        a={k:500 for k in p.COUNTERS}
        a.update(first_input_tokens=100,peak_input_tokens=150,responses=2)
        prod=dict(root_thread_id=self.root,threads={self.root:a},all_logged={'total_tokens':500},gaps=[],status='complete')
        cfg=dict(self.cfg,limits=p.LIMITS)
        with patch.object(p,'read',return_value=cfg),patch.object(p,'summarize_sessions',
            side_effect=[prod,dict(threads={},status='unavailable')]):
            report=p.account(self.d,'dev','turn')
            self.assertEqual(report['status'],'partial')
            self.assertEqual(report['production']['status'],'complete')

    def test_charges_for_unbound_and_mixed_work(self):
        a={k:500 for k in p.COUNTERS}
        a.update(first_input_tokens=100,peak_input_tokens=150,responses=2)
        fake=dict(root_thread_id=self.root,threads={self.root:a,'unregistered':a},
                  all_logged={'total_tokens':1000},gaps=[],status='complete')
        cfg=dict(self.cfg,limits=p.LIMITS)
        with patch.object(p,'read',return_value=cfg),patch.object(p,'summarize_sessions',return_value=fake):
            report=p.account(self.d)
            self.assertEqual(report['status'],'partial')
            self.assertEqual(report['roles']['unbound']['total_tokens'],500)
            self.assertRaises(ValueError,p.account,self.d,self.root,'dev')
            self.assertRaises(ValueError,p.account,self.d,'separate','dev')


# Relay
class RelayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run = Path(tmp.name).resolve()/"job"
        (self.run/"input").mkdir(parents=True)
        (self.run/"input/paper.pdf").write_bytes(b"scope fixture")
        self.j = start(self.run, "model", "2", "fixture", [350, 180], "author", "unit test")
        self.r = Relay(self.run)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CODEX_THREAD_ID", None)

    def stage(self, key, state="review_pending"):
        # Synthetic state machine only. Real guard cannot sign these plans.
        plan = read(self.j.plan)
        current = False
        for row in plan["steps"]:
            if row["id"] == key:
                row["status"] = state
                current = True
            else:
                row["status"] = "planned" if current else "passed"
        self.j.plan.write_text(json.dumps(plan))

    def test_idempotent_and_locked_to_real_thread(self):
        os.environ["CODEX_THREAD_ID"] = "t1"
        self.assertRaises(ValueError, self.r.bind, "author", "somebody")
        self.assertRaises(ValueError, self.r.bind, SCI)
        self.assertEqual(self.r.next()["unbound"], ["author"])
        first = self.r.bind("author")
        self.assertEqual(first["stage"], "source")
        self.assertEqual(first, self.r.bind("author"))
        self.assertEqual(self.r.next()["unbound"], [])
        self.assertEqual(len(self.r._entries()[0]), 1)
        assigned = self.r.job()
        self.assertRaises(ValueError, assigned.begin, "canvas")
        self.assertRaises(ValueError, assigned.gate, "review")
        os.environ["CODEX_THREAD_ID"] = "t2"
        self.assertRaises(ValueError, self.r.bind, "author")
        self.assertRaises(ValueError, assigned.require, "survey")
        self.assertRaises(ValueError, self.r.job)

    def test_source_author_and_parallel_reader(self):
        self.r.bind("author", "a1")
        j = self.r.job("a1")
        evidence = []
        for path in j.step("survey")["outputs"]:
            write(j.w/path, {"kind": "test only"})
            evidence.append(j.w/path)
        observations = {k: ("pass", evidence, "Synthetic scope fixture " + k)
                        for k in j.step("survey")["required_checks"]}
        j.finish("survey", observations, "pass")
        j.begin("mechanism")
        self.assertEqual(self.r.next()["unbound"], [COVER])
        self.assertRaises(ValueError, self.r.bind, COVER, "a1")
        author = self.r.job("a1")
        self.assertRaises(ValueError, author.report, "mechanism", COVER, None, {}, "pass")
        packet = self.r.bind(COVER, "reader")
        self.assertEqual(packet["read"], ["input/paper.pdf"])
        reader = self.r.job("reader")
        self.assertRaises(ValueError, reader.finish, "mechanism", {}, "pass")
        self.assertRaises(ValueError, reader.report, "mechanism", COVER, None, {}, "pass")
        self.assertRaises(ValueError, reader.scaffold, "mechanism", COVER, "review", j.w/"checks/other.json")
        self.assertEqual(self.r.advance()["state"], "in_progress")
        self.assertEqual(j.step("blueprint")["status"], "planned")

    def test_anonymous_board_and_new_workers(self):
        self.r.bind("author", "a1")
        self.stage("blueprint", "in_progress")
        self.assertRaises(ValueError, self.r.bind, "author", "a1")
        self.r.bind("author", "a2")
        write(self.j.t/"board/board.png", {})
        write(self.j.t/"board/critique.template.json", {})
        packet = self.r.bind(SKETCH, "blind")
        self.assertEqual([Path(p).name for p in packet["read"]], ["board.png", "critique.template.json"])
        self.assertEqual(packet["write"], "scratch/reviews/sketch")
        self.assertRaises(ValueError, self.r.job("blind").finish, "blueprint", {}, "pass")
        write(self.j.r/"sketch/critique.json", {"reader":"author", "board_sha256":sha(self.j.t/"board/board.png")})
        self.assertRaisesRegex(ValueError, "critique", self.r.job("a2").finish, "blueprint", {}, "pass")
        self.stage("canvas", "in_progress")
        self.assertRaises(ValueError, self.r.bind, "author", "a2")
        self.r.bind("author", "a3")
        self.assertRaises(ValueError, self.r.bind, VIS, "new-reader")
        self.stage("canvas")
        self.assertRaises(ValueError, self.r.bind, SCI, "blind")
        self.assertRaises(ValueError, self.r.bind, VIS, "a3")
        self.assertEqual(self.r.bind(SCI, "science")["read"], ["scratch/model/figure.png"])
        self.assertRaises(ValueError, self.r.bind, VIS, "science")
        self.assertEqual(self.r.bind(VIS, "geometry")["read"], ["scratch/model/figure.png"])
        self.assertRaises(ValueError, self.r.job("science").scaffold, "canvas", SCI,
                          "semantic", self.j.r/"visual/forged.json")
        self.assertRaises(ValueError, self.r.bind, "author", "a2", "package")
        packet = self.r.bind("author", "a4", "package")
        self.assertEqual(packet["read"], [])
        self.assertRaises(ValueError, self.r.job, "a4")

    def test_missing_and_failed_reports_stop(self):
        self.stage("canvas")
        self.r.bind(SCI, "reader1")
        self.r.bind(VIS, "reader2")
        self.assertEqual(self.r.advance()["state"], "review_pending")
        j = self.r.job("reader1")
        obs = {k: ("fail", j.src, "Fixture missing") for k in j.step("canvas")["reviewer_checks"][SCI]}
        path = j.report("canvas", SCI, j.r/"science/review.json", obs, "fail")
        self.assertRaisesRegex(ValueError, "Rejected", self.r.advance)
        path.write_text("{}")
        self.assertRaisesRegex(ValueError, "Changed", self.r.advance)
        self.assertFalse(j.step("canvas").get("reviews"))
        self.assertEqual(j.step("approved_figures")["status"], "planned")

    def test_unbound_and_tampered_evidence(self):
        self.stage("mechanism")
        self.r.bind(COVER, "reader1")
        write(self.j.r/"mechanism/review.json", {})
        self.assertRaisesRegex(ValueError, "Unbound", self.r.advance)
        ledger = next(self.r.ledger.glob("*.json"))
        ledger.write_text(ledger.read_text()+" ")
        self.assertRaisesRegex(ValueError, "history", self.r.next)
        self.j.src.write_bytes(b"changed")
        self.assertRaisesRegex(ValueError, "Protected", self.r.next)

    def test_gate_order_and_preflight(self):
        # Simulate only the control flow and assert calls. Never create a
        # valid review, a signature, or an approval receipt in the test.
        for key, roles, target in (("mechanism", (COVER,), "blueprint"),
                                   ("canvas", (SCI, VIS), "approved_figures")):
            self.stage(key)
            g = _workflow_gate(self.j.plan)
            g.outputs = Mock(return_value={})
            g.verify_finished = Mock()
            g.report = Mock()
            for role in roles:
                self.r.bind(role, "t-"+role)
                path = self.j.r/FOLDERS[role]/"review.json"
                with patch.object(Job, "report", side_effect=lambda *args: write(path, {"status":"pass"}) or path):
                    self.r.job("t-"+role).report(key, role, path, {}, "pass")
            with patch("harness.relay._workflow_gate", return_value=g), patch.object(self.r.j, "accept") as accept, \
                 patch.object(self.r.j, "begin") as begin, patch.object(self.r.j, "require") as require:
                g.report.side_effect = [None]*(len(roles)-1) + [ValueError("review gate failed")]
                self.assertRaisesRegex(ValueError, "review gate", self.r.advance)
                accept.assert_not_called()
                begin.assert_not_called()
                g.report.reset_mock()
                g.report.side_effect = None
                self.r.advance()
                self.assertEqual([c.args[2] for c in g.report.call_args_list], list(roles))
                accept.assert_called_once_with(key, {r:self.j.r/FOLDERS[r]/"review.json" for r in roles})
                require.assert_called_once_with(key, "passed")
                begin.assert_called_once_with(target)
            self.assertFalse(list((self.j.w/"receipts").glob("*-review-*.json")))

    def test_no_bypass_or_bad_scope(self):
        self.stage("canvas", "planned")
        self.assertRaises(ValueError, self.r.advance)  # No genuine blueprint finish.
        self.stage("canvas", "failed")
        self.assertRaises(ValueError, self.r.advance)
        self.stage("canvas")
        self.j.r.mkdir()
        (self.j.r/"science").symlink_to(self.j.f)
        self.assertRaisesRegex(ValueError, "alias", self.r.bind, SCI, "reader2")
        self.assertFalse(self.r.ledger.exists())


# Revision
class RevisionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.run = self.base / "next"
        self.folder = self.run / rv.LAYOUT
        self.old = self.base / "history" / rv.LAYOUT
        for folder in (self.old, self.folder):
            (folder / "native/proof").mkdir(parents=True)

    def test_never_reuse_or_nest_runs(self):
        prior = self.base / "history"
        for dest in (prior, prior / "draft", self.base, self.run):
            with self.assertRaises(ValueError):
                rv.prepare(prior, dest, rv.RULES, "artist")
        self.assertFalse((self.run / rv.PLAN).exists())

    def test_no_unsigned_input(self):
        prior = self.base / "history"
        rv.write(prior / rv.PLAN, dict(scope=dict(mode="figures_only"), steps=[]))
        target = self.base / "unused"
        with self.assertRaisesRegex(ValueError, "signed manuscript"):
            rv.prepare(prior, target, rv.RULES, "artist")
        self.assertFalse(target.exists())

    def test_label_or_colour_change_cannot_replace_geometry(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">'
               '<path id="witness" stroke="#114422" stroke-width="3" d="M12 20 L85 40"/>'
               '<circle cx="12" cy="20" r="6" fill="#114422"/></svg>')
        name = "native/proof/method.svg"
        (self.old / name).write_text(svg)
        new = self.folder / name
        new.write_text(svg.replace("#114422", "#225566"))
        with self.assertRaisesRegex(ValueError, "geometry"):
            rv._compare_native(self.folder, self.old)
        new.write_text(svg.replace("L85 40", "L55 20 L55 40 L85 40"))
        rv._compare_native(self.folder, self.old)
        record = rv.read(self.folder / "prior-native.json")
        self.assertEqual(record["previous"], rv._ref(self.old / name))
        self.assertEqual(record["previous_blind"], rv._ref(self.folder / "prior-native-blind.png"))

    def test_review_is_not_overwritten(self):
        path = self.folder / "science-blind.json"
        rv._store(path, {"first_read": "anonymous"})
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            rv._store(path, {"first_read": "changed"})
        self.assertEqual(rv.read(path), {"first_read": "anonymous"})

    def test_no_unread_or_self_approval(self):
        with self.assertRaises(ValueError):
            rv.submit(self.run, "author", {})
        gate = SimpleNamespace(steps={"reflow": {"status": "in_progress"}, "patch": {"status": "planned"}})
        with patch.object(rv, "_open", return_value=(gate, self.folder, self.old, {})):
            with self.assertRaisesRegex(ValueError, "sealed"):
                rv.submit(self.run, "visual", {})
            with self.assertRaisesRegex(ValueError, "audited patch"):
                rv.finish(self.run, {})
            gate.steps["reflow"]["status"] = "review_pending"
            with self.assertRaisesRegex(ValueError, "Both independent"):
                rv.patch(self.run)
        self.assertFalse((self.run / "deliverables").exists())

    def test_require_actual_observations(self):
        keys = ("placement", "continuity", "references")
        for notes in ({}, dict.fromkeys(keys, "pass"), dict.fromkeys(keys, "repeated observation")):
            with self.assertRaises(ValueError):
                rv._observations(notes, keys)

    def test_physical_worker_guard_is_batch_only(self):
        gate = SimpleNamespace(plan={"authorization": {}})
        with patch("harness.production.join") as join, patch("harness.production.current", return_value="worker"):
            self.assertEqual(rv._actor(gate, "design"), {})
            join.assert_not_called()
            manifest = self.base / "batch.json"
            rv.write(manifest, dict(thread="root", turn="turn"))
            gate.plan = dict(authorization=dict(batch=str(manifest)), scope=dict(protected_inputs=[rv._ref(manifest)]))
            gate.base = self.base / "jobs" / "example" / ".workflow"
            self.assertEqual(rv._actor(gate, "science"), {"physical_thread": "worker"})
            join.assert_called_once_with(self.base, "example", "science")
            rv.write(self.folder / "reflow-self.json", dict(physical_thread="other"))
            with patch("harness.production.binding_record", return_value={"workers": {"design": "worker"}}):
                with self.assertRaisesRegex(ValueError, "worker mismatch"):
                    rv._check_threads(gate, self.folder)
            manifest.write_text("{}")
            with self.assertRaisesRegex(ValueError, "Unbound production"):
                rv._actor(gate, "visual")

    def test_preview_matches_new_increment_and_six_checks(self):
        source = self.run / "input/paper.pdf"
        source.parent.mkdir()
        folder = self.folder
        art = folder / "native/proof/figure.pdf"
        with fitz.open() as doc:
            page = doc.new_page(width=240, height=160)
            page.insert_text((15, 20), "Synthetic manuscript")
            page.insert_text((15, 120), "Figure S. Segment")
            doc.save(source)
        with fitz.open() as doc:
            doc.new_page(width=80, height=40).draw_line((4, 4), (76, 36))
            doc.save(art)
        for where in (self.old, folder):
            shutil.copyfile(source, where / "blank.pdf")
        rv.write(folder / "layout.json", dict(source=rv.sha(source), anchor=1))
        rv.write(self.old / "finalcheck.json", dict(source_sha256=rv.sha(source),
                 base_sha=rv.sha(source), pdf_hash="synthetic-control"))
        rv.write(folder / "placements.json", dict(source_sha256=rv.sha(source), placements=[
            dict(figure_id="Supplement", page=1, roi_pt=[15, 40, 95, 80],
                 figure_pdf="native/proof/figure.pdf", figure_sha256=rv.sha(art))]))
        preview = folder / "preview.pdf"
        rv._render(folder, preview)
        gate = SimpleNamespace(plan=dict(task_id="synthetic", authorization=dict(prior_release="fixture")))
        rv._audit(gate, folder, self.old, preview, True)
        rv._render(folder, folder / "other.pdf")
        self.assertEqual(rv.sha(preview), rv.sha(folder / "other.pdf"))
        self.assertTrue((folder / "candidate.png").is_file())
        self.assertEqual(len(rv.read(folder / "precheck.json")["checks"]), 6)
        (folder / "blank.pdf").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            rv._render(folder, folder / "unverified.pdf")
        self.assertFalse((folder / "unverified.pdf").exists())


# Compact
class CompactTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"new-run"
        (self.root/"input").mkdir(parents=True)
        (self.root/"input/paper.pdf").write_bytes(b"scope-test")

    def begin(self, slug="unit"):
        return start(self.root,slug,"2-4,6","method only",[350,180],"scientist","isolated test")

    def test_start_only_and_preserve_roles(self):
        job = self.begin()
        self.assertEqual(job.state()["state"], "in_progress")
        self.assertEqual(job.step("canvas")["required_reviewers"],[SCI,VIS])
        self.assertEqual(job.step("mechanism")["required_reviewers"],[COVER])
        self.assertEqual(sha(job.src),sha(job.f/"evidence/original.pdf"))
        for name in STORY:
            self.assertTrue(any(x.endswith("/story/"+name) for x in job.step("blueprint")["outputs"]))
            self.assertTrue(any(x.endswith("/story/"+name) for x in job.step("approved_figures")["outputs"]))
        self.assertRaises(ValueError,job.release)
        self.assertRaises(ValueError,job.package)
        self.assertRaises(ValueError,job.finish,"survey",{},"pass")
        self.assertRaises(ValueError,job.begin,"canvas")
        self.assertRaises(ValueError,self.begin)
        self.assertEqual(read(job.plan)["revision"],1)

    def test_transient_style_preserves_local_references(self):
        from unittest.mock import patch
        job = self.begin()
        raw = job.f/"draft.json"
        raw.write_text("{}")
        def trace(cmd,*args):
            paths = [Path(args[args.index(key)+1]) for key in ("--scene","--out")]
            self.assertTrue(all(p.parent==job.f for p in paths))
            paths[1].write_text("{}")
            if cmd=="match-color":
                raise ValueError("deliberate failure")
        with patch.object(job,"require"), patch("harness.compact.cli",side_effect=trace):
            with self.assertRaisesRegex(ValueError,"deliberate failure"):
                job.render(raw)
        self.assertEqual(list(job.f.glob("*.json")), [raw])

    def test_discovery_matches_cli(self):
        import argparse
        from harness import cli
        action = next(item for item in cli._parser()._actions if isinstance(item,argparse._SubParsersAction))
        published = read(cli.ROOT/"module.json")["cli"]["commands"]
        self.assertCountEqual(published, list(action.choices))

    def test_original_inventory_and_no_guessed_edges(self):
        from harness.compact import inventory, crosswalk, graph
        job = self.begin()
        original = inventory(job,job.f,job.owner,"one observed relation",
            {"token":("node","p.1","tokens"),"join":("dependency","p.1","join tokens")})
        mapping = {"token":(["x"],"source object"),"join":(["link"],"joint operation")}
        self.assertRaises(ValueError,crosswalk,original,job.f,"wrong",mapping)
        self.assertRaises(ValueError,crosswalk,original,job.f,job.owner,{})
        detail = crosswalk(original,job.f,job.owner,mapping)
        self.assertEqual(detail["source_coverage"][1]["dependency_ids"],["link"])
        from unittest.mock import patch
        with patch.object(job,"require"):
            args = (job,"inspect","local",{"a":("p.1","tokens are joined")},
                {"x":("data","Tokens","separate",["a"]),"y":("output","Union","joint",["a"])},
                {"link":("x","y","join","units","both",["a"])},{"c":("joint",["a"],["path"])})
            with self.assertRaises(ValueError):
                graph(*args, {"path":("c","both",["y","x"],["link"],"order")})
            self.assertFalse((job.f/"mechanism.json").exists())
            result = graph(*args, {"path":("c","both",["x","y"],["link"],"order")})
            self.assertEqual(read(result)["required_paths"][0]["node_ids"],["x","y"])

    def test_shared_objects_but_distinct_connector_namespace(self):
        from harness.mechanism_contracts import check_binding_ids
        nodes = [{"scene_ids":["marker","shared"]},{"scene_ids":["shared","point"]}]
        operation = dict(representation="internal_operation",container_id="frame",label_ids=["label"])
        for item in ("marker","frame","label"):
            with self.subTest(item=item), self.assertRaisesRegex(ValueError,"distinct: "+item):
                check_binding_ids(nodes,[operation,dict(representation="connector",connector_ids=[item])])
        both = dict(representation="connector",connector_ids=["route"])
        check_binding_ids(nodes,[operation,both,both])

    def test_no_path_injection(self):
        for key in ("../escape", "survey", "a/../b", "reviews"):
            self.assertRaises(ValueError,self.begin,key)
        self.assertFalse((self.root/".workflow").exists())
