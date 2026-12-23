"""Lettering Typesetting Label Policy regression cases."""
import contextlib
import fitz
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from harness import scientific_typesetting as st
from harness.canvas_engine import render_scene
from harness.cli import main
from harness.lettering import historical_label_replay, require_direct_labels, compile_labels, replay, run
from harness.lettering import run, replay, match, review_labels, compile_labels
from harness.mechanism_contracts import validate_scene_contract
from harness.method_design import audit_expression, check_scene_labels
from harness.method_reading import compile_study
from harness.workflow_helpers import measure_scene_typography
from pathlib import Path
from tests import test_lettering, test_mechanism_contracts, test_method_reading
from tests import test_method_reading as fixture
from unittest.mock import patch
from xml.etree import ElementTree as ET

def label(line="Input", x=40, extra=""):
    return f'<text id="label-a" x="{x}" y="30" text-anchor="middle" {extra}>{line}</text>'


def art(content):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="200pt" height="100pt" '
            'viewBox="0 0 200 100">'+content+'</svg>').encode()


class TestLettering(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        self.args=Namespace(source=p/"paper.pdf",svg=p/"draft.svg",width_pt=200.0,
                            out_dir=p/"result",minimum_pt=None,label_pt=None,family="label")
        with fitz.open() as doc:
            pg=doc.new_page()
            pg.insert_text((20,45),"The controls use the same reference.",fontname="tiro",fontsize=10)
            doc.save(self.args.source)
        self.style=match(self.args.source)
        self.args.svg.write_bytes(art(label()))

    def test_replay_and_outlines(self):
        res=run(self.args)
        out=self.args.out_dir
        self.assertEqual(res["font"],"TeX Gyre Heros")
        svg=(out/"method.svg").read_bytes()
        self.assertNotIn(b"<text",svg)
        self.assertIn(b"<path",svg)
        self.assertEqual(replay(self.args.source,out/"lettering.json",svg)["label_pt"],8.0)
        with self.assertRaisesRegex(ValueError,"fresh"):
            run(self.args)

    def test_final_width_changes_units(self):
        for width in (100,200,380):
            live,svg,report=compile_labels(art(label()),self.style,width,family="title")
            label_size=float(ET.fromstring(live)[0].get("font-size"))
            self.assertAlmostEqual(label_size*width/200,8.0)
            self.assertEqual(report["font"],"TeX Gyre Termes")
            with fitz.open(stream=svg,filetype="svg") as d:
                self.assertAlmostEqual(d[0].rect.width,width,places=2)

    def test_match_body_and_explicit_journal_size(self):
        from harness.lettering import scale_policy
        self.assertEqual(scale_policy(None,None,None),(8,8))
        self.assertEqual(scale_policy(11,None,None),(8.5,8.5))
        self.assertEqual(scale_policy(16,None,None),(9,9))
        self.assertEqual(scale_policy(10,7,8),(7,8))
        with self.assertRaisesRegex(ValueError,'minimum'):
            scale_policy(10,None,7.9)

    def test_below_final_size(self):
        with self.assertRaisesRegex(ValueError,"minimum"):
            compile_labels(art(label()),self.style,200,7.5,6)
        self.assertEqual(compile_labels(art(label()),self.style,200,5,6)[2]["label_pt"],6)

    def test_empty_manuscript_is_flagged(self):
        _,_,r=compile_labels(art(label()),dict(self.style,body_pt=None,fallback=True),200)
        self.assertTrue(r["fallback"])

    def test_clipping_and_overlap(self):
        for text,issue in [(label(x=1),"outside"),(label()+label(x=42).replace("label-a","label-b"),"Overlapping")]:
            with self.assertRaisesRegex(ValueError,issue):
                compile_labels(art(text),self.style,200)

    def test_unsafe_hidden_or_unmeasurable_content(self):
        for text in [label("x=y"),label("𐀀"),'<g transform="scale(.1)">'+label()+'</g>',
                     label(extra='opacity="0"'),label(extra='style="font-size:1"'),
                     label().replace('label-a','a'),label("")]:
            with self.subTest(text=text),self.assertRaises(ValueError):
                compile_labels(art(text),self.style,200)

    def test_prose_review_preserves_evidence(self):
        lines=dict(a="The left view sees all earlier samples.",b="需要特别说明的是这里使用了所有历史样本",
                   c="Feature map",d="feature map",e="10 ms")
        r=review_labels(lines)
        self.assertEqual(r["review_for_caption"],["a","b"])
        self.assertEqual(r["review_repeated_phrases"],["d"])
        self.assertEqual(len(lines),5)

    def test_no_substitution(self):
        run(self.args)
        out=self.args.out_dir
        path=out/"lettering.json"
        svg=(out/"method.svg").read_bytes()
        with self.assertRaisesRegex(ValueError,"does not match"):
            replay(self.args.source,path,svg+b" ")
        (out/"editable.svg").write_bytes(art(label("Output")))
        with self.assertRaisesRegex(ValueError,"does not match"):
            replay(self.args.source,path,svg)

    def test_no_deceptive_report(self):
        run(self.args)
        out=self.args.out_dir
        path=out/"lettering.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text()),label_pt=12)))
        with self.assertRaisesRegex(ValueError,"strictly smaller"):
            replay(self.args.source,path,(out/"method.svg").read_bytes())

    def test_colocated_report_discovery_and_replay(self):
        case=fixture.Reading()
        case.setUp()
        self.addCleanup(case.doCleanups)
        a=case.a
        a.svg.write_bytes(case.svg.replace(b"</svg>",label().encode()+b"</svg>"))
        self.args.source=a.source
        self.args.svg=a.svg
        run(self.args)
        a.svg=self.args.out_dir/"method.svg"
        compile_study(a)
        self.assertTrue((a.out_dir/"lettering.json").is_file())
        self.assertEqual(json.loads((a.out_dir/"report.json").read_text())["lettering"]["labels"],1)

    def test_compose_fails_unverified_label(self):
        case=fixture.Reading()
        case.setUp()
        self.addCleanup(case.doCleanups)
        args=case.a
        args.svg.write_bytes(case.svg.replace(b"</svg>",label().encode()+b"</svg>"))
        with self.assertRaisesRegex(ValueError,"letter-method"):
            compile_study(args)
        self.assertFalse(args.out_dir.exists())


# Typesetting
class Typography(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.env=patch.dict(os.environ,{'PAPER_FIGURE_MATH_CACHE':str(self.root/'cache')})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.pdf=self.root/'test.pdf'
        with fitz.open() as doc:
            page=doc.new_page()
            page.insert_text((15,45),'The quick brown fox',fontname='tiro')
            doc.save(self.pdf)
        self.s={'canvas_pt':[310,112],'objects':[
            {'id':'label','type':'text','text':'Physical model','weight':'bold','font_size':11,'bbox':[10,10,295,29]},
            {'id':'eq','type':'math','latex':r'$x=\sqrt{a^2+b^2}$','font_size':11,'bbox':[10,32,295,95]}]}
        self.scene=self.root/'test.json'

    def save(self):
        self.scene.write_text(json.dumps(self.s))
        return self.scene

    def test_all_font_files(self):
        from fontTools.ttLib import TTFont
        catalog=json.loads(st.INDEX.read_text())
        self.assertEqual(len(catalog),19)
        for key,meta in catalog.items():
            with TTFont(st.font_path(key)) as font:
                self.assertEqual(meta['math'],'MATH' in font)

    def test_real_ink_at_dashed_source(self):
        # Deliberately point upward, the opposite of PDF path normalization.
        self.s = dict(canvas_pt=[90,80],objects=[
            dict(id='target', type='box', bbox=[20,10,70,30],stroke_width=.6),
            dict(id='source', type='box', bbox=[20,43,70,67],stroke_width=.6)],
            connectors=[{'id':'link','from':{'id':'source','port':'top'},
                         'to':{'id':'target','port':'bottom'},'color':'#495A65',
                         'dash_array':'2.8,1.8','width_pt':.9,'head_pt':3.5}])
        bad=render_scene(self.save(),self.root/'gap',fast=True)
        self.assertIn('connector_dash_source_gap',{v['code'] for v in bad['violations']})
        self.s['connectors'][0]['dash_array']='3.2,1.8'
        fixed=render_scene(self.save(),self.root/'fixed',fast=True)
        self.assertEqual(fixed['status'],'pass',fixed['violations'])
        self.assertEqual(fixed['connector_metrics']['endpoint_contacts'][0]['source_ink_gap_pt_1440dpi'],0)

    def test_only_visible_text_and_all_nested_labels(self):
        manuscript = self.root / "ocr.pdf"
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((15,30), "Printed title", fontname="tiro", fontsize=10)
            page.insert_text((15,45), "Hidden text " * 8, fontname="helv", fontsize=7, render_mode=3)
            doc.save(manuscript)
        style = st.match(manuscript)
        self.assertEqual((style["profile"],style["body_pt"]), ("times",10))
        eq = dict(id="x",type="math",text="x")
        label = dict(id="caption",type="text",text="Label")
        scene = dict(groups=[dict(id="container",objects=[dict(type="box",id="box",objects=[label,eq])])])
        st.apply_style(scene,style)
        self.assertEqual(eq["latex"], "x")
        self.assertEqual(label["font_size"], 8.5)

    def test_distinct_manuscript_families(self):
        self.assertEqual(st.match(self.pdf)['profile'],'times')
        for key,expected in [('SourceSans3-Regular','sans'),('STIXTwoText-Regular','stix'),
                             ('LibertinusSerif-Regular','libertinus'),('lmroman10-regular','modern')]:
            dest=self.root/(key+'.pdf')
            with fitz.open() as doc:
                page=doc.new_page()
                page.insert_text((25,70),'Manuscript body',fontname='body',fontfile=str(st.font_path(key)))
                doc.save(dest)
            self.assertEqual(st.match(dest)['profile'],expected)

    def test_blank_and_override(self):
        blank=self.root/'blank.pdf'
        with fitz.open() as doc:
            doc.new_page()
            doc.save(blank)
        self.assertTrue(st.match(blank)['fallback'])
        self.assertEqual(st.match(blank,'stix')['math'],'STIXTwoMath-Regular')

    def test_reject_nonmath_and_unbounded_input(self):
        for raw in [r'\input{file}',r'\directlua{a}',r'\begin{document}',r'\end{document}',
                    r'\begin{cases}x\end{matrix}',r'\begin{aligned}x',r'\end{matrix}',None,
                    r'\csname foo\endcsname',r'a^^41',r'x$ab',r'\def\x{a}',r'x%y','a'*2049]:
            with self.subTest(raw=str(raw)[:30]),self.assertRaises(ValueError):
                st.formula({'id':'eq','latex':raw})

    def test_bound_faces_and_evidence(self):
        style=st.match(self.pdf,engine='mathtext')
        for change in [dict(title='SourceSans3'),dict(math='lmroman10-regular'),
                       dict(fallback=True),dict(source_sha256='stale'),dict(schema=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                st.Typesetter({**style,**change},[])
        with self.assertRaisesRegex(ValueError,'different source'):
            st.apply_style({'color_profile':{'evidence':{'source_sha256':'0'*64}}},style)
        scene=st.apply_style({'objects':[dict(type='text',id='heading',font_role='title')]},style)
        self.assertEqual(scene['objects'][0]['font_size'],10)
        with self.assertRaisesRegex(ValueError,'weight'):
            st.Typesetter(style,[]).lettering(dict(id='x',weight=300))

    def test_external_cache_checked_against_inputs_and_expression(self):
        # A synthetic engine plus a deterministic model of kpathsea resolution.
        exe=self.root/'lualatex'
        locator=self.root/'kpsewhich'
        for binary in (exe,locator):
            binary.write_bytes(b'test')
            binary.chmod(0o700)
        names=['lualatex.fmt','article.cls','amsmath.sty','unicode-math.sty',
               'unicode-math-luatex.sty','fontspec.sty','luaotfload.lua']
        inputs=[str(self.root/n) for n in names]
        for name in inputs:
            Path(name).write_bytes(b'original')
        resolved=subprocess.CompletedProcess([],0,stdout='\n'.join(inputs).encode())
        style=st.match(self.pdf)
        objects=[dict(id=i,type='math',latex=i[0]) for i in ['x','x-copy','y']]
        def compile_batch(_exe,_env,_files,expressions):
            return [dict(glyphs=[['M0 0L1 0L1 1Z',[size,0,0,-size,0,0],raw]],
                         rules=[],fonts=['test']) for raw,size in expressions],inputs
        def check(hits,status='verified'):
            records,info=st.compile_formulas(objects,style)
            self.assertEqual((info['unique'],info['hits'],info['misses'],info['cache_status']),
                             (2,hits,2-hits,status))
            self.assertEqual(records['x'],records['x-copy'])
            self.assertEqual(records['y']['glyphs'][0][-1],'y')
        with patch.object(st,'runtime',return_value=(str(exe),{})), \
                patch.object(st,'_compile',side_effect=compile_batch) as compile_mock, \
                patch.object(st.subprocess,'run',return_value=resolved) as probe:
            check(0)
            check(2)
            self.assertEqual(compile_mock.call_count,1)
            self.assertEqual(probe.call_count,2)
            a,b=(self.root/'cache').glob('*.json')
            a.write_bytes(b.read_bytes())
            check(1)
            a.write_text('{')
            check(1)
            payload=json.loads(a.read_bytes())
            del payload['hash']
            payload['result']['glyphs'][0][1]=[12]
            st._save_cache(a,payload)
            check(1)
            Path(inputs[2]).write_text('package changed')
            check(0)
            check(2)
            resolved.stdout=resolved.stdout.replace(b'amsmath.sty',b'other/amsmath.sty')
            check(0,'unverified_dependencies')
            probe.side_effect=subprocess.TimeoutExpired([],10)
            check(0,'unverified_dependencies')
            locator.unlink()
            check(0,'unverified_dependencies')
            self.assertEqual(len(list((self.root/'cache').iterdir())),2)

    def test_font_hash_missing_glyph_and_disabled_runtime(self):
        s=st.apply_style(self.s,st.match(self.pdf))
        with patch.object(st,'runtime',return_value=(None,{})),self.assertRaisesRegex(ValueError,'LuaLaTeX'):
            measure_scene_typography(self.save())
        s['typography']['engine']='mathtext'
        s['objects'][0]['text']='\U0010ffff'
        with self.assertRaisesRegex(ValueError,'glyph'):
            measure_scene_typography(self.save())
        s['typography']['manifest_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'catalog'):
            measure_scene_typography(self.save())

    def test_draft_and_legacy(self):
        for mode in ('legacy','mathtext'):
            if mode=='mathtext':
                st.apply_style(self.s,st.match(self.pdf,engine=mode))
            a=render_scene(self.save(),self.root/mode,fast=True)
            self.assertEqual(a['status'],'pass',a['violations'])
            self.assertEqual('typography' in a,mode!='legacy')

    def test_summary_keeps_diagnostics(self):
        st.apply_style(self.s,st.match(self.pdf,engine='mathtext'))
        self.s['objects'][0].update(wrap=False,text='too wide '*35)
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(main(['measure-text','--scene',str(self.save()),'--summary']),2)
        report=json.loads(buf.getvalue())
        self.assertNotIn('details',report)
        self.assertIn('text_overflow_predicted',{i['code'] for i in report['issues']})

    @unittest.skipUnless(st.runtime()[0],'LuaLaTeX unavailable')
    def test_real_math_and_cache(self):
        st.apply_style(self.s,st.match(self.pdf,'stix'))
        self.s['objects'][1].update(latex=r'$\displaystyle\frac{a}{b}+\sqrt{x^2}+\begin{pmatrix}1&2\\3&4\end{pmatrix}+\mathbf{v}+\textbf{A}$')
        pre=measure_scene_typography(self.save())
        self.assertEqual(pre['status'],'pass',pre['issues'])
        self.assertEqual(pre['typography']['formula_cache']['misses'],1)
        self.assertTrue(any('bold' in key.lower() for key in pre['typography']['formula_cache']['fonts']))
        r=render_scene(self.scene,self.root/'full',export_pptx=True)
        self.assertEqual(r['status'],'pass',r['violations'])
        if Path(st.runtime()[0]).is_relative_to(st.ENGINE):
            self.assertEqual(r['typography']['formula_cache']['hits'],1)
        self.assertEqual(r['pptx']['text_shapes'],1)
        self.assertGreater(r['pptx']['vector_shapes'],4)
        self.assertAlmostEqual(pre['details'][0]['min_glyph_pt'],r['min_math_pt'],places=1)
        self.s['objects'][1].update(font_size=8.6,latex=r'$x_{a_b}$')
        report=measure_scene_typography(self.save())
        self.assertIn('math_glyph_below_minimum',{i['code'] for i in report['issues']})


# Label policy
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
        case = self.fixture(test_mechanism_contracts.Design)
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
