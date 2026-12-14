"""Offline fixtures for connector grouping, colour screening and legend checks."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.signal_audit import audit_signals


def sample():
    return dict(theme="acl_compact", palette={"swatch": "#FF0000"},
                connectors=[dict(id="a", color="#f00", semantics={"phase": "training"}),
                            dict(id="b", color="#006A00")],
                color_intent={"signals": {"a": "input", "b": "result"}})


class SignalAuditTests(unittest.TestCase):
    def test_legacy_and_inferred_groups(self):
        self.assertEqual(audit_signals({})["groups"], {})
        self.assertEqual(audit_signals({}, {})["total_length_pt"], 0)
        report = audit_signals(dict(connectors=[
            dict(id="a", semantics={"phase": "training"}, dashed=True),
            dict(id="b", dash_array="2,3"), dict(id="c"), dict(id="d")],
            color_profile={"roles": {"c": "focus"}}))
        self.assertEqual(set(report["groups"]), {"training", "dashed", "focus", "solid"})
        self.assertEqual(report["groups"]["solid"]["styles"][0]["width_pt"], 1.3)
        self.assertEqual(len(report["pairs"]), 6)

    def test_pure_replay_and_independent_simulations(self):
        scene = sample()
        previous = copy.deepcopy(scene)
        report = audit_signals(scene)
        self.assertEqual(scene, previous)
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)
        self.assertNotIn("total_length_pt", report)
        self.assertEqual(report["pairs"][0]["classes"], ["input", "result"])
        self.assertEqual(report["pairs"][0]["risks"], ["protanopia_delta_e76"])
        self.assertGreater(report["pairs"][0]["delta_lstar"], 10)
        self.assertEqual(report["review_count"], 1)
        self.assertTrue(report["warnings"])
        scene["connectors"].reverse()
        self.assertEqual(audit_signals(scene), report)
        scene["connectors"][0]["color"] = "#0A0"
        self.assertEqual(audit_signals(scene)["pairs"][0]["risks"],
                         ["delta_lstar", "deuteranopia_delta_e76"])
        scene["connectors"][0]["color"] = "white"
        self.assertEqual(audit_signals(scene)["review_count"], 0)

    def test_multiple_styles_and_redundancy(self):
        scene = sample()
        scene["connectors"][1].update(color="black")
        scene["connectors"].append(dict(id="c", color="#000"))
        scene["color_intent"]["signals"]["c"] = "input"
        pair = audit_signals(scene)["pairs"][0]
        self.assertEqual(pair["delta_lstar"], 0)
        self.assertEqual(pair["unencoded_example"], ["c", "b"])
        scene["connectors"][1].update(width_pt=1.25)
        pair = audit_signals(scene)["pairs"][0]
        self.assertTrue(pair["review"])
        self.assertIsNone(pair["unencoded_example"])
        scene["connectors"][1].update(width_pt=1, dashed=True)
        pair = audit_signals(scene)["pairs"][0]
        self.assertTrue(pair["dash_distinct"])
        self.assertIsNone(pair["unencoded_example"])

    def test_nested_legend_matches_rendered_defaults(self):
        scene = sample()
        divider = dict(type="divider", id="key", color="swatch", bbox=[0, 0, 12, 2])
        scene.update(groups=[dict(objects=[dict(type="box", objects=[divider])])])
        scene["color_intent"]["legend"] = {"key": "a"}
        with self.assertRaisesRegex(ValueError, "Legend"):
            audit_signals(scene)
        scene["connectors"][0]["dash_array"] = "3,2"
        self.assertEqual(audit_signals(scene)["legend"], {"key": "a"})
        divider["bbox"][2] = 6
        with self.assertRaisesRegex(ValueError, "too short"):
            audit_signals(scene)
        divider.update(color="white")
        with self.assertRaisesRegex(ValueError, "color"):
            audit_signals(scene)

    def test_bad_intent(self):
        for field, value in [("legend", {"missing": "a"}), ("legend", {"key": "missing"}),
                             ("signals", {"key": "input"}), ("signals", {"a": " "}),
                             ("signals", []), ("legend", {"key": 0})]:
            scene = sample()
            scene.update(objects=[dict(id="key", type="text")])
            scene["color_intent"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                audit_signals(scene)

    def test_measured_lengths_require_complete_matching_ids(self):
        scene = sample()
        rows = {"a": {"total_length_pt": 12}, "b": {"total_length_pt": 36}}
        result = audit_signals(scene, {"per_connector": rows})
        self.assertEqual(result["total_length_pt"], 48)
        self.assertEqual(result["groups"]["input"]["length_pt"], 12)
        self.assertEqual(result["groups"]["result"]["length_share"], .75)
        for bad in [{}, {**rows, "other": {}}, {**rows, "b": {"total_length_pt": float("nan")}}]:
            with self.assertRaises(ValueError):
                audit_signals(scene, {"per_connector": bad})


if __name__ == "__main__":
    unittest.main()
