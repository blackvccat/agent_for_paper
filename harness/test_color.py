"""Independent-of-manuscript palette fixtures and failure tests."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import scientific_color as sc
from harness.canvas_engine import render_scene
from harness.cli import main


def manuscript(path, colors, linked=False):
    with fitz.open() as doc:
        page = doc.new_page(width=240, height=150)
        for i, color in enumerate(colors):
            for j in range(4):
                y = 12 + 36*i + j*6
                page.draw_line((20,y), (200,y), color=color)
        if linked:
            for y in [99,119]:
                page.insert_text((20,y), "reference", color=(0,0,1))
            page.insert_link(dict(kind=fitz.LINK_URI,
                                  uri="https://example.org", **{"from":fitz.Rect(10,80,115,130)}))
        doc.save(path)


def data_scene(kind):
    obj = dict(id="panel",type="mini_plot",bbox=[10,10,205,95])
    scene = dict(schema_version=3, theme="acl_compact",canvas_pt=[220,110],objects=[obj])
    if kind == "line":
        obj.update(series=[dict(series_id="A",points=[[0,.1],[.4,.6],[1,.45]]),
                           dict(series_id="B",points=[[0,.38],[.45,.15],[1,.84]])])
    if kind == "bar":
        obj.update(bars=[dict(x=.15+i*.18,width=.13,y=v,series_id=k)
                         for i,(v,k) in enumerate(zip([.76,.71,.52,.36],["B","A","B","A"]))])
    if kind in ("sequential","diverging"):
        scene["objects"] = [dict(type="box", id=f"b{i}", bbox=[10+40*i,24,46+40*i,79],color_value=i)
                            for i in range(5)]
        scene["color_intent"] = dict(domain=[0,4])
        if kind == "diverging":
            scene["color_intent"]["center"] = 2
    return scene


class ColorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pdf = self.root/"a.pdf"
        manuscript(self.pdf,[(.15,.43,.81),(.84,.42,.12)])
        self.evidence = sc.inspect_pdf(self.pdf)

    def test_manuscript_changes_cool_and_focus(self):
        other = self.root/"b.pdf"
        manuscript(other,[(.23,.64,.54),(.81,.16,.24)])
        scene = data_scene("line")
        a,b = [sc.bind(scene,e)["color_profile"] for e in (self.evidence,sc.inspect_pdf(other))]
        for key in ("structure","focus","surface","tint"):
            self.assertNotEqual(a["colors"][key],b["colors"][key])
        self.assertNotEqual(a["series"],b["series"])

    def test_blank_link_only_and_print_theme(self):
        for i,linked in enumerate((True,False)):
            blank = self.root / f"b{i}.pdf"
            manuscript(blank,[],linked=linked)
            evidence = sc.inspect_pdf(blank)
            self.assertTrue(evidence["weak"])
            result = sc.bind(data_scene("line"),evidence)
            self.assertEqual(sc.validate(result)["mode"], "mono")
            for v in result["color_profile"]["series"].values():
                self.assertEqual(len(set(sc.rgb(v))),1)
        scene = dict(data_scene("bar"),theme="ieee_systems")
        self.assertEqual(sc.validate(sc.bind(scene,self.evidence))["mode"],"mono")

    def test_topology_takes_precedence_and_roles_propagate(self):
        scene = data_scene("line")
        for mark in scene["objects"][0]["series"]:
            del mark["series_id"]
            mark["color"] = "#334455"
        scene["objects"] += [dict(id="module",type="group_panel"),dict(id="A",parent="module",type="box")]
        scene["connectors"] = [{"id":"edge","from":{"id":"panel"},"to":{"id":"A"}}]
        scene["color_intent"] = dict(roles={"module":"focus_panel","A":"focus"})
        out = sc.bind(scene,self.evidence)
        self.assertEqual(sc.validate(out)["type"],"architecture")
        self.assertEqual(out["connectors"][0]["color"], out["color_profile"]["colors"]["focus"])
        self.assertEqual(out["objects"][0]["series"], scene["objects"][0]["series"])

    def test_series_keys_stable_across_panels_and_reordering(self):
        scene = data_scene("line")
        other = dict(copy.deepcopy(scene["objects"][0]),id="other")
        other["series"].reverse()
        scene["objects"].append(other)
        scene["objects"].append(dict(type="divider",id="legend",series_id="B"))
        out = sc.bind(scene,self.evidence)
        a,b,c = out["objects"]
        self.assertEqual(a["series"][1]["color"], b["series"][0]["color"])
        self.assertEqual(c["color"], b["series"][0]["color"])
        self.assertNotEqual(a["series"][0]["color"], c["color"])

    def test_actual_exports_and_no_data_mutation(self):
        for kind in ["line","bar","sequential","diverging"]:
            with self.subTest(kind=kind):
                scene = data_scene(kind)
                original = copy.deepcopy(scene)
                result = sc.bind(scene,self.evidence)
                self.assertEqual(sc.validate(result)["type"],kind)
                self.assertEqual(scene, original)
                for old,new in zip(scene["objects"],result["objects"]):
                    for field in ("bars","series"):
                        for i,mark in enumerate(old.get(field,[])):
                            for key,value in mark.items():
                                self.assertEqual(value,new[field][i][key])
                source = self.root / "scene.json"
                source.write_text(json.dumps(result))
                report = render_scene(source, self.root/kind,fast=True)
                self.assertEqual(report["status"], "pass", report["violations"])
                self.assertEqual(report["color_audit"]["type"],kind)
                self.assertEqual(json.loads((self.root/kind/"color_profile.json").read_text()),result["color_profile"])

    def test_quantitative_directions(self):
        for kind in ["sequential","diverging"]:
            scene = data_scene(kind)
            out = sc.bind(scene,self.evidence)
            values = [sc.luminance(o["fill"]) for o in out["objects"]]
            if kind == "sequential":
                self.assertTrue(all(a>b for a,b in zip(values,values[1:])))
            else:
                self.assertTrue(values[0]<values[1]<values[2]>values[3]>values[4])
            scene["objects"][2]["color_value"] = 10
            with self.assertRaises(ValueError):
                sc.bind(scene,self.evidence)

    def test_invalid_ambiguous_or_unsafe_input(self):
        for intent in [dict(roles={"unknown":"focus"}),dict(roles={"panel":"fake"}),
                       dict(series_order=["A"]),dict(domain=[1,0]),dict(type="nonexistent")]:
            with self.assertRaises(ValueError):
                sc.bind(dict(data_scene("line"),color_intent=intent),self.evidence)
        with self.assertRaises(ValueError):
            sc.bind(data_scene("diverging"),self.evidence,mode="mono")
        with self.assertRaises(ValueError):
            sc.bind(dict(data_scene("bar"),typography={"source_sha256":"different"}),self.evidence)
        bad = dict(objects=[dict(id="title",type="text",color="#DDDDDD")],color_intent=dict(roles={"title":"preserve"}))
        with self.assertRaisesRegex(ValueError,"contrast"):
            sc.bind(bad,self.evidence)

    def test_replay_drift_and_legacy(self):
        a = data_scene("line")
        self.assertIsNone(sc.validate(a))
        with self.assertRaises(ValueError):
            sc.validate(dict(a,color_intent={}))
        out = sc.bind(a,self.evidence)
        self.assertEqual(sc.bind(out,self.evidence),out)
        out["objects"][0]["series"][0]["color"]="#00FF00"
        with self.assertRaisesRegex(ValueError,"binding"):
            sc.validate(out)

    def test_preserve_resolves_original_palette_in_svg(self):
        s = data_scene("line")
        s.update(palette={"accent":"#AB1021"},color_intent={"roles":{"reference":"preserve"}})
        s["objects"] = [dict(id="reference", type="box", bbox=[10,10,205,95], fill="accent",stroke="none")]
        result = sc.bind(s,self.evidence)
        self.assertEqual(result["objects"][0]["fill"],"#AB1021")
        path = self.root/"test.json"
        path.write_text(json.dumps(result))
        render_scene(path,self.root/"proof",fast=True)
        self.assertIn("#AB1021",(self.root/"proof/figure.svg").read_text().upper())
        s["objects"][0]["type"] = "encoder_block"
        with self.assertRaises(ValueError):
            sc.bind(s,self.evidence)

    def test_points_and_nested_marks_freeze_their_named_paints(self):
        scene = data_scene("line")
        scene.update(palette={"accent":"#AB1021"},color_intent={"type":"architecture"})
        o = scene["objects"][0]
        o.update(points=o["series"].pop()["points"], color="accent",color_role="preserve")
        o["series"][0].pop("series_id")
        o["series"][0].update(color="accent",color_role="preserve")
        out = sc.bind(scene,self.evidence)
        sc.validate(out)
        self.assertEqual(out["objects"][0]["color"],"#AB1021")
        self.assertEqual(out["objects"][0]["series"][0]["color"],"#AB1021")

    def test_guide_is_lighter_than_structural_trace(self):
        scene = data_scene("line")
        scene["objects"][0].update(zero_line=True)
        result = sc.bind(scene,self.evidence)
        guide = result["objects"][0]["zero_color"]
        signal = result["color_profile"]["colors"]["structure"]
        self.assertGreater(sc.luminance(guide),sc.luminance(signal))
        self.assertGreater(sc.contrast(guide,signal),2)

    def test_white_on_white_points_are_rejected(self):
        scene = data_scene("line")
        plot = scene["objects"][0]
        plot.update(points=plot.pop("series")[0]["points"],color="#FFFFFF")
        scene["color_intent"] = dict(roles={"panel":"preserve"})
        with self.assertRaisesRegex(ValueError, "contrast"):
            sc.bind(scene, self.evidence)

    def test_inline_points_do_not_collide_with_series(self):
        s = data_scene("line")
        o = s["objects"][0]
        o["points"] = o["series"].pop()["points"]
        del o["series"][0]["series_id"]
        result = sc.bind(s,self.evidence)
        plot = result["objects"][0]
        self.assertNotEqual(plot["color"],plot["series"][0]["color"])
        self.assertEqual(sc.validate(result)["checks"],2)

    def test_warm_only_is_not_source_pair(self):
        path = self.root/"warm.pdf"
        manuscript(path,[(.8,.3,.12)])
        result = sc.bind(data_scene("bar"), sc.inspect_pdf(path))
        self.assertEqual(result["color_profile"]["selection"]["reason"], "derived_complement")

    def test_cli_equivalence_and_exclusive_write(self):
        scene = self.root/"source.json"
        scene.write_text(json.dumps(data_scene("bar")))
        args = ["match-color","--scene",str(scene),"--source",str(self.pdf),"--out"]
        first,second = self.root/"A.json", self.root/"B.json"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(args+[str(first)]),0)
            self.assertEqual(main(args+[str(second),"--summary"]),0)
            self.assertEqual(main(args+[str(first)]),2)
        self.assertEqual(first.read_bytes(),second.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
