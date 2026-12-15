"""Production-independent checks of measured layout, colour and data readings."""
from pathlib import Path
import copy
import tempfile
import unittest

import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import composition as c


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
        from harness import studio, test_studio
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


if __name__ == "__main__":
    unittest.main()
