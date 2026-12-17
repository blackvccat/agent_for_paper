"""Object Extraction Object Exploration regression cases."""
import fitz
import json
import sys
import tempfile
import unittest
from harness.method_design import validate_layout_choice
from harness.method_options import propose
from harness.object_exploration import choose, plan, explore, export, fingerprint
from harness.object_extraction import extract
from harness.review_contracts import reference
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test_mechanism_contracts import fixture

class ExtractionTests(unittest.TestCase):
    def manuscript(self, *pages):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        pdf = Path(directory.name) / "unrelated-title.pdf"
        with fitz.open() as document:
            for blocks in pages:
                page = document.new_page()
                for i, body in enumerate(blocks):
                    font = "china-s" if any(ord(c) > 255 for c in body) else "helv"
                    page.insert_text((30, 50 + 68 * i), body, fontname=font, fontsize=9)
            document.save(pdf)
        return pdf

    def test_scope_provenance_and_repeatability(self):
        path = self.manuscript(
            ["Catherine Spruce and James Field", "Stanford University", "Abstract",
             "We track copper beads in water. We group the beads.", "1. Introduction",
             "Figure 2 shows the results.", "Fig. 1. Silver apples."],
            ["Fig. 2: Copper beads are divided into chan-\nnels. We track the beads.",
             "3. Methods", "We sort the beads and measure channels.", "Table 1. Jade nuggets.",
             "References", "Stewart, P. Gold rings and other souvenirs."])
        original = path.read_bytes()
        result = extract(path, figure="Figure 2")
        self.assertEqual(result, extract(path, figure="Fig. 2"))
        self.assertEqual(original, path.read_bytes())
        self.assertEqual(result["language"], "en")
        self.assertEqual(result["caption_page"], 2)
        self.assertIn("channels.", result["caption"])
        self.assertIn("channels", [o["label"] for o in result["objects"]])
        self.assertIn("track", [o["label"] for o in result["operations"]])
        self.assertEqual(result["objects"][0]["label"], "beads")
        self.assertEqual({e["page"] for e in result["objects"][0]["evidence"]}, {1, 2})
        self.assertNotRegex(json.dumps(result), r"apples|Spruce|nuggets|Stanford|Stewart|souvenirs|unrelated")
        for group in ("objects", "operations"):
            scores = [o["score"] for o in result[group]]
            self.assertEqual(scores, sorted(scores, reverse=True))
            for item in result[group]:
                self.assertTrue(item["evidence"])
                for ref in item["evidence"]:
                    self.assertIn(ref["page"], (1, 2))
                    self.assertIn(item["label"].lower(), ref["quote"].lower())

    def test_chinese_and_full_width_figure_id(self):
        path = self.manuscript(["图 １：将玻璃珠分组，跟踪玻璃珠的位置。", "图 1 显示了测量结果。"])
        result = extract(path, figure="Figure 1")
        self.assertEqual(result["language"], "zh")
        self.assertIn("玻璃珠", [o["label"] for o in result["objects"]])
        self.assertIn("分组", [o["label"] for o in result["operations"]])
        self.assertEqual(result["caption_page"], 1)

    def test_abstract_only_and_methods_only(self):
        for heading in ["Abstract", "2. Methods"]:
            path = self.manuscript([heading, "We measure spiral shells."])
            result = extract(path)
            self.assertIn("spiral shells", [o["label"] for o in result["objects"]])
            self.assertEqual(result["caption"], "")
            self.assertIsNone(result["caption_page"])

    def test_integrates_complete_nodes_but_only_exact_text_matches(self):
        mechanism = dict(nodes=[dict(id="obj1", label="Pearl", kind="entity"),
                                dict(id="x", label="ear", kind="data"),
                                dict(id="pick", label="Filter", kind="operation")])
        original = json.dumps(mechanism)
        standalone = extract(None, mechanism=mechanism)
        self.assertEqual(standalone["excerpts"], [])
        self.assertEqual(standalone["operations"][0]["evidence"], [dict(node_id="pick")])
        path = self.manuscript(["Figure 1: Filter the pearl and the clay pellets."])
        result = extract(path, mechanism=mechanism)
        self.assertEqual(original, json.dumps(mechanism))
        combined = result["objects"] + result["operations"]
        items = {o["id"]: o for o in combined}
        self.assertEqual(len(items), len(combined))
        self.assertEqual(len(items["obj1"]["evidence"]), 2)
        self.assertEqual(items["x"]["evidence"], [dict(node_id="x")])
        self.assertIn("clay pellets", [o["label"] for o in result["objects"]])

    def test_noun_verb_overlap_and_unique_ids_across_categories(self):
        path = self.manuscript(["Figure 1: Samples are grouped into clusters. We filter the samples."])
        result = extract(path, figure="Figure 1")
        self.assertIn("clusters", [o["label"] for o in result["objects"]])
        self.assertIn("Samples", [o["label"] for o in result["objects"]])
        self.assertIn("filter", [o["label"] for o in result["operations"]])
        ids = [o["id"] for o in result["objects"] + result["operations"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_ambiguous_and_missing_targets_never_borrow_another_caption(self):
        path = self.manuscript(["Figure 1. Polymer rods.", "Figure 1. Crystal rods.", "Figure 2 shows rods."])
        for figure in ("Figure 1", "Figure 2", "Figure 3", "not a figure"):
            with self.assertRaises(ValueError):
                extract(path, figure=figure)
        self.assertEqual(extract(path)["caption"], "")

    def test_no_traceable_objects(self):
        with self.assertRaises(ValueError):
            extract(None)
        for invalid in ({}, dict(nodes=[]), dict(nodes=[{}]), dict(nodes=[dict(id="a", label="snow")] * 2)):
            with self.assertRaises(ValueError):
                extract(None, mechanism=invalid)
        for blocks in ([], ["References", "Nobody et al. The color of sound."], ["Figure 1. We measure."]):
            with self.assertRaises(ValueError):
                extract(self.manuscript(blocks))


# Object exploration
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
