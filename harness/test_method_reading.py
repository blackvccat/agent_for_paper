"""Method-body proofs using isolated, synthetic papers, with no model calls."""
from argparse import Namespace
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import fitz
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.method_reading import read_pages, compile_study, validate, check_binding
from harness.review_contracts import reference


class Reading(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        self.p=p
        self.a=Namespace(source=p/"paper.pdf",reading=p/"reading.json",story=p/"story.json",
                         svg=p/"method.svg",out_dir=p/"result",summary=True,backend="mupdf")
        with fitz.open() as doc:
            page=doc.new_page()
            for i,t in enumerate(["Figure 7. Summary of the method.",
                                  "At dusk the left lobe folds inward.",
                                  "After cooling, the tip returns to its original position."]):
                page.insert_text((26,40+i*60),t)
            doc.save(self.a.source)
        self.data=read_pages(self.a.source,"1")
        self.a.reading.write_text(json.dumps(self.data))
        self.story=dict(version=1,source_sha256=self.data["source_sha256"],question="When does the tip return?",
                        answer="After cooling",scope="Cycle",language="en",omissions="Duration",
                        selection_reason="See both registrations",selected="overlay",
                        alternatives=[dict(id=i,entry="tip",visual_relation=s,risk="Shape ambiguity")
                                      for i,s in [("overlay","overlap"),("pair","pair against baseline")]],
                        evidence=[dict(id=str(i),block=f"p1b{i}",quote=self.data["blocks"][f"p1b{i}"]["text"],
                                       role="body",section="Method") for i in [1,2]],
                        claims=[dict(id="tip",subject="tip",change="return",condition="cooled",
                                     cannot_infer="duration",evidence=["1","2"],ink_ids=["trace"])])
        self.a.story.write_text(json.dumps(self.story))
        self.svg=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60" width="120pt" height="60pt"><g id="trace"><path d="M8 8 L30 40 L48 9" fill="none" stroke="#334477"/></g></svg>'
        self.a.svg.write_bytes(self.svg)

    def test_unfamiliar_method_without_carrier_lookup(self):
        with patch("harness.object_exploration.choose",side_effect=AssertionError):
            report=compile_study(self.a)
        self.assertTrue(report["independent_review_required"])
        self.assertEqual(report["body_blocks"],["p1b1","p1b2"])
        with self.assertRaises(ValueError):
            compile_study(self.a)

    def test_caption_cannot_supply_prose(self):
        a=self.story["evidence"][1]
        a.update(block="p1b0",quote=self.data["blocks"]["p1b0"]["text"])
        for role in ("caption","body"):
            a["role"]=role
            with self.assertRaises(ValueError):
                validate(self.data,self.story,self.svg)

    def test_wrong_quote(self):
        self.story["evidence"][0]["quote"]="This passage is invented."
        with self.assertRaises(ValueError):
            validate(self.data,self.story,self.svg)

    def test_no_hidden_marks(self):
        for change in [b'id="missing"',b'id="trace" display="none"',b'id="trace" style="opacity:0"']:
            with self.assertRaises(ValueError):
                validate(self.data,self.story,self.svg.replace(b'id="trace"',change))

    def test_cannot_relabel_same_relation(self):
        self.story["alternatives"][1]["visual_relation"]="  OVERLAP"
        with self.assertRaises(ValueError):
            validate(self.data,self.story,self.svg)

    def test_mutated_index_and_wrong_source(self):
        self.data["blocks"]["p1b1"]["text"]="altered"
        self.a.reading.write_text(json.dumps(self.data))
        with self.assertRaises(ValueError):
            compile_study(self.a)
        self.assertFalse(self.a.out_dir.exists())
        with self.assertRaises(ValueError):
            read_pages(self.a.source,"1-12")

    def test_actual_scene_and_proof_replay(self):
        compile_study(self.a)
        b={key:reference(getattr(self.a,key)) for key in ["source","story","reading","svg"]}
        b.update(report=reference(self.a.out_dir/"report.json"),
                 realization={"tip":dict(node_id="mechanism",scene_ids=["drawing"])})
        m={"sources":[b["source"]]}
        check_binding(b,self.p,m,{"mechanism":["drawing"]})
        with self.assertRaises(ValueError):
            check_binding(b,self.p,m,{"mechanism":["other"]})
        (self.a.out_dir/"figure.pdf").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            check_binding(b,self.p,m,{"mechanism":["drawing"]})


if __name__=="__main__":
    unittest.main()
