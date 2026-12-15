"""Publication labels, measured native SVG and scoped historical revalidation."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import test_lettering, test_method_design, test_method_reading
from harness.lettering import (historical_label_replay, require_direct_labels,
                               compile_labels, replay, run)
from harness.mechanism_contracts import validate_scene_contract
from harness.method_design import audit_expression, check_scene_labels
from harness.method_reading import compile_study


def pair(text, **options):
    head = dict(id="h", type="text", text="Stream", bbox=[5, 4, 105, 18],
                align="center", weight="bold", font_size=12)
    below = dict(id="s", type="text", text=text, bbox=[10, 20, 100, 32],
                 align="center", font_size=9)
    return {"s": dict(below, **options), "h": head}


class LabelPolicy(unittest.TestCase):
    def fixture(self, cls):
        case = cls()
        case.setUp()
        self.addCleanup(case.doCleanups)
        return case

    def test_prose_without_heading_or_long_sentence(self):
        for text in ("This helps", "Uses all layers", "Noise is reduced", "这里展示结果", "用于解释", "越大越好"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "k .*prose"):
                require_direct_labels({"k":dict(text=text)})

    def test_geometry_not_order_or_name(self):
        for text in ("Two-stage example", "Average across\nall layers", "通过两路合并", "Stream"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "s .*subtitle under h"):
                require_direct_labels(pair(text))
        for change in (dict(parent="neighbor"), dict(bbox=[5,55,105,68]),
                       dict(bbox=[120,20,200,32]), dict(weight=700,font_size=12)):
            require_direct_labels(pair("Average across layers", **change))

    def test_keep_data_conditions_operations_units_legend_and_math(self):
        for text in ("7", "21 ms", "N = 48", "1 weight unit", "A", "Input vector", "Reduce noise",
                     "K-means clustering", "Training only", "If signal is absent", "仅训练时", "反向传播", "标准差"):
            with self.subTest(text=text):
                require_direct_labels(pair(text))
        x = dict(purpose="mathematical", language=dict(target="en"),
                 formulae=[dict(object_id="m")], legend=dict(entries=[dict(label_id="s")]))
        rows = dict(pair("Active in both"), m=dict(type="math", latex=r"\sqrt{n}"))
        self.assertEqual(audit_expression(rows, x)["math_objects"], 1)

    def test_bound_name_sole_operation_and_source_data(self):
        m = dict(nodes=[dict(id="d", label="Raw data", kind="data", source_anchors=["a"])],
                 source_anchors=[dict(id="a", statement="Quoted answer: It is blue")])
        b = dict(node_bindings=[dict(id="d", scene_ids=["s"])],
                 dependency_bindings=[dict(representation="internal_operation",label_ids=["s"])])
        check_scene_labels(pair("It is blue"), {}, b, m)
        check_scene_labels(pair("Sum over channels"), {}, b, m)
        b["dependency_bindings"][0]["label_ids"].append("other")
        with self.assertRaisesRegex(ValueError, "subtitle"):
            check_scene_labels(pair("Sum over channels"), {}, b, m)
        m["nodes"][0]["label"] = "Aligned input samples"
        check_scene_labels(pair("Aligned input samples"), {}, b, m)
        with self.assertRaisesRegex(ValueError, "prose"):
            check_scene_labels(pair("It is red"), {}, b, m)

    def test_formal_scene_and_history(self):
        case = self.fixture(test_method_design.Design)
        case.s["groups"].append(dict(id="inside",bbox=[10,10,180,80],
                                     objects=list(pair("For illustration").values())))
        case.write()
        with self.assertRaisesRegex(ValueError, "s .*subtitle under h"):
            validate_scene_contract(case.scene, final=True)
        with historical_label_replay():
            validate_scene_contract(case.scene, final=True)
        with self.assertRaisesRegex(ValueError, "s .*subtitle under h"):
            validate_scene_contract(case.scene)
        case.s["groups"].pop()
        case.s["connectors"][0]["label"] = "This reduces noise"
        case.write()
        with self.assertRaisesRegex(ValueError, "encode:label .*prose"):
            validate_scene_contract(case.scene, final=True)

    def test_letter_method_uses_authored_position_before_restyling(self):
        case = self.fixture(test_lettering.TestLettering)
        top = test_lettering.label("Filter", x=95, extra='font-size="13"')
        sub = '<text id="label-b" x="95" y="45" text-anchor="middle" font-size="9">For illustration</text>'
        case.args.svg.write_bytes(test_lettering.art("<g>"+sub+top+"</g>"))
        with self.assertRaisesRegex(ValueError, "label-b .*subtitle under label-a"):
            run(case.args)
        self.assertFalse(case.args.out_dir.exists())
        compile_labels(test_lettering.art(top+sub.replace("For illustration","10 ms")), case.style, 200)

    def test_archived_evidence_is_not_a_new_approval(self):
        args = self.fixture(test_lettering.TestLettering).args
        args.svg.write_bytes(test_lettering.art(test_lettering.label("This helps", x=90)))
        with historical_label_replay():
            run(args)
            svg = (args.out_dir/"method.svg").read_bytes()
            report = args.out_dir/"lettering.json"
            replay(args.source, report, svg)
            with self.assertRaisesRegex(ValueError, "does not match"):
                replay(args.source, report, svg+b" ")
        with self.assertRaisesRegex(ValueError, "prose"):
            replay(args.source, report, svg)

    def test_legacy_switch_does_not_admit_unmeasured_labels(self):
        case = self.fixture(test_method_reading.Reading)
        case.a.legacy_study = True
        case.a.svg.write_bytes(case.svg.replace(b"</svg>",test_lettering.label().encode()+b"</svg>"))
        with self.assertRaisesRegex(ValueError, "letter-method"):
            compile_study(case.a)


if __name__ == "__main__":
    unittest.main()
