"""Logic Layout Narrative regression cases."""
import base64
import hashlib
import json
import sys
import tempfile
import unittest
from harness import studio
from harness import flow as f
from harness.concept_batch import svg, label, group
from PIL import Image
from harness import logic_layout as audit, flow
from harness import narrative as n, flow
from harness.divergence import digest
from harness.review_contracts import sha
from pathlib import Path
from tests.test_review_contracts import png
from types import SimpleNamespace
from types import SimpleNamespace as Args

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


class Layout(unittest.TestCase):
    def setUp(self):
        case=Route()
        case.setUp()
        self.spec=case.s
        self.spec["scopes"]=[dict(id="middle",frame="boundary",members=["filter"],
                                  meaning="Processing within the filtration stage")]
        self.raw=case.raw.replace("</svg>",'<rect id="boundary" x="58" y="10" width="52" height="49" stroke="#AFAFAF" fill="none"/></svg>')

    def test_inline_detail(self):
        group=self.spec['scopes'][0]
        group.update(unfold=True,members=['rain','filter'])
        detail=audit.structure(self.spec)['scopes']['middle']['inside']
        self.assertEqual(detail,dict(entry=['rain'],exit=['filter'],edges=['first'],conditions=[]))
        group['members']=['filter']
        with self.assertRaisesRegex(ValueError,"internal path"):audit.structure(self.spec)
        group['unfold']='yes'
        with self.assertRaisesRegex(ValueError,"boolean"):audit.structure(self.spec)

    def test_real_frame(self):
        profile=flow.check(self.raw,self.spec)["layout"]
        self.assertEqual(profile["scopes"]["middle"]["enters"],["first"])
        self.assertEqual(profile["scopes"]["middle"]["leaves"],["next"])

    def test_zoom_binding(self):
        group=self.spec['scopes'][0]
        group["detail_of"]="rain"
        self.assertEqual(audit.structure(self.spec)["scopes"]["middle"]["detail_of"],"rain")
        group["detail_of"]="filter"
        with self.assertRaisesRegex(ValueError,"overview"):audit.structure(self.spec)

    def test_scene_parent(self):
        scene=dict(groups=[dict(id='box',objects=[dict(id='a',type='icon')])],
                   objects=[dict(id='b',type='box'),dict(id='c',type='box')],
                   connectors=[{'from':{'id':'a'},'to':{'id':k}} for k in ['b','c']])
        r=dict(grouping='A shared stage',route_space='The branches separate',reference_key='Rightward transfer',
               scopes=dict(box='Source inside stage'),junctions=dict(a='Two outgoing transfers'))
        with self.assertRaisesRegex(ValueError,'signal origins'):
            audit.scene_layout(dict(trace=dict(layout=r)),scene)
        r['outlets']={'a':dict(kind='shared',source='Both see the same icon',
            signals={'edge-1':'Observe state at B','edge-2':'Retain that state at C'})}
        audit.scene_layout(dict(trace=dict(layout=r)),scene)
        r['scopes']={}
        with self.assertRaisesRegex(ValueError,'scopes'):audit.scene_layout(dict(trace=dict(layout=r)),scene)

    def test_wrong_frame_membership(self):
        self.spec["scopes"][0]["members"]=["rain"]
        with self.assertRaisesRegex(ValueError,"outside frame"):flow.check(self.raw,self.spec)

    def test_wrong_route(self):
        from PIL import Image
        mask=lambda _:Image.new("L",(80,50),255)
        labels=dict(rain=(2,4,8,8),filter=(100,6,110,13),map=(130,1,159,10))
        self.spec["scopes"][0]["members"]=["rain"]
        with self.assertRaisesRegex(ValueError,"through frame"):
            audit.check_frames(self.spec,mask,labels,dict(next=[(12,22)]),1)

    def test_fork_and_crossing(self):
        spec=self.spec
        spec["links"].append(edge("bypass","rain","map",[(48,3),(48,61)]))
        info=audit.structure(spec)
        self.assertEqual(info["near_routes"],[["bypass","first"]])
        self.assertEqual(set(info["junctions"]),{"rain","map"})
        notes=dict(grouping="Near the filter",route_space="Outside the filter boundary",
           reference_key="The bypass has an independent signal",
           scopes=dict(middle="Filter is an isolated operation"),
           junctions=dict(rain="Direct and filtered branches",map="Both branches lead to the map"))
        row=dict(trace=dict(layout=notes))
        notes["near_routes"]=[dict(edges=["first","bypass"],reading="Crossing is not a join")]
        with self.assertRaisesRegex(ValueError,"local scope"):audit.check_read(row,spec)
        spec['scopes'][0].update(members=['rain','filter'],frame=None)
        with self.assertRaisesRegex(ValueError,"Unassigned"):audit.check_read(row,spec)
        spec["scopes"].append(dict(id="result",members=["filter","map"],meaning="Projection of filtered values"))
        notes["scopes"]["result"]="The final grid uses two signals"
        pairs=notes.pop('near_routes')
        with self.assertRaisesRegex(ValueError,"nearby"):audit.check_read(row,spec)
        notes["near_routes"]=pairs
        self.assertGreater(info["junctions"]["rain"]["span_pt"],20)
        with self.assertRaisesRegex(ValueError,"signal origins"):audit.check_read(row,spec)
        notes["outlets"]={"rain":dict(kind="shared",source="Both routes start at the same rainfall record",
            signals=dict(first="Filter the original reading"))}
        with self.assertRaisesRegex(ValueError,"outgoing edge"):audit.check_read(row,spec)
        signals=notes["outlets"]["rain"]["signals"]
        signals["bypass"]=signals["first"]
        with self.assertRaisesRegex(ValueError,"Individual observations"):audit.check_read(row,spec)
        signals["bypass"]="Map the raw observation directly"
        audit.check_read(row,spec)
        notes['junctions'].pop("map")
        with self.assertRaisesRegex(ValueError,"junctions"):audit.check_read(row,spec)


