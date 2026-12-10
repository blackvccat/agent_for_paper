"""Isolated positive and adversarial review-contract fixtures; no model calls or manuscript edits."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.review_contracts import (inventory_nodes, read, reference, semantic_contract,
                                      validate_bundle, validate_semantic_review, validate_visual_review)


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def png(path, color=(255, 255, 255), width=120, height=60):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress((b"\0" + bytes(color)*width)*height)) + chunk(b"IEND", b"")
    Path(path).write_bytes(data)


def fixture(base, reviewer="author"):
    """Synthetic provenance records exercise validation only; they do not claim real imagegen usage."""
    base = Path(base)
    groups = [{"id": "input-panel", "bbox": [8, 8, 50, 52]}, {"id": "model-panel", "bbox": [70, 8, 112, 52]}]
    objects = [{"id": "records", "type": "icon", "icon": "dataset", "parent": "input-panel", "bbox": [16, 20, 40, 44]},
               {"id": "model", "type": "icon", "icon": "encoder", "parent": "model-panel", "bbox": [78, 20, 102, 44]}]
    sem = {"source_object": "records", "target_object": "model", "action": "encodes", "signal": "features",
           "phase": "training", "source_locator": "Synthetic fixture method paragraph"}
    baseline = {"canvas_pt": [120, 60], "groups": groups, "objects": objects,
                "connectors": [{"id": "encode", "from": {"id": "records", "port": "right"},
                                "to": {"id": "model", "port": "left"}, "semantics": sem}]}
    save(base / "baseline.json", baseline)
    final = copy.deepcopy(baseline)
    for obj in final["objects"]:
        obj.update(type="image", path=obj["id"] + ".png")
        obj.pop("icon")
        png(base / obj["path"], (90, 120, 140), 200, 200)
        save(base / (obj["id"] + ".prep.json"), {"status": "pass", "sha256": reference(base / obj["path"])["sha256"], "effective_dpi": 600, "bbox_pt": obj["bbox"]})
    save(base / "scene.json", final)
    png(base / "before.png")
    png(base / "figure.png", (235, 240, 245))
    from harness.asset_slots import compare_beautification
    compare_beautification(base / "before.png", base / "figure.png", base / "comparison.png")
    common = {"schema_version": 1, "status": "pass", "reviewer": reviewer,
              "final_scene": reference(base / "scene.json"), "final_figure": reference(base / "figure.png")}
    semantic = {**common, "blind_read_summary": "Records feed an encoder during training.",
                "arrows": [{"id": "encode", "read_source": "records", "read_target": "model", "read_action": "encodes",
                            "read_signal": "features", "phase": "training", "visual_evidence": "A rightward connector touches both named symbols.",
                            "source_verification": "Both endpoints and feature flow agree with the fixture paragraph.", "unambiguous": True, "matches_source": True}]}
    visual = {**common, "baseline_scene": reference(base / "baseline.json"), "before_figure": reference(base / "before.png"),
              "comparison": reference(base / "comparison.png"), "inventory": [],
              "style_contract": {"id": "flat-blue", "palette": ["#4B718D"], "linework": "uniform fine lines", "corners": "micro", "rendering": "flat matte"},
              "generations": [], "comparisons": [], "panel_assessments": [], "inspected": ["before", "after", "comparison", "print_size"]}
    for key in inventory_nodes(baseline):
        visual["inventory"].append({"id": key, "action": "redraw" if key in {"records", "model"} else "retain",
                                    "reason": "Symbol silhouettes are unified." if key in {"records", "model"} else "Existing frame already groups this stage clearly.",
                                    "semantic_purpose": "Identifies the named input or encoder stage."})
    for key in ("records", "model"):
        visual["generations"].append({"id": key, "provider": "builtin_image_gen", "operation": "generate", "style_id": "flat-blue",
                                      "prompt": "Synthetic fixture prompt: a flat blue technical symbol without text; no actual model invocation.",
                                      "asset": reference(base / (key + ".png")), "preparation_report": reference(base / (key + ".prep.json"))})
    for key in ("overview", "records", "model"):
        visual["comparisons"].append({"id": key, "before_observation": "The baseline symbol has inconsistent weight.",
                                      "after_observation": "The silhouette and line weight agree across both stages.", "benefit": "Faster recognition at the same print scale.", "result": "improved"})
    for key in ("input-panel", "model-panel"):
        visual["panel_assessments"].append({"id": key, "observation": "The complete stage stays legible and visually consistent.", "no_regression": True})
    save(base / "semantic.json", semantic)
    save(base / "visual.json", visual)
    return final, semantic, visual


class ReviewContractsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="figure-review-test-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.scene, self.semantic, self.visual = fixture(self.base)

    def validate(self):
        return validate_bundle(self.base / "scene.json", self.base / "figure.png", "author",
                               {"connector_semantics", "visual_inventory", "beautification_comparison", "icon_enrichment"},
                               self.base / "semantic.json", self.base / "visual.json")

    def scene_changed(self):
        save(self.base / "scene.json", self.scene)
        for report, name in ((self.semantic, "semantic.json"), (self.visual, "visual.json")):
            report["final_scene"] = reference(self.base / "scene.json")
            save(self.base / name, report)

    def test_complete_review_passes(self):
        self.assertEqual(self.validate()["status"], "pass")

    def test_missing_arrow_contract_rejected(self):
        del self.scene["connectors"][0]["semantics"]
        self.scene_changed()
        with self.assertRaisesRegex(ValueError, "missing arrow semantics"):
            self.validate()

    def test_unlabelled_container_feedback_rejected(self):
        self.scene["connectors"][0]["from"]["id"] = "input-panel"
        self.scene_changed()
        with self.assertRaisesRegex(ValueError, "container endpoint"):
            self.validate()

    def test_labelled_justified_container_is_supported(self):
        c = self.scene["connectors"][0]
        c["from"]["id"] = "input-panel"
        c["semantics"].update(from_container_reason="The stage border represents its contained records symbol.", label_id="relation")
        self.scene["objects"].append({"id": "relation", "type": "text", "text": "features", "bbox": [48, 10, 72, 22]})
        self.scene_changed()
        self.assertEqual(self.validate()["status"], "pass")

    def test_container_cannot_proxy_an_unrelated_object(self):
        self.test_labelled_justified_container_is_supported()
        self.scene["connectors"][0]["semantics"]["source_object"] = "model"
        self.scene_changed()
        with self.assertRaisesRegex(ValueError, "outside its attached container"):
            self.validate()

    def test_wrong_blind_read_endpoint_or_ambiguous_arrow_rejected(self):
        for update in ({"read_target": "input-panel"}, {"unambiguous": False}, {"phase": "inference"}):
            with self.subTest(update=update):
                data = copy.deepcopy(self.semantic)
                data["arrows"][0].update(update)
                save(self.base / "semantic.json", data)
                with self.assertRaises(ValueError):
                    self.validate()

    def test_missing_or_extra_blind_read_arrow_rejected(self):
        self.semantic["arrows"] = []
        save(self.base / "semantic.json", self.semantic)
        with self.assertRaisesRegex(ValueError, "every connector"):
            self.validate()

    def test_bidirectional_requires_both_read_actions(self):
        self.scene["connectors"][0].update(bidirectional=True)
        self.scene["connectors"][0]["semantics"]["reverse_action"] = "requests features"
        self.scene_changed()
        with self.assertRaisesRegex(ValueError, "reverse direction"):
            self.validate()

    def test_inventory_omission_and_pending_rejected(self):
        for mutate in (lambda v: v["inventory"].pop(), lambda v: v["inventory"][0].update(action="pending")):
            v = copy.deepcopy(self.visual)
            mutate(v)
            save(self.base / "visual.json", v)
            with self.assertRaises(ValueError):
                self.validate()

    def test_unresolved_or_unimplemented_addition_candidate_rejected(self):
        for candidate in ({"id": "missing-auditor", "decision": "pending", "reason": "Needs a visual auditor."},
                          {"id": "missing-auditor", "decision": "implement", "reason": "Needs a visual auditor."}):
            v = copy.deepcopy(self.visual)
            v["inventory"][0]["candidate_additions"] = [candidate]
            save(self.base / "visual.json", v)
            with self.assertRaises(ValueError):
                self.validate()

    def test_retained_label_cannot_hide_an_actual_redraw(self):
        next(v for v in self.visual["inventory"] if v["id"] == "records")["action"] = "retain"
        save(self.base / "visual.json", self.visual)
        with self.assertRaisesRegex(ValueError, "falsely marked retained"):
            self.validate()

    def test_only_one_icon_without_complete_scope_justification_rejected(self):
        baseline = read(self.base / "baseline.json")
        self.scene["objects"][1] = baseline["objects"][1]
        self.scene_changed()
        next(v for v in self.visual["inventory"] if v["id"] == "model")["action"] = "retain"
        self.visual["generations"] = self.visual["generations"][:1]
        self.visual["comparisons"] = self.visual["comparisons"][:2]
        save(self.base / "visual.json", self.visual)
        with self.assertRaisesRegex(ValueError, "One small asset"):
            self.validate()
        self.visual["limited_change_justification"] = "Full inventory confirms the model symbol already matches the master; both panels were compared independently."
        save(self.base / "visual.json", self.visual)
        self.assertEqual(self.validate()["status"], "pass")

    def test_missing_generation_style_provenance_or_preparation_rejected(self):
        for mutate in (lambda v: v["generations"].clear(),
                       lambda v: v["generations"][0].update(style_id="unrelated-style"),
                       lambda v: v["generations"][0].update(operation="edit")):
            v = copy.deepcopy(self.visual)
            mutate(v)
            save(self.base / "visual.json", v)
            with self.assertRaises(ValueError):
                self.validate()

    def test_stale_scene_figure_and_comparison_rejected(self):
        for key, f in (("scene", "scene.json"), ("figure", "figure.png"), ("comparison", "comparison.png")):
            with self.subTest(key=key):
                path = self.base / f
                original = path.read_bytes()
                path.write_bytes(original + b"drift")
                with self.assertRaisesRegex(ValueError, "Stale"):
                    self.validate()
                path.write_bytes(original)

    def test_blank_or_truncated_comparison_cannot_replace_real_evidence(self):
        for invalid in ("blank", "truncated"):
            with self.subTest(invalid=invalid):
                path = self.base / "comparison.png"
                png(path, width=264, height=92)
                if invalid == "truncated":
                    path.write_bytes(path.read_bytes()[:24])
                self.visual["comparison"] = reference(path)
                save(self.base / "visual.json", self.visual)
                with self.assertRaises(ValueError):
                    self.validate()

    def test_invalid_png_compression_returns_cli_exit_two(self):
        import subprocess
        path = self.base / "comparison.png"
        data = bytearray(path.read_bytes())
        pos = 33  # signature + complete IHDR chunk
        size = struct.unpack(">I", data[pos:pos+4])[0]
        self.assertEqual(data[pos+4:pos+8], b"IDAT")
        data[pos+8:pos+8+size] = b"\0"*size
        data[pos+8+size:pos+12+size] = struct.pack(">I", zlib.crc32(data[pos+4:pos+8+size]) & 0xffffffff)
        path.write_bytes(data)
        self.visual["comparison"] = reference(path)
        save(self.base / "visual.json", self.visual)
        result = subprocess.run([sys.executable, str(ROOT / "harness/cli.py"), "check-figure-review",
                                 "--scene", str(self.base / "scene.json"), "--figure", str(self.base / "figure.png"),
                                 "--reviewer", "author", "--semantic-review", str(self.base / "semantic.json"),
                                 "--visual-review", str(self.base / "visual.json")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "fail")

    def test_final_bbox_and_actual_pixels_determine_dpi(self):
        self.scene["objects"][0]["bbox"] = [10, 10, 370, 170]
        self.scene_changed()
        with self.assertRaisesRegex(ValueError, "preparation bbox"):
            self.validate()
        prep = self.base / "records.prep.json"
        report = read(prep)
        report["bbox_pt"] = self.scene["objects"][0]["bbox"]
        save(prep, report)
        self.visual["generations"][0]["preparation_report"] = reference(prep)
        save(self.base / "visual.json", self.visual)
        with self.assertRaisesRegex(ValueError, "Actual final asset DPI"):
            self.validate()

    def test_whole_figure_and_per_panel_benefit_required(self):
        for mutate in (lambda v: v["comparisons"].pop(0), lambda v: v["panel_assessments"].pop(),
                       lambda v: v["comparisons"][0].update(result="worse"), lambda v: v.update(inspected=["after"])):
            v = copy.deepcopy(self.visual)
            mutate(v)
            save(self.base / "visual.json", v)
            with self.assertRaises(ValueError):
                self.validate()

    def test_inventory_tool_covers_unselected_visual_nodes(self):
        from harness.asset_slots import plan_beautification
        result = plan_beautification(self.base / "baseline.json", self.base / "inventory.json")
        self.assertEqual({v["id"] for v in result["inventory"]}, {"records", "model", "input-panel", "model-panel"})
        self.assertTrue(all(v["action"] == "pending" for v in result["inventory"]))

    def test_inventory_includes_unframed_text_or_math_semantic_nodes(self):
        scene = {"objects": [{"id": "loss", "type": "math", "text": "L"},
                             {"id": "update", "type": "text", "text": "Update"},
                             {"id": "title", "type": "text", "text": "Figure"}],
                 "connectors": [{"id": "grad", "from": {"id": "loss"}, "to": {"id": "update"}}]}
        self.assertEqual(set(inventory_nodes(scene)), {"loss", "update"})

    def test_comparison_preserves_scale_and_protects_inputs(self):
        from harness.asset_slots import compare_beautification
        with self.assertRaisesRegex(ValueError, "aliases"):
            compare_beautification(self.base / "before.png", self.base / "figure.png", self.base / "before.png")
        png(self.base / "other.png", width=121)
        with self.assertRaisesRegex(ValueError, "same dimensions"):
            compare_beautification(self.base / "before.png", self.base / "other.png", self.base / "bad.png")

    def test_guard_accepts_complete_contract_and_pins_independent_review_details(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("review_contract_guard", ROOT / "paper-figure-workflow/scripts/workflow_guard.py")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        (self.base / "flow.md").write_text("Isolated fixture workflow")
        (self.base / "source.txt").write_text("Protected fixture")
        checks = ["connector_semantics", "visual_inventory", "beautification_comparison", "icon_enrichment"]
        outputs = [str(self.base / v) for v in ("scene.json", "figure.png", "semantic.json", "visual.json")]
        p = {"schema_version": 1, "task_id": "review-contract-integration", "plan_owner": "coordinator",
             "workflow": reference(self.base / "flow.md"), "authorization": {"source": "Isolated behavior test"},
             "scope": {"mode": "workflow_maintenance", "protected_inputs": [reference(self.base / "source.txt")],
                       "allowed_write_paths": [{"path": str(self.base), "kind": "directory"}]},
             "steps": [{"id": "canvas", "owner": "author", "status": "planned", "outputs": outputs,
                        "required_checks": checks, "required_reviewers": ["peer"],
                        "figure_reviews": [{"scene": outputs[0], "figure": outputs[1]}]},
                       {"id": "release", "owner": "coordinator", "status": "planned", "depends_on": ["canvas"],
                        "outputs": [str(self.base / "release.json")], "required_checks": ["verified"]}]}
        plan = self.base / "plan.json"
        save(plan, p)
        g = guard.Gate(plan)
        g.begin("canvas", "author", [], [])

        def report(who, semantic, visual):
            return {"task_id": p["task_id"], "step_id": "canvas", "status": "pass", "reviewer": who,
                    "artifact_hashes": g.outputs(g.steps["canvas"]),
                    "checks": [{"id": c, "status": "pass", "evidence": [{**reference(f), "summary": "Complete isolated structured observation."} for f in (semantic, visual)]} for c in checks],
                    "figure_reviews": [{"scene": outputs[0], "figure": outputs[1], "semantic_review": str(semantic), "visual_review": str(visual)}]}

        self_report = self.base / "self.json"
        save(self_report, report("author", self.base / "semantic.json", self.base / "visual.json"))
        g.finish("canvas", "author", self_report)
        for name, original in (("semantic", self.semantic), ("visual", self.visual)):
            r = copy.deepcopy(original)
            r["reviewer"] = "peer"
            save(self.base / (name + "-peer.json"), r)
        peer = self.base / "peer.json"
        save(peer, report("peer", self.base / "semantic-peer.json", self.base / "visual-peer.json"))
        g.review("canvas", "peer", peer)
        g.release("release", "coordinator", self.base / "release.json")
        # A second unreviewed scientific scene cannot finish in a generic delivery step.
        from copy import deepcopy
        delivery_plan = deepcopy(g.plan)
        delivery_plan["figure_review_contract_version"] = 1
        delivery_plan["scope"]["mode"] = "standalone_figures"
        unknown_scene = self.base / "unreviewed.scene.json"
        unknown = deepcopy(self.scene)
        unknown["connectors"][0].pop("semantics")
        save(unknown_scene, unknown)
        delivery = {"id": "delivery", "owner": "delivery-author", "status": "planned", "outputs": [str(unknown_scene)], "required_checks": ["generic_check"]}
        delivery_plan["steps"].append(delivery)
        save(self.base / "delivery-plan.json", delivery_plan)
        dg = guard.Gate(self.base / "delivery-plan.json")
        dg.begin("delivery", "delivery-author", [], [])
        dr = {"task_id": p["task_id"], "step_id": "delivery", "status": "pass", "reviewer": "delivery-author",
              "artifact_hashes": dg.outputs(dg.steps["delivery"]),
              "checks": [{"id": "generic_check", "status": "pass", "evidence": [{**reference(unknown_scene), "summary": "A generic check cannot replace figure review."}]}]}
        save(self.base / "delivery-self.json", dr)
        with self.assertRaisesRegex(guard.GateError, "no approved figure review"):
            dg.finish("delivery", "delivery-author", self.base / "delivery-self.json")
        unknown_scene.write_bytes((self.base / "scene.json").read_bytes())
        dr["artifact_hashes"] = dg.outputs(dg.steps["delivery"])
        dr["checks"][0]["evidence"][0] = {**reference(unknown_scene), "summary": "A byte-identical approved scene copy is supported."}
        save(self.base / "delivery-self.json", dr)
        dg.finish("delivery", "delivery-author", self.base / "delivery-self.json")
        # Nor may an unreviewed preview be published under the formal figures partition.
        formal = self.base / "formal"
        (formal / "figures").mkdir(parents=True)
        unexpected_png = formal / "figures/unreviewed.png"
        png(unexpected_png, (200, 100, 50))
        dg.plan["scope"]["deliverables_root"] = str(formal)
        with self.assertRaisesRegex(guard.GateError, "not a copy of an approved figure"):
            dg.deliverables([{"artifact_hashes": {str(unexpected_png.resolve()): guard.digest(unexpected_png)}}], self.base / "receipt.json")
        # A semantically still-PASS edit cannot silently replace a signed observation.
        r = read(self.base / "visual-peer.json")
        r["comparisons"][0]["benefit"] = "A different still-valid observation after signing."
        save(self.base / "visual-peer.json", r)
        with self.assertRaisesRegex(guard.GateError, "Evidence changed"):
            g.verify_passed(g.steps["canvas"])


if __name__ == "__main__":
    unittest.main()
