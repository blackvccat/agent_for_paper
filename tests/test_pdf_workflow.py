"""Pdf Workflow Workflow Quality regression cases."""
from __future__ import annotations
import contextlib
import fitz
import io
import json
import sys
import tempfile
import unittest
from PIL import Image
from harness.canvas_engine import render_scene
from harness.cli import main
from harness.pdf_patcher import patch_pdf
from harness.preservation_audit import audit_preservation
from harness.review_contracts import decode_png, png_size, read, sha
from harness.survey_pdf import survey_pdf
from harness.workflow_helpers import init_review_scaffold, measure_scene_typography
from harness.workflow_quality import verify_render, asset_hashes, check_bindings
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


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


# Workflow quality
ROOT = Path(__file__).resolve().parents[1]


class QualityTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.scene = self.root / "scene.json"
        self.out = self.root / "render"
        self.scene.write_text(json.dumps(dict(canvas_pt=[200,90], theme="acl_compact",
            objects=[dict(type="box", id="input", bbox=[12,20,78,70]),
                     dict(type="box", id="output", bbox=[120,20,182,70])],
            connectors=[{"id":"x","from":{"id":"input","port":"right"},"to":{"id":"output","port":"left"}}])))

    def cli(self, *args, expected=0):
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            code = main(list(map(str,args)))
        self.assertEqual(code, expected, captured.getvalue())
        return json.loads(captured.getvalue())

    def test_reject_overwriting_method_proof(self):
        locked = self.root/"method_audit.json"
        locked.write_text("prior review")
        self.cli("prepare-proof","--source",self.root/"missing.pdf","--layout",self.scene,
                 "--scene",self.root/"candidate.json","--out-dir",self.root,expected=2)
        self.assertEqual(locked.read_text(), "prior review")
        self.assertFalse((self.root/"candidate.json").exists())

    def test_draft_dimensions_same_geometry_but_never_formal(self):
        draft = self.root / "draft"
        a = render_scene(self.scene, draft, fast=True)
        self.assertEqual(a["dpi"],144)
        self.assertEqual(png_size(draft/"figure.png"),(400,180))
        with self.assertRaisesRegex(ValueError,"full"):
            verify_render(self.scene,draft)
        b = render_scene(self.scene,self.out)
        self.assertEqual(b["dpi"],300)
        for contact in b["connector_metrics"]["endpoint_contacts"]:
            self.assertGreater(contact.pop("crop_index"), 0)
        self.assertEqual(a["connector_metrics"], b["connector_metrics"])
        self.assertEqual(verify_render(self.scene,self.out)["endpoints"],2)
        saved = {p.name:sha(p) for p in self.out.iterdir()}
        for args in (dict(fast=True),dict(fast=True,export_pptx=True)):
            with self.assertRaises(ValueError):
                render_scene(self.scene,self.out,**args)
        self.assertEqual(saved, {p.name:sha(p) for p in self.out.iterdir()})

    def test_reuse_requires_matching_files_scene_and_draft_mode(self):
        def render():
            return render_scene(self.scene,self.out,fast=True,reuse_draft=True)
        self.assertEqual(render()["status"],"pass")
        self.assertTrue(render()["reused_draft"])
        (self.out/"figure.png").write_bytes(b"damaged")
        self.assertFalse(render().get("reused_draft"))
        report = read(self.out/"geometry_audit.json")
        report["connector_metrics"]["endpoint_contacts"].clear()
        (self.out/"geometry_audit.json").write_text(json.dumps(report))
        self.assertEqual(len(render()["connector_metrics"]["endpoint_contacts"]),2)
        spec = read(self.scene)
        spec["objects"][0]["bbox"][2] += 4
        self.scene.write_text(json.dumps(spec))
        self.assertFalse(render().get("reused_draft"))
        with self.assertRaisesRegex(ValueError,"--fast"):
            render_scene(self.scene,self.out,reuse_draft=True)

    def test_rejects_manually_refreshed_preview_hash(self):
        report = render_scene(self.scene,self.out)
        path = self.out/"figure.png"
        with Image.open(path) as im:
            im.putpixel((2,2),(198,30,25))
            im.save(path)
        report["artifact_sha256"][path.name] = sha(path)
        (self.out/"geometry_audit.json").write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError,"pixels"):
            verify_render(self.scene,self.out)

    def test_incomplete_or_mixed_outputs(self):
        report = render_scene(self.scene,self.out,export_pptx=True)
        self.assertEqual(verify_render(self.scene,self.out)["files"],7)
        (self.out/"figure.pptx").write_bytes(b"older revision")
        with self.assertRaisesRegex(ValueError,"PPTX"):
            verify_render(self.scene,self.out)
        with self.assertRaisesRegex(ValueError,"stale"):
            render_scene(self.scene,self.out)
        report["connector_metrics"]["endpoint_contacts"].pop()
        fresh = render_scene(self.scene,self.root/"second")
        fresh["connector_metrics"]["endpoint_contacts"] = report["connector_metrics"]["endpoint_contacts"]
        (self.root/"second/geometry_audit.json").write_text(json.dumps(fresh))
        with self.assertRaisesRegex(ValueError,"endpoint"):
            verify_render(self.scene,self.root/"second")

    def test_failed_pptx_export_preserves_existing_files(self):
        render_scene(self.scene,self.out,export_pptx=True)
        before = {p.name:sha(p) for p in self.out.iterdir()}
        def break_export(svg, output, **kwargs):
            output.write_bytes(b"incomplete")
            raise ValueError("export interrupted")
        with patch("harness.pptx_exporter.export_pptx", side_effect=break_export), self.assertRaises(ValueError):
            render_scene(self.scene,self.out,export_pptx=True)
        self.assertEqual(before,{p.name:sha(p) for p in self.out.iterdir()})

    def test_unchanged_manifest_cannot_hide_replaced_font(self):
        from harness import scientific_typesetting as typesetting
        key, row = next(iter(read(typesetting.INDEX).items()))
        face = self.root / row["path"]
        face.parent.mkdir(parents=True, exist_ok=True)
        face.write_bytes(typesetting.font_path(key).read_bytes())
        index = self.root / "manifest.json"
        index.write_text(json.dumps({key: row}))
        spec = dict(typography=dict(manifest_sha256=sha(index), source_sha256=sha(self.scene)))
        with patch.multiple(typesetting, INDEX=index, FONTS=self.root):
            check_bindings(spec, self.scene)
            face.write_bytes(face.read_bytes() + b"changed")
            with self.assertRaisesRegex(ValueError, "Unverified scientific font"):
                check_bindings(spec, self.scene)

    def test_same_source_and_nested_assets(self):
        spec = dict(typography=dict(manifest_sha256=sha(ROOT/"fonts/manifest.json"),source_sha256="0"*64))
        with self.assertRaisesRegex(ValueError,"different manuscript"):
            check_bindings(spec,self.scene)
        spec = {"groups":[{"id":"group","objects":[{"id":"child","type":"image","src":"input.png"}]}]}
        path = self.root/"input.png"
        Image.new("RGB",(8,8),"white").save(path)
        before = asset_hashes(self.scene,spec)
        self.assertEqual(before,{"child":sha(path)})
        Image.new("RGB",(8,8),"black").save(path)
        self.assertNotEqual(before,asset_hashes(self.scene,spec))

    def test_no_silent_loss_of_plot_series_in_plain_scene(self):
        scene = read(self.scene)
        scene["objects"].append(dict(id="data",type="mini_plot",bbox=[10,10,160,80],
                                     plot_type="tensor_stack",series=[dict(points=[[0,0],[1,1]])]))
        self.scene.write_text(json.dumps(scene))
        with self.assertRaisesRegex(ValueError,"ignore declared marks"):
            render_scene(self.scene, self.out)

    def test_label_wrapping_and_default_math_size_match_renderer(self):
        scene = dict(canvas_pt=[200,100], groups=[dict(id="group", bbox=[8,8,192,94],
            objects=[dict(type="text",id="label", text="word " * 20,bbox=[15,16,82,36],padding=2),
                     dict(type="math",id="eq",latex="x+y",bbox=[15,48,82,82])])])
        self.scene.write_text(json.dumps(scene))
        pre = measure_scene_typography(self.scene)
        self.assertEqual(pre["labels"][0]["font_size"],10)
        self.assertGreater(pre["labels"][0]["lines"],1)
        self.assertEqual(pre["details"][0]["font_size"],12)
        self.assertIn("text_overflow_predicted",[r["code"] for r in pre["issues"]])
        compact = self.cli("measure-text","--scene",self.scene,"--summary",expected=2)
        self.assertNotIn("labels",compact)
        self.assertEqual(compact["issue_count"],len(pre["issues"]))

    def test_mathtext_substitution_is_not_a_valid_glyph(self):
        scene = dict(canvas_pt=[120,80], objects=[dict(type="math",id="eq",latex="\u6c49",bbox=[8,8,95,72])])
        self.scene.write_text(json.dumps(scene))
        with self.assertRaisesRegex(ValueError,"glyph"):
            measure_scene_typography(self.scene)

    def test_review_scaffold_never_overwrites_evidence(self):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps(dict(task_id="demo",steps=[dict(id="stage",outputs=[])])))
        before = sha(self.scene)
        with self.assertRaisesRegex(ValueError,"already exists"):
            init_review_scaffold(plan,"stage","owner",self.scene)
        self.assertEqual(sha(self.scene),before)

    def test_evidence_decoder_and_crc_checks(self):
        for mode in ["RGB","RGBA"]:
            image = Image.new(mode,(65,32),"orange")
            for x in range(14):
                image.putpixel((x,x), (x*5,24,90))
            png = self.root/f"{mode}.png"
            image.save(png)
            self.assertEqual(decode_png(png),decode_png(png,accelerate=False))
            self.assertEqual(png_size(png),(65,32))
            blob = bytearray(png.read_bytes())
            blob[-6] ^= 1
            png.write_bytes(blob)
            with self.assertRaises(ValueError):
                png_size(png)

    def test_batch_proof_refuses_existing_outputs_and_counts_usage(self):
        from harness.workflow_usage import summarize_usage
        self.out.mkdir()
        occupied=self.out/"figure.pdf"
        occupied.write_bytes(b"immutable")
        self.cli("prepare-proof","--source",self.scene,"--layout",self.scene,"--scene",
                 self.root/"bound.json","--out-dir",self.out,expected=2)
        self.assertEqual(occupied.read_bytes(),b"immutable")
        log=self.root/"usage.jsonl"
        log.write_text("")
        self.assertIsNone(summarize_usage([log],"missing")["totals"])
        self.assertEqual(self.cli("usage","--log",log,"--root-turn-id","missing",
                                  "--summary",expected=2)["status"],"unavailable")

    def test_cli_compact_checks_and_log_collision(self):
        result = self.cli("doctor","--summary")
        self.assertGreater(result["verified"],80)
        self.assertLess(len(json.dumps(result)),1500)
        before = sha(self.scene)
        self.cli("self-test","--log",self.scene,expected=2)
        self.assertEqual(sha(self.scene),before)
        self.cli("smoke-test","--out-dir",self.root,expected=2)
