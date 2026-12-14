"""Small synthetic manuscripts, independent of any production run."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import fitz

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import scientific_typesetting as st
from harness.canvas_engine import render_scene
from harness.cli import main
from harness.workflow_helpers import measure_scene_typography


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


if __name__=='__main__':
    unittest.main()