class Illustration(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p=Path(d.name)
        self.scene=self.p/'scene.json'
        self.objs=[]
        body=''
        for k,x,colour in [('symbol',4,(20,92,90)),('source',60,(122,60,31))]:
            png(self.p/(k+'.png'),colour,width=30,height=24)
            asset=self.p/(k+'.png')
            slot=dict(asset_kind='concept_icon',allow_generation=True,semantic_subject='Abstract memory symbol')
            if k=='source':
                slot=dict(asset_kind='experimental_image',allow_generation=False,semantic_subject='Input',
                          source_anchor='Supplied observation',source_sha256=sha(asset))
            self.objs.append(dict(type='image',id=k,path=asset.name,asset_slot=slot))
            encoded=base64.b64encode(asset.read_bytes()).decode()
            body+=f'<g id="{k}"><image x="{x}" y="5" width="30" height="24" href="data:image/png;base64,{encoded}"/></g>'
        self.svg='<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">'+body+'<path d="M10 40H92" stroke="#272727"/></svg>'
        self.save()

    def save(self,edges=()):
        self.scene.write_text(json.dumps(dict(objects=self.objs,connectors=edges)))

    def test_removed_only_concept(self):
        from PIL import Image
        import io
        files,info,_=audit.separate(self.svg,self.scene)
        self.assertEqual(info["optional"],['symbol'])
        im=Image.open(io.BytesIO(files['without-concepts.png']))
        full=Image.open(io.BytesIO(files['full.png']))
        self.assertEqual(im.getpixel((200,205)),(255,255,255))
        self.assertNotEqual(full.getpixel((200,205)),im.getpixel((200,205)))
        self.assertEqual(im.getpixel((850,201)),(122,60,31))
        self.assertNotIn(b'base64',files['geometry.svg'])

    def test_no_endpoint(self):
        self.save([{"from":{"id":"symbol"},"to":{"id":"source"}}])
        with self.assertRaisesRegex(ValueError,"endpoint"):audit.separate(self.svg,self.scene)

    def test_no_generated_evidence(self):
        self.objs[1]["asset_slot"]["allow_generation"]=True
        self.save()
        with self.assertRaisesRegex(ValueError,"allow_generation"):audit.separate(self.svg,self.scene)

    def test_identity_and_replay(self):
        from harness.svg_validator import validate_svg_bytes
        self.assertEqual(validate_svg_bytes(self.svg.encode())['status'],'fail')
        with self.assertRaisesRegex(ValueError,"Unregistered"):
            audit.separate(self.svg.replace('id="symbol"','id="alias"'),self.scene)
        png(self.p/'symbol.png',(255,0,0))
        with self.assertRaisesRegex(ValueError,"differs"):audit.separate(self.svg,self.scene)

    def test_need_independent_read(self):
        with self.assertRaisesRegex(ValueError,'full plate'):
            audit.read_scene(self.svg,self.scene,dict(studio={}))
        path=self.p/'figure.svg'
        path.write_text(self.svg)
        report=audit.command(SimpleNamespace(svg=path,scene=self.scene,out_dir=self.p/'proof'))
        self.assertFalse(report['approved'])


# Narrative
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
    def test_reader_can_discover_unplanned_action(self):
        self.assess["grades"]["outflow"]=dict(result="absent", observations=[],
                                              reason="Outflow has no visible route.")
        r=self.grade()
        self.assertEqual((r["clear"],r["total"],r["accepted"]),(2,3,False))
        del self.assess["grades"]["outflow"]
        self.assess["omissions"]=["The bypass may rejoin downstream"]
        self.assertFalse(self.grade()["accepted"])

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
                proc=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve().parents[1]/'harness/cli.py'),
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
