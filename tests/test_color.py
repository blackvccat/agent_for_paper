"""Color Editorial Color regression cases."""
import contextlib
import copy
import fitz
import io
import json
import sys
import tempfile
import unittest
from harness import scientific_color as sc
from harness.canvas_engine import render_scene
from harness.cli import main
from harness.editorial_color import swatch
from harness.workflow_quality import check_bindings
from pathlib import Path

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

    def test_link_underlines_and_image_mask_on_rotated_pages(self):
        for rotation in (0, 90, 180, 270):
            with self.subTest(rotation=rotation):
                pdf = self.root / f"link-{rotation}.pdf"
                with fitz.open() as doc:
                    page = doc.new_page(width=320, height=200)
                    for y in (30, 60, 90):
                        page.insert_text((20, y), "reference", color=(0, 0, 1))
                        page.draw_line((20, y+1), (75, y+1), color=(0, 0, 1))
                        page.insert_link({"kind": fitz.LINK_URI, "uri": "https://example.org",
                                          "from": fitz.Rect(19, y-12, 76, y+3)})
                    logo = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 5, 5), False)
                    logo.clear_with(100)
                    page.insert_image(fitz.Rect(220, 50, 280, 110), pixmap=logo)
                    page.set_rotation(rotation)
                    doc.save(pdf)
                evidence = sc.inspect_pdf(pdf)
                self.assertEqual(evidence["excluded"], {"linked_text": 3, "linked_vector": 3})
                self.assertEqual(evidence["candidates"], [])
                self.assertEqual(sc.validate(sc.bind(data_scene("line"), evidence))["mode"], "mono")

    def test_large_rotated_page_excludes_link_colors(self):
        link_pdf = self.root / "links.pdf"
        manuscript(link_pdf, [], linked=True)
        for rotation in [90,180,270]:
            with fitz.open(link_pdf) as doc:
                page = doc[0]
                page.set_rotation(rotation)
                doc.xref_set_key(page.xref, "UserUnit", "2")
                file = self.root / f"links-{rotation}.pdf"
                doc.save(file)
            self.assertTrue(sc.inspect_pdf(file)["weak"])

    def test_no_disappearing_series_or_unrendered_plot_data(self):
        for kind in ("encoder_block", "tensor_stack", "group_bars", "basic"):
            scene = data_scene("line")
            scene["objects"][0]["plot_type"] = kind
            scene["color_intent"] = dict(roles={"panel":"preserve"})
            if kind == "basic":
                scene["objects"][0]["groups"] = [{"value": 1}]
            with self.assertRaisesRegex(ValueError, "ignore declared marks"):
                sc.bind(scene, self.evidence)
        for points in [[[1,1]], [[1,1],[1,1]]]:
            scene = data_scene("line")
            scene["objects"][0]["series"][1]["points"] = points
            with self.assertRaisesRegex(ValueError, "distinct points"):
                sc.bind(scene, self.evidence)

    def test_raster_votes_and_single_filled_object_are_weak(self):
        path = self.root / "raster.pdf"
        with fitz.open() as doc:
            page = doc.new_page(width=320, height=200)
            pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 4, 4), False)
            pix.set_rect(pix.irect, (0, 0, 255))
            page.insert_image(fitz.Rect(10, 10, 180, 180), pixmap=pix)
            page.draw_rect((220, 70, 280, 135), color=(1, 0, 0), fill=(1, 0, 0))
            doc.save(path)
        evidence = sc.inspect_pdf(path)
        self.assertTrue(evidence["weak"])
        self.assertEqual(max(c["direct_weight"] for c in evidence["candidates"]), 1)
        self.assertTrue(evidence["sources"]["raster_page"])
        self.assertEqual(sc.validate(sc.bind(data_scene("bar"), evidence))["mode"], "mono")
        forced = sc.bind(data_scene("bar"), evidence, mode="color")
        self.assertEqual(forced["color_profile"]["selection"]["reason"], "theme_fallback")

    def test_nested_containers_and_panel_background(self):
        scene = data_scene("line")
        group = dict(id="stage", bbox=[7, 7, 212, 102], objects=scene.pop("objects"))
        scene.update(groups=[group], color_intent=dict(roles={"stage": "focus_panel"}))
        result = sc.bind(scene, self.evidence)
        self.assertEqual(sc.validate(result)["type"], "line")
        self.assertNotIn("parent", group["objects"][0])
        self.assertEqual(result["groups"][0]["objects"][0]["parent"], "stage")
        path = self.root / "nested.json"
        path.write_text(json.dumps(result))
        report = render_scene(path, self.root / "nested", fast=True)
        self.assertEqual(report["status"], "pass", report["violations"])
        svg = (self.root / "nested/figure.svg").read_text().upper()
        for color in result["color_profile"]["series"].values():
            self.assertIn(color, svg)
        group.update(fill="#111", stroke="none")
        scene["color_intent"]["roles"]["stage"] = "preserve"
        with self.assertRaisesRegex(ValueError, "contrast"):
            sc.bind(scene, self.evidence)
        with self.assertRaisesRegex(ValueError, "contrast"):
            sc.bind(dict(objects=[dict(id="a", type="panel_label", fill="black")]), self.evidence)

    def test_cross_chart_identity_and_mixed_positional_marks(self):
        for mode in ("mono", "color"):
            intent = dict(series_order=["B", "A", "C"])
            line = sc.bind(dict(data_scene("line"), color_intent=intent), self.evidence, mode=mode)
            bar = sc.bind(dict(data_scene("bar"), color_intent=intent), self.evidence, mode=mode)
            self.assertEqual(line["color_profile"]["series"], bar["color_profile"]["series"])
            self.assertGreaterEqual(line["color_profile"]["grayscale"][0]["delta_lstar"], 10)
        scene = data_scene("line")
        plot = scene["objects"][0]
        plot["bars"] = data_scene("bar")["objects"][0]["bars"][:1]
        for mark in plot["bars"] + plot["series"]:
            mark.pop("series_id")
        result = sc.bind(scene, self.evidence)
        self.assertEqual(len(result["color_profile"]["series"]), 3)
        plot["series"][1]["series_id"] = "index-0"
        with self.assertRaisesRegex(ValueError, "overlaps"):
            sc.bind(scene, self.evidence)

    def test_actual_colors_after_overrides_and_grayscale_warning(self):
        scene = data_scene("line")
        first, second = scene["objects"][0]["series"]
        for item in [first, second]:
            item.pop("series_id")
            item["color_role"] = "preserve"
        first["color"], second["color"] = "#234", "#223344"
        with self.assertRaisesRegex(ValueError, "Indistinguishable mark colors"):
            sc.bind(scene, self.evidence)
        second["color"] = "#253A4A"
        result = sc.bind(scene, self.evidence)
        self.assertTrue(result["color_profile"]["grayscale"][0]["review"])
        self.assertIn("panel/series/1", sc.validate(result)["warnings"][-1])
        second.pop("color")
        with self.assertRaisesRegex(ValueError, "explicit color"):
            sc.bind(scene, self.evidence)
        first.clear()
        first.update(series_id="A", points=[[0, 0], [1, 1]])
        second["color"] = sc.bind(data_scene("line"), self.evidence)["color_profile"]["series"]["A"]
        with self.assertRaisesRegex(ValueError, "Indistinguishable mark colors"):
            sc.bind(scene, self.evidence)

    def test_grouped_band_uses_rendered_opacity(self):
        scene = data_scene("bar")
        plot = scene["objects"][0]
        plot.pop("bars")
        plot.update(plot_type="group_bars", threshold=1.0,
                    groups=[dict(value=1, series_id=s, label=s) for s in ["A", "B"]])
        result = sc.bind(scene, self.evidence)
        self.assertEqual(sc.validate(result)["checks"], 2)
        profile = result["color_profile"]
        for row, s, opacity in zip(profile["checks"], "AB", [.56, .16]):
            fg = sc.rgb(profile["series"][s])
            self.assertEqual(row["bg"], sc.hexcolor(1 - opacity + opacity * x for x in fg))
        plot["bars"] = data_scene("bar")["objects"][0]["bars"]
        with self.assertRaisesRegex(ValueError, "ignore declared marks"):
            sc.bind(scene, self.evidence)

    def test_retained_series_must_match_other_panels(self):
        scene = data_scene("line")
        other = dict(copy.deepcopy(scene["objects"][0]), id="other")
        scene["objects"].append(other)
        scene["color_intent"] = {"roles": {"other": "preserve"}}
        other["series"][0]["color"] = "#443322"
        other["series"][1]["color"] = "#112233"
        with self.assertRaisesRegex(ValueError, "conflicting paint for series A"):
            sc.bind(scene, self.evidence)

    def test_grayscale_includes_implicit_schematic_colors_and_resists_drift(self):
        scene = data_scene("line")
        scene["color_intent"] = {"type": "architecture"}
        scene["objects"][0]["plot_type"] = "dual_curve"
        for item in scene["objects"][0]["series"]:
            item.pop("series_id")
        bound = sc.bind(scene, self.evidence)
        profile = bound["color_profile"]
        self.assertEqual(len(profile["grayscale"]), 1)
        palette = sc.load_theme("acl_compact")["palette"]
        self.assertEqual(profile["grayscale"][0]["colors"],
                         sorted([palette["series_1"], palette["series_2"]], key=sc.luminance))
        profile["grayscale"].clear()
        profile.pop("binding_sha256")
        profile["binding_sha256"] = sc.digest(bound)
        with self.assertRaisesRegex(ValueError, "does not reproduce"):
            sc.validate(bound)

    def test_frozen_v37_binding_and_schema_rejection(self):
        # Independently captured before changing the binder, from manuscript() above.
        evidence = dict(source_sha256="2315a8aea8a48d47eb1414f402ea5db70b734a17479a66e49cd5e1be84c7cff2",
                        pages=1, sources={"vector": 2}, weak=False, candidates=[
                            dict(rgb="#266ECF", hue=214.44, weight=4, pages=[1]),
                            dict(rgb="#D66B1F", hue=24.92, weight=4, pages=[1])])
        frozen = sc._bind(data_scene("line"), evidence, schema=1)
        self.assertEqual(frozen["color_profile"]["binding_sha256"],
                         "b5a24971f1b998e597f1b93cc6a1d78bdfe70941d796a1067db0c29c1a0b5ae1")
        self.assertEqual(sc.validate(frozen)["min_ratio"], 5.8721)
        for invalid in (None, {"schema": True}, {"schema": 99}):
            with self.assertRaisesRegex(ValueError, "schema"):
                sc.validate(dict(frozen, color_profile=invalid))

    def test_topology_takes_precedence_without_recoloring_independent_signals(self):
        scene = data_scene("line")
        for mark in scene["objects"][0]["series"]:
            del mark["series_id"]
            mark["color"] = "#334455"
        scene["objects"] += [dict(id="module",type="group_panel"),dict(id="A",parent="module",type="box")]
        scene["connectors"] = [{"id":"edge","from":{"id":"panel"},"to":{"id":"A"}}]
        scene["color_intent"] = dict(roles={"module":"focus_panel","A":"focus"})
        out = sc.bind(scene,self.evidence)
        self.assertEqual(sc.validate(out)["type"],"architecture")
        old = sc._bind(scene, self.evidence, schema=2)
        self.assertEqual(old["connectors"][0]["color"], old["color_profile"]["colors"]["focus"])
        self.assertEqual(out["connectors"][0]["color"], out["color_profile"]["colors"]["ink"])
        sc.validate(old)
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
        previous = sc._bind(data_scene("bar"), sc.inspect_pdf(path), schema=2)
        self.assertEqual(previous["color_profile"]["selection"]["reason"], "derived_complement")
        self.assertEqual(result["color_profile"]["selection"]["reason"], "source_anchor")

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


