"""Divergence Concept Batch regression cases."""
import json
import shutil
import sys
import tempfile
import unittest
from argparse import Namespace
from copy import deepcopy
from harness import divergence as d
from harness.compact import Job, SCI, VIS, cli, plan_for, read, sha, write
from harness.concept_batch import board, compose, group, label, svg as batch_svg
from harness.method_design import require_method_search
from harness.method_reading import check_binding
from harness.method_reading import validate, compile_study, check_binding
from harness.review_contracts import reference
from pathlib import Path
from tests import test_method_reading as fixture
from xml.etree import ElementTree as ET

def svg(shape):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60" width="120pt" height="60pt">'
            '<g id="trace" fill="#992233">'+shape+'</g></svg>')


class Divergence(unittest.TestCase):
    def setUp(self):
        self.case = fixture.Reading()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.p, self.story = self.case.p, self.case.story
        options = [dict(id=str(i),question="Question "+str(i),focus=["tip"],entry="Start",
                        visual_relation="Relation "+str(i),risk="Unclear",shortlist_reason="Focus")
                   for i in range(6)]
        self.concepts = dict(version=1,source_sha256=self.story["source_sha256"],
                             claim_ids=["tip"],concepts=options)
        self.drawings = [self.case.svg.decode(),svg('<circle cx="35" cy="30" r="20"/>'),
                         svg('<rect x="10" y="10" width="40" height="18"/>'),
                         svg('<path d="M18 23 L55 5 L33 50 L51 42 Z"/>')]
        for i in range(3):
            self.add(i)
        self.a = Namespace(concepts=self.p/"ideas.json",out_dir=self.p/"board",deck=self.p/"board/deck.json",
                           critique=self.p/"read.json",decision=self.p/"decision.json",story=self.case.a.story,
                           out=self.p/"version2.json")

    def add(self,i):
        name = str(i)+".svg"
        (self.p/name).write_text(self.drawings[i])
        self.concepts["concepts"][i].update(sketch=name,marks={"tip":"trace"})

    def board(self):
        self.a.concepts.write_text(json.dumps(self.concepts))
        d.sketch(self.a)
        return d.read(self.a.deck)

    def decide(self):
        deck = self.board()
        critic = d.read(self.a.out_dir/"critique.template.json")
        critic.update(reader="peer")
        for obs in critic["observations"]:
            obs.update(first_read="Seen "+obs["id"],risk="Misread",without_labels="Shape cues")
        self.a.critique.write_text(json.dumps(critic))
        self.decision = dict(author="writer",primary="0",reason="Align both states",
            correction="Explain the time",deck_sha256=deck["deck_sha256"],
            tradeoffs=[dict(id=r["id"],gain="Spot "+r["id"],cost="Cost") for r in deck["drafts"]],
            transfers=[{"from":"0","claim":"tip","to":"trace","why":"Preserve the trajectory"}])
        self.a.decision.write_text(json.dumps(self.decision))
        d.select(self.a)
        return d.read(self.a.out)

    def test_end_to_end_and_replay(self):
        self.add(3)
        self.decide()
        args = self.case.a
        args.legacy_study = False
        args.story = self.a.out
        compile_study(args)
        ref = {key:reference(getattr(args,key)) for key in ["source","story","reading","svg"]}
        ref.update(report=reference(args.out_dir/"report.json"),
                   realization={"tip":dict(node_id="site",scene_ids=["mark"])})
        result = check_binding(ref,self.p,{"sources":[ref["source"]]}, {"site":["mark"]})
        self.assertEqual(result["shortlist"],list("0123"))
        self.assertEqual(result["transfers"],1)

    def test_repeat_render_uses_fresh_folder(self):
        self.board()
        with self.assertRaisesRegex(ValueError,"fresh board"):
            d.sketch(self.a)

    def test_legacy_draft_requires_opt_in(self):
        self.case.a.legacy_study = False
        with self.assertRaisesRegex(ValueError,"select-method"):
            compile_study(self.case.a)

    def test_new_blueprint_no_bypass(self):
        x = dict(purpose="overview")
        m = dict(nodes=[{}, {}, {}])
        with self.assertRaisesRegex(ValueError,"sketch comparison"):
            require_method_search(x,m)
        require_method_search(dict(purpose="reproduction"),m)
        require_method_search(dict(x,constraint="Fixed simple graph"),dict(nodes=[{},{}]))

    def test_fewer_than_six_ideas(self):
        self.concepts["concepts"].pop()
        with self.assertRaisesRegex(ValueError,"6–10"):
            self.board()

    def test_relabelled_relationship(self):
        self.concepts["concepts"][5]["visual_relation"]="  RELATION  0 "
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            self.board()

    def test_missing_thumbnail(self):
        self.concepts["concepts"][2].pop("sketch")
        with self.assertRaisesRegex(ValueError,"Draw"):
            self.board()

    def test_cosmetic_variants(self):
        for variant in (self.drawings[0].replace("#334477","red").replace("</svg>",'<text x="0" y="26">NEW</text></svg>'),
                        self.drawings[0].replace('<g ','<g transform="rotate(180 60 30)" '),
                        self.drawings[0].replace('</svg>','<path id="label-title" d="M10 5H100V24Z"/></svg>')):
            with self.subTest(svg=variant):
                (self.p/"1.svg").write_text(variant)
                with self.assertRaisesRegex(ValueError,"Too similar"):
                    self.board()

    def test_occluded_offpage_and_invisible(self):
        for bad in (self.drawings[1].replace("35","235"),self.drawings[1].replace('id="trace"','id="trace" opacity="0"'),
                    self.drawings[1].replace('</svg>','<rect width="120" height="60" fill="white"/></svg>')):
            (self.p/"1.svg").write_text(bad)
            with self.assertRaisesRegex(ValueError,"Invisible"):
                self.board()

    def test_rejects_untrusted_paths_and_active_svg(self):
        (self.p/"1.svg").write_text(svg('<script>1</script>'))
        with self.assertRaisesRegex(ValueError,"static"):
            self.board()
        self.concepts["concepts"][1]["sketch"]="../other.svg"
        with self.assertRaisesRegex(ValueError,"inside"):
            self.board()

    def test_unreviewed_board_and_self_review(self):
        story = self.decide()
        for key,value in [("reader","WRITER"),("board_sha256","f"*64),("observations",[])]:
            design=deepcopy(story["design"])
            design["critique"][key]=value
            design["decision"]["critique_sha256"]=d.digest(design["critique"])
            with self.assertRaises(ValueError):
                d.selection(design,story)
        (self.a.out_dir/"board.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"Changed review"):
            d.select(self.a)

    def test_changed_draft_or_missing_tradeoff(self):
        story = self.decide()
        for field in ("deck","decision"):
            changed = deepcopy(story)
            if field=="deck":
                changed["design"][field]["drafts"][0]["svg"]=self.drawings[1]
            else:
                changed["design"][field]["tradeoffs"].pop()
            with self.assertRaises(ValueError):
                validate(self.case.data,changed,self.case.svg)

    def test_cannot_change_winner_or_reuse_id(self):
        story = self.decide()
        with self.assertRaisesRegex(ValueError,"overrides"):
            validate(self.case.data,dict(story,selected="1"),self.case.svg)
        with self.assertRaisesRegex(ValueError,"feature lost"):
            validate(self.case.data,story,self.drawings[1].encode())
        with self.assertRaisesRegex(ValueError,"version 2"):
            validate(self.case.data,dict(story,version=1),self.case.svg)

    def test_transfer_needs_selected_claim(self):
        story=self.decide()
        story["design"]["decision"]["transfers"][0]["to"]="another"
        with self.assertRaisesRegex(ValueError,"Transfer"):
            validate(self.case.data,story,self.case.svg)


# Concept batch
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
            row.update(svg=batch_svg(120, 60, art), marks={"tip":"trace"})
        self.live = batch_svg(120, 60, self.trace, label("a", 65, 24, "Tip"))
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
        element = ET.fromstring(batch_svg(100, 50, label('x"', 1, 20, "a & b < c")))[0]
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
        self.assertRaisesRegex(ValueError, "letter-method", self.finish, batch_svg(120, 60, self.trace))
        self.evidence["evidence"][0]["quote"] = "An unsupported quotation"
        self.assertRaisesRegex(ValueError, "Missing quotation", self.finish)
        self.assertEqual(frozen, {key:sha(path) for key, path in paths.items()})
        for name in ("decision.json", "evidence.json", "story.json", "proof"):
            self.assertFalse((self.job.t/name).exists())
