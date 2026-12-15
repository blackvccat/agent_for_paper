"""Independent synthetic failures. No evidence or ratings from manuscript jobs."""
import sys,unittest,tempfile,json
from pathlib import Path
from types import SimpleNamespace as Args
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import narrative as n, flow
from harness.test_flow import base,edge
from harness.divergence import digest
from PIL import Image

class Reading(unittest.TestCase):
    def setUp(self):
        self.story=dict(question='Where does rainfall go?',thread='Observe a drop before and after filtering',
          alternative='Show the grid response first',selection='The incoming drop explains the changed surface',
          counterexample='A direct reading implies unfiltered rainfall',pivot='change',
          beats=dict(change=dict(steps=['first'],change='Water hits a filter',why='It separates out sediment',cues=['mesh']),
                     output=dict(steps=['next'],change='Produce a map',why='Locate retained water',cues=['label-map'])))
        self.s=dict(inputs=['rain'],outputs=['map'],nodes={k:'label-'+k for k in ['rain','filter','map']},
         links=[edge('first','rain','filter',[[33,30],[68,30]]),edge('next','filter','map',[[100,30],[138,30]])],
         bind={'water':'rain','image':'map'},dependencies={'run':['first','next']},narrative=self.story)
        self.m=dict(nodes=[dict(id='water',kind='data'),dict(id='image',kind='output')],
                    dependencies=[dict(id='run',source='water',target='image')])
        self.raw=flow.route(base().replace('<rect x="70"','<rect id="mesh" x="70"'),self.s)
        self.first=dict(reader='readerA',picture_sha256=n.fingerprint(self.raw),
               recall=dict(observations=[dict(claim='Rain is filtered',seen='An arrow lands on the mesh'),
               dict(claim='Water appears on a map',seen='The final map at right')],uncertainty='No scale for the water level'))
        self.assess=dict(first_sha256=digest(self.first),narrative_sha256=digest(self.story),decision='accept',
              grades={k:dict(result='clear',reason='Both endpoints are described',observations=[i])
                      for i,k in enumerate(self.story['beats'])})
    def check(self):
        return n.validate(self.story,self.s,self.m,self.raw)
    def grade(self):
        return n.assess(self.first,self.assess,self.story,self.raw,'readerA')
    def test_unfolded_mechanism(self):
        self.s["scopes"]=[dict(id="filtering",members=["rain","filter","map"],
            meaning="Observe suspended sediment through filtration",unfold=True)]
        with self.assertRaisesRegex(ValueError,"manuscript evidence"):self.check()
        self.m["source_anchors"]=[dict(id="start"),dict(id="end")]
        self.story["coverage"]=dict(start=dict(beat="change",cue="mesh",rule="Rain passes a filter",
            risk="The filter could look like a pump",depth="main",essential=True),
            end=dict(beat="output",cue="label-map",rule="Filtered water appears on a map",
            risk="Do not confuse the mapped value with input",depth="main",essential=True))
        with self.assertRaisesRegex(ValueError,"observable states"):self.check()
        self.raw=self.raw.replace('<rect x="140"','<rect id="grid" x="140"')
        self.story["beats"]["output"]["cues"].append("grid")
        self.assertIn("grid",self.check()["inside"]["filtering"]["marks"]["map"])
        self.story["coverage"]["end"].update(depth="outside",essential=False,boundary="Not shown here")
        with self.assertRaisesRegex(ValueError,"internal branch"):self.check()

    def test_grounded(self):
        self.assertEqual(self.check()['beats'],2)
        self.assertTrue(self.grade()['accepted'])
    def test_labels_only(self):
        self.story['beats']['change']['cues']=['label-filter']
        with self.assertRaisesRegex(ValueError,'objects themselves'):self.check()
    def test_hidden_cue(self):
        self.raw=self.raw.replace('id="mesh"','id="mesh" opacity="0"')
        with self.assertRaises(ValueError):self.check()
    def test_unrelated_cue(self):
        self.story['beats']['output']['cues']=['label-rain']
        with self.assertRaisesRegex(ValueError,'local change'):self.check()
    def test_empty_account(self):
        del self.story['beats']['output']
        with self.assertRaisesRegex(ValueError,'unaccounted'):self.check()
    def test_unread(self):
        self.assess['grades']['output'].update(result='absent',observations=[])
        self.assertFalse(self.grade()['accepted'])
    def test_no_posthoc_fix(self):
        self.first['recall']['observations'][0]['claim']='Another interpretation'
        with self.assertRaisesRegex(ValueError,'Lock'):self.grade()
    def test_redraw(self):
        self.raw=self.raw.replace('#DCDBCF','#0000BB')
        with self.assertRaisesRegex(ValueError,'picture'):self.grade()
    def test_unknown_reference(self):
        self.assess['grades']['output']['observations']=[-1]
        with self.assertRaisesRegex(ValueError,'real first-pass'):self.grade()
    def test_no_reader_swap(self):
        self.first['reader']='readerB'
        with self.assertRaisesRegex(ValueError,'reader'):self.grade()
    def test_veto(self):
        self.assess['decision']='revise'
        with self.assertRaisesRegex(ValueError,'vetoed'):
            n.gate_check(dict(flow=self.s),self.m,self.raw,dict(trace=dict(first=self.first,reconciliation=self.assess)),'readerA')
    def test_omit_wrong_reading(self):
        self.assess['grades']['output']['observations']=[0]
        self.assertFalse(self.grade()['accepted'])
    def test_cli_lifecycle(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            def run(*argv,code=0):
                proc=subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('cli.py')),
                                     'story-method',*map(str,argv)],text=True,capture_output=True)
                self.assertEqual(proc.returncode,code,proc.stdout+proc.stderr)
                return json.loads(proc.stdout)
            svg=d/'sample.svg';svg.write_text(self.raw)
            args=['--svg',svg,'--flow',d/'map.json','--mechanism',d/'graph.json']
            for name,v in [('graph',self.m),('map',self.s),('recall',self.first['recall']),('decision',self.assess)]:
                (d/(name+'.json')).write_text(json.dumps(v))
            run('isolate','--svg',svg,'--out-dir',d/'view')
            run('record','--reader','readerA','--image',d/'view/figure.png','--recall',d/'recall.json','--out-dir',d/'read')
            grade=['grade',*args,'--reader','readerA','--first',d/'read/first.json','--assessment',d/'decision.json']
            self.assertEqual(run(*grade)['status'],'read')
            self.assess['grades']['output']['result']='wrong'
            (d/'decision.json').write_text(json.dumps(self.assess))
            self.assertEqual(run(*grade,code=2)['status'],'revise')
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=Path(tmp);p=b/'titled.svg';p.write_text(self.raw)
            args=Args(action='isolate',svg=p,out_dir=b/'trial')
            raw=n.command(args)
            self.assertEqual([x.name for x in args.out_dir.iterdir()],['figure.png'])
            img=args.out_dir/'figure.png'
            with Image.open(img)as i:
                self.assertTrue(set(i.info)<={'dpi'})
            self.assertEqual(raw['picture_sha256'],self.first['picture_sha256'])
            q=b/'observations.json';q.write_text(json.dumps(self.first['recall']))
            args=Args(action='record',image=img,recall=q,out_dir=b/'sealed',reader='readerA')
            self.assertEqual(n.command(args)['first_sha256'],digest(self.first))
            with self.assertRaises(ValueError):n.command(args)
    def test_missing_narrative(self):
        del self.s['narrative']
        with self.assertRaisesRegex(ValueError,'visual argument'):n.gate_check(dict(flow=self.s),self.m,self.raw)
    def test_scope(self):
        self.m['source_anchors']=[dict(id='sample'),dict(id='scale')]
        self.m['dependencies'][0]['source_anchors']=['sample']
        with self.assertRaisesRegex(ValueError,'source anchor'):n.coverage(self.story,self.s,self.m)
        row=dict(beat='change',cue='mesh',rule='Rain enters the filter',risk='Direct unfiltered reading',essential=True,depth='main')
        self.story['coverage']=dict(sample=row,scale=dict(row,beat='output',cue='label-map',depth='expanded',
              rule='No quantitative prediction',essential=False,boundary='The method only illustrates flow'))
        self.assertEqual(n.coverage(self.story,self.s,self.m)['scale'],'expanded')
        self.story['coverage']['scale']['essential']=True
        with self.assertRaisesRegex(ValueError,'appendix'):n.coverage(self.story,self.s,self.m)
    def test_unrelated_scope(self):
        self.m['source_anchors']=[dict(id='sample')]
        self.m['dependencies'][0]['source_anchors']=['sample']
        self.s['dependencies']['run']=['next']
        self.story['coverage']={'sample':dict(beat='change',cue='mesh',rule='A real filter',risk='Wrong direction',essential=True,depth='main')}
        with self.assertRaisesRegex(ValueError,'unrelated'):n.coverage(self.story,self.s,self.m)
    def test_control(self):
        n.gate_check(dict(purpose='comparison'),self.m,base())

if __name__=='__main__':unittest.main()
