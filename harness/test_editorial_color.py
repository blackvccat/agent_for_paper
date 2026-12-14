"""Regression checks on synthetic evidence and complete frozen scenes."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import fitz
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import scientific_color as sc
from harness.editorial_color import swatch
from harness.workflow_quality import check_bindings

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
        out=sc.bind(self.layout,self.e)
        sel=out["color_profile"]["selection"]
        self.assertEqual(sel["reason"],"repeated_frames")
        self.assertEqual(len(sel["source_colors"]),1)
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


if __name__=="__main__":
    unittest.main(verbosity=2)
