"""Synthetic asset and review fixtures only. No image model calls or approvals."""
from __future__ import annotations

import copy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.asset_policy import CONCEPTS, SUPPLIED, audit_assets, validate_asset_plan
from harness.asset_slots import extract_asset_slots, plan_beautification, prepare_slot_asset
from harness.review_contracts import read, reference, sha, validate_visual_review
from harness.test_review_contracts import fixture, png, save
from harness.workflow_quality import asset_hashes


class AssetPolicyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="asset-policy-")
        self.addCleanup(directory.cleanup)
        self.base = d = Path(directory.name)
        self.path = d / "scene.json"
        # Historical synthetic review fixture provides known PNG bytes, inventory,
        # comparison pixels and records of two changes. Bind a modern mixed scene.
        self.scene, _, self.review = fixture(d)
        self.scene["connectors"] = []
        self.photo, self.concept = self.scene["objects"]
        png(d / "original.png", (90, 120, 140), 200, 200)
        png(d / "raw.png", (30, 90, 200), 200, 200)
        (d / "data.csv").write_text("x,y\n0,0\n1,1\n", encoding="utf-8")
        self.m = {"sources": [reference(d / "original.png"), reference(d / "data.csv")],
                  "source_anchors": [{"id": "capture", "source_index": 0, "locator": "Frame 1"},
                                     {"id": "results", "source_index": 1, "locator": "Rows 2-3"}],
                  "nodes": [{"id": "records", "source_anchors": ["capture"]},
                            {"id": "model", "source_anchors": ["results"]}]}
        self.photo["asset_slot"] = dict(asset_kind="photograph", allow_generation=False,
                                       semantic_subject="Original view", source_anchor="capture",
                                       source_sha256=sha(d / "original.png"))
        self.concept["asset_slot"] = dict(asset_kind="concept_icon", allow_generation=True,
                                         semantic_subject="Symbolic encoder")
        self.slots = [dict(id=o["id"], parent=o["parent"], purpose="Identify " + o["id"],
                           mechanism_node_ids=[o["id"]], style_id="flat-blue", **o["asset_slot"])
                      for o in self.scene["objects"]]
        self.b = {"explanation": {}, "art_direction": {"asset_slots": self.slots, "style_id": "flat-blue"},
                  "node_bindings": [{"id": "records", "scene_ids": ["records"]},
                                    {"id": "model", "scene_ids": ["model"]}]}
        self.review["generations"].pop(0)
        prep = prepare_slot_asset(d / "raw.png", d / "model.png", self.concept["bbox"],
                                  asset_kind="concept_icon", remove_bg=False, report_path=d / "model.prep.json")
        self.g = self.review["generations"][0]
        self.g.update(asset=reference(d / "model.png"), preparation_report=reference(d / "model.prep.json"))
        self.assertEqual(prep["asset_kind"], "concept_icon")
        self.bind()

    def bind(self):
        d = self.base
        save(d / "mechanism.json", self.m)
        self.b["mechanism"] = reference(d / "mechanism.json")
        save(d / "blueprint.json", self.b)
        self.scene["scientific_contract"] = dict(version=2, blueprint=reference(d / "blueprint.json"),
                                                mechanism=reference(d / "mechanism.json"))
        save(self.path, self.scene)

    def audit(self):
        self.bind()
        return audit_assets(self.scene, self.path, self.b, self.m)

    def review_assets(self):
        self.bind()
        d = self.base
        for name in ("figure.pdf", "figure.svg", "debug_overlay.png", "micro_crops.png"):
            (d / name).write_bytes(b"fixture artifact for review identity only")
        save(d / "svg_validation.json", {"status": "pass"})
        artifacts = ("figure.pdf", "figure.svg", "figure.png", "debug_overlay.png", "micro_crops.png",
                     "svg_validation.json")
        save(d / "geometry_audit.json", dict(schema_version=2, status="pass", dpi=300, fast_mode=False,
                                              violations=[], scene_sha256=sha(self.path),
                                              asset_sha256=asset_hashes(self.path, self.scene),
                                              artifact_sha256={name: sha(d / name) for name in artifacts}))
        self.review.update(final_scene=reference(self.path), connector_inspection_manifest=reference(d / "geometry_audit.json"))
        save(d / "visual.json", self.review)
        return validate_visual_review(self.path, d / "figure.png", d / "visual.json", "author")

    def native(self, obj, kind="icon"):
        self.slots[:] = [s for s in self.slots if s["id"] != obj["id"]]
        obj.pop("asset_slot")
        obj.pop("path")
        obj["type"] = kind
        if kind == "icon":
            obj["icon"] = "dataset"
        self.review["generations"] = []
        self.review.pop("style_contract", None)

    def test_source_only_slots_do_not_produce_prompts(self):
        for kind in sorted(SUPPLIED):
            self.photo["asset_slot"]["asset_kind"] = self.slots[0]["asset_kind"] = kind
            self.bind()
            manifest = extract_asset_slots(self.path)
            self.assertEqual(manifest["evidence_slots"], ["records"])
            self.assertEqual([o["id"] for o in manifest["slots"]], ["model"])
            self.assertEqual(manifest["slots"][0]["provider"], "builtin_image_gen")
        self.native(self.concept)
        self.bind()
        self.assertEqual(extract_asset_slots(self.path)["slot_count"], 0)
        self.assertEqual(self.review_assets()["source_assets"], 1)

    def test_undeclared_generation_is_closed_even_without_scientific_contract(self):
        for changes in ({}, {"asset_kind": "concept_icon"}, {"allow_generation": True},
                        {"asset_kind": "unknown", "allow_generation": True},
                        {"asset_kind": "concept_icon", "allow_generation": 1},
                        {"asset_kind": "concept_icon", "allow_generation": False},
                        {"asset_kind": "concept_icon", "allow_generation": True, "source_anchor": "capture"}):
            self.concept["asset_slot"] = dict(semantic_subject="Encoded input", **changes)
            save(self.path, {"objects": [self.concept]})
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                extract_asset_slots(self.path)

    def test_all_evidence_kinds_block_generation_and_matting(self):
        for kind in [*sorted(SUPPLIED), "experimental_data", "other", None]:
            self.slots[0].update(asset_kind=kind, allow_generation=True)
            self.photo["asset_slot"].update(asset_kind=kind, allow_generation=True)
            self.bind()
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_asset_plan(self.b, self.m, self.base / "blueprint.json")
            with self.assertRaises(ValueError):
                extract_asset_slots(self.path)
            with self.assertRaises(ValueError):
                prepare_slot_asset(self.base / "original.png", self.base / "bad.png", self.photo["bbox"], asset_kind=kind)
        self.assertFalse((self.base / "bad.png").exists())

    def test_nested_placeholders_are_checked_and_all_concept_kinds_supported(self):
        self.concept.pop("path")
        self.concept.update(type="icon", icon="encoder")
        self.scene["objects"].pop()
        self.scene["groups"][1]["objects"] = [self.concept]
        for kind in sorted(CONCEPTS):
            self.concept["asset_slot"]["asset_kind"] = self.slots[1]["asset_kind"] = kind
            self.bind()
            self.assertEqual(extract_asset_slots(self.path)["slots"][0]["asset_kind"], kind)
        self.concept["asset_slot"].pop("allow_generation")
        with self.assertRaises(ValueError):
            self.audit()
        del self.concept["asset_slot"]
        self.concept.update(type="image", path="model.png")
        with self.assertRaises(ValueError):
            self.audit()
        with self.assertRaises(ValueError):
            extract_asset_slots(self.path)

    def test_missing_unknown_or_unrelated_source_blocks_the_plan(self):
        for changes in ({"source_anchor": None}, {"source_anchor": "other"},
                        {"source_anchor": "results", "source_sha256": sha(self.base / "data.csv")},
                        {"source_sha256": None}, {"source_sha256": "a" * 64}):
            self.slots[0].update(self.photo["asset_slot"], **changes)
            self.bind()
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_asset_plan(self.b, self.m, self.base / "blueprint.json")

    def test_missing_source_bytes_or_replaced_copy_are_rejected(self):
        png(self.base / "records.png", (1, 2, 3), 200, 200)
        with self.assertRaisesRegex(ValueError, "source image bytes"):
            self.audit()
        self.photo["path"] = "original.png"
        png(self.base / "original.png", (1, 2, 3), 200, 200)
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.audit()
        (self.base / "original.png").unlink()
        with self.assertRaises((OSError, ValueError)):
            self.audit()

    def test_original_cannot_be_stretched_or_relabeled(self):
        self.photo["fit"] = "stretch"
        with self.assertRaisesRegex(ValueError, "contain"):
            self.audit()
        self.photo.pop("fit")
        self.photo["asset_slot"] = copy.deepcopy(self.concept["asset_slot"])
        with self.assertRaisesRegex(ValueError, "identity differs"):
            self.audit()

    def test_source_bytes_cannot_back_a_concept_under_another_filename(self):
        self.concept["path"] = "records.png"
        with self.assertRaisesRegex(ValueError, "reuse mechanism evidence"):
            self.audit()

    def test_slot_reports_cannot_overwrite_evidence_or_mounted_copy(self):
        for name in ("original.png", "records.png", "data.csv", "scene.json", "mechanism.json", "blueprint.json"):
            path = self.base / name
            original = sha(path)
            for command in (extract_asset_slots, plan_beautification):
                with self.subTest(name=name, command=command.__name__), self.assertRaisesRegex(ValueError, "aliases"):
                    command(self.path, path)
                self.assertEqual(sha(path), original)

    def test_slot_owner_must_actually_bind_the_source(self):
        self.b["node_bindings"][0]["scene_ids"] = ["unrelated"]
        self.b["node_bindings"][1]["scene_ids"].append("records")
        self.slots[0]["mechanism_node_ids"].append("model")
        with self.assertRaisesRegex(ValueError, "unrelated"):
            self.audit()

    def test_legacy_readback_does_not_issue_prompts(self):
        self.b.pop("explanation")
        self.assertEqual(self.audit()["status"], "legacy")
        with self.assertRaisesRegex(ValueError, "Legacy"):
            extract_asset_slots(self.path)
        self.native(self.photo)
        self.native(self.concept)
        self.bind()
        self.assertEqual(extract_asset_slots(self.path)["slot_count"], 0)

    def test_unsupported_generation_requests_are_rejected(self):
        for field, value in (("semantic_subject", "UI screenshot"), ("style", "photorealistic"),
                             ("semantic_subject", "生成真实实验数据"), ("semantic_subject", "实拍照片"),
                             ("palette", ["#111111", "original measurements"])):
            self.concept["asset_slot"] = dict(asset_kind="concept_icon", allow_generation=True,
                                              semantic_subject="Symbolic encoder")
            self.concept["asset_slot"][field] = value
            save(self.path, {"objects": [self.concept]})
            with self.subTest(value=value), self.assertRaises(ValueError):
                extract_asset_slots(self.path)

    def test_native_redraws_do_not_require_generation_or_exemption(self):
        self.native(self.concept)
        self.native(self.photo)
        self.assertFalse(self.audit()["generation_slots"])
        self.assertEqual(extract_asset_slots(self.path)["slot_count"], 0)
        self.assertEqual(self.review_assets()["generated_assets"], 0)

    def test_schematic_and_quantitative_native_plots_are_distinct(self):
        self.native(self.concept, "mini_plot")
        self.concept.update(points=[[0, 0], [1, 1]])
        with self.assertRaisesRegex(ValueError, "plot_provenance"):
            self.audit()
        self.concept["plot_provenance"] = dict(kind="schematic", reason="Only direction is illustrated")
        self.assertEqual(self.audit()["schematic_plots"], ["model"])
        self.concept["plot_provenance"].update(source_anchor="results")
        with self.assertRaises(ValueError):
            self.audit()
        self.concept["plot_provenance"] = dict(kind="quantitative", source_anchor="results",
                                              source_sha256=sha(self.base / "data.csv"), transform="CSV x,y directly")
        self.assertEqual(self.audit()["quantitative_plots"], ["model"])
        self.assertEqual(self.review_assets()["generated_assets"], 0)
        self.concept["asset_slot"] = self.photo["asset_slot"]
        with self.assertRaisesRegex(ValueError, "native scientific"):
            self.audit()
        self.concept.pop("asset_slot")
        self.concept["plot_provenance"]["source_sha256"] = sha(self.base / "original.png")
        with self.assertRaisesRegex(ValueError, "source_sha256"):
            self.audit()

    def test_native_plot_cannot_be_an_image_or_use_generation_fields(self):
        self.native(self.concept, "mini_plot")
        self.concept.update(plot_provenance=dict(kind="schematic", reason="Illustration only"))
        for field in ("path", "src", "generated", "provider", "allow_generation"):
            self.concept[field] = "hidden"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "native marks|artwork permission"):
                self.audit()
            self.concept.pop(field)
        self.concept.update(type="image", path="model.png", asset_slot=self.photo["asset_slot"])
        with self.assertRaises(ValueError):
            self.audit()
        self.concept.pop("plot_provenance")
        self.concept["points"] = [[0, 1], [1, 2]]
        with self.assertRaisesRegex(ValueError, "native plots"):
            self.audit()

    def test_mixed_review_requires_only_concept_generation_proof(self):
        result = self.review_assets()
        self.assertEqual((result["source_assets"], result["generated_assets"]), (1, 1))
        for ids in ([], ["records"], ["records", "model"], ["model", "model"]):
            self.review["generations"] = [dict(self.g, id=key) for key in ids]
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, "each concept"):
                self.review_assets()
        self.review["generations"] = [self.g]
        self.review["retained_generations"] = [{"id": "records"}]
        with self.assertRaisesRegex(ValueError, "each concept"):
            self.review_assets()

    def test_generation_raw_input_and_reference_cannot_be_evidence(self):
        self.g.update(operation="edit", reference_image=reference(self.base / "records.png"))
        with self.assertRaisesRegex(ValueError, "editing original"):
            self.review_assets()
        self.g.update(operation="generate")
        self.g.pop("reference_image")
        prep = self.base / "model.prep.json"
        save(prep, dict(read(prep), source="records.png", source_sha256=sha(self.base / "records.png")))
        self.g["preparation_report"] = reference(prep)
        with self.assertRaisesRegex(ValueError, "matted"):
            self.review_assets()

    def test_retained_concept_and_original_are_checked_against_actual_baseline_bytes(self):
        self.review_assets()
        d = self.base
        save(d / "historical.scene.json", self.scene)
        save(d / "historical.visual.json", dict(self.review, final_scene=reference(d / "historical.scene.json")))
        old = d / "old"
        old.mkdir()
        save(old / "scene.json", self.scene)
        for name in ("records.png", "model.png"):
            (old / name).write_bytes((d / name).read_bytes())
        self.review.update(generations=[], baseline_scene=reference(old / "scene.json"),
                           retained_generations=[dict(id="model", source_review=reference(d / "historical.visual.json"))],
                           comparisons=self.review["comparisons"][:1])
        self.review.pop("style_contract")
        for row in self.review["inventory"]:
            row["action"] = "retain"
        result = self.review_assets()
        self.assertEqual((result["source_assets"], result["retained_assets"]), (1, 1))
        png(old / "records.png", (0, 0, 0))
        with self.assertRaisesRegex(ValueError, "baseline bytes"):
            self.review_assets()

    def test_generated_slot_cannot_use_false_purpose_or_style(self):
        self.g["prompt"] = "Reproduce an experimental curve"
        with self.assertRaisesRegex(ValueError, "source-only evidence"):
            self.review_assets()
        self.g["prompt"] = "Encoder glyph"
        self.g["style_id"] = self.review["style_contract"]["id"] = "other"
        with self.assertRaisesRegex(ValueError, "planned concept"):
            self.review_assets()


if __name__ == "__main__":
    unittest.main()
