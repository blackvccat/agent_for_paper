"""Synthetic, offline regression tests for evidence-scoped candidate discovery."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import fitz

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.object_extraction import extract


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


if __name__ == "__main__":
    unittest.main()