# Editorial color
class ColorEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source=Path(tmp.name)/"evidence.pdf"
        with fitz.open() as doc:
            for i in range(2):
                p=doc.new_page(width=340,height=230)
                for j in range(4):
                    p.draw_rect((10+70*j,20,60+70*j,48),color=(.31,.16,.52) if not i else (.19,.36,.18))
                    for c,y in [("#1f77b4",80),("#ff7f0e",139)]:
                        p.draw_line((10,y+j*10),(290,y+j*10),color=sc.rgb(c),width=3)
            doc.save(self.source)
        self.e=sc.inspect_pdf(self.source)
        self.layout=dict(theme="acl_compact",objects=[dict(type="box",id="a"),dict(type="box",id="b")],
            connectors=[dict(id="link",**{"from":{"id":"a"},"to":{"id":"b"}})],
            color_intent=dict(roles={"b":"focus"}))

    def test_frames_beat_unrelated_plot_cycle(self):
        from harness.editorial_color import paper_ink, print_inks, plate_palette
        anchor=paper_ink(self.source)
        out=sc.bind(self.layout,self.e)
        sel=out["color_profile"]["selection"]
        self.assertEqual(sel["reason"],"repeated_frames")
        self.assertEqual(len(sel["source_colors"]),1)
        self.assertEqual(anchor['reference'],sel['source_colors'][0])
        self.assertTrue(anchor['pages'])
        for mode in ('pair','single','mono'):
            spec=dict(mode=mode,bind={'result':'focus'})
            profile=print_inks(anchor,spec)
            table=plate_palette(dict(print_profile=profile,press=spec,palette={'fixed':'#379Ab3'}))
            self.assertEqual(table['fixed'],'#379Ab3')
            self.assertEqual(table['result'],table['print.focus'])
            self.assertGreaterEqual(profile['gray_gap'],10)
            self.assertGreaterEqual(profile['text_min'],4.5)
            if mode=='mono':
                self.assertTrue(all(len(set(sc.rgb(v)))==1 for v in profile['inks'].values()))
        self.assertNotIn(sel["source_colors"][0],["#1F77B4","#FF7F0E"])
        check_bindings(out,self.source)
        self.assertEqual(sc.bind(out,self.e),out)

    def test_rectangle_restricts_pages_and_marks(self):
        rows=[]
        for page in (1,2):
            regions=[dict(page=page,rect_pt=[2,2,322,55])]
            e=sc.inspect_pdf(self.source,regions)
            self.assertEqual(len(e["samples"]),1)
            self.assertEqual(e["samples"][0]["page"],page)
            self.assertEqual(e["samples"][0]["frames"],4)
            self.layout["color_intent"]["regions"]=regions
            rows.append(sc.bind(self.layout,e)["color_profile"]["colors"]["focus"])
        self.assertNotEqual(*rows)
        with self.assertRaises(ValueError):
            sc.bind(self.layout,self.e)

    def test_declared_source_and_evidence(self):
        self.layout["color_intent"]["accent_ref"]=dict(rgb="#ff7f0e",page=2,basis="Confirmed legend")
        out=sc.bind(self.layout,self.e)
        self.assertEqual(out["color_profile"]["selection"]["source_colors"],["#FF7F0E"])
        check_bindings(out,self.source)
        bad=dict(self.e,pages=12)
        with self.assertRaisesRegex(ValueError,"evidence"):
            check_bindings(sc.bind(self.layout,bad),self.source)
        for rgb in ("#123456","bad"):
            self.layout["color_intent"]["accent_ref"]["rgb"]=rgb
            with self.assertRaises(ValueError):
                sc.bind(self.layout,self.e)

    def test_lines_alone_do_not_color_frames(self):
        regions=[dict(page=1,rect_pt=[1,60,330,210])]
        evidence=sc.inspect_pdf(self.source,regions)
        self.assertEqual(len(evidence["samples"]),2)
        evidence["regions"]=[]
        out=sc.bind(self.layout,evidence)
        self.assertEqual(sc.validate(out)["mode"],"mono")
        self.assertEqual(out["color_profile"]["selection"]["source_colors"],[])

    def test_bad_roi(self):
        for region in [dict(page=True,rect_pt=[0,0,5,5]),dict(page=2,rect_pt=[0,0,341,0]),
                       dict(page=1,rect_pt=[-1,2,4,8]),dict(page=1,rect_pt=[0,float("nan"),5,5])]:
            with self.assertRaises(ValueError):
                sc.inspect_pdf(self.source,[region])

    def test_srgb_bounds_and_luminance(self):
        for h in range(0,360,20):
            xs=[sc.luminance(swatch(h,.18,i/20)) for i in range(1,20)]
            self.assertTrue(all(a<b for a,b in zip(xs,xs[1:])))
        self.assertEqual(swatch(0,0,1),"#FFFFFF")

    def test_frozen_v38_reproduces(self):
        frozen=sc._bind(self.layout,self.e,schema=2)
        self.assertEqual(sc.validate(json.loads(json.dumps(frozen)))["mode"],"color")
        self.assertNotIn("signals",frozen["color_profile"])


