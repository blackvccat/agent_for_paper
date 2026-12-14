"""Real, small SVG, PNG and PDF fixtures. No model calls or external papers."""
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import divergence as d
from harness.method_design import require_method_search
from harness.method_reading import validate, compile_study, check_binding
from harness.review_contracts import reference
from harness import test_method_reading as fixture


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


if __name__ == "__main__":
    unittest.main()
