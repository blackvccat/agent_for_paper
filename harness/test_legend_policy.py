"""Regression checks on visible legend evidence, independent of manuscript fixtures."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.legend_policy import audit_legend, validate_legend_plan


def plan(*rows):
    return {"explanation": {"legend": {"reason": "Labels identify the visible marks.", "entries": list(rows)}}}


def label(name, text, y=8, x=26):
    return dict(id=name, type="text", text=text, bbox=[x, y, x+48, y+10], font_size=8)


def binding(kind, target, name, text, **kwargs):
    return dict(kind=kind, targets=[target], label_id=name, text=text, **kwargs)


def signals():
    scene = dict(theme="acl_compact", palette={"focus": "#a00"}, canvas_pt=[200, 100],
                 groups=[dict(id="panel", bbox=[4, 4, 190, 90], objects=[
                     dict(id="legend", type="box", bbox=[5, 5, 80, 38], fill="white", objects=[
                         dict(type="divider", id="sample", bbox=[7, 12, 22, 14], color="focus",
                              style="dashed", stroke_width=.85),
                         label("key", "Update")])])],
                 connectors=[dict(id=cid, color="#AA0000", width_pt=.85, dash_array="3,2")
                             for cid in ("a", "b")],
                 color_intent=dict(signals={"a": "updates", "b": "updates"}, legend={"sample": "a"}))
    return scene, plan(dict(kind="signal", signal="updates", label_id="key", text="Update"))


class LegendPolicyTests(unittest.TestCase):
    def test_simple_omission_and_distinct_phases(self):
        self.assertEqual(audit_legend({}, plan())["entries"], 0)
        self.assertEqual(audit_legend({"connectors": [{"id": "a"}]}, plan())["samples"], 0)
        for invalid in (None, {}, {"reason": " ", "entries": []}, {"reason": "No keys."}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_legend_plan({"explanation": {"legend": invalid}}, {})
        mech = {"dependencies": [{"id": "d1", "phase": "training"}, {"id": "d2", "phase": "inference"}]}
        bp = dict(plan(), dependency_bindings=[dict(id=d["id"], representation="connector",
                                                   connector_ids=["c"+str(i)]) for i,d in enumerate(mech["dependencies"])])
        with self.assertRaisesRegex(ValueError, "mixed phases"):
            validate_legend_plan(bp, mech)
        bp["explanation"] = signals()[1]["explanation"]
        self.assertEqual(validate_legend_plan(bp, mech)["planned_connectors"], 2)

    def test_full_nested_signal_group_and_pure_replay(self):
        scene, bp = signals()
        initial = deepcopy((scene, bp))
        report = audit_legend(scene, bp)
        self.assertEqual((scene, bp), initial)
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)
        self.assertEqual(report["bindings"][0]["targets"], ["a", "b"])
        # The representative still matches, but another group member drifted.
        for change in (dict(width_pt=1.3), dict(color="black"), dict(dash_array=None),
                       dict(bidirectional=True), dict(head_color="white")):
            trial = deepcopy(scene)
            trial["connectors"][1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit_legend(trial, bp)

    def test_visible_samples_and_real_text_only(self):
        scene, bp = signals()
        for i, changes in enumerate((
            [dict(bbox=[7,12,13,14]), dict(style="solid"), dict(color="black"),
             dict(stroke_width=.815), dict(type="text"), dict(opacity=0)],
            [dict(text="Training"), dict(text="\u200b"), dict(type="box"), dict(opacity=0),
             dict(color="white"), dict(color="none"), dict(font_size=5), dict(bbox=[135,62,175,74])]
        )):
            for change in changes:
                trial = deepcopy(scene)
                trial["groups"][0]["objects"][0]["objects"][i].update(change)
                with self.subTest(change=change), self.assertRaises(ValueError):
                    audit_legend(trial, bp)
        with self.assertRaises(ValueError):
            audit_legend(scene, plan())

    def test_signal_coverage_is_not_key_count(self):
        scene, bp = signals()
        scene["color_intent"]["signals"]["b"] = "copy"
        with self.assertRaisesRegex(ValueError, "Missing legend"):
            audit_legend(scene, bp)
        scene["objects"] = [dict(type="divider", id="other", bbox=[7,47,22,49], color="focus",
                                 stroke_width=.85), label("copy_key","Copy",43)]
        bp["explanation"]["legend"]["entries"].append(dict(kind="signal", signal="copy",
                                                          sample_id="other", label_id="copy_key", text="Copy"))
        with self.assertRaisesRegex(ValueError, "indistinguishable"):
            audit_legend(scene, bp)
        scene["objects"][0]["stroke_width"] = scene["connectors"][1]["width_pt"] = 1.2
        self.assertEqual(audit_legend(scene, bp)["samples"], 2)

    def test_local_connector_or_native_label(self):
        wire = {"id": "ab", "bidirectional": True, "from": {"id": "left", "port": "right"},
                "to": {"id": "right", "port": "left"}}
        scene = dict(objects=[dict(id="left", type="box", bbox=[0,8,20,18]),
                              dict(id="right", type="box", bbox=[92,8,112,18]), label("txt", "Exchange",20)],
                     connectors=[wire])
        bp = plan(binding("signal","ab","txt","Exchange"))
        with self.assertRaisesRegex(ValueError, "unrelated"):
            audit_legend(scene, bp)
        wire["semantics"] = dict(label_id="txt")
        self.assertEqual(audit_legend(scene, bp)["samples"], 0)
        scene["objects"][-1]["bbox"] = [25,85,80,95]
        with self.assertRaisesRegex(ValueError, "too far"):
            audit_legend(scene, bp)
        wire["label"] = "Exchange"
        self.assertEqual(audit_legend(scene, plan(binding("signal","ab","ab:label","Exchange")))["targets"], 1)

    def test_actual_curve_and_bar_categories(self):
        marks = [dict(id="chart", type="mini_plot", bbox=[10,30,110,70], xlim=[0, 2],
                      bars=[dict(x=.5, y=1, width=.9, fill="black"), dict(x=1.5, y=.2, width=.9, fill="#777")])]
        scene = dict(objects=marks+[label("a","Cold",17,11), label("b","Hot",17,62)])
        bp = plan(binding("category","chart.bars.0","a","Cold"), binding("category","chart.bars.1","b","Hot"))
        self.assertEqual(audit_legend(scene, bp)["targets"], 2)
        marks[0]["bars"].reverse()
        with self.assertRaisesRegex(ValueError, "too far"):
            audit_legend(scene, bp)
        with self.assertRaisesRegex(ValueError, "Missing legend"):
            audit_legend(scene, plan())

    def test_grouped_series_key_and_implicit_curve_defaults(self):
        chart = dict(type="mini_plot", id="s", bbox=[10,22,120,65], series_id="old",
                     points=[[0,1],[1,0]], color="ink")
        key = dict(type="divider", id="line", bbox=[10,11,22,13], color="ink", style="solid",
                   series_id="old", stroke_width=1.2)
        scene = dict(objects=[chart, key, label("l","Baseline")])
        bp = plan(dict(kind="category", series_id="old", sample_id="line", label_id="l", text="Baseline"))
        self.assertEqual(audit_legend(scene, bp)["bindings"][0]["targets"], ["s.points"])
        key["stroke_width"] = 1.1
        with self.assertRaisesRegex(ValueError, "width"):
            audit_legend(scene, bp)

    def test_native_plot_labels_require_actual_rendered_fields(self):
        scene = dict(objects=[dict(id="plot", type="mini_plot", bbox=[4,4,150,86], plot_type="dual_curve",
                                   series=[dict(label="Old", points=[[0,1],[1,0]]),
                                           dict(label="New", points=[[0,0],[1,1]])])])
        bp = plan(*(binding("category", f"plot.series.{i}", f"plot.series.{i}:label", name)
                    for i,name in enumerate(("Old", "New"))))
        self.assertEqual(audit_legend(scene, bp)["targets"], 2)
        scene["objects"][0]["plot_type"] = "basic"  # basic ignores series.label
        with self.assertRaisesRegex(ValueError, "missing visible plot"):
            audit_legend(scene, bp)

    def test_scale_shape_and_term_do_not_require_connectors(self):
        scene = dict(objects=[dict(id="cell", type="box", color_value=.5, fill="black", bbox=[8,22,20,32]),
                              label("unit","0–1 K",22),
                              dict(id="gate", type="operator", op="gate", bbox=[8,42,20,52]),
                              label("op","Mask",42), dict(label("term","MA",62),legend_kind="abbreviation"),
                              label("glossary","MA (moving average)",82)],
                     color_intent={"type":"sequential","domain":[0,1]})
        bp = plan(binding("scale","cell","unit","0–1 K"), binding("shape","gate","op","Mask"),
                  binding("abbreviation","term","glossary","MA (moving average)",term="MA"))
        self.assertEqual(audit_legend(scene, bp)["connectors"], 0)
        for i in range(3):
            copy = deepcopy(bp)
            copy["explanation"]["legend"]["entries"].pop(i)
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, "Missing legend"):
                audit_legend(scene, copy)
        scene["objects"][-2]["text"] = "Other term"
        with self.assertRaisesRegex(ValueError, "missing abbreviation"):
            audit_legend(scene, bp)

    def test_repeated_shapes_cannot_swap_adjacent_labels(self):
        children = []
        rows = []
        for i, name in enumerate(("Rising", "Falling")):
            oid, lid, y = "curve"+str(i), "caption"+str(i), 12+i*11
            children.extend([dict(id=oid, type="mini_plot", bbox=[2,y,22,y+10], points=[[0,i],[1,1-i]]),
                             label(lid,name,y)])
            rows.append(binding("shape",oid,lid,name))
        scene = dict(groups=[dict(id="panel",bbox=[1,1,80,40],objects=children)])
        self.assertEqual(audit_legend(scene, plan(*rows))["targets"], 2)
        with self.assertRaisesRegex(ValueError, "Missing legend"):
            audit_legend(scene, plan(rows[0]))
        rows[0]["targets"], rows[1]["targets"] = rows[1]["targets"], rows[0]["targets"]
        with self.assertRaisesRegex(ValueError, "too far"):
            audit_legend(scene, plan(*rows))

    def test_numeric_scale_respects_the_author_domain(self):
        scene = dict(color_intent={"domain":[-3,8],"center":0},objects=[
            dict(id="tile", type="box", color_value=2, fill="#177"),
            label("unit","Difference"), label("min","−3"), label("mid","0"), label("max","8")])
        row = binding("scale","tile","unit","Difference")
        with self.assertRaisesRegex(ValueError, "bounds"):
            audit_legend(scene, plan(row))
        row["ticks"] = [dict(label_id=name,text=text,value=n)
                        for name,text,n in (("min","−3",-3),("mid","0",0),("max","8",8))]
        self.assertEqual(audit_legend(scene, plan(row))["entries"], 1)
        scene["color_intent"]["center"] = 1
        with self.assertRaisesRegex(ValueError, "center"):
            audit_legend(scene, plan(row))


if __name__ == "__main__":
    unittest.main()
