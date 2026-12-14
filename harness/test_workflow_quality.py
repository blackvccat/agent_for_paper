"""Cross-stage invariants. No published papers or user-owned inputs."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.canvas_engine import render_scene
from harness.cli import main
from harness.review_contracts import decode_png, png_size, read, sha
from harness.workflow_helpers import init_review_scaffold, measure_scene_typography
from harness.workflow_quality import verify_render, asset_hashes, check_bindings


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


if __name__ == "__main__":
    unittest.main(verbosity=2)
