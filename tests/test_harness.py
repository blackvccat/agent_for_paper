"""Isolated survey, vector canvas, incremental PDF, and release tests."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import fitz
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.canvas_engine import render_scene
from harness.pdf_patcher import patch_pdf
from harness.preservation_audit import audit_preservation
from harness.survey_pdf import probe_tools, survey_pdf

GUARD = ROOT / "paper-figure-workflow/scripts/workflow_guard.py"
CLI = ROOT / "harness/cli.py"
CHECK_IDS = {
    "glyphs_fonts_positions_colors", "captions_line_numbers_tables_layout",
    "links_bookmarks_metadata_ids", "original_objects_streams",
    "outside_roi_pixels", "figure_placement",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = probe_tools()

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="figure-harness-test-")
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.source = self.base / "original.pdf"
        self.figure = self.base / "figure.pdf"
        self.patched = self.base / "patched.pdf"
        with fitz.open() as document:
            page = document.new_page(width=400, height=420)
            page.insert_text((30, 45), "See Figure 1. This original text precedes the method illustration.", fontsize=10)
            page.insert_text((30, 232), "Figure 1: Schematic overview of the method.", fontsize=9)
            page.insert_text((30, 277), "The stages in Figure 1 explain the original algorithm.", fontsize=10)
            page.insert_text((10, 312), "16", fontsize=8)
            page.insert_text((30, 340), "f(x) = x + 1", fontsize=11, color=(0.3, 0.2, 0.1))
            page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(30, 325, 105, 344),
                              "uri": "https://example.org/supplement"})
            page.add_rect_annot(fitz.Rect(324, 350, 342, 369))
            page.draw_line((30, 363), (340, 363), color=(0.2, 0.2, 0.2))
            document.new_page(width=400, height=420).insert_text((30, 46), "Original appendix.")
            document.set_metadata({"title": "Original draft", "author": "Fixture author", "subject": "Synthetic test"})
            document.set_toc([[1, "Method", 1], [1, "Appendix", 2]])
            document.save(self.source)
        with fitz.open() as document:
            page = document.new_page(width=100, height=65)
            page.draw_rect((2, 2, 98, 63), color=(0.16, 0.45, 0.36), fill=(0.85, 0.96, 0.91))
            page.insert_text((12, 34), "Vector fixture", fontsize=11)
            document.save(self.figure)
        self.baseline_hash = sha(self.source)
        self.placements = write_json(self.base / "placements.json", {
            "source_sha256": self.baseline_hash,
            "placements": [{"figure_id": "Figure 1", "page": 1,
                            "roi_pt": [45, 68, 355, 207], "figure_pdf": self.figure.name,
                            "figure_sha256": sha(self.figure)}],
        })

    def tearDown(self):
        self.assertEqual(sha(self.source), self.baseline_hash)

    def audit(self, patched=None, placements=None, output=None):
        return audit_preservation(
            self.source, patched or self.patched, placements or self.placements,
            output or self.base / "audit", "harness-test", "independent-auditor",
        )

    def scene(self):
        spec = json.loads((ROOT / "paper-figure-workflow/templates/scene.template.json").read_text())
        path = write_json(self.base / "scene.json", spec)
        return path, spec

    def legacy_scene(self):
        spec = {
            "canvas_pt": [312, 124],
            "safe_margin_pt": 8,
            "min_text_pt": 8,
            "min_math_pt": 6,
            "lanes": [{"id": "center-route", "bbox": [122, 45, 190, 76], "axis": "x"}],
            "groups": [
                {"id": "input-panel", "bbox": [16, 24, 122, 96], "fill": "#EDF6F3", "stroke": "#78958F"},
                {"id": "output-panel", "bbox": [190, 24, 296, 96], "fill": "#EEF2F8", "stroke": "#78958F"},
            ],
            "objects": [
                {"id": "input-label", "type": "text", "parent": "input-panel", "bbox": [29, 34, 109, 52],
                 "text": "Input", "font_size": 11, "align": "center", "weight": "bold", "color": "#203542"},
                {"id": "input-math", "type": "math", "parent": "input-panel", "bbox": [29, 57, 109, 84],
                 "text": "x", "font_size": 13, "color": "#203542", "align": "center"},
                {"id": "output-label", "type": "text", "parent": "output-panel", "bbox": [203, 34, 283, 52],
                 "text": "Output", "font_size": 11, "align": "center", "weight": "bold", "color": "#203542"},
                {"id": "output-math", "type": "math", "parent": "output-panel", "bbox": [203, 57, 283, 84],
                 "text": "f(x)", "font_size": 13, "color": "#203542", "align": "center"},
            ],
            "constraints": [{"type": "align_top", "ids": ["input-panel", "output-panel"]}],
            "connectors": [
                {"id": "transform", "from": {"id": "input-panel", "port": "right"},
                 "to": {"id": "output-panel", "port": "left"}, "lane": "center-route",
                 "color": "#2F776F", "head_color": "#203542"}
            ],
        }
        path = write_json(self.base / "legacy-scene.json", spec)
        return path, spec

    def test_visible_contour_ports_reject_old_bbox_gaps_and_cover_both_ends(self):
        from unittest.mock import patch
        from harness.canvas_engine import Scene
        scene = {"canvas_pt": [320,230], "theme": "acl_compact", "objects": [
            {"id":"input", "type":"box", "bbox":[20,110,50,140]},
            {"id":"encoder", "type":"encoder_block", "bbox":[90,100,160,150]},
            {"id":"circle", "type":"operator", "bbox":[200,100,280,150], "op":"add"},
            {"id":"upper", "type":"box", "bbox":[105,20,145,50]},
            {"id":"lower", "type":"box", "bbox":[105,200,145,220]}], "connectors": [
            {"id":"in", "from":{"id":"input","port":"right"}, "to":{"id":"encoder","port":"left"}},
            {"id":"out", "from":{"id":"encoder","port":"right"}, "to":{"id":"circle","port":"left"}},
            {"id":"up", "from":{"id":"encoder","port":"top"}, "to":{"id":"upper","port":"bottom"}},
            {"id":"down", "from":{"id":"encoder","port":"bottom"}, "to":{"id":"lower","port":"top"}}]}
        path = write_json(self.base / "contours.json", scene)
        fixed = render_scene(path, self.base / "fixed-contours")
        self.assertEqual(fixed["status"], "pass", fixed["violations"])
        contacts = fixed["connector_metrics"]["endpoint_contacts"]
        self.assertEqual(len(contacts), 8)
        # A fill's implicit closing edge must never masquerade as a stroke.
        encoder_strokes = [r for r in fixed["measured_objects"] if r["id"]=="encoder" and r.get("stroke_pt",0)>0]
        self.assertTrue(any(abs(a[0]-93)<.01 and abs(b[0]-93)<.01
                            for r in encoder_strokes for a,b in r["segments"]))
        self.assertTrue(all(c["status"] == "pass" and c["contour_distance_pt"] < .12 for c in contacts))
        self.assertEqual({c["crop_index"] for c in contacts}, set(range(1,9)))
        self.assertGreater(next(c for c in contacts if c["object_id"]=="circle")["actual_endpoint_pt"][0], 200)
        def old_anchor(renderer, endpoint):
            x0,y0,x1,y1 = renderer.entries[endpoint["id"]]["bbox"]
            offset = endpoint.get("offset",0)
            return {"left":((x0,(y0+y1)/2+offset),(-1,0)),
                    "right":((x1,(y0+y1)/2+offset),(1,0)),
                    "top":(((x0+x1)/2+offset,y0),(0,-1)),
                    "bottom":(((x0+x1)/2+offset,y1),(0,1))}[endpoint["port"]]
        with patch.object(Scene, "anchor", old_anchor):
            old = render_scene(path, self.base / "old-bbox-contours")
        detached = [v for v in old["violations"] if v["code"]=="connector_endpoint_detached"]
        self.assertGreaterEqual(len(detached), 5, detached)
        self.assertTrue(any(c["visible_gap_pt"] and c["visible_gap_pt"] > 2 for c in old["connector_metrics"]["endpoint_contacts"]))
        # An adversarial metadata-only anchor shifted off the visible target must
        # also fail; no bbox exemption or primitive-ID allowlist can certify it.
        current_anchor = Scene.anchor
        def fake_anchor(renderer, endpoint):
            point, normal = current_anchor(renderer, endpoint)
            return (point[0]+10*normal[0],point[1]+10*normal[1]),normal
        with patch.object(Scene, "anchor", fake_anchor):
            bad = render_scene(path, self.base / "malicious-detached")
        self.assertTrue(any(v["code"]=="connector_endpoint_detached" for v in bad["violations"]))

    def test_native_dash_requires_real_pixel_gaps_and_open_straight_strokes(self):
        from unittest.mock import patch
        scene = {"canvas_pt":[250,130], "theme":"acl_compact", "objects":[
            {"id":"a","type":"box","bbox":[15,45,45,85]},
            {"id":"b","type":"box","bbox":[155,45,185,85]}], "connectors":[
            {"id":"feedback","from":{"id":"a","port":"right"},"to":{"id":"b","port":"left"},
             "dashed":True,"color":"#9E5A32","width_pt":.85,"head_pt":3.5}]}
        path = write_json(self.base / "dashes.json",scene)
        with patch("harness.rich_canvas.open_degenerate_strokes",lambda body:body):
            broken = render_scene(path,self.base / "closed-dashed")
        self.assertTrue(any(v["code"]=="connector_rendered_dash_solid" for v in broken["violations"]))
        self.assertEqual(broken["connector_metrics"]["rendered_signal_styles"]["feedback"]["exported_dashes"],["[ 3 2 ] 0"])
        fixed = render_scene(path,self.base / "open-dashed")
        self.assertEqual(fixed["status"],"pass",fixed["violations"])
        style = fixed["connector_metrics"]["rendered_signal_styles"]["feedback"]
        self.assertGreater(style["rendered_segments"][0]["visible_gap_fraction"],.25)
        with fitz.open(self.base / "open-dashed/figure.pdf") as pdf:
            dashed = [d for d in pdf[0].get_drawings() if d.get("dashes")=="[ 3 2 ] 0"]
            self.assertTrue(dashed)
            self.assertFalse(any(i[0]=="re" for d in dashed for i in d["items"]))
        # Two separately declared identical routes are a real ambiguity even
        # when each carries legitimate native dash metadata.
        scene["connectors"].append({**scene["connectors"][0],"id":"duplicate"})
        collision = render_scene(write_json(path,scene),self.base / "overlap-dashed")
        self.assertTrue(any(v["code"]=="connector_collinear_overlap" for v in collision["violations"]))

    def test_survey_white_redaction_uses_supported_rect_area(self):
        source = self.base / "white-redaction.pdf"
        with fitz.open(self.source) as pdf:
            pdf[0].add_redact_annot(fitz.Rect(35,70,355,210),fill=(1,1,1))
            pdf[0].apply_redactions()
            pdf.save(source)
        before = sha(source)
        report = survey_pdf(source,self.base / "redaction-survey",tools=self.tools)
        self.assertEqual(report["figures"][0]["slot_status"],"requires_slot_review")
        self.assertEqual(sha(source),before)
        # A full-page opaque white paint is a background, not an obstacle.
        background = self.base / "white-background.pdf"
        with fitz.open(self.source) as pdf:
            pdf[0].draw_rect(pdf[0].rect,color=None,fill=(1,1,1),overlay=False)
            pdf.save(background)
        self.assertEqual(survey_pdf(background,self.base / "background-survey",tools=self.tools)["figures"][0]["slot_status"],"verified_blank")

    def test_survey_detects_caption_closed_blank_and_reference_context(self):
        out = self.base / "survey"
        report = survey_pdf(self.source, out, tools=self.tools)
        self.assertEqual(report["source_sha256"], self.baseline_hash)
        self.assertEqual(report["page_count"], 2)
        figure, = report["figures"]
        self.assertEqual(figure["caption"], "Figure 1: Schematic overview of the method.")
        self.assertEqual(figure["column_type"], "full_width")
        self.assertEqual(figure["slot_status"], "verified_blank")
        self.assertEqual(figure["triage_hint"], "method_derivable")
        self.assertEqual({r["position"] for r in figure["reference_context"]}, {"before", "after"})
        roi = figure["roi"]
        self.assertGreater(roi["height_pt"], 120)
        self.assertGreater(roi["width_pt"], 250)
        self.assertLess(roi["y1"], figure["caption_bbox_pt"][1])
        self.assertEqual(report, json.loads((out / "survey.json").read_text()))
        with Image.open(out / figure["preview"]) as image:
            self.assertEqual(image.size, (600, 630))
            image.verify()

    def test_survey_infers_two_columns_and_separate_slots(self):
        original = self.base / "columns.pdf"
        with fitz.open() as document:
            page = document.new_page(width=500, height=420)
            for x in (32, 269):
                for y in (55, 68, 81, 318):
                    page.insert_text((x, y), "This sentence marks the body of this column.", fontsize=9)
            page.insert_text((32, 225), "Figure 2: The left method.", fontsize=9)
            page.insert_text((269, 247), "Figure 3: The right method.", fontsize=9)
            document.save(original)
        report = survey_pdf(original, self.base / "columns", tools=self.tools)
        self.assertEqual([row["column_type"] for row in report["figures"]], ["left_column", "right_column"])
        left, right = [row["roi"] for row in report["figures"]]
        self.assertLess(left["x1"], right["x0"])

    def test_survey_detects_blocked_visual_slot(self):
        original = self.base / "occupied.pdf"
        with fitz.open() as document:
            page = document.new_page(width=400, height=420)
            page.draw_rect(fitz.Rect(30, 20, 370, 210), color=(0, 0, 0), fill=(0, 0, 0))
            page.insert_text((32, 221), "Figure 4: Reported benchmark results.", fontsize=9)
            document.save(original)
        figure, = survey_pdf(original, self.base / "occupied", tools=self.tools)["figures"]
        self.assertIsNone(figure["roi"])
        self.assertEqual(figure["slot_status"], "requires_slot_review")
        self.assertEqual(figure["triage_hint"], "blocked_missing_data")

    def test_survey_refuses_source_alias(self):
        out = self.base / "linked"
        out.mkdir()
        (out / "survey.json").symlink_to(self.source)
        with self.assertRaisesRegex(ValueError, "aliases"):
            survey_pdf(self.source, out, tools=self.tools)

    def test_scene_template_is_clean_vector_pdf_and_real_glyphs(self):
        source, scene = self.scene()
        out = self.base / "render"
        report = render_scene(source, out, export_pptx=True)
        self.assertEqual(report["status"], "pass", report.get("violations"))
        self.assertEqual(report["violations"], [])
        self.assertEqual(report["backend"], "rich-svg-pymupdf")
        self.assertEqual(report["style_policy"], "publication_flat")
        self.assertEqual(report["vector_gradients"], 0)
        self.assertEqual(report["connector_metrics"]["max_bends"], 0)
        self.assertEqual(report["pptx"]["gradient_downgrades"], [])
        for file in ("figure.svg", "figure.pdf", "figure.png", "debug_overlay.png",
                     "micro_crops.png", "svg_validation.json", "geometry_audit.json", "figure.pptx"):
            self.assertGreater((out / file).stat().st_size, 0, file)
        self.assertEqual(report, json.loads((out / "geometry_audit.json").read_text()))
        with fitz.open(out / "figure.pdf") as document:
            page = document[0]
            self.assertEqual((page.rect.width, page.rect.height), tuple(scene["canvas_pt"]))
            self.assertIn("Observation", page.get_text())
            self.assertIn("Representation", page.get_text())
            self.assertIn("Comparison", page.get_text())
            self.assertGreater(len(page.get_drawings()), 10)
            self.assertEqual(page.get_images(), [])
            self.assertTrue(any(span["chars"] for span in page.get_texttrace()))
        with Image.open(out / "figure.png") as image:
            page_pixels = tuple(round(side * 300 / 72) for side in scene["canvas_pt"])
            self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(image.size, page_pixels)))
            image.verify()
        with Image.open(out / "debug_overlay.png") as debug:
            debug.verify()
        with Image.open(out / "micro_crops.png") as crops:
            self.assertGreater(crops.width, 400)
            self.assertGreater(crops.height, 300)
            crops.verify()

    def test_v32_publication_flat_policy_enforces_anti_ai_and_minimal_bends(self):
        from harness.asset_slots import extract_asset_slots
        from harness.themes import VENUE_THEMES, load_theme

        # All four flagship venue themes enforce publication_flat, matte defaults, and icon_style contracts
        for name in VENUE_THEMES:
            t = load_theme(name)
            self.assertEqual(t["style_policy"], "publication_flat")
            self.assertFalse(t["default_gradient"])
            self.assertEqual(t["default_elevation"], 0)
            self.assertLessEqual(t["group_radius_pt"], 2.5)
            self.assertLessEqual(t["radius_pt"], 3.0)
            self.assertIn("NO gradients", t["icon_style"]["forbidden"])

        # Bad scene violating all 6 publication_flat anti-AI / connector rules
        bad_scene = write_json(self.base / "bad-pub.json", {
            "scene_version": 3,
            "canvas_pt": [320, 160],
            "theme": "acl_compact",
            "safe_margin_pt": 8,
            "groups": [
                {"id": "g1", "bbox": [12, 16, 130, 120], "gradient": True, "elevation": 1, "radius": 8},
                {"id": "g2", "bbox": [170, 22, 304, 126], "fill": "#F7F9FB", "stroke": "#A8B5C2", "radius": 1.5, "dashed": True},
            ],
            "objects": [
                {"id": "b1", "type": "box", "parent": "g1", "bbox": [24, 30, 116, 62], "fill": "#FFFFFF", "stroke": "#A8B5C2", "radius": 6},
                {"id": "b2", "type": "box", "parent": "g2", "bbox": [182, 36, 290, 68], "fill": "#FFFFFF", "stroke": "#A8B5C2", "radius": 2},
                {"id": "t1", "type": "text", "parent": "b1", "bbox": [28, 38, 112, 54], "text": "Stage A", "font_size": 9},
                {"id": "t2", "type": "text", "parent": "b2", "bbox": [186, 44, 286, 60], "text": "Stage B", "font_size": 9},
            ],
            "connectors": [
                # Unnecessary 2-bend Z-staircase with 6pt vertical offset (micro-jog + staircase)
                {"id": "jog", "from": {"id": "b1", "port": "right"}, "to": {"id": "b2", "port": "left"}, "dashed": True},
                # Excessive 3-bend wraparound
                {"id": "wrap", "from": {"id": "g1", "port": "bottom"}, "to": {"id": "g2", "port": "right"},
                 "waypoints": [[71, 142], [310, 142], [310, 74]]},
            ],
        })
        bad_audit = render_scene(bad_scene, self.base / "bad-pub-out")
        self.assertEqual(bad_audit["status"], "fail")
        codes = {v["code"] for v in bad_audit["violations"]}
        self.assertTrue({
            "decorative_gradient",
            "transparent_frame_or_shadow",
            "excessive_corner_radius",
            "connector_micro_jog",
            "connector_unnecessary_staircase",
            "connector_excessive_bends",
        } <= codes, bad_audit["violations"])

        # Clean publication_flat scene with dashed group, dashed feedback, 0-bend forward + 1-bend L feedback + venue icon slot
        clean_scene = write_json(self.base / "clean-pub.json", {
            "scene_version": 3,
            "canvas_pt": [320, 150],
            "theme": "ieee_systems",
            "safe_margin_pt": 8,
            "groups": [
                {"id": "g1", "bbox": [14, 16, 134, 96], "fill": "#F4F6F8", "stroke": "#8C9AA6", "dashed": True},
                {"id": "g2", "bbox": [184, 16, 304, 96], "fill": "#F4F6F8", "stroke": "#8C9AA6", "dashed": True},
            ],
            "objects": [
                {"id": "b1", "type": "box", "parent": "g1", "bbox": [24, 30, 124, 62], "fill": "#FFFFFF", "stroke": "#1D4B7A"},
                {"id": "b2", "type": "box", "parent": "g2", "bbox": [194, 30, 294, 62], "fill": "#FFFFFF", "stroke": "#1D4B7A"},
                {"id": "ic1", "type": "icon", "parent": "b1", "bbox": [28, 38, 42, 54], "icon": "dataset",
                 "asset_slot": {"asset_kind": "concept_icon", "allow_generation": True, "semantic_subject": "Technical specification sheet"}},
                {"id": "t1", "type": "text", "parent": "b1", "bbox": [46, 38, 120, 54], "text": "Stage A", "font_size": 9},
                {"id": "t2", "type": "text", "parent": "b2", "bbox": [198, 38, 290, 54], "text": "Stage B", "font_size": 9},
                {"id": "fb", "type": "box", "bbox": [184, 114, 304, 136], "fill": "#E8EEF3", "stroke": "#334E68"},
                {"id": "t3", "type": "text", "parent": "fb", "bbox": [190, 118, 298, 132], "text": "Verifier", "font_size": 9, "align": "center"},
            ],
            "connectors": [
                {"id": "main", "from": {"id": "b1", "port": "right"}, "to": {"id": "b2", "port": "left"}},
                {"id": "check", "from": {"id": "g2", "port": "bottom"}, "to": {"id": "fb", "port": "top"}},
                {"id": "ret", "from": {"id": "fb", "port": "left"}, "to": {"id": "g1", "port": "bottom"},
                 "waypoints": [[74, 125]], "dashed": True},
            ],
        })
        manifest = extract_asset_slots(clean_scene)
        self.assertTrue(manifest["slots"][0]["grayscale_required"])
        self.assertIn("grayscale/B&W print", manifest["slots"][0]["prompt"])
        clean_audit = render_scene(clean_scene, self.base / "clean-pub-out", export_pptx=True)
        self.assertEqual(clean_audit["status"], "pass", clean_audit.get("violations"))
        self.assertEqual(clean_audit["connector_metrics"]["max_bends"], 1)
        self.assertEqual(clean_audit["pptx"]["gradient_downgrades"], [])
        with fitz.open(self.base / "clean-pub-out/figure.pdf") as doc:
            dashes = [dr.get("dashes") for dr in doc[0].get_drawings() if dr.get("dashes") and dr.get("dashes") != "[] 0"]
            self.assertGreaterEqual(len(dashes), 3, "Dashed group frames and dashed connectors must emit native PDF dashes")

        # Explicit PDF Type-2 axial shading remains fully supported when explicitly enabled in legacy/colorbar mode
        grad_scene = write_json(self.base / "grad-compat.json", {
            "scene_version": 3,
            "canvas_pt": [180, 90],
            "theme": "academic_editorial",
            "safe_margin_pt": 6,
            "groups": [{"id": "g", "bbox": [12, 12, 168, 78], "gradient": True}],
            "objects": [{"id": "lbl", "type": "text", "parent": "g", "bbox": [24, 34, 156, 56], "text": "Shading", "font_size": 10}],
        })
        grad_audit = render_scene(grad_scene, self.base / "grad-out")
        self.assertEqual(grad_audit["status"], "pass", grad_audit.get("violations"))
        self.assertGreater(grad_audit["vector_gradients"], 0)
        with fitz.open(self.base / "grad-out/figure.pdf") as doc:
            self.assertTrue(any(kind == "fill-shade" for kind, _ in doc[0].get_bboxlog()))

    def test_math_preflight_measures_the_expression_actually_rendered(self):
        from harness.workflow_helpers import measure_scene_typography
        scene = {"canvas_pt": [200, 60], "objects": [{"id": "formula", "type": "math",
                 "bbox": [10, 10, 35, 35], "font_size": 12,
                 "text": "$a+b+c+d+e+f$", "latex": "$x$"}], "connectors": []}
        source = write_json(self.base / "dual.json", scene)
        preflight = measure_scene_typography(source)
        self.assertTrue(any(v["id"] == "formula" and v["code"] == "math_overflow_predicted"
                            for v in preflight["issues"]))
        dual = render_scene(source, self.base / "dual", fast=True)
        self.assertEqual(dual["status"], "fail")
        scene["objects"][0].pop("latex")
        long_only = write_json(self.base / "text-only.json", scene)
        render_scene(long_only, self.base / "text-only", fast=True)
        self.assertEqual(sha(self.base / "dual/figure.png"), sha(self.base / "text-only/figure.png"))
        scene["objects"][0].pop("text")
        scene["objects"][0]["latex"] = "$x$"
        short_only = write_json(self.base / "latex-only.json", scene)
        self.assertEqual(measure_scene_typography(short_only)["status"], "pass")
        self.assertEqual(render_scene(short_only, self.base / "latex-only", fast=True)["status"], "pass")

    def test_geometry_flags_overflow_overlap_and_crossing(self):
        source, scene = self.legacy_scene()
        scene["objects"].extend([
            {"id": "overflow", "type": "text", "parent": "input-panel",
             "bbox": [25, 27, 39, 35], "text": "Overlong glyphs", "font_size": 11, "wrap": False},
            {"id": "edge", "type": "box", "bbox": [1, 2, 28, 36], "fill": "#ffffff", "stroke": "#333333"},
            {"id": "crossed", "type": "box", "bbox": [132, 47, 180, 79], "fill": "#ffffff", "stroke": "#333333"},
            {"id": "tiny", "type": "text", "bbox": [140, 52, 179, 71],
             "text": "Stroke", "font_size": 5},
        ])
        write_json(source, scene)
        result = render_scene(source, self.base / "bad-render")
        self.assertEqual(result["status"], "fail")
        violations = result["violations"]
        codes = {row["code"] for row in violations}
        self.assertTrue({"outside_safe_area", "text_overflow", "box_overlap",
                         "connector_box_collision", "connector_text_collision",
                         "text_below_minimum"} <= codes, violations)
        self.assertTrue(any("crossed" in json.dumps(v) for v in violations if v["code"] == "connector_box_collision"))
        self.assertTrue(any("overflow" in json.dumps(v) for v in violations if v["code"] == "text_overflow"))

    def test_geometry_checks_real_math_smaller_than_policy(self):
        source, scene = self.legacy_scene()
        scene["min_math_pt"] = 30
        write_json(source, scene)
        result = render_scene(source, self.base / "small-math")
        self.assertEqual(result["status"], "fail")
        self.assertIn("math_below_minimum", {v["code"] for v in result["violations"]})

    def test_scene_vector_plot_icon_and_local_asset_exports(self):
        path = self.base / "all-objects.json"
        Image.new("RGBA", (24, 24), (28, 100, 85, 170)).save(self.base / "overlay.png")
        (self.base / "mechanism.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">'
            '<path d="M 2 10 L 10 2 L 18 10 L 10 18 Z" fill="#2F776F"/></svg>',
            encoding="utf-8",
        )
        write_json(path, {
            "canvas_pt": [260, 130], "safe_margin_pt": 8,
            "objects": [
                {"id": "series", "type": "mini_plot", "bbox": [16, 16, 116, 70],
                 "xlim": [0, 4], "ylim": [-1, 2], "zero_line": True,
                 "shades": [{"x0": 0.5, "x1": 1.7, "fill": "#EDF6F3"}],
                 "points": [[0.2, 0.2], [1.2, 0.6], [2, -0.5], [3.7, 1.6]],
                 "bars": [{"x": 2.5, "y": 1.3, "width": 0.4}],
                 "vectors": [{"from": [0.8, 0], "to": [1.5, 1.1]}]},
                {"id": "window", "type": "icon", "icon": "time_window", "bbox": [127, 18, 153, 52]},
                {"id": "svg-vector", "type": "image", "path": "mechanism.svg", "bbox": [169, 18, 207, 52]},
                {"id": "png-overlay", "type": "image", "path": "overlay.png", "bbox": [219, 18, 243, 46]},
                {"id": "equation", "type": "math", "text": "$x_i^2+\\alpha$", "font_size": 14,
                 "bbox": [35, 87, 225, 117]},
            ],
        })
        output = self.base / "all-objects"
        audit = render_scene(path, output)
        self.assertEqual(audit["status"], "pass", audit["violations"])
        self.assertFalse(audit["vector_only"])
        with fitz.open(output / "figure.pdf") as document:
            page = document[0]
            self.assertEqual(len(page.get_image_info()), 1)
            self.assertGreaterEqual(len(page.get_drawings()), 12)
            self.assertEqual(page.get_text().strip(), "")

    def test_patch_and_independent_six_check_audit(self):
        patch_pdf(self.source, self.placements, self.patched)
        self.assertTrue(self.patched.read_bytes().startswith(self.source.read_bytes()))
        self.assertGreater(self.patched.stat().st_size, self.source.stat().st_size)
        report = self.audit()
        self.assertEqual(report["status"], "pass", report)
        row, = report["outputs"]
        self.assertEqual(row["sha256"], sha(self.patched))
        self.assertEqual({check["id"] for check in row["checks"]}, CHECK_IDS)
        for check in row["checks"]:
            self.assertEqual(check["status"], "pass", check)
            self.assertTrue(check["evidence"], check)
            for item in check["evidence"]:
                self.assertEqual(sha(Path(item["path"])), item["sha256"])
        with fitz.open(self.source) as original, fitz.open(self.patched) as result:
            self.assertEqual(original.metadata, result.metadata)
            self.assertEqual(original.xref_get_key(-1, "Info"), result.xref_get_key(-1, "Info"))
            self.assertEqual(original.get_toc(), result.get_toc())
            self.assertTrue(result[0].get_xobjects())

    def test_patcher_rejects_original_output_and_wrong_inputs(self):
        with self.assertRaises((OSError, ValueError, RuntimeError)):
            patch_pdf(self.source, self.placements, self.source)
        manifest = json.loads(self.placements.read_text())
        for field, value in (
            ("figure_sha256", "0" * 64), ("roi_pt", [10, 10, 20, 20]),
            ("roi_pt", [30, 24, 370, 140]), ("page", 10),
        ):
            with self.subTest(field=field, value=value):
                broken = copy.deepcopy(manifest)
                broken["placements"][0][field] = value
                bad = write_json(self.base / "invalid.json", broken)
                with self.assertRaises((OSError, ValueError, RuntimeError)):
                    patch_pdf(self.source, bad, self.patched)
                self.assertFalse(self.patched.exists())

    def test_auditor_flags_graphic_damage_outside_roi(self):
        patch_pdf(self.source, self.placements, self.patched)
        damaged = self.base / "damaged.pdf"
        shutil.copyfile(self.patched, damaged)
        with fitz.open(damaged) as document:
            document[1].draw_rect((45, 100, 75, 123), color=(0, 0, 0), fill=(0, 0, 0))
            document.save(damaged, incremental=True, no_new_id=True, encryption=fitz.PDF_ENCRYPT_KEEP)
        report = self.audit(damaged)
        self.assertEqual(report["status"], "fail")
        by_id = {check["id"]: check for check in report["outputs"][0]["checks"]}
        outside = by_id["outside_roi_pixels"]
        self.assertEqual(outside["status"], "fail")
        details = " ".join(Path(e["path"]).read_text() for e in outside["evidence"] if Path(e["path"]).suffix == ".json")
        self.assertIn("144", details)
        self.assertIn("300", details)
        self.assertEqual(by_id["glyphs_fonts_positions_colors"]["status"], "pass")

    def test_auditor_flags_figure_at_wrong_native_position(self):
        patch_pdf(self.source, self.placements, self.patched)
        manifest = json.loads(self.placements.read_text())
        manifest["placements"][0]["roi_pt"] = [80, 70, 355, 211]
        wrong = write_json(self.base / "incorrect-roi.json", manifest)
        report = self.audit(placements=wrong)
        checks = {check["id"]: check["status"] for check in report["outputs"][0]["checks"]}
        self.assertEqual(checks["figure_placement"], "fail")

    def test_legacy_guard_accepts_real_preservation_report(self):
        release_root = self.base / "deliverables"
        for partition in ("patched_paper", "figures", "editable_sources", "qa_and_advisory"):
            (release_root / partition).mkdir(parents=True)
        ledger = self.base / ".workflow"
        ledger.mkdir()
        patched = release_root / "patched_paper" / "paper.pdf"
        release = release_root / "qa_and_advisory" / "release.json"
        evidence = release_root / "qa_and_advisory"
        # This fixture isolates legacy six-property preservation, not a full v3.3 figure review.
        # The comprehensive new figure contract has its own positive/negative integration tests.
        flow = self.base / "legacy-preservation-workflow.md"
        flow.write_text("Isolated legacy preservation-only workflow fixture.\n", encoding="utf-8")
        plan = write_json(ledger / "plan.json", {
            "schema_version": 1, "revision": 1, "task_id": "harness-test", "plan_owner": "coordinator",
            "workflow": {"path": str(flow), "sha256": sha(flow)},
            "authorization": {"source": "Synthetic integration test"},
            "figures": [{"id": "Figure 1", "triage": "method_derivable"}],
            "scope": {
                "mode": "figures_only", "blocked_figures": [], "deliverables_root": str(release_root),
                "allowed_write_paths": [{"path": str(p), "kind": "directory"} for p in (ledger, release_root)],
                "protected_inputs": [{"path": str(self.source), "sha256": self.baseline_hash}],
                "preservation": {"source": "../original.pdf",
                                 "outputs": ["../deliverables/patched_paper/paper.pdf"],
                                 "incremental_pdf": True},
            },
            "steps": [
                {"id": "patch", "owner": "producer", "required_reviewers": ["independent-auditor"],
                 "status": "planned", "outputs": ["../deliverables/patched_paper/paper.pdf"],
                 "required_checks": ["preserved"]},
                {"id": "release", "owner": "coordinator", "depends_on": ["patch"], "status": "planned",
                 "outputs": [str(release)], "required_checks": ["delivered"]},
            ],
        })

        def gate(*args):
            result = subprocess.run([sys.executable, "-B", str(GUARD), "--plan", str(plan), *args],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        gate("begin", "--step", "patch", "--agent", "producer")
        patch_pdf(self.source, self.placements, patched)
        # Release allows only declared final files. Keep detailed run-time evidence
        # in the ledger for this test, with hashes attached to the release receipt.
        report = self.audit(patched=patched, output=ledger / "evidence")
        self.assertEqual(report["status"], "pass", report)
        preservation = ledger / "evidence/preservation.json"
        for agent, command, flag in (("producer", "finish", "--self-check"),
                                     ("independent-auditor", "review", "--report")):
            proc_report = write_json(ledger / f"{agent}.json", {
                "task_id": "harness-test", "step_id": "patch", "reviewer": agent,
                "status": "pass", "artifact_hashes": {str(patched): sha(patched)},
                "checks": [{"id": "preserved", "status": "pass",
                            "evidence": [{"path": str(preservation), "sha256": sha(preservation),
                                          "summary": "All six live checks pass for the patched file."}]}],
            })
            gate(command, "--step", "patch", "--agent", agent, flag, str(proc_report))
        gate("release", "--step", "release", "--agent", "coordinator", "--out", str(release),
             "--preservation-report", str(preservation))
        self.assertEqual(json.loads(release.read_text())["status"], "pass")
        self.assertTrue(evidence.is_dir())

    def test_cli_end_to_end_native_size_and_nonzero_for_invalid_patch(self):
        common = [sys.executable, "-B", str(CLI)]

        def invoke(*args, expected=0):
            ran = subprocess.run(common + list(args), text=True, capture_output=True)
            self.assertEqual(ran.returncode, expected, ran.stdout + ran.stderr)
            return json.loads(ran.stdout)

        preview = self.base / "cli-survey"
        surveyed = invoke("survey", "--source", str(self.source), "--out-dir", str(preview))
        self.assertEqual(surveyed["captions"], 1)
        figure, = json.loads((preview / "survey.json").read_text())["figures"]
        roi = figure["roi"]
        scene_path, scene = self.legacy_scene()
        scene["canvas_pt"] = [roi["width_pt"], roi["height_pt"]]
        write_json(scene_path, scene)
        rendered = self.base / "cli-render"
        invoke("render-scene", "--scene", str(scene_path), "--out-dir", str(rendered))

        figure_pdf = rendered / "figure.pdf"
        placements = write_json(self.base / "cli-placements.json", {
            "source_sha256": surveyed["source_sha256"],
            "placements": [{"figure_id": figure["figure_id"], "page": figure["page"],
                            "roi_pt": roi["rect_pt"], "figure_pdf": str(figure_pdf),
                            "figure_sha256": sha(figure_pdf)}],
        })
        with fitz.open(figure_pdf) as document:
            for measured, requested in zip((document[0].rect.width, document[0].rect.height), scene["canvas_pt"]):
                self.assertAlmostEqual(measured, requested, places=3)
        patch_common = ("patch-pdf", "--source", str(self.source), "--placements", str(placements))
        self.assertEqual(invoke(*patch_common, "--output", str(self.source), expected=2)["status"], "fail")
        invoke(*patch_common, "--output", str(self.patched))
        audited = invoke("audit-preservation", "--source", str(self.source), "--patched", str(self.patched),
                         "--placements", str(placements), "--out-dir", str(self.base / "cli-audit"),
                         "--task-id", "harness-test", "--reviewer", "cli-independent")
        self.assertEqual(audited["status"], "pass")

    def test_v3_svg_validator_rejects_raster_script_nan_and_duplicate_ids(self):
        from harness.svg_validator import validate_svg_bytes

        clean = (b'<svg xmlns="http://www.w3.org/2000/svg" width="100pt" height="60pt" viewBox="0 0 100 60">'
                 b'<rect id="r1" x="4" y="4" width="92" height="52" fill="#edf5fa"/></svg>')
        self.assertEqual(validate_svg_bytes(clean)["status"], "pass")

        import base64, io
        buf = io.BytesIO()
        Image.new("RGBA", (4, 4), (10, 20, 30, 255)).save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        raster = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">'
                  f'<image id="img1" x="0" y="0" width="10" height="10" href="data:image/png;base64,{b64}"/></svg>').encode()
        self.assertEqual(validate_svg_bytes(raster, allow_raster=False)["status"], "fail")
        self.assertEqual(validate_svg_bytes(raster, allow_raster=True)["status"], "pass")

        script = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">'
                  b'<script>alert(1)</script><rect id="r1" x="0" y="0" width="10" height="10"/></svg>')
        self.assertEqual(validate_svg_bytes(script)["status"], "fail")

        bad_num = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">'
                   b'<path id="p1" d="M 0 NaN L 10 10"/></svg>')
        self.assertEqual(validate_svg_bytes(bad_num)["status"], "fail")

        dup_id = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">'
                  b'<rect id="dup" x="1" y="1" width="10" height="10"/>'
                  b'<rect id="dup" x="20" y="1" width="10" height="10"/></svg>')
        self.assertEqual(validate_svg_bytes(dup_id)["status"], "fail")

    def test_v3_export_pptx_native_shapes_compound_holes_and_live_text(self):
        from pptx import Presentation
        from harness.pptx_exporter import export_pptx

        # 1. Compound-hole SVG + live text -> native OOXML PPTX without PowerPoint
        svg_path = self.base / "compound.svg"
        svg_path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="200pt" height="120pt" viewBox="0 0 200 120">'
            '<path id="donut" d="M 20 20 H 120 V 100 H 20 Z M 45 45 V 75 H 95 V 45 Z" fill="#107C7A" fill-rule="evenodd"/>'
            '<text id="lbl" x="140" y="64" font-family="Helvetica" font-size="12" fill="#162B3D">Live</text>'
            '</svg>',
            encoding="utf-8",
        )
        pptx_out = self.base / "compound.pptx"
        report = export_pptx(svg_path, pptx_out)
        self.assertEqual(report["status"], "pass", report)
        self.assertGreaterEqual(report["native_shape_count"], 2)
        self.assertTrue(report["reopened"])
        self.assertEqual(report["z_order"], ["donut", "lbl"])
        prs = Presentation(str(pptx_out))
        self.assertEqual(len(prs.slides), 1)
        texts = [sh.text_frame.text for sh in prs.slides[0].shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        self.assertIn("Live", texts)

        # 2. Full v3 rich scene template renders and exports PPTX cleanly
        source, _ = self.scene()
        rendered = self.base / "v3-with-pptx"
        audit = render_scene(source, rendered, export_pptx=True)
        self.assertEqual(audit["status"], "pass", audit.get("violations"))
        self.assertEqual(audit["pptx"]["status"], "pass")
        self.assertTrue((rendered / "figure.pptx").is_file())

    def test_v3_merge_text_manifest_pixel_and_normalized_coords(self):
        from harness.text_manifest import merge_text

        svg_in = self.base / "base.svg"
        svg_in.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="200pt" height="100pt" viewBox="0 0 200 100">'
            '<rect id="bg" x="0" y="0" width="200" height="100" fill="#ffffff"/></svg>',
            encoding="utf-8",
        )
        manifest = write_json(self.base / "text-manifest.json", {
            "schema_version": "1.0",
            "source_canvas": {"width": 1000, "height": 500},
            "text_elements": [
                {"id": "px-label", "content": "Stage A", "x": 250, "y": 250,
                 "coordinate_space": "pixels", "font_size": 50, "font_size_space": "pixels",
                 "fill": "#162B3D", "paint_order": 10},
                {"id": "norm-label", "content": "Stage B", "x": 0.75, "y": 0.5,
                 "coordinate_space": "normalized", "font_size": 10, "font_size_space": "svg",
                 "fill": "#107C7A", "paint_order": 11},
            ],
        })
        svg_out = self.base / "merged.svg"
        res = merge_text(svg_in, manifest, svg_out)
        self.assertEqual(res["status"], "pass")
        merged_xml = svg_out.read_text(encoding="utf-8")
        self.assertIn("Stage A", merged_xml)
        self.assertIn("Stage B", merged_xml)

    def test_gemini_extension_uses_the_shared_workflow(self):
        manifest = json.loads((ROOT / "gemini-extension.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "agent-for-paper")
        self.assertEqual(manifest["version"], json.loads((ROOT / "module.json").read_text())["version"])
        skill = ROOT / "skills" / "paper-figure-workflow" / "SKILL.md"
        text = skill.read_text(encoding="utf-8")
        self.assertIn("name: paper-figure-workflow", text)
        for link in ("paper-figure-workflow/SKILL.md", "module.json",
                     "paper-figure-workflow/references/hosts.md", "README.md"):
            self.assertIn("(../../" + link + ")", text)
            self.assertTrue((skill.parent / "../.." / link).samefile(ROOT / link))
        self.assertNotIn("mcpServers", manifest)
        self.assertNotIn("contextFileName", manifest)

    def test_v3_doctor_passes_passively_without_launching_chrome(self):
        from harness.doctor import doctor

        report = doctor(ROOT, probe_live_chrome=False)
        self.assertEqual(report["status"], "pass", report)
        manifest = Path(__file__).resolve().parents[1] / ".codex-plugin" / "plugin.json"
        self.assertEqual(report["module_version"], json.loads(manifest.read_text())["version"])
        self.assertEqual(report["workflow_version"], report["module_version"])
        self.assertIn("rich-svg-pymupdf", report["available_backends"])
        self.assertIn("pptx-ooxml", report["available_backends"])
        self.assertNotEqual(report["backends"]["chrome-html"]["status"], "installed_but_unusable")
        self.assertEqual(report["file_integrity"]["status"], "pass", report["file_integrity"])

    def test_doctor_rejects_stale_workflow_even_when_index_matches(self):
        from harness.doctor import doctor

        snapshot = json.loads((ROOT / "入口核验.json").read_text(encoding="utf-8"))
        for name in snapshot["files"]:
            target = self.base / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        name = snapshot["workflow"]
        path = self.base / name
        text = path.read_text(encoding="utf-8")
        line = f'  version: "{snapshot["version"]}"'
        self.assertIn(line, text)
        for bad in ['  version: "0.0.0-stale"', "", line + "\n" + line]:
            with self.subTest(header=bad):
                path.write_text(text.replace(line, bad, 1) + "\n" + line, encoding="utf-8")
                snapshot["files"][name] = sha(path)
                write_json(self.base / "入口核验.json", snapshot)
                result = doctor(self.base)
                self.assertEqual(result["file_integrity"]["status"], "pass")
                self.assertEqual(result["status"], "fail")
                self.assertTrue(any("SKILL.md metadata.version" in e for e in result["errors"]))

    def test_v3_cli_doctor_validate_pptx_and_merge_text(self):
        common = [sys.executable, "-B", str(CLI)]

        def invoke(*args, expected=0):
            ran = subprocess.run(common + list(args), text=True, capture_output=True)
            self.assertEqual(ran.returncode, expected, ran.stdout + ran.stderr)
            return json.loads(ran.stdout)

        doc_out = invoke("doctor", "--json")
        self.assertEqual(doc_out["status"], "pass")

        source, _ = self.scene()
        out = self.base / "cli-v3"
        rendered = invoke("render-scene", "--scene", str(source), "--out-dir", str(out), "--export-pptx")
        self.assertEqual(rendered["status"], "pass")
        self.assertEqual(rendered["pptx"]["status"], "pass")

        validated = invoke("validate-svg", "--svg", str(out / "figure.svg"))
        self.assertEqual(validated["status"], "pass")

        pptx_out = self.base / "standalone.pptx"
        exported = invoke("export-pptx", "--svg", str(out / "figure.svg"), "--output", str(pptx_out))
        self.assertEqual(exported["status"], "pass")
        self.assertTrue(pptx_out.is_file())

    def test_v32_asset_slots_flood_fill_preserves_interior_white_and_pptx_picture(self):
        from PIL import ImageDraw
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        from harness.asset_slots import extract_asset_slots, prepare_slot_asset

        # Build a synthetic white-bg icon with a dark teal outer border and pure white interior facet
        raw_icon = self.base / "raw-slot.png"
        canvas = Image.new("RGB", (400, 300), (255, 255, 255))
        draw = ImageDraw.Draw(canvas)
        draw.rectangle([60, 40, 340, 260], fill=(16, 124, 122), outline=(22, 43, 61), width=12)
        draw.rectangle([120, 90, 280, 210], fill=(255, 255, 255))  # interior white must survive!
        canvas.save(raw_icon)

        clean_icon = self.base / "clean-slot.png"
        prep = prepare_slot_asset(raw_icon, clean_icon, [10, 10, 50, 40], min_dpi=300, asset_kind="concept_icon")
        self.assertEqual(prep["status"], "pass")
        self.assertTrue(prep["background_removed"])
        self.assertGreaterEqual(prep["effective_dpi"], 300.0)
        with Image.open(clean_icon) as img:
            self.assertEqual(img.mode, "RGBA")
            # Outer corner must be transparent; center interior white must stay opaque!
            self.assertEqual(img.getpixel((0, 0))[3], 0)
            cx, cy = img.width // 2, img.height // 2
            self.assertEqual(img.getpixel((cx, cy))[3], 255)
            self.assertGreater(img.getpixel((cx, cy))[0], 240)

        # Extract slots + mount clean transparent PNG into a Scene IR -> render PDF/SVG/PNG/PPTX
        slot_scene = self.base / "slot-scene.json"
        write_json(slot_scene, {
            "scene_version": 3,
            "canvas_pt": [200, 100],
            "theme": "academic_editorial",
            "safe_margin_pt": 4,
            "groups": [{"id": "card", "bbox": [8, 8, 192, 90], "elevation": 1}],
            "objects": [
                {
                    "id": "semantic-icon",
                    "type": "image",
                    "parent": "card",
                    "bbox": [14, 20, 54, 50],
                    "path": str(clean_icon),
                    "fit": "contain",
                    "asset_slot": {
                        "asset_kind": "concept_icon", "allow_generation": True,
                        "semantic_subject": "Multi-day stock feature matrix",
                        "fallback_primitive": "tensor_stack",
                    },
                },
                {
                    "id": "card-title",
                    "type": "text",
                    "parent": "card",
                    "bbox": [62, 24, 184, 44],
                    "text": "Semantic Slot Test",
                    "font_size": 9,
                    "weight": "bold",
                    "wrap": False,
                },
            ],
        })
        manifest = extract_asset_slots(slot_scene)
        self.assertEqual(manifest["slot_count"], 1)
        self.assertIn("STRICTLY ZERO text", manifest["slots"][0]["prompt"])

        out_dir = self.base / "slot-out"
        audit = render_scene(slot_scene, out_dir, export_pptx=True)
        self.assertEqual(audit["status"], "pass", audit.get("violations"))
        # PDF images must be pre-composited onto parent gradient/fill (no /SMask -> zero page-blending drift!)
        with fitz.open(out_dir / "figure.pdf") as fig_pdf:
            for im_info in fig_pdf[0].get_images(full=True):
                self.assertEqual(im_info[1], 0, "PDF slot image should not carry /SMask")
        self.assertEqual(audit["pptx"]["status"], "pass")
        self.assertEqual(audit["pptx"]["image_shapes"], 1)
        self.assertGreaterEqual(audit["pptx"]["vector_shapes"], 1)
        self.assertGreaterEqual(audit["pptx"]["text_shapes"], 1)
        prs = Presentation(str(out_dir / "figure.pptx"))
        self.assertTrue(any(sh.shape_type == MSO_SHAPE_TYPE.PICTURE for sh in prs.slides[0].shapes))

        # CLI list-slots & prepare-asset & export-pptx --allow-raster
        common = [sys.executable, "-B", str(CLI)]
        listed = json.loads(subprocess.run(
            common + ["list-slots", "--scene", str(slot_scene)],
            check=True, text=True, capture_output=True,
        ).stdout)
        self.assertEqual(listed["slot_count"], 1)
        cli_png = self.base / "cli-clean.png"
        prepped = json.loads(subprocess.run(
            common + ["prepare-asset", "--asset-kind", "concept_icon", "--input", str(raw_icon), "--output", str(cli_png),
                      "--bbox", "10", "10", "50", "40"],
            check=True, text=True, capture_output=True,
        ).stdout)
        self.assertEqual(prepped["status"], "pass")
        cli_pptx = self.base / "cli-slot.pptx"
        exp = json.loads(subprocess.run(
            common + ["export-pptx", "--svg", str(out_dir / "figure.svg"),
                      "--output", str(cli_pptx), "--allow-raster"],
            check=True, text=True, capture_output=True,
        ).stdout)
        self.assertEqual(exp["status"], "pass")
        self.assertEqual(exp["image_shapes"], 1)

    def test_bidirectional_head_ratio_respects_publication_limit(self):
        from harness.canvas_geometry import _evaluate_connectors

        for style in ("orthogonal", "curved"):
            for rules in ({}, {"max_head_ratio": 0.8, "max_bidirectional_head_ratio": 0.48}):
                with self.subTest(style=style, rules=rules):
                    routes = {
                        str(length): {"points": [[0, 0], [length, 0]], "style": style,
                                      "head_pt": 2.8, "bidirectional": True}
                        for length in (15, 16, 17)
                    }
                    metrics = _evaluate_connectors(routes, rules)
                    self.assertEqual(metrics["connectors_too_short"], ["15"])
                    self.assertEqual(metrics["per_connector"]["16"]["head_ratio"], 0.35)
                    self.assertEqual(metrics["per_connector"]["17"]["head_ratio"], 0.3294)
                    stricter = _evaluate_connectors(routes, {"max_head_ratio": 0.30})
                    self.assertEqual(stricter["connectors_too_short"], ["15", "16", "17"])

    def test_v32_primitives_and_micro_detail_firewall(self):
        from xml.etree import ElementTree as XML

        # 1) Positive test: bidirectional connectors, operator nodes (circle & square), panel_label, and micro_crops.png
        good_scene = write_json(self.base / "primitives-good.json", {
            "scene_version": 3,
            "canvas_pt": [420, 180],
            "theme": "acl_compact",
            "style_policy": "publication_flat",
            "safe_margin_pt": 8,
            "groups": [
                {"id": "panel-a", "bbox": [12, 24, 204, 168], "fill": "#F7F9FB", "stroke": "#A8B5C2", "radius": 2.0, "dashed": True},
                {"id": "panel-b", "bbox": [224, 24, 408, 168], "fill": "#F7F9FB", "stroke": "#A8B5C2", "radius": 2.0, "dashed": True},
            ],
            "objects": [
                {"id": "lbl-a", "type": "panel_label", "bbox": [12, 9, 28, 22], "text": "a", "font_size": 10},
                {"id": "lbl-b", "type": "panel_label", "bbox": [224, 9, 240, 22], "text": "b", "font_size": 10},
                {"id": "node-1", "type": "box", "parent": "panel-a", "bbox": [22, 42, 92, 74], "fill": "#FFFFFF", "stroke": "#A8B5C2", "radius": 2.0},
                {"id": "node-1-t", "type": "text", "parent": "node-1", "bbox": [26, 50, 88, 66], "text": "Agent 1", "font_size": 8.5, "align": "center", "weight": "bold"},
                {"id": "node-2", "type": "box", "parent": "panel-a", "bbox": [22, 106, 92, 138], "fill": "#FFFFFF", "stroke": "#A8B5C2", "radius": 2.0},
                {"id": "node-2-t", "type": "text", "parent": "node-2", "bbox": [26, 114, 88, 130], "text": "Agent 2", "font_size": 8.5, "align": "center", "weight": "bold"},
                {"id": "op-add", "type": "operator", "parent": "panel-a", "bbox": [116, 50, 132, 66], "op": "add", "shape": "circle"},
                {"id": "op-concat", "type": "operator", "parent": "panel-a", "bbox": [116, 114, 132, 130], "op": "concat", "shape": "square"},
                {"id": "pool", "type": "box", "parent": "panel-a", "bbox": [154, 42, 194, 138], "fill": "#EFF3F7", "stroke": "#8E9FAD", "radius": 2.0},
                {"id": "pool-t", "type": "text", "parent": "pool", "bbox": [157, 74, 191, 106], "text": "Peer\npool", "font_size": 8.0, "align": "center", "weight": "bold"},
                {"id": "op-mul", "type": "operator", "parent": "panel-b", "bbox": [244, 44, 260, 60], "op": "mul", "shape": "circle"},
                {"id": "op-avg", "type": "operator", "parent": "panel-b", "bbox": [290, 44, 308, 62], "op": "avg", "shape": "square"},
                {"id": "op-split", "type": "operator", "parent": "panel-b", "bbox": [340, 44, 358, 62], "op": "split", "shape": "circle"},
                {"id": "op-merge", "type": "operator", "parent": "panel-b", "bbox": [266, 108, 284, 126], "op": "merge", "shape": "circle"},
                {"id": "op-gate", "type": "operator", "parent": "panel-b", "bbox": [326, 108, 344, 126], "op": "gate", "shape": "square"},
            ],
            "connectors": [
                {"id": "n1-op", "from": {"id": "node-1", "port": "right"}, "to": {"id": "op-add", "port": "left"}, "width_pt": 0.9, "head_pt": 3.0},
                {"id": "n2-op", "from": {"id": "node-2", "port": "right"}, "to": {"id": "op-concat", "port": "left"}, "width_pt": 0.9, "head_pt": 3.0},
                {"id": "bidir-1", "from": {"id": "op-add", "port": "right"}, "to": {"id": "pool", "port": "left", "offset": -32}, "bidirectional": True, "width_pt": 0.9, "head_pt": 3.0},
                {"id": "bidir-2", "from": {"id": "op-concat", "port": "right"}, "to": {"id": "pool", "port": "left", "offset": 32}, "bidirectional": True, "width_pt": 0.9, "head_pt": 3.0},
                {"id": "ab-link", "from": {"id": "panel-a", "port": "right"}, "to": {"id": "panel-b", "port": "left"}, "width_pt": 1.0, "head_pt": 3.5},
            ],
        })
        good_out = self.base / "primitives-good-out"
        good_report = render_scene(good_scene, good_out, export_pptx=True)
        self.assertEqual(good_report["status"], "pass", good_report.get("violations"))
        self.assertEqual(good_report["violations"], [])
        self.assertTrue(good_report["connector_metrics"]["per_connector"]["bidir-1"]["bidirectional"])
        self.assertEqual(good_report["connector_metrics"]["per_connector"]["bidir-1"]["total_length_pt"], 22.0)
        self.assertEqual(good_report["connector_metrics"]["parallel_crowding"], [])
        self.assertEqual(good_report["pptx"]["status"], "pass")
        self.assertEqual(good_report["pptx"]["gradient_downgrades"], [])
        svg_root = XML.fromstring((good_out / "figure.svg").read_bytes())
        bidir_group = next(g for g in svg_root.iter() if g.get("id") == "bidir-1")
        polygons = [el for el in bidir_group if el.tag.endswith("polygon")]
        self.assertEqual(len(polygons), 2, "Bidirectional connector must render both start and end arrowheads")
        with Image.open(good_out / "micro_crops.png") as sheet:
            self.assertGreater(sheet.width, 400)
            sheet.verify()

        # 2) Negative firewall fixture replicating the invisible anchor + short crowded bus hack
        bad_scene = write_json(self.base / "firewall-bad.json", {
            "scene_version": 3,
            "canvas_pt": [220, 140],
            "theme": "acl_compact",
            "style_policy": "publication_flat",
            "safe_margin_pt": 8,
            "objects": [
                {"id": "card-1", "type": "box", "bbox": [20, 20, 110, 52], "fill": "#FFFFFF", "stroke": "#A8B5C2", "radius": 2.0},
                {"id": "card-1-t", "type": "text", "parent": "card-1", "bbox": [24, 28, 106, 44], "text": "Agent 1", "font_size": 8.5, "align": "center"},
                {"id": "card-2", "type": "box", "bbox": [20, 72, 110, 104], "fill": "#FFFFFF", "stroke": "#A8B5C2", "radius": 2.0},
                {"id": "card-2-t", "type": "text", "parent": "card-2", "bbox": [24, 80, 106, 96], "text": "Agent 2", "font_size": 8.5, "align": "center"},
                {"id": "fake-bus", "type": "divider", "bbox": [120, 22, 120.8, 102], "color": "#8E9FAD", "stroke_width": 0.9},
                {"id": "ghost-1", "type": "box", "bbox": [119, 28, 120, 44], "fill": "none", "stroke": "none"},
                {"id": "ghost-2", "type": "box", "bbox": [119, 80, 120, 96], "fill": "none", "stroke": "none"},
            ],
            "connectors": [
                {"id": "pub-1", "from": {"id": "card-1", "port": "right", "offset": -2}, "to": {"id": "ghost-1", "port": "left", "offset": -2}, "width_pt": 0.75, "head_pt": 2.0},
                {"id": "read-1", "from": {"id": "ghost-1", "port": "left", "offset": 2}, "to": {"id": "card-1", "port": "right", "offset": 2}, "width_pt": 0.75, "head_pt": 2.0},
                {"id": "pub-2", "from": {"id": "card-2", "port": "right", "offset": -2}, "to": {"id": "ghost-2", "port": "left", "offset": -2}, "width_pt": 0.75, "head_pt": 2.0},
                {"id": "read-2", "from": {"id": "ghost-2", "port": "left", "offset": 2}, "to": {"id": "card-2", "port": "right", "offset": 2}, "width_pt": 0.75, "head_pt": 2.0},
            ],
        })
        bad_out = self.base / "firewall-bad-out"
        bad_report = render_scene(bad_scene, bad_out, export_pptx=False)
        self.assertEqual(bad_report["status"], "fail")
        codes = {v["code"] for v in bad_report["violations"]}
        for required_code in ("invisible_anchor_box", "connector_too_short",
                              "connector_parallel_crowding", "dangling_bus_divider"):
            self.assertIn(required_code, codes, f"Missing firewall violation {required_code}; got {codes}")
        self.assertTrue((bad_out / "micro_crops.png").is_file())

    def package_fixture(self, count=1, asset_path="records.png", unsigned_svg=False):
        from tests.test_review_contracts import fixture, png, reference
        from harness.workflow_helpers import _workflow_gate
        base=self.base / "package-fixture";base.mkdir()
        flow=base / "workflow.md";flow.write_text("Isolated packaging contract fixture")
        protected=base / "source.txt";protected.write_text("Immutable isolated source")
        ancestor=base / "ancestor.txt";ancestor.write_text("Reviewed ancestor artifact")
        evidence=base / "observations.txt";evidence.write_text("Concrete synthetic fixture observations")
        contracts=[];outputs=[]
        for index in range(1,count+1):
            work=base / ("work-"+str(index));work.mkdir()
            scene,semantic,visual=fixture(work)
            if asset_path != "records.png":
                destination=(work / asset_path).resolve();destination.parent.mkdir(parents=True,exist_ok=True)
                png(destination,(90,120,140),200,200)
                scene["objects"][0]["path"]=asset_path
                write_json(work / "scene.json",scene)
                semantic["final_scene"]=reference(work / "scene.json")
                visual["final_scene"]=reference(work / "scene.json")
                visual["generations"][0]["asset"]=reference(destination)
                write_json(work / "semantic.json",semantic);write_json(work / "visual.json",visual)
            for report,name,reviewer in ((semantic,"semantic-reviewer.json","science-reader"),(visual,"visual-reviewer.json","visual-reader")):
                independent=copy.deepcopy(report);independent["reviewer"]=reviewer
                write_json(work / name,independent)
            (work / "figure.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            with fitz.open() as doc:
                doc.new_page(width=120,height=60);doc.save(work / "figure.pdf")
            write_json(work / "geometry_audit.json",{"status":"pass","figure_index":index})
            png(work / "debug_overlay.png");png(work / "micro_crops.png")
            contracts.append({"figure_id":"Figure "+str(index),"scene":str(work / "scene.json"),"figure":str(work / "figure.png")})
            outputs.extend(str(path) for path in work.iterdir() if path.is_file() and not (unsigned_svg and path.suffix==".svg"))
        plan={"schema_version":1,"task_id":"package-receipt-fixture","revision":1,"plan_owner":"coordinator",
            "authorization":{"source":"Isolated positive and adversarial packaging tests"},
            "workflow":{"path":str(flow),"sha256":sha(flow)},
            "scope":{"mode":"workflow_maintenance","allowed_write_paths":[{"path":str(base),"kind":"directory"}],
                     "allowed_delete_paths":[],"protected_inputs":[{"path":str(protected),"sha256":sha(protected)}],
                     "deliverables_root":"deliverables"},
            "steps":[{"id":"ancestor","owner":"ancestor-author","status":"planned","outputs":[str(ancestor)],
                      "depends_on":[],"required_checks":["verified"],"required_reviewers":["ancestor-reader"]},
                     {"id":"canvas","owner":"author","status":"planned","outputs":outputs,
                      "depends_on":["ancestor"],"required_checks":["connector_semantics","visual_inventory","beautification_comparison","icon_enrichment"],
                      "required_reviewers":["science-reader","visual-reader"],
                      "reviewer_checks":{"science-reader":["connector_semantics"],"visual-reader":["visual_inventory","beautification_comparison","icon_enrichment"]},
                      "figure_reviews":contracts}]}
        package_outputs=[str(base / "placements.json")]
        for index in range(1,count+1):
            slug="figure-"+str(index)
            package_outputs.extend(str(base / "deliverables/figures" / (slug+ext)) for ext in (".svg",".pdf",".png"))
            source_tree=base / "deliverables/editable_sources" / slug if count>1 else base / "deliverables/editable_sources"
            qa_tree=base / "deliverables/qa_and_advisory" / slug if count>1 else base / "deliverables/qa_and_advisory"
            package_outputs.extend(str(source_tree / name) for name in (slug+".scene.json","records.png","model.png"))
            package_outputs.append(str(qa_tree / "geometry_audit.json"))
        plan["steps"].append({"id":"package","owner":"packager","status":"planned","depends_on":["canvas"],
                              "outputs":package_outputs,"required_checks":["copied"],"required_reviewers":["package-reader"]})
        path=write_json(base / "plan.json",plan)
        def report(sid,role,name):
            gate=_workflow_gate(path);step=gate.steps[sid]
            proofs=[{"path":str(evidence),"sha256":sha(evidence),"summary":"Observed the exact isolated fixture artifacts."}]
            rows=[]
            if sid=="canvas":
                for contract in contracts:
                    work=Path(contract["scene"]).parent
                    semantic=work / ("semantic.json" if role=="author" else "semantic-reviewer.json")
                    visual=work / ("visual.json" if role=="author" else "visual-reviewer.json")
                    proofs.extend({"path":str(p),"sha256":sha(p),"summary":"Current complete synthetic contract observations."} for p in (semantic,visual))
                    rows.append({"scene":contract["scene"],"figure":contract["figure"],"semantic_review":str(semantic),"visual_review":str(visual)})
            return write_json(base / name,{"task_id":plan["task_id"],"step_id":sid,"attempt":1,"reviewer":role,"status":"pass",
                "artifact_hashes":gate.outputs(step),"checks":[{"id":key,"status":"pass","evidence":proofs} for key in step.get("reviewer_checks",{}).get(role,step["required_checks"])],
                "figure_reviews":rows})
        for sid,author,readers in (("ancestor","ancestor-author",["ancestor-reader"]),("canvas","author",["science-reader","visual-reader"])):
            _workflow_gate(path).begin(sid,author,[],[])
            _workflow_gate(path).finish(sid,author,report(sid,author,sid+"-self.json"))
            for reader in readers:
                _workflow_gate(path).review(sid,reader,report(sid,reader,sid+"-"+reader+"-review.json"))
        return path,base

    def test_packaging_verifies_receipts_and_ancestors_before_any_output(self):
        from harness.workflow_helpers import package_deliverables
        path,base=self.package_fixture()
        result=package_deliverables(path,base / "placements.json")
        self.assertEqual(result["status"],"pass")
        self.assertEqual((base / "work-1/figure.pdf").read_bytes(),(base / "deliverables/figures/figure-1.pdf").read_bytes())
        for attack in ("forged_status","stale_canvas","stale_ancestor","workflow"):
            with self.subTest(attack=attack):
                shutil.rmtree(base / "deliverables");(base / "placements.json").unlink()
                plan=json.loads(path.read_text());saved=path.read_bytes()
                target=None;original=None
                if attack=="forged_status":
                    plan["steps"][1].pop("finish");write_json(path,plan)
                else:
                    target={"stale_canvas":base / "work-1/figure.svg","stale_ancestor":base / "ancestor.txt","workflow":base / "workflow.md"}[attack]
                    original=target.read_bytes();target.write_bytes(original+b"drift")
                with self.assertRaises(ValueError):
                    package_deliverables(path,base / "placements.json")
                self.assertFalse((base / "deliverables").exists())
                self.assertFalse((base / "placements.json").exists())
                path.write_bytes(saved)
                if target:
                    target.write_bytes(original)
                package_deliverables(path,base / "placements.json")

    def test_packaging_namespaces_multiple_figures_and_rejects_escaping_assets(self):
        from harness.workflow_helpers import package_deliverables
        path,base=self.package_fixture(count=2)
        package_deliverables(path,base / "placements.json")
        for index in (1,2):
            qa=base / ("deliverables/qa_and_advisory/figure-"+str(index)+"/geometry_audit.json")
            self.assertEqual(json.loads(qa.read_text())["figure_index"],index)
            self.assertTrue((base / ("deliverables/editable_sources/figure-"+str(index)+"/records.png")).is_file())
        shutil.rmtree(base)
        path,base=self.package_fixture(asset_path="../../escaped.png")
        with self.assertRaisesRegex(ValueError,"escapes delivery partition"):
            package_deliverables(path,base / "placements.json")
        self.assertFalse((base / "deliverables").exists())

    def test_package_outputs_match_guard_delivery_policy_and_exclude_unsigned_siblings(self):
        from harness.workflow_helpers import _workflow_gate,package_deliverables
        path,base=self.package_fixture()
        work=base / "work-1"
        (work / "figure.pptx").write_bytes(b"unsigned optional sibling created after canvas approval")
        write_json(work / "visual_review.json",{"status":"pass","unsigned":True})
        write_json(work / "svg_validation.json",{"status":"pass","unsigned":True})
        _workflow_gate(path).begin("package","packager",[],[])
        package_deliverables(path,base / "placements.json")
        self.assertFalse((base / "deliverables/editable_sources/figure-1.pptx").exists())
        self.assertFalse((base / "deliverables/qa_and_advisory/visual_review.json").exists())
        self.assertFalse((base / "deliverables/qa_and_advisory/svg_validation.json").exists())
        self.assertFalse(list((base / "deliverables").rglob("debug_overlay.png")))
        self.assertFalse(list((base / "deliverables").rglob("micro_crops.png")))
        def report(role,name):
            gate=_workflow_gate(path);step=gate.steps["package"]
            return write_json(base / name,{"task_id":gate.plan["task_id"],"step_id":"package","attempt":1,"status":"pass","reviewer":role,
                "artifact_hashes":gate.outputs(step),"checks":[{"id":"copied","status":"pass","evidence":[
                    {"path":str(base / "observations.txt"),"sha256":sha(base / "observations.txt"),
                     "summary":"Copied approved bytes only; scratch inspection sheets and unsigned siblings are absent."}]}]})
        _workflow_gate(path).finish("package","packager",report("packager","package-self.json"))
        _workflow_gate(path).review("package","package-reader",report("package-reader","package-review.json"))
        gate=_workflow_gate(path)
        checked=[gate.verify_passed(step) for step in gate.steps.values()]
        self.assertIsNotNone(gate.deliverables(checked,str(base / "release.json")))

    def test_package_rejects_formal_sibling_without_signed_hash(self):
        from harness.workflow_helpers import package_deliverables
        path,base=self.package_fixture(unsigned_svg=True)
        with self.assertRaisesRegex(ValueError,"lacks a current signed artifact hash"):
            package_deliverables(path,base / "placements.json")
        self.assertFalse((base / "deliverables").exists())
        self.assertFalse((base / "placements.json").exists())

    def test_publication_crossing_override_cannot_disable_hard_limit(self):
        scene={"canvas_pt":[320,220],"theme":"acl_compact","style_policy":"publication_flat",
               "max_crossings_per_connector":1000,"objects":[
               {"id":"left","type":"box","bbox":[10,100,30,120]},
               {"id":"right","type":"box","bbox":[290,100,310,120]}],
               "connectors":[{"id":"main","from":{"id":"left","port":"right"},"to":{"id":"right","port":"left"}}]}
        for index,x in enumerate((70,110,150,190,230)):
            scene["objects"].extend([{"id":"top"+str(index),"type":"box","bbox":[x-10,20,x+10,40]},
                                     {"id":"bottom"+str(index),"type":"box","bbox":[x-10,180,x+10,200]}])
            scene["connectors"].append({"id":"vertical"+str(index),"from":{"id":"top"+str(index),"port":"bottom"},
                                         "to":{"id":"bottom"+str(index),"port":"top"}})
        path=write_json(self.base / "crossings.json",scene)
        report=render_scene(path,self.base / "hard-crossings",fast=True)
        self.assertTrue(any(v["code"]=="connector_excessive_crossings" for v in report["violations"]))
        scene["style_policy"]="legacy"
        self.assertEqual(render_scene(write_json(path,scene),self.base / "legacy-crossings",fast=True)["status"],"pass")

    def test_v351_stage_envelope_and_u_turn_guardrails(self):
        """v3.5.1 deterministically rejects inter-stage connectors that detour outside stage panels or U-turn backtrack."""
        bad_scene = write_json(self.base / "v351-bad-routing.json", {
            "schema_version": 2,
            "canvas_pt": [300, 180],
            "theme": "acl_compact",
            "style_policy": "publication_flat",
            "safe_margin_pt": 6,
            "objects": [
                {"id": "s1", "type": "group_panel", "bbox": [10, 12, 130, 140], "fill": "#F3F8F8", "stroke": "#1A6B6E", "radius": 2.0},
                {"id": "a", "type": "box", "parent": "s1", "bbox": [24, 34, 114, 70], "fill": "#FFFFFF", "stroke": "#1A6B6E", "radius": 2.0},
                {"id": "at", "type": "text", "parent": "a", "bbox": [26, 44, 112, 60], "text": "Encoder", "font_size": 8.5, "align": "center"},
                {"id": "s2", "type": "group_panel", "bbox": [160, 12, 290, 140], "fill": "#FAF6F2", "stroke": "#9E5A32", "radius": 2.0},
                {"id": "b", "type": "box", "parent": "s2", "bbox": [174, 96, 276, 130], "fill": "#FFFFFF", "stroke": "#9E5A32", "radius": 2.0},
                {"id": "bt", "type": "text", "parent": "b", "bbox": [176, 105, 274, 121], "text": "Adam Update", "font_size": 8.5, "align": "center"},
            ],
            "connectors": [
                {
                    "id": "bad_wrap",
                    "from": {"id": "b", "port": "bottom", "offset": 0},
                    "to": {"id": "a", "port": "bottom", "offset": 0},
                    "waypoints": [[225, 160], [69, 160]],
                    "width_pt": 0.95,
                    "head_pt": 3.8,
                }
            ],
        })
        bad_report = render_scene(bad_scene, self.base / "v351-bad-out", export_pptx=False, fast=True)
        self.assertEqual(bad_report["status"], "fail")
        codes = {v["code"] for v in bad_report["violations"]}
        self.assertIn("connector_outside_stage_envelope", codes)
        self.assertIn("connector_u_turn_detour", codes)
        almost = json.loads(bad_scene.read_text())
        almost["connectors"][0].update(waypoints=[[225, 141],[69, 141]], max_bends=99)
        near = render_scene(write_json(self.base / "near.json", almost), self.base / "near-out", fast=True)
        self.assertIn("connector_outside_stage_envelope", {row["code"] for row in near["violations"]})
        self.assertEqual(near["connector_metrics"]["per_connector"]["bad_wrap"]["max_bends_allowed"],2)
        relaxed=json.loads(bad_scene.read_text())
        relaxed.update(enforce_stage_envelope=False,max_connector_backtrack_pt=1000)
        relaxed_report=render_scene(write_json(bad_scene,relaxed),self.base / "v351-relaxed-out",fast=True)
        self.assertTrue({"connector_outside_stage_envelope","connector_u_turn_detour"} <= {v["code"] for v in relaxed_report["violations"]})

        good_scene = write_json(self.base / "v351-good-routing.json", {
            "schema_version": 2,
            "canvas_pt": [300, 180],
            "theme": "acl_compact",
            "style_policy": "publication_flat",
            "safe_margin_pt": 6,
            "objects": [
                {"id": "s1", "type": "group_panel", "bbox": [10, 12, 130, 168], "fill": "#F3F8F8", "stroke": "#1A6B6E", "radius": 2.0},
                {"id": "a", "type": "box", "parent": "s1", "bbox": [24, 70, 114, 106], "fill": "#FFFFFF", "stroke": "#1A6B6E", "radius": 2.0},
                {"id": "at", "type": "text", "parent": "a", "bbox": [26, 80, 112, 96], "text": "Encoder", "font_size": 8.5, "align": "center"},
                {"id": "s2", "type": "group_panel", "bbox": [160, 12, 290, 168], "fill": "#FAF6F2", "stroke": "#9E5A32", "radius": 2.0},
                {"id": "b", "type": "box", "parent": "s2", "bbox": [174, 70, 276, 106], "fill": "#FFFFFF", "stroke": "#9E5A32", "radius": 2.0},
                {"id": "bt", "type": "text", "parent": "b", "bbox": [176, 80, 274, 96], "text": "Adam Update", "font_size": 8.5, "align": "center"},
            ],
            "connectors": [
                {
                    "id": "clean_direct",
                    "from": {"id": "b", "port": "left", "offset": 0},
                    "to": {"id": "a", "port": "right", "offset": 0},
                    "width_pt": 0.95,
                    "head_pt": 3.8,
                }
            ],
        })
        good_report = render_scene(good_scene, self.base / "v351-good-out", export_pptx=False, fast=True)
        self.assertEqual(good_report["status"], "pass", good_report.get("violations"))
        self.assertEqual(good_report["violations"], [])
        self.assertEqual(good_report["connector_metrics"]["connectors_with_u_turn_detour"], [])
