"""Synthetic geometry and failure cases. No production signatures."""
import sys,unittest,json,tempfile,hashlib
from pathlib import Path
from xml.etree import ElementTree as ET
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import studio as st,studio_data as sd,lettering
from harness.method_reading import sha

def axis(domain=(0,10),span=(25,145)):
    return dict(domain=list(domain),range=list(span),unit='length')
INK='#293763'
class Studio(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.b=Path(temp.name);self.file=self.b/'points.csv'
        self.file.write_text('x,y,l,h,c\n1,2,0,3,A\n2,2,1,4,A\n4,3,2,5,B\n5,NA,4,6,B\n10,6,8,10,B\n')
        self.digest,self.rows=sd.table(self.file)
        self.scales={'x':axis(),'y':axis((0,6),(74,22))}
        self.base=dict(id='plot-l',x='x',y='y',sx='x',sy='y',ink=INK,weight=2,missing='report')
        self.svg=self.b/'base.svg'
        self.svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="180" height="95" viewBox="0 0 180 95">'
           '<path id="base" d="M25 22V74H154" stroke="#111111" fill="none"/>'
           '<g id="plot-l"/><text id="label-display-name" x="14" y="14">Values</text>'
           '<text id="label-key-unit" x="130" y="90">mm</text></svg>')
        self.spec=dict(profile='stix',body_pt=10,width_pt=180,label_pt=9,focus='plot-l',
         question='Do the measurements coincide?',claim='The middle points differ',boundary='No causal finding follows',
         reader_path='Follow the points across the axis',visual_choice='Position makes differences measurable',
         counterfactual='Erase the individual points',alternative='Averages obscure spread',
         data=dict(kind='observations',sha256=self.digest,provenance='Synthetic local regression test',
         observation_unit='A single recorded point',layers=[dict(self.base,op='point')],scales=self.scales))
        self.study=self.b/'plan.json';self.study.write_bytes(st.encoded(self.spec))
        self.args=NS(studio='render',out_dir=self.b/'out',study=self.study,csv=self.file,source=None,svg=self.svg)
    def draw(self,op,kind='observations',**kw):
        return sd.marks(self.rows,dict({**self.base,'op':op},**kw),self.scales,kind)
    def test_duplicate_column(self):
        self.file.write_text('x,x\n1,2')
        with self.assertRaises(ValueError):sd.table(self.file)
    def test_missing(self):
        p=sd.profile(self.file,['c'],['y'])
        self.assertEqual(p['groups'][1]['columns']['y']['missing'],1)
        with self.assertRaises(ValueError):self.draw('point',missing='fail')
    def test_reject_raw_inference(self):
        for t in sd.EMPIRICAL:
            with self.assertRaises(ValueError):self.draw(t,'aggregates')
    def test_intervals(self):
        p,r=self.draw('interval','aggregates',low='l',high='h',interval_type='95% paired CI')
        self.assertEqual(len(p),8)
        with self.assertRaises(ValueError):self.draw('interval',low='h',high='l',interval_type='95% CI')
    def test_swarm_quantiles(self):
        self.rows[0]['x']='2'
        p,r=self.draw('swarm',lane=36,half_span=18)
        self.assertEqual(p[0].get('cx'),p[1].get('cx'))
        self.assertNotEqual(p[0].get('cy'),p[1].get('cy'))
        with self.assertRaises(ValueError):self.draw('swarm',lane=36,half_span=2)
        _,r=self.draw('quantiles',lane=42,median_ink=INK)
        self.assertEqual(r['quartiles'],[2,4,5])
    def test_histogram(self):
        _,r=self.draw('histogram',edges=[0,5,10])
        self.assertEqual(r['counts'],[3,2])
        for edges in [[1,2,5],[0,1,10],[0,0]]:
            with self.assertRaises(ValueError):self.draw('histogram',edges=edges)
    def test_ecdf(self):
        self.scales['y']=axis((0,1),(70,10))
        p,_=self.draw('ecdf')
        self.assertEqual(p[-1].get('y2'),'10')
        self.assertEqual(p[1].get('y2'),'58')
    def test_traces_do_not_interpolate(self):
        p,_=self.draw('trace')
        self.assertEqual(len(p),2)
        self.rows.reverse()
        with self.assertRaises(ValueError):self.draw('trace')
    def test_zero_and_domain(self):
        self.assertEqual(len(self.draw('bar')[0]),4)
        self.scales['x']=axis((1,10))
        with self.assertRaises(ValueError):self.draw('bar')
        with self.assertRaises(ValueError):sd.scale(axis())(-.01)
        with self.assertRaises(ValueError):sd.scale(dict(axis(),type='log'))
        self.assertAlmostEqual(sd.scale(dict(axis((1,100)),type='log'))(10),85)
    def test_matrix_pair_and_category(self):
        self.assertEqual(sd.scale(dict(axis(('A','B')),type='category'))('B'),115)
        self.assertEqual(len(self.draw('pair',x2='h',y2='y')[0]),4)
        p,_=self.draw('cell',value='l',height=4,breaks=[2],inks=[INK,'#772234'])
        self.assertEqual(p[2].get('fill'),'#772234')
    def test_native_and_replay(self):
        a=self.args;result=st.command(a)
        self.assertFalse(result['release'])
        a.studio='verify';st.command(a)
        typ=st.read(a.out_dir/'lettering.json')
        self.assertEqual(len(typ['roles']),2)
        self.assertIn('STIXTwoText-Bold',str(typ))
        with self.assertRaises(ValueError):
            (a.out_dir/'method.svg').write_text('stale');st.command(a)
    def test_no_source_swap(self):
        self.file.write_text(self.file.read_text()+'3,3,2,4,C\n')
        with self.assertRaises(ValueError):st.command(self.args)
    def test_layer_tamper(self):
        files,_=st.build(self.args)
        raw=files['method.svg'].decode()
        for changed in [raw.replace('cx="37"','cx="39"'),raw.replace('id="plot-l"','id="plot-l" opacity="0"')]:
            with self.assertRaises(ValueError):st.verify_data(changed,self.spec,self.file)
    def test_blind_veto_stale_and_unprotected(self):
        files,record=st.build(self.args)
        art=self.b/'actual.svg';art.write_bytes(files['method.svg'])
        gate=NS(path=Path,key=str,plan={'scope':{'protected_inputs':[]}})
        notes=dict(view=record['view'],decision='accept',first_fixation='The leftmost response mark',next_relation='Separation across scale',
            strongest_alternative='Only comparing medians',reason_to_keep='The overlap remains visible',negative_space='White gutter before the scale',
            print_risk='Thin edge on the upper mark',evidence_mode='measured',data_file=str(self.file),study_file=str(self.study))
        def check(**kw):st.check_review(gate,dict(studio=dict(notes,**kw),focus='plot-l'),'visual',art)
        with self.assertRaises(ValueError):check()
        gate.plan['scope']['protected_inputs']=[dict(path=str(p),sha256=sha(p))for p in (self.study,self.file)]
        check()
        for arg in [dict(decision='reject'),dict(view={}),dict(evidence_mode='concept'),dict(print_risk='')]:
            with self.assertRaises(ValueError):check(**arg)
    def test_paper_scope(self):
        import fitz
        src=self.b/'article.pdf'
        with fitz.open()as doc:
            p=doc.new_page();p.insert_text((30,50),'Each record represents one individual measured once.',fontname='tiro');doc.save(src)
        self.spec.update(paper_sha256=sha(src),passages=[dict(page=1,quote='Each record represents one individual')])
        self.args.source=src;self.study.write_bytes(st.encoded(self.spec))
        out,_=st.build(self.args)
        self.assertEqual(json.loads(out['lettering.json'])['source_sha256'],sha(src))
        self.spec['passages'][0]['quote']='An unrelated unsupported observation'
        with self.assertRaises(ValueError):st.source_style(src,self.spec)
    def test_hide_one_dot(self):
        self.svg.write_text(self.svg.read_text().replace('</svg>','<rect x="34" y="53" width="7" height="7" fill="#FFFFFF"/></svg>'))
        with self.assertRaisesRegex(ValueError,'hides data'):st.build(self.args)
    def test_frame(self):
        self.scales['x']['range']=[25,180]
        self.study.write_bytes(st.encoded(self.spec))
        with self.assertRaisesRegex(ValueError,'clipped'):st.build(self.args)
    def test_symbol(self):
        self.assertTrue(self.draw('point',symbol='diamond')[0][0].tag.endswith('polygon'))
        with self.assertRaises(ValueError):self.draw('swarm',lane=3,symbol='diamond',half_span=40)
    def test_cli_status_and_compare(self):
        self.svg.write_text(self.svg.read_text().replace('Values','Adélie'))
        st.command(self.args)
        a=self.args.out_dir
        b=self.b/'next';self.args.out_dir=b
        self.spec['data']['layers'][0].update(op='trace')
        self.study.write_bytes(st.encoded(self.spec))
        st.command(self.args)
        for ns in (NS(studio='profile',csv=self.file,group=[],field=[]),
                   NS(studio='compare',candidate=[a,b],out_dir=self.b/'board'),
                   NS(studio='view',svg=b/'method.svg',out_dir=self.b/'view')):
            self.assertEqual(st.command(ns)['status'],'pass')
        with self.assertRaises(ValueError):st.compare([a,a],self.b/'board2')
        d=self.b/'third';self.args.out_dir=d
        self.spec['question']='A different question'
        self.study.write_bytes(st.encoded(self.spec));st.command(self.args)
        with self.assertRaisesRegex(ValueError,'one question'):st.compare([a,d],self.b/'board3')
    def test_script_only_figure(self):
        import fitz
        src=self.b/'article.pdf'
        with fitz.open()as doc:
            p=doc.new_page();p.insert_text((30,50),'One branch becomes two pathways.');doc.save(src)
        self.spec.update(paper_sha256=sha(src),passages=[dict(page=1,quote='One branch becomes two pathways')],focus='branch')
        self.args.source=src;self.args.csv=None
        self.spec.pop('data')
        self.svg.write_text(self.svg.read_text().replace('<g id="plot-l"/>','<path id="branch" d="M26 55H85L128 30M85 55L128 74" stroke="#006671" fill="none"/>'))
        self.study.write_bytes(st.encoded(self.spec))
        self.assertEqual(st.command(self.args)['layers'],{})
        folder=self.args.out_dir
        lettering.replay(src,folder/'lettering.json',(folder/'method.svg').read_bytes())
if __name__=='__main__':unittest.main()
