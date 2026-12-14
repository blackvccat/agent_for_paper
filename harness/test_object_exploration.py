"""Offline metamorphic and source-binding tests; no paper-specific fixtures."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.object_exploration import choose, plan, explore, export, fingerprint
from harness.method_design import validate_layout_choice
from harness.method_options import propose
from harness.test_mechanism_contracts import fixture
from harness.review_contracts import reference


def facts(text):
    return dict(caption=text,caption_page=1,language="en",operations=[],
                objects=[dict(id=str(i),label=s,evidence=[dict(page=1,quote=text)])
                         for i,s in enumerate(("source","tokens","views"))])


class ExplorationTests(unittest.TestCase):
    def test_general_cues(self):
        for text,expected in [
            ("Local nodes communicate by message passing.","neighbourhood"),
            ("Univariate waveforms segmented into windows.","intervals"),
            ("A mask is applied to input images.","occlusion"),
            ("Two modalities share matching labels.","matching"),
            ("Items are reordered using context.","ordering"),
            ("We compare the angle between two vectors.","directions"),
            ("Contextualized sequences of words.","sequence")]:
            self.assertEqual(choose(facts(text))[0]["carrier"],expected)

    def test_no_negated_or_unrelated_action(self):
        for s in ("Images without masking.","No masked image tokens.","Compare unmasked images.",
                  "Figure 2. Example results on masked images."):
            f=facts(s)
            f["excerpts"]=[dict(page=4,quote="A network performs message passing between nodes.")]
            self.assertEqual(plan(f)["carrier"],"inventory")

    def test_unsupported_details_are_not_added(self):
        s="Mask image patches. Encode the visible patches."
        self.assertEqual([v["key"] for v in plan(facts(s))["views"]],["masked","gather"])
        self.assertEqual(plan(facts("Patches in a masked image."))["carrier"],"inventory")

    def test_names_do_not_supply_operations(self):
        for name in ("PatchTST","PatchMixer","WindowNet","Other"):
            text=f"{name} architecture. Time series data is split into several channels."
            self.assertEqual(plan(facts(text))["carrier"],"inventory")
            r=plan(facts(text+" Each channel is segmented into patches and used as tokens."))
            self.assertEqual(r["carrier"],"intervals")
            self.assertEqual(r["choices"][0]["relation"],"segmented")

    def test_unsupported_order_and_norm_are_not_angles(self):
        for text in ("Visible image patches are masked after encoding.",
                     "Encoding before masking the visible image patches.",
                     "Match gradient norms without projecting them.",
                     "Gradient vectors with L2-norm balancing."):
            self.assertEqual(plan(facts(text))["carrier"],"inventory")

    def test_non_latin_does_not_get_english_art(self):
        f=facts("节点通过图结构进行消息传递。")
        f["language"]="zh"
        self.assertEqual(choose(f)[0]["carrier"],"neighbourhood")
        self.assertEqual(plan(f)["carrier"],"inventory")

    def test_alternatives_nondestructive_and_distinct(self):
        f=facts("Time series channels use segmented windows as tokens.")
        before=json.dumps(f)
        for x,y in [(540,310),(504,216),(360,440)]:
            r=plan(f,width=x,height=y)
            self.assertEqual(fingerprint(r),fingerprint(plan(f,width=x,height=y)))
            self.assertEqual(r["selected"],r["alternatives"][0]["id"])
            parts=[str(a["partition"]) for a in r["alternatives"]]
            self.assertGreaterEqual(len(set(parts)),2)
            for a in r["alternatives"]:
                rects=[]
                for v in a["views"]:
                    left,top,w,h=v["rect"]
                    self.assertTrue(0<=left<left+w<=x and 0<=top<top+h<=y)
                    for X,Y,W,H in rects:
                        self.assertTrue(X+W<=left or left+w<=X or top+h<=Y or Y+H<=top)
                    rects.append(v["rect"])
        self.assertEqual(before,json.dumps(f))

    def test_aspect_and_semantics_affect_choice(self):
        f=facts("Pairs of modalities with matched samples.")
        self.assertNotEqual(plan(f)["selected"],plan(f,width=360,height=440)["selected"])
        self.assertNotEqual(plan(f)["carrier"],plan(facts("Ranked candidate items."))["carrier"])

    def test_block_impossible_page(self):
        with self.assertRaises(ValueError):
            plan(facts("Contextual tokens."),width=60,height=220)

    def test_new_choices_replay_and_bind_actual_nodes(self):
        with TemporaryDirectory() as d:
            m,b,*_=fixture(Path(d))
            options=propose(m,bind_search=True)
            x=dict(candidates=options["candidates"])
            bindings={v["id"]:v["scene_ids"] for v in b["node_bindings"]}
            node=next(iter(bindings))
            def check():
                validate_layout_choice(x,m,bindings,Path(d))
            with self.assertRaises(ValueError):
                check()
            x["layout_choice"]=dict(options["layout_choice"],rationale="Retain comparison",node_ids=[node],scene_ids=bindings[node])
            check()
            for k,v in (("scene_ids",["invisible"]),("search_sha256","wrong"),("carrier","fake"),("layout","changed")):
                old=x["layout_choice"][k]
                x["layout_choice"][k]=v
                with self.assertRaises(ValueError):
                    check()
                x["layout_choice"][k]=old

    def test_study_artifacts_are_bound(self):
        from harness.object_exploration import attach
        with TemporaryDirectory() as d:
            base=Path(d)
            m,b,*_=fixture(base)
            options=propose(m,bind_search=True)
            path=base/"mechanism.json"
            result=explore(None,mechanism=path)
            report=export(result,base/"render")
            self.assertTrue(report["review_required"])
            with self.assertRaises(ValueError):
                export(result,base/"render")
            attach(options,m,report)
            bindings={v["id"]:v["scene_ids"] for v in b["node_bindings"]}
            node=next(iter(bindings))
            options["layout_choice"].update(study=reference(base/"render/exploration.json"),
                         mechanism=reference(path),rationale="Compare positions",
                         node_ids=[node],scene_ids=bindings[node])
            validate_layout_choice(options,m,bindings,base)
            (base/"render/figure.png").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                validate_layout_choice(options,m,bindings,base)


if __name__=="__main__":
    unittest.main()
