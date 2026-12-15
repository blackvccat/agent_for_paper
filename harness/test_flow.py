"""Tiny counterexamples for reading a directed method at final width."""
import sys,unittest,tempfile,hashlib,json
from pathlib import Path
from types import SimpleNamespace as Args
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import flow as f,studio
from harness.concept_batch import svg,label,group
from harness.divergence import digest

def edge(k,p,q,pts,kind='flow',**kw):
    return {'id':k,'from':p,'to':q,'points':pts,'signal':'current sample','ink':'#244355','kind':kind,**kw}

def block(k,x):
    return group(k,f'<rect x="{x}" y="20" width="28" height="22" fill="#DCDBCF"/>',
                 label(k,x+3,34,k))

def base():
    return svg(174,72,block('rain',3),block('filter',70),block('map',140))

class Route(unittest.TestCase):
    def setUp(self):
        self.s=dict(inputs=['rain'],outputs=['map'],nodes={k:'label-'+k for k in ['rain','filter','map']},
         links=[edge('first','rain','filter',[[33,30],[68,30]]),edge('next','filter','map',[[100,30],[138,30]])],
         bind={'water':'rain','image':'map'},dependencies={'run':['first','next']})
        self.m=dict(nodes=[dict(id='water',kind='data'),dict(id='image',kind='output')],
                    dependencies=[dict(id='run',source='water',target='image')])
        self.raw=f.route(base(),self.s)
        self.r=dict(trace=dict(entry='Rain enters from the left',change='Filtering separates the water',
                    result='A mapped response',possible_misread='The output is not a measurement',
                    art_sha256=hashlib.sha256(self.raw.encode()).hexdigest(),
                    flow_sha256=digest(self.s),walks=[['first','next']]))
    def audit(self):
        f.audit({'flow':self.s},self.m,self.raw,self.r)
    def test_read(self):
        self.audit()
    def test_stale(self):
        self.r['trace']['art_sha256']='old'
        with self.assertRaisesRegex(ValueError,'Stale'):self.audit()
    def test_omitted(self):
        self.r['trace']['walks']=[]
        with self.assertRaisesRegex(ValueError,'Unread'):self.audit()
    def test_no_route(self):
        with self.assertRaises(ValueError):f.audit({},self.m,self.raw)
    def test_comparison(self):
        self.r['trace'].update(art_sha256=hashlib.sha256(base().encode()).hexdigest(),baseline='Common zero point',quantity='Rain per square metre')
        f.audit(dict(purpose='comparison'),self.m,base(),self.r)
        self.m['nodes'][0]['kind']='operation'
        with self.assertRaises(ValueError):f.audit(dict(purpose='comparison'),self.m,base(),self.r)
    def test_direction(self):
        self.s['links'][0]['points'].reverse()
        with self.assertRaisesRegex(ValueError,'Reversed'):f.check(self.raw,self.s)
    def test_no_head(self):
        with self.assertRaises(ValueError):f.check(self.raw.replace('fill="#244355"','fill="none"'),self.s)
    def test_floating(self):
        self.s['links'][0]['points'][-1]=[55,30]
        with self.assertRaisesRegex(ValueError,'Floating'):f.check(f.route(base(),self.s),self.s)
    def test_wrong_object(self):
        self.s['bind']['water']='filter'
        with self.assertRaisesRegex(ValueError,'destination'):f.check(self.raw,self.s,self.m)
    def test_missing_dependency(self):
        self.s['dependencies']={}
        with self.assertRaisesRegex(ValueError,'dependency'):f.check(self.raw,self.s,self.m)
    def test_collision(self):
        raw=base().replace('</svg>','<rect x="45" y="26" width="10" height="12" fill="#000000"/></svg>')
        with self.assertRaisesRegex(ValueError,'crosses ink'):f.check(f.route(raw,self.s),self.s)
    def test_overlaid(self):
        self.s['joins']={'filter':'all'}
        self.s['links'].append(dict(self.s['links'][0],id='other',points=[[33,30.4],[68,30.4]]))
        with self.assertRaises(ValueError):f.check(f.route(base(),self.s),self.s)
    def test_control(self):
        self.s['links'][0].update(kind='control',guard='label-k')
        raw=base().replace('</svg>',label('k',44,65,'K')+'</svg>')
        with self.assertRaisesRegex(ValueError,'away'):f.check(f.route(raw,self.s),self.s)
    def test_single_fork(self):
        self.s['links'][0].update(kind='choice',guard='label-cut')
        with self.assertRaisesRegex(ValueError,'conditional'):f.graph(self.s)
    def test_undirected_loop(self):
        self.s['nodes']['test']='label-test';self.s['joins']={'filter':'repeat'}
        self.s['links'] += [edge('a','filter','test',[[0,0],[5,5]]),
           edge('b','test','filter',[[5,5],[1,1]],'feedback',guard='label-stop')]
        f.graph(self.s)
        self.s['links'][-1]['kind']='flow'
        with self.assertRaisesRegex(ValueError,'cycle'):f.graph(self.s)
    def test_disconnected_loop(self):
        self.s['nodes'].update(one='label-one',two='label-two')
        self.s['links'] += [edge('a','one','two',[]),edge('b','two','one',[])]
        with self.assertRaisesRegex(ValueError,'unreachable'):f.graph(self.s)
    def test_mixed_types(self):
        self.s['links'][0].update(points=[[33,30],[43,13],[57,14],[68,30]],curve=True)
        f.check(f.route(base(),self.s),self.s,self.m)
    def test_numeric_subtitle(self):
        raw=svg(180,60,group('a','<text id="label-key" x="32" y="18" font-size="12" font-weight="bold" textLength="55">Synthesis</text>'),
              group('b','<text id="label-note" x="32" y="32" font-size="10" textLength="93">Q + 3 answers + votes</text>'))
        with self.assertRaisesRegex(ValueError,'small explanatory'):f.check_tiers(raw)
        f.check_tiers(raw.replace('Q + 3 answers + votes','16 calls'))
        f.check_tiers(raw.replace('y="32"','y="56"'))
    def test_faint_arrow(self):
        self.s['links'][0]['ink']='#F5F5F5'
        with self.assertRaisesRegex(ValueError,'Invisible'):f.check(f.route(base(),self.s),self.s)
    def test_feedback_gaps(self):
        line=edge('b','test','filter',[[2,5],[16,37],[90,70],[100,5]],'feedback',curve=True)
        self.assertGreater(f.draw_edge(line)[0].get('d').count('M'),3)
    def test_decline_missing_choice_read(self):
        self.s['links'][0].update(kind='control',guard='label-amount')
        raw=base().replace('</svg>',label('amount',44,23,'k')+'</svg>')
        self.raw=f.route(raw,self.s)
        self.r['trace'].update(flow_sha256=digest(self.s),art_sha256=hashlib.sha256(self.raw.encode()).hexdigest())
        with self.assertRaisesRegex(ValueError,'condition'):self.audit()
        self.r['trace']['decisions']={'first':'Amount determines selection'}
        self.audit()
    def test_first_read(self):
        from harness.press import Job
        with tempfile.TemporaryDirectory() as tmp:
            job=Job.__new__(Job)
            job.role='science';job.require=lambda *args:None
            job.base=job.folder=job.native=Path(tmp)
            (job.base/'proof').mkdir()
            (job.base/'proof/method.svg').write_text(self.raw)
            job.blind_file.write_text('{}')
            (job.native/'intent.json').write_text('{"purpose":"method"}')
            with self.assertRaisesRegex(ValueError,'before opening'):job.brief()
            record=('Rain enters', 'Filtered once', 'Map produced', 'Illustration only')
            job.read_trace(*record)
            self.assertEqual(json.loads(job.reading_file.read_text())['entry'],record[0])
            with self.assertRaises(FileExistsError):job.read_trace(*record)
    def test_studio(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            spec=dict(profile='stix',body_pt=10,width_pt=174,label_pt=9,focus='filter',
             question='What is changed?',claim='Only a qualitative sketch',boundary='No causal effect',
             reader_path='Follow the flow',visual_choice='Three named objects',counterfactual='Erase the filter',
             alternative='Two separate rows',purpose='method',flow=self.s)
            args=Args(svg=root/'base.svg',study=root/'study.json',source=None,csv=None,out_dir=root/'render',studio='render')
            import fitz
            args.source=root/'original.pdf'
            with fitz.open() as doc:
                doc.new_page().insert_text((50,60),'Rain is filtered before mapping.',fontsize=10,fontname='tiro')
                doc.save(args.source)
            spec.update(paper_sha256=hashlib.sha256(args.source.read_bytes()).hexdigest(),
                        passages=[dict(page=1,quote='Rain is filtered before mapping.')])
            args.svg.write_text(base());args.study.write_text(json.dumps(spec))
            studio.command(args)
            self.assertEqual(json.loads((args.out_dir/'trace.json').read_text())['routes'],2)
            del spec['flow'];args.study.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError,'path missing'):studio.build(args)
if __name__=='__main__':unittest.main()
