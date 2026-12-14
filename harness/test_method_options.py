"""Compact graph fixtures for offline method composition."""
import json
import unittest
from unittest.mock import patch

if __package__:
    from .method_options import propose
else:
    from method_options import propose


def sample(links, purpose="Explain the method"):
    nodes = [dict(id=k, label=k, kind=kind, critical=k != "z") for k, kind in
             zip("abcz", ("data", "operation", "output", "entity"))]
    edges = [dict(id=str(i), source=a, target=b, phase=p, critical=i < 2)
             for i, (a, b, p) in enumerate(links)]
    path = dict(id="walk", contribution_id="one", node_ids=list("abc"),
                dependency_ids=["0", "1"], phase="training")
    return dict(figure_id="figure", purpose=purpose, nodes=nodes, dependencies=edges, required_paths=[path])


class MethodOptionsTests(unittest.TestCase):
    def test_complete_graph_with_shared_nodes_cycle_and_convergence(self):
        m = sample([("a", "b", "both"), ("b", "c", "training"), ("c", "b", "training"),
                    ("b", "a", "inference")])
        original = json.dumps(m)
        report = propose(m)
        self.assertEqual(json.dumps(m), original)
        self.assertEqual(report, propose(m))
        self.assertEqual(report["required_paths"], m["required_paths"])
        self.assertEqual(report["dependencies"], [{k: e[k] for k in ("id", "source", "target", "phase")}
                                                  for e in m["dependencies"]])
        by_id = {c["id"]: c["groups"] for c in report["candidates"]}
        self.assertEqual(set(by_id), {"branches", "cycle", "phase_lanes"})
        self.assertEqual([g["dependency_ids"] for g in by_id["cycle"][:2]], [["1"], ["2"]])
        self.assertEqual([g["dependency_ids"] for g in by_id["branches"][:2]], [["0"], ["2"]])
        for groups in by_id.values():
            self.assertCountEqual([k for g in groups for k in g["dependency_ids"]], list("0123"))
            self.assertEqual({n for g in groups for n in g["node_ids"]}, set("abcz"))
            for group in groups:
                for k in group["dependency_ids"]:
                    edge = m["dependencies"][int(k)]
                    self.assertTrue({edge["source"], edge["target"]} <= set(group["node_ids"]))

    def test_no_mixed_cycle_or_fan_from_parallel_signals(self):
        m = sample([("a", "b", "training"), ("b", "c", "training"),
                    ("a", "b", "training"), ("c", "a", "inference")])
        self.assertEqual([c["id"] for c in propose(m)["candidates"]], ["phase_lanes", "path", "detail"])
        with self.assertRaises(ValueError):
            propose(m, limit=1)

    def test_deduplicate_focus_and_partition_across_different_names(self):
        m = sample([("a", "b", "both"), ("b", "c", "training")])
        self.assertEqual([c["id"] for c in propose(m)["candidates"]], ["phase_lanes", "path"])

    def test_math_and_metadata_only_references(self):
        m = sample([("a", "b", "training"), ("b", "c", "training")], "纯数学算法推导")
        rows = [dict(code="M01", domain="A", pattern="总览拆解", title="unused"),
                dict(code="M02", domain="A", pattern="过程总览", file="unused"),
                dict(code="M03", domain="B", pattern="过程总览", note="unused")]
        with patch("pathlib.Path.read_text", return_value=json.dumps(rows)) as read:
            options = propose(m, atlas="index.json", limit=2)["candidates"]
            read.assert_called_once()
        self.assertEqual([c["id"] for c in options], ["detail", "path"])
        self.assertTrue(all("公式" in c["carrier"] for c in options))
        self.assertEqual([c["references"][0]["code"] for c in options], ["M01", "M03"])
        self.assertNotIn("unused", json.dumps(options))


    def test_symbolic_node_names_do_not_force_equations(self):
        m = sample([("a", "b", "training"), ("b", "c", "training")], "Overview")
        for n in m["nodes"]:
            n["label"] = "f(x)=y"
        self.assertFalse(any("公式关系" in c["carrier"] for c in propose(m)["candidates"]))


if __name__ == "__main__":
    unittest.main()
