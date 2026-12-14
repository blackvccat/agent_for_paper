#!/usr/bin/env python3
"""Synthetic end-to-end checks for survey, patching and preservation."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import fitz

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.pdf_patcher import patch_pdf
from harness.preservation_audit import audit_preservation
from harness.survey_pdf import survey_pdf


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class PDFWorkflowTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="pdf-workflow-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "source.pdf"
        self.patched = self.root / "patched.pdf"
        self.figure = self.root / "figure.pdf"
        self.manifest = self.root / "placements.json"
        with fitz.open() as art:
            page = art.new_page(width=80, height=40)
            page.draw_rect((2, 2, 78, 38), color=(0, .3, .5))
            page.insert_text((8, 18), "Test", fontsize=8)
            art.save(self.figure)

    def survey(self):
        return survey_pdf(self.source, self.root / "survey", tools={})

    def placements(self, *pairs):
        data = {"source_sha256": digest(self.source), "placements": [
            {"figure_id": f"Figure {i}", "page": page, "roi_pt": roi,
             "figure_pdf": self.figure.name, "figure_sha256": digest(self.figure)}
            for i, (page, roi) in enumerate(pairs, 1)
        ]}
        self.manifest.write_text(json.dumps(data), encoding="utf-8")

    def audit(self):
        report = audit_preservation(self.source, self.patched, self.manifest, self.root / "qa",
                                    "pdf-test", "independent-test")
        self.assertEqual(len(report["outputs"][0]["checks"]), 6)
        return report

    def evidence(self, check):
        return json.loads((self.root / "qa" / f"{check}.json").read_text(encoding="utf-8"))

    def test_bilingual_columns_context_and_blank_pages(self):
        with fitz.open() as doc:
            page = doc.new_page(width=500, height=300)
            for x, side in ((32, "Left"), (269, "Right")):
                for y in (45, 58, 71):
                    page.insert_text((x, y), f"{side} column of the submitted manuscript.", fontsize=9)
            page.insert_text((32, 220), "图 １：方法框架", fontname="china-s", fontsize=10)
            page.insert_text((269, 220), "Fig. 2. Experimental results.", fontsize=10)
            page.insert_text((32, 250), "图 1 显示了方法。", fontname="china-s", fontsize=9)
            page.insert_text((269, 250), "The results in Fig.2 support this.", fontsize=9)
            doc.new_page(width=500, height=300)
            doc.save(self.source)
        result = self.survey()
        self.assertEqual(result["textless_pages"], [2])
        left, right = result["figures"]
        self.assertEqual(left["caption"], "图 １：方法框架")
        self.assertEqual(left["triage_hint"], "method_derivable")
        self.assertEqual(right["triage_hint"], "blocked_missing_data")
        self.assertLess(left["roi"]["x1"], right["roi"]["x0"])
        for i, item in enumerate((left, right), 1):
            self.assertEqual(item["figure_id"], f"Figure {i}")
            self.assertEqual(item["column_type"], ("left_column", "right_column")[i - 1])
            self.assertEqual(item["slot_status"], "verified_blank")
            self.assertEqual([r["position"] for r in item["reference_context"]], ["after"])
            self.assertIn(("Left", "Right")[i - 1], item["caption_neighbors"]["above"][-1])
        self.placements(*((row["page"], row["roi"]["rect_pt"]) for row in result["figures"]))
        patch_pdf(self.source, self.manifest, self.patched)
        self.assertEqual(self.audit()["status"], "pass")
        self.assertEqual(self.evidence("outside_roi_pixels")["outside_changed_pixels_by_dpi"],
                         {"144": 0, "300": 0})

    def test_number_boundaries_and_prose_references(self):
        with fitz.open() as doc:
            for caption in ("Figure 1: Algorithm", "Figure 1.2. Method", "Fig. S1: Overview"):
                page = doc.new_page(width=245, height=240)
                page.insert_text((20, 195), caption, fontsize=9)
            page = doc.new_page(width=245, height=240)
            page.insert_text((20, 160), "圖 3-2 流程示意", fontsize=9, fontname="china-s")
            page.insert_text((20, 180), "图3-2中有三个步骤。", fontsize=9, fontname="china-s")
            page.insert_text((20, 205), "Figure 1.2 shows the first step.", fontsize=9)
            page.insert_text((20, 222), "See Fig.S1 and Figure 10.", fontsize=9)
            doc.save(self.source)
        items = self.survey()["figures"]
        self.assertEqual([item["figure_id"] for item in items],
                         ["Figure 1", "Figure 1.2", "Figure S1", "Figure 3-2"])
        self.assertEqual([len(item["reference_context"]) for item in items], [0, 1, 1, 1])

    def test_chinese_prose_verbs_are_references_not_captions(self):
        with fitz.open() as doc:
            page = doc.new_page(width=300, height=240)
            for y, text in ((35, "图 1 比较了两种方法。"), (55, "图 1 采用单层神经网络"),
                            (195, "图 1 两种方法的结构比较")):
                page.insert_text((20, y), text, fontsize=10, fontname="china-s")
            doc.save(self.source)
        item, = self.survey()["figures"]
        self.assertEqual(item["caption"], "图 1 两种方法的结构比较")
        self.assertEqual(item["slot_status"], "verified_blank")
        self.assertEqual([r["position"] for r in item["reference_context"]], ["before", "before"])

    def test_invisible_captions_are_excluded_but_glyphs_remain_protected(self):
        with fitz.open() as doc:
            page = doc.new_page(width=300, height=240)
            page.insert_text((20, 185), "Figure 1. Architecture", fill_opacity=0)
            page = doc.new_page(width=300, height=240)
            page.insert_text((20, 90), "Figure 2. Hidden", render_mode=3)
            page.insert_text((20, 105), "See Figure 3.", fill_opacity=0)
            page.insert_text((20, 190), "Figure 3. Architecture")
            doc.save(self.source)
        report = self.survey()
        self.assertEqual(report["textless_pages"], [1])
        item, = report["figures"]
        self.assertEqual(item["figure_id"], "Figure 3")
        self.assertFalse(item["reference_context"])
        self.assertGreater(item["roi"]["y0"], 105)
        self.placements((2, [20, 30, 220, 165]))
        with self.assertRaisesRegex(ValueError, "original text"):
            patch_pdf(self.source, self.manifest, self.patched)

    def test_repeated_and_overlapping_slots_are_review_only(self):
        with fitz.open() as doc:
            for caption in ("Figure 1: First", "Figure 01: Second"):
                page = doc.new_page(width=300, height=200)
                page.insert_text((20, 160), caption, fontsize=9)
            page = doc.new_page(width=300, height=200)
            page.insert_text((20, 160), "Figure 2: Left", fontsize=9)
            page.insert_text((160, 160), "Figure 3: Right", fontsize=9)
            doc.save(self.source)
        items = self.survey()["figures"]
        self.assertEqual(len(items), 4)
        for item in items:
            self.assertEqual(item["slot_status"], "requires_slot_review")
            self.assertIsNone(item["roi"])
            self.assertIsNotNone(item["review_candidate_roi"])

    def test_uniform_colored_content_fails_patch_and_independent_audit(self):
        with fitz.open() as doc:
            page = doc.new_page(width=240, height=200)
            page.draw_rect((20, 10, 220, 165), fill=(.1, .3, .6), color=None)
            page.insert_text((20, 177), "Figure 1: Method", fontsize=9)
            doc.save(self.source)
        self.assertIsNone(self.survey()["figures"][0]["roi"])
        self.placements((1, [30, 20, 210, 150]))
        with self.assertRaisesRegex(ValueError, "pure white"):
            patch_pdf(self.source, self.manifest, self.patched)
        self.assertFalse(self.patched.exists())
        # Recreate a legacy candidate that incorrectly accepted a uniform fill.
        with patch("harness.pdf_patcher.verify_blank", return_value=None):
            patch_pdf(self.source, self.manifest, self.patched)
        self.assertEqual(self.audit()["status"], "fail")
        evidence = self.evidence("figure_placement")
        self.assertEqual(evidence["status"], "fail")
        for reading in evidence["pages"][0]["pixel_observations"].values():
            self.assertTrue(reading["original_visually_uniform"])
            self.assertFalse(reading["original_pure_white"])
            self.assertFalse(reading["original_blank"])

    def test_crop_rotation_and_userunit_visible_placement(self):
        with fitz.open() as doc:
            for rotation in (0, 90, 180, 270):
                page = doc.new_page(width=240, height=240)
                page.set_cropbox(fitz.Rect(25, 35, 220, 215))
                page.set_rotation(rotation)
                position = fitz.Point(16, 165) * page.derotation_matrix
                page.insert_text(position, f"Figure {len(doc)}: Method.", fontsize=10, rotate=rotation)
                doc.xref_set_key(page.xref, "UserUnit", "1.5")
            doc.save(self.source)
        findings = self.survey()["figures"]
        self.assertEqual(len(findings), 4)
        for row in findings:
            self.assertAlmostEqual(row["caption_bbox_pt"][0], 24, places=2)
            self.assertAlmostEqual(row["caption_bbox_pt"][1], findings[0]["caption_bbox_pt"][1], places=2)
        self.placements(*((row["page"], row["roi"]["rect_pt"]) for row in findings))
        patch_pdf(self.source, self.manifest, self.patched)
        self.assertEqual(self.audit()["status"], "pass")

    def test_annotation_with_indirect_rect_is_protected(self):
        with fitz.open() as doc:
            page = doc.new_page(width=240, height=200)
            page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(20, 10, 220, 165),
                              "uri": "https://example.org"})
            page = doc.reload_page(page)
            link = page.get_links()[0]["xref"]
            ref = doc.get_new_xref()
            doc.update_object(ref, doc.xref_get_key(link, "Rect")[1])
            doc.xref_set_key(link, "Rect", f"{ref} 0 R")
            doc.save(self.source)
        self.placements((1, [30, 20, 210, 150]))
        with self.assertRaisesRegex(ValueError, "annotation or link"):
            patch_pdf(self.source, self.manifest, self.patched)
        self.assertFalse(self.patched.exists())

    def test_figure_annotations_forms_and_links_fail_patch_and_legacy_audit(self):
        with fitz.open() as doc:
            doc.new_page(width=240, height=200)
            doc.save(self.source)
        static = self.figure.read_bytes()
        for kind in ("FreeText", "Square", "Link", "Widget"):
            with self.subTest(kind=kind), fitz.open("pdf", static) as doc:
                page = doc[0]
                rect = fitz.Rect(5, 19, 70, 36)
                if kind == "FreeText":
                    page.add_freetext_annot(rect, "Required", fontsize=8)
                elif kind == "Square":
                    page.add_rect_annot(rect)
                elif kind == "Link":
                    page.insert_link({"kind": fitz.LINK_URI, "from": rect, "uri": "https://example.org"})
                else:
                    widget = fitz.Widget()
                    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
                    widget.field_name, widget.field_value = "label", "Required"
                    widget.rect = rect
                    page.add_widget(widget)
                self.figure.write_bytes(doc.tobytes())
                self.patched = self.root / f"{kind}.pdf"
                self.placements((1, [30, 20, 210, 150]))
                with self.assertRaisesRegex(ValueError, "static figure PDF"):
                    patch_pdf(self.source, self.manifest, self.patched)
                self.assertFalse(self.patched.exists())
                # The legacy patch copied only the page stream. Reproduce
                # that output and require the auditor to detect the omission.
                with patch("harness.pdf_patcher.verify_static_figure", return_value=None):
                    patch_pdf(self.source, self.manifest, self.patched)
                self.assertEqual(self.audit()["status"], "fail")
                evidence = self.evidence("figure_placement")
                self.assertEqual(evidence["status"], "fail")
                self.assertIn("static figure PDF", evidence["pages"][0]["error"])

    def test_static_art_preserves_manuscript_annotations_and_links(self):
        with fitz.open() as doc:
            page = doc.new_page(width=240, height=230)
            page.draw_line((20, 155), (220, 155), width=1)
            page.add_freetext_annot((20, 165, 150, 185), "Keep this", fontsize=8)
            page.add_rect_annot((16, 160, 153, 190))
            page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(20, 193, 150, 215),
                              "uri": "https://example.org"})
            doc.save(self.source)
        with fitz.open("pdf", self.figure.read_bytes()) as doc:
            empty = doc.get_new_xref()
            doc.update_object(empty, "[]")
            doc.xref_set_key(doc[0].xref, "Annots", f"{empty} 0 R")
            self.figure.write_bytes(doc.tobytes())
        original = digest(self.source)
        self.placements((1, [30, 20, 210, 150]))
        patch_pdf(self.source, self.manifest, self.patched)
        self.assertEqual(self.audit()["status"], "pass")
        self.assertEqual(digest(self.source), original)
        with fitz.open(self.patched) as doc:
            self.assertEqual(len(doc[0].annot_xrefs()), 3)
            self.assertEqual(len(doc[0].get_links()), 1)

    def test_malformed_bounds_and_conflicting_rois_fail_before_publish(self):
        with fitz.open() as doc:
            doc.new_page(width=240, height=200)
            doc.save(self.source)
        original = digest(self.source)
        for value in (True, -1, 10**400, 241, float("inf"), float("nan"), "0", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.placements((1, [0, 0, value, 140]))
                patch_pdf(self.source, self.manifest, self.patched)
            self.assertFalse(self.patched.exists())
        self.placements((1, [10, 10, 190, 130]), (1, [40, 60, 230, 170]))
        with self.assertRaisesRegex(ValueError, "overlapping"):
            patch_pdf(self.source, self.manifest, self.patched)
        self.assertEqual(digest(self.source), original)
        self.assertFalse(self.patched.exists())


if __name__ == "__main__":
    unittest.main()
