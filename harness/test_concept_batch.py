"""Synthetic sketch reads only. No approvals, external papers or model calls."""
import shutil
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import test_method_reading as fixture
from harness.compact import Job, SCI, VIS, cli, plan_for, read, sha, write
from harness.concept_batch import board, compose, group, label, svg
from harness.method_reading import check_binding


class ConceptBatch(unittest.TestCase):
    def setUp(self):
        sample = fixture.Reading()
        sample.setUp()
        self.addCleanup(sample.doCleanups)
        run = sample.p/"run"
        (run/"input").mkdir(parents=True)
        shutil.copyfile(sample.a.source, run/"input/paper.pdf")
        plan = plan_for(run, "unit", "1", "synthetic", [240, 120], "author", "isolated fixture")
        next(s for s in plan["steps"] if s["id"] == "blueprint")["status"] = "in_progress"
        write(run/".workflow/plan.json", plan)
        self.job = j = Job(run)
        (j.f/"evidence").mkdir(parents=True)
        shutil.copyfile(j.src, j.f/"evidence/original.pdf")
        cli("read-method", "--source", j.src, "--pages", "1", "--out", j.s/"survey/reading.json", "--summary")
        write(j.f/"mechanism.json", dict(nodes=[dict(id="site")]))
        self.ideas = [dict(id=str(i), question=f"Question {i}", focus=["tip"], entry="Start",
                           visual_relation=f"Relation {i}", risk="Ambiguous", shortlist_reason="Test")
                      for i in range(6)]
        self.trace = group("trace", '<path d="M8 8 L30 40 L48 9" fill="none" stroke="#334477"/>')
        for row, art in zip(self.ideas, [self.trace, group("trace", '<circle cx="35" cy="30" r="20"/>'),
                                         group("trace", '<rect x="10" y="10" width="40" height="18"/>')]):
            row.update(svg=svg(120, 60, art), marks={"tip":"trace"})
        self.live = svg(120, 60, self.trace, label("a", 65, 24, "Tip"))
        self.evidence = {k: sample.story[k] for k in
                         ("question","answer","scope","language","omissions","evidence","claims")}
        self.choice = dict(primary="0", reason="Compare both states", correction="Mark the tip",
                           tradeoffs=[dict(id=str(i), gain=f"Gain {i}", cost="Test") for i in range(3)],
                           transfers=[{"from":"0", "claim":"tip", "to":"trace", "why":"Keep the trace"}])
        self.links = {"tip":dict(node_id="site", scene_ids=["mark"])}

    def submit(self):
        return board(self.job, ["tip"], self.ideas)

    def reviewed(self, reader="fixture-reader"):
        paths = self.submit()
        template = read(paths["template"])
        template["reader"] = reader
        for obs in template["observations"]:
            obs.update(first_read="Fixture " + obs["id"], risk="Fixture risk", without_labels="Fixture cue")
        write(paths["critique"], template)
        return paths

    def finish(self, art=None):
        return compose(self.job, self.choice, self.evidence, self.live if art is None else art, self.links)

    def test_cli_to_portable_binding(self):
        paths = self.reviewed()
        j = self.job
        self.assertEqual(set(paths), {"board", "template", "critique"})
        self.assertEqual(read(paths["template"])["reader"], "")
        self.assertEqual(read(paths["template"])["board_sha256"], sha(paths["board"]))
        self.assertEqual([o["id"] for o in read(paths["template"])["observations"]], list("ABC"))
        before = sha(paths["critique"])
        result = self.finish(lambda: self.live)
        self.assertEqual(result["source"]["path"], "evidence/original.pdf")
        self.assertEqual(result["svg"]["path"], "story/proof/method.svg")
        self.assertEqual(read(j.t/"proof/lettering.json")["width_pt"], 240)
        self.assertEqual(read(j.t/"decision.json")["author"], j.owner)
        self.assertEqual(sha(paths["critique"]), before)
        report = check_binding(result, j.f, {"sources":[result["source"]]}, {"site":["mark"]})
        self.assertEqual(report["selected"], "0")
        self.assertEqual(report["transfers"], 1)
        self.assertRaisesRegex(ValueError, "fresh selection", self.finish)
        self.assertRaisesRegex(ValueError, "fresh study", self.submit)

    def test_design_packet_and_pinned_selection_retry(self):
        import json
        from harness.concept_batch import brief,lock_design
        from unittest.mock import patch
        job=self.job
        anchors=[dict(id="ref",locator="p1",statement="original")]
        sample=dict(nodes=[dict(id="site",kind="data",label="sample",source_anchors=["ref"])],
                    purpose="compare",scope_boundary="single",source_anchors=anchors,
                    dependencies=[],required_paths=[])
        (job.f/"mechanism.json").write_text(json.dumps(sample))
        packet=brief(job)
        chunk=next(iter(packet["blocks"]))
        self.assertTrue(brief(job,[chunk])["text"][chunk].startswith(packet["blocks"][chunk]))
        self.assertRaisesRegex(ValueError,"Unknown source block",brief,job,["missing"])
        self.reviewed()
        def seal(svg):
            return lock_design(job,self.choice,self.evidence,lambda:svg,self.links,
                bindings={},dependencies={},art={},treatments={},choices={},language={},legend={},
                purpose="comparison",formulae=[])
        with patch("harness.compact.blueprint",side_effect=ValueError("layout incomplete")):
            self.assertRaisesRegex(ValueError,"layout incomplete",seal,self.live)
            self.assertRaisesRegex(ValueError,"layout incomplete",seal,self.live)
            self.assertRaisesRegex(ValueError,"Artwork changed",seal,self.live.replace("Tip","Top"))
            self.choice["reason"]="a different justification"
            self.assertRaisesRegex(ValueError,"another selection",seal,self.live)

    def test_escaped_labels(self):
        element = ET.fromstring(svg(100, 50, label('x"', 1, 20, "a & b < c")))[0]
        self.assertEqual(element.text, "a & b < c")
        self.assertEqual(element.get("id"), 'label-x"')

    def test_no_partial_board(self):
        j = self.job
        self.assertRaisesRegex(ValueError, "6–10", board, j, ["tip"], self.ideas[:-1])
        self.ideas[1]["marks"] = {}
        self.assertRaisesRegex(ValueError, "claims", self.submit)
        self.ideas[1] = dict(self.ideas[1], marks={"tip":"trace"}, svg=self.ideas[0]["svg"])
        self.assertRaisesRegex(ValueError, "Too similar", self.submit)
        self.assertFalse(j.t.exists())
        self.assertFalse(j.r.exists())

    def test_independent_read_required(self):
        paths = self.submit()
        self.assertFalse(paths["critique"].exists())
        self.assertRaisesRegex(ValueError, "critique", self.finish)
        for reader in ["AUTHOR", SCI, VIS]:
            write(paths["critique"], dict(read(paths["template"]), reader=reader))
            self.assertRaisesRegex(ValueError, "independent", self.finish)
            paths["critique"].unlink()
        write(paths["critique"], dict(read(paths["template"]), reader="fixture"))
        self.assertRaisesRegex(ValueError, "first_read", self.finish, lambda: self.fail("premature drawing"))
        self.assertFalse((self.job.t/"decision.json").exists())

    def test_changed_source(self):
        (self.job.f/"evidence/original.pdf").write_bytes(b"stale")
        self.assertRaisesRegex(ValueError, "Changed source", self.submit)

    def test_stale_or_incomplete_mapping(self):
        paths = self.reviewed()
        self.assertRaisesRegex(ValueError, "Map every", compose, self.job, self.choice, self.evidence,
                               self.live, {})
        self.assertRaisesRegex(ValueError, "Conflicting", compose, self.job, dict(self.choice, author=SCI),
                               self.evidence, self.live, self.links)
        self.links["tip"]["node_id"] = "other"
        self.assertRaisesRegex(ValueError, "mechanism node", self.finish)
        (self.job.t/"sketch-2.svg").write_text(self.live)
        self.assertRaisesRegex(ValueError, "drawings changed", self.finish)
        self.assertTrue(paths["board"].is_file())

    def test_failed_lettering_and_composition_leave_board_intact(self):
        paths = self.reviewed()
        frozen = {key:sha(path) for key, path in paths.items()}
        self.assertRaisesRegex(ValueError, "letter-method", self.finish, svg(120, 60, self.trace))
        self.evidence["evidence"][0]["quote"] = "An unsupported quotation"
        self.assertRaisesRegex(ValueError, "Missing quotation", self.finish)
        self.assertEqual(frozen, {key:sha(path) for key, path in paths.items()})
        for name in ("decision.json", "evidence.json", "story.json", "proof"):
            self.assertFalse((self.job.t/name).exists())


if __name__ == "__main__":
    unittest.main()
