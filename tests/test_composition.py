"""Composition Legend Policy regression cases."""
import copy
import json
import sys
import tempfile
import unittest
from copy import deepcopy
from harness import composition as c
from harness.legend_policy import audit_legend, validate_legend_plan
from pathlib import Path

class Composition(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.csv = self.root/'contrast.csv'
        self.csv.write_text('key,start,end,lo,hi\na,4,5.20,4.5,6\nb,3,2,1,2.4\nc,2,2.0,2,2.4\n')
        self.svg = self.root/'view.svg'
        self.raw = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50" width="100" height="50">'
                    '<rect id="first" x="3" y="4" width="20" height="30" fill="#EE0000"/>'
                    '<circle id="last" cx="52" cy="23" r="8" fill="#007900"/>'
                    '<g id="empty"/></svg>')
        self.svg.write_text(self.raw)
        self.facets = {k:dict(mark=('first' if j%2 else 'last'),finding=k+' distinct observation')
                       for j,k in enumerate(c.FACETS)}

    def pdf(self, columns):
        import fitz
        p = self.root/'test.pdf'
        with fitz.open() as doc:
            page = doc.new_page(width=400,height=400)
            for col in range(columns):
                for y in range(50,240,14):
                    page.insert_text((24+col*184,y),'sample of repeated text '* (3 if columns==1 else 2),
                                     fontsize=8 if columns==2 else 10)
            doc.save(p)
        return p

    def test_measure_two_columns(self):
        path = self.pdf(2)
        plan = c.measure(path,1,130)
        self.assertEqual(len(plan['columns']),2)
        self.assertAlmostEqual(plan['width_pt']-c.measure(path,1,kind='detail')['width_pt'],184,places=2)
        self.assertEqual(plan['body_font'][0]['pt'],8)
        c.check_span(path,dict(page=1,roi=[24,50,plan['edges_pt'][1],180]))

    def test_measure_one_column(self):
        self.assertEqual(len(c.measure(self.pdf(1),1)['columns']),1)

    def test_no_guessed_dimensions(self):
        path = self.pdf(0)
        self.assertEqual(c.measure(path,1)['status'],'unresolved')
        for p,h in [(2,10),(1,-1),(1,float('inf'))]:
            with self.assertRaises(ValueError):c.measure(path,p,h)

    def test_require_real_span_exception(self):
        path = self.pdf(2)
        l = dict(page=1,roi=[24,10,193,90])
        with self.assertRaises(ValueError):c.check_span(path,l)
        l['span_exception'] = dict(reason='protected',constraint='Fixed ruled table',
                                   alternative='Reflow on next page',page=1,quote='Nonexistent citation')
        with self.assertRaises(ValueError):c.check_span(path,l)
        l['span_exception']['quote']='sample of repeated text'
        c.check_span(path,l)

    def test_compare_signs_and_null(self):
        out = c.quantitative(self.csv,'key','end','mm','start','lo','hi','2')
        self.assertEqual([out[x]for x in ('positive','negative','unchanged')],[1,1,1])
        self.assertEqual(out['examples'],['b','c'])
        self.assertEqual(out['extremes'][1]['delta'],'1.20')

    def test_avoid_false_inference(self):
        with self.assertRaises(ValueError):c.quantitative(self.csv,'key','end','mm',lower='lo',upper='hi')
        with self.assertRaises(ValueError):c.quantitative(self.csv,'key','end','mm',lower='hi',upper='lo',null='0')
        self.csv.write_text('k,v\na,1\na,2\n')
        with self.assertRaises(ValueError):c.quantitative(self.csv,'k','v','mm')

    def test_order_records_ties_without_false_moves(self):
        self.csv.write_text('id,x,y,z\na,7,6,6\nb,6,6,7\nc,5,9,10\n')
        out = c.order_profile(self.csv,'id',['x','y','z'],detail=True)
        self.assertEqual(out['axes'][1]['rank_intervals'],[(2,3),(2,3),(1,1)])
        self.assertEqual(out['axes'][1]['order'],[2,0,1])
        self.assertEqual(out['changes'][1]['moved_up'],0)
        self.assertEqual(out['changes'][1]['moved_down'],0)
        self.assertEqual(out['changes'][0]['examples'][0]['minimum_shift'],2)
        self.assertEqual(c.order_profile(self.csv,'id',['x','z'],True)['axes'][0]['leading_examples'],['c'])

    def test_order_rejects_missing_value_and_duplicate_axis(self):
        self.csv.write_text('id,x,y\na,3,NA\n')
        for fields in [['x','y'],['x','x'],['x','id']]:
            with self.assertRaises(ValueError):c.order_profile(self.csv,'id',fields)

    def test_grey_tie(self):
        ink = c.inks(self.svg)
        self.assertEqual(ink['explicit_inks'],2)
        self.assertLessEqual(ink['closest_pairs'][0][0],1)

    def test_complete_review(self):
        c.verify_facets(dict(facets=self.facets),self.raw,False)
        for k in c.FACETS:
            with self.assertRaises(ValueError):
                c.verify_facets(dict(facets={a:b for a,b in self.facets.items() if a!=k}),self.raw,False)

    def test_chart_must_explain_interval(self):
        f = self.facets
        f['chart']=dict(mark='first',finding='Lowest point estimate',reference='Zero means equal')
        with self.assertRaises(ValueError):c.verify_facets(dict(facets=f),self.raw,True)
        f['chart'].update(uncertainty='Uncertainty unreported',alternative='Grouped positions mask the change')
        c.verify_facets(dict(facets=f),self.raw,True)

    def test_invisible_and_copied(self):
        for mark in ['missing','empty']:
            self.facets['logic']['mark']=mark
            with self.assertRaises(ValueError):c.verify_facets(dict(facets=self.facets),self.raw,False)
        self.facets['logic']=self.facets['palette']
        with self.assertRaises(ValueError):c.verify_facets(dict(facets=self.facets),self.raw,False)

    def test_alternate_data_replay(self):
        from harness import studio
        from tests import test_studio
        fixture=test_studio.Studio()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        def build(spec):
            fixture.study.write_bytes(studio.encoded(spec))
            return studio.build(fixture.args)[0]['method.svg'].decode()
        spec=fixture.spec
        raw=build(spec)
        for mod in (dict(ink='#DF1122'), dict(op='trace')):
            other=copy.deepcopy(spec)
            other['data']['layers'][0].update(mod)
            svg=build(other)
            if 'ink' in mod:
                with self.assertRaises(ValueError):c.check_alternative(raw,spec,svg,other,fixture.file)
            else:
                c.check_alternative(raw,spec,svg,other,fixture.file)
                from types import SimpleNamespace
                art=fixture.b/'review.svg'
                art.write_text(raw)
                alt=fixture.b/'alternate.svg'
                alt.write_text(svg)
                locked=fixture.b/'primary.json'
                locked.write_bytes(studio.encoded(spec))
                protected=[dict(path=str(p),sha256=c.sha(p)) for p in (art,alt,locked,fixture.file,fixture.study)]
                gate=SimpleNamespace(composition=True,path=Path,key=str,plan=dict(scope=dict(protected_inputs=protected)))
                observations={k:dict(mark='plot-l',finding='Concrete observation of '+k)for k in c.FACETS}
                observations['chart']=dict(mark='plot-l',reference='Identical reference origin',finding='Check individual points',
                    uncertainty='No uncertainty available',alternative='Connecting the points implies a sequence')
                note=dict(facets=observations,decision='accept',view=studio.proofs(raw)[1],first_fixation='The first point',next_relation='Then an isolated mark',
                    strongest_alternative='The connecting line',reason_to_keep='No implied interpolation',negative_space='Narrow upper margin',print_risk='Coincident marks are hard to see',
                    evidence_mode='measured',data_file=str(fixture.file),study_file=str(locked),alternate_study=str(fixture.study),alternate_svg=str(alt))
                row=dict(studio=note,focus='plot-l')
                studio.check_review(gate,row,'visual',art)
                protected.pop()
                with self.assertRaises(ValueError):studio.check_review(gate,row,'visual',art)
                other['question']='Different question'
                with self.assertRaises(ValueError):c.check_alternative(raw,spec,svg,other,fixture.file)


# Legend policy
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
