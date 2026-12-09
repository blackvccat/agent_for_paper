#!/usr/bin/env python3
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
        report = render_scene(source, out)
        self.assertEqual(report["status"], "pass", report.get("violations"))
        self.assertEqual(report["violations"], [])
        self.assertEqual(report["backend"], "rich-svg-pymupdf")
        self.assertGreater(report["vector_gradients"], 0)
        for file in ("figure.svg", "figure.pdf", "figure.png", "debug_overlay.png",
                     "svg_validation.json", "geometry_audit.json"):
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
            self.assertTrue(any(kind == "fill-shade" for kind, _ in page.get_bboxlog()))
            self.assertTrue(any(span["chars"] for span in page.get_texttrace()))
        with Image.open(out / "figure.png") as image:
            page_pixels = tuple(round(side * 300 / 72) for side in scene["canvas_pt"])
            self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(image.size, page_pixels)))
            image.verify()
        with Image.open(out / "debug_overlay.png") as debug:
            debug.verify()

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

    def test_guard_accepts_real_preservation_report(self):
        release_root = self.base / "deliverables"
        for partition in ("patched_paper", "figures", "editable_sources", "qa_and_advisory"):
            (release_root / partition).mkdir(parents=True)
        ledger = self.base / ".workflow"
        ledger.mkdir()
        patched = release_root / "patched_paper" / "paper.pdf"
        release = release_root / "qa_and_advisory" / "release.json"
        evidence = release_root / "qa_and_advisory"
        flow = ROOT / "paper-figure-workflow/SKILL.md"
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

    def test_v3_doctor_passes_passively_without_launching_chrome(self):
        from harness.doctor import doctor

        report = doctor(ROOT, probe_live_chrome=False)
        self.assertEqual(report["status"], "pass", report)
        self.assertEqual(report["module_version"], "3.2.0-harness")
        self.assertIn("rich-svg-pymupdf", report["available_backends"])
        self.assertIn("pptx-ooxml", report["available_backends"])
        self.assertNotEqual(report["backends"]["chrome-html"]["status"], "installed_but_unusable")
        self.assertEqual(report["file_integrity"]["status"], "pass", report["file_integrity"])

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
        prep = prepare_slot_asset(raw_icon, clean_icon, [10, 10, 50, 40], min_dpi=300)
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
            common + ["prepare-asset", "--input", str(raw_icon), "--output", str(cli_png),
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