class PaletteReviewTests(unittest.TestCase):
    def audit(self, colors, **kw):
        from harness.editorial_color import audit_palette
        scene = dict(objects=[dict(id=str(i),type="box",fill=c) for i,c in enumerate(colors)], **kw)
        before = json.dumps(scene)
        result = audit_palette(scene)
        self.assertEqual(before, json.dumps(scene))
        self.assertTrue(result["independent_review_required"])
        return result

    def test_blue_orange_and_exact_cycle(self):
        r = self.audit(["#1f77b4","#ff7f0e"])
        self.assertIn("default_cycle_on_structure",r["flags"])
        self.assertIn("cool_warm_structure",r["flags"])
        self.assertEqual(r["marks"]["#1F77B4"],["0.fill"])

    def test_pastel_blocks_and_electric_pair(self):
        self.assertIn("pastel_stage_blocks",self.audit(["#DBEAFE","#DCFCE7","#FEF3C7"])["flags"])
        self.assertIn("electric_blue_violet",self.audit(["#2563EB","#9333EA"])["flags"])
        self.assertEqual(self.audit(["#563D6C","#F4EFF9","#FFFFFF"])["flags"],[])

    def test_source_is_not_output(self):
        r=self.audit(["#333333"],color_profile={"selection":{"source_colors":["#9467BD"]}})
        self.assertEqual(r["flags"],[])
        self.assertIn("verify_default_source_role",r["observations"])

    def test_plot_semantics_excluded(self):
        for kind in ("line","sequential","diverging","categorical"):
            r=self.audit(["#1f77b4","#ff7f0e"],color_intent={"type":kind})
            self.assertEqual(r["scope"],"data_encoding")
            self.assertEqual(r["flags"],[])

    def test_routes_and_unknowns(self):
        r=self.audit(["unknown"],connectors=[dict(id="x",color="key")],palette={"key":"#1F77B4"})
        self.assertIn("majority_colored_routes",r["flags"])
        self.assertEqual(r["unresolved"],["0.fill"])


    def test_auto_nested_and_flat_match_without_mutating(self):
        from harness.editorial_color import audit_palette
        flat=self.audit(["#1F77B4","#FF7F0E"],color_intent={"type":"auto"})
        self.assertIn("default_cycle_on_structure",flat["flags"])
        group=dict(id="stage",stroke="#1F77B4",objects=[dict(type="box",id="b",fill="#FF7F0E")])
        for extra in ({},{"objects":[]}):
            scene=dict(groups=[group],**extra)
            before=json.dumps(scene)
            self.assertEqual(audit_palette(scene)["flags"],flat["flags"])
            self.assertEqual(before,json.dumps(scene))

    def test_untyped_domain_and_plot_data(self):
        from harness.editorial_color import audit_palette
        for hints,expected in [({"domain":[0,1]},"sequential"),({"domain":[-1,1],"center":0},"diverging")]:
            report=self.audit(["#1F77B4","#FF7F0E"],color_intent=hints)
            self.assertEqual(report["figure_type"],expected)
            self.assertEqual(report["flags"],[])
        data=dict(type="mini_plot",id="p",groups=[dict(color="#1F77B4"),dict(color="#FF7F0E")])
        self.assertEqual(audit_palette(dict(groups=[dict(id="g",objects=[data])]))["figure_type"],"bar")

    def test_mixed_plot_and_operator(self):
        from harness.editorial_color import audit_palette
        obj=[dict(id="x",type="operator",stroke="#FF7F0E"),
             dict(id="y",type="box",fill="#1F77B4",series_id="a")]
        self.assertEqual(audit_palette(dict(objects=obj))["flags"],[])
        del obj[1]["series_id"]
        self.assertIn("default_cycle_on_structure",audit_palette(dict(objects=obj))["flags"])
