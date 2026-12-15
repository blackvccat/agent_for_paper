"""Handoff and failure tests. No independent approval receipts are produced."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.compact import COVER, SCI, VIS, Job, read, sha, start, write
from harness.relay import Relay, SKETCH, FOLDERS, _workflow_gate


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


if __name__ == "__main__":
    unittest.main()
