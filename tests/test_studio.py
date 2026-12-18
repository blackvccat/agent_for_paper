"""Studio Figures regression cases."""
import json
import hashlib
import tempfile
import unittest
from harness import studio as st, studio_data as sd, lettering
from harness.figure_studio import Plate, divide, scale
from harness.figures import start, jury
from harness.method_reading import sha
from harness.narrative import source_read
from harness.plates import studies, paint, selected
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from xml.etree import ElementTree as ET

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


# Figures


def verdict():
    return dict(requirements=[dict(page='1',quote='rain falls on the old city',
        rule='rainfall is measured',result='clear',refs=[1])],omissions=[],art='print test',
        fix='none',decision='accept')


class DesignTests(unittest.TestCase):
    def test_open_set(self):
        report=verdict()
        def pass_review():
            return source_read([dict(seen=['rainfall'])],[report],{'1':'rain falls on the old city'})['accepted']
        self.assertTrue(pass_review())
        report['omissions'].append('material removed before returning water')
        self.assertFalse(pass_review())
        report['omissions'].clear()
        report['requirements'][0]['refs']=[]
        self.assertFalse(pass_review())
        report['requirements'][0]['refs']=[2]
        self.assertFalse(pass_review())
        report['requirements'][0].update(refs=[1],page='4')
        self.assertFalse(pass_review())

    def test_quantitative_geometry(self):
        self.assertEqual(divide(10,32,[1,2],2),[(10,10),(22,20)])
        self.assertEqual(scale((0,100),(60,20))(75),30)

    def test_object_routes_and_units(self):
        p=Plate(300,80)
        def motif(plate,w,h,ink):
            plate.dot(w/2,h/2,9,ink)
        a=p.motif('first',motif,0,0,20,20,ink='#111111')
        b=p.motif('next',motif,80,20,20,20,ink='#cc5511')
        self.assertEqual(a.port('E').at(),(20,10))
        self.assertEqual(b.port('W').at(),(80,30))
        p.connect(a.port('E'),b.port('W'))
        p.band(0,42,100,53,5,'#442211')
        with self.assertRaises(ValueError): a.port('N',2)
        with self.assertRaises(ValueError): p.band(1,2,3,4,-1,'#bbbbbb')
        with self.assertRaises(ValueError): p.connect(a.port('E'),a.port('E'))

    def test_measured_layers_and_instances(self):
        from harness.plates import Score
        family='texgyreheros'
        s=Score({'label':family,'title':family},{'ink':'#123456','red':'#ee5555'},200,80)
        s.draw([['strip','a',0,0,'y',.5,6,[['x',12,'ink'],['y',3,'red']]],
                ['strip','b',60,0,'y',.5,6,[['y',3,'red'],['x',12,'ink']]],
                ['stream','a_x','b_x','ink'],['stream','a_y','b_y','red'],
                ['use','cut',20,40], ['use','cut',90,40,'next',{'ink':'red'}],
                ['link','cut_mark.E','next_mark.W']],
               {'cut':dict(w=35,h=12,marks=[['box','mark',0,0,35,12,'ink']])})
        s.route()
        self.assertEqual(s.port('b_x.W').at(),(60,4.5))
        self.assertEqual(s.port('a_x.S.0.75').at(),(4.5,6.0))
        self.assertEqual(s.port('next_mark.W').at(),(90,46))
        self.assertRaises(ValueError,s.stream,'a_x','b_y','ink')
        s.stream('a_x','b_x',{'fill':'red','trim':['ink',.5]})
        self.assertRaises(ValueError,s.stream,'a_x','b_x',{'fill':'red','trim':['ink',3]})
        s.draw([['track','one',5,12,'disc',10,10,12,0,[['a','ink'],['b','red']]],
                ['track','two',5,28,'disc',10,10,12,0,[['b','red'],['c','ink']]],
                ['carry','one','two','S','N',.7,2]])
        s.route()
        self.assertEqual(s.transitions[-1],dict(stages=['one','two'],retained=['b'],
                                                 removed=['a'],introduced=['c']))
        for axis in ('x','y'):
            s.flow(axis,0,0,120 if axis=='x' else 0,65 if axis=='y' else 0,axis,.5,3,4,
                   [['new','keep',4,'ink'],['old','miss',3,'red'],['old','keep',2,'ink']])
            self.assertEqual(s.transitions[-1]['margins'],{'in':{'new':4,'old':5},'out':{'keep':6,'miss':3}})
            end=s.refs[axis+'_out_keep_2']
            self.assertEqual((end.y,end.h) if axis=='x' else (end.x,end.w),(2,1))
        s.glyphs={'eye':dict(w=6,h=6,marks=[['dot','-',3,3,2,'$ink']])}
        s.symbols={'v':dict(shape='eye',ink='red',label='Estimate')}
        s.finishes={'group':dict(cut=3,inlay=['red',2,4,.6],opening=[5,'#ffffff'])}
        s.draw([['scope','test',1,1,30,28,{'finish':'group'}],
                ['scale','axis',[-2,2],[60,20]],
                ['ruler','y','axis',22,30,[-2,0,2],{'ink':'red'}],
                ['interval','ci','y','axis',41,-1,2,6,
                 {'ink':'red','caps':True,'hatch':['ink',2,.5],'end':['eye','red']}],
                ['interval','zero','x','axis',35,1,1,5,{'ink':'red','caps':True}],
                ['key',94,30,'v']])
        self.assertEqual(s.port('test.N.0').at(),(1,4))
        self.assertEqual(s.port('test.N.0.5').at(),(16,1))
        self.assertEqual(s.measurements[0]['bounds'],[38,20,6,30])
        self.assertEqual(s.measurements[1]['bounds'],[30,32.5,0,5])
        self.assertEqual(s.port('ci_end.N').at(),(41,17))
        before=ET.tostring(s.p.layers[1])
        s.frame_crossings([(10,20),(10,40)])
        self.assertEqual(ET.tostring(s.p.layers[1]),before)
        self.assertEqual(s.details[-1][0],'crossing')
        self.assertRaises(ValueError,s.interval,'x','y','axis',41,0,2,5,{'hatch':['red',0,.5]})

    def test_reflow_and_ports(self):
        from harness.plates import arrange, layers, Score
        parts={'small':{'w':26,'h':9},'wide':{'w':55,'h':14},'caption':{'w':32,'h':20}}
        row=dict(axis='x',items=['small','wide'],align='end',gap=9)
        w,h,marks=arrange(dict(axis='y',items=[row,'caption'],pad=3,gap=10),parts)
        self.assertEqual((w,h),(96,50))
        self.assertEqual(marks,[['use','small',3,8],['use','wide',38,3],['use','caption',32,27]])
        self.assertEqual(layers(dict(actor='stone',w=33,h=15,under=[['t']],marks=[['line']])),
                         [['t'],['art','face','stone',0,0,33,15],['line']])
        # Enlarging the group carries its children, ports and heading together.
        w,h,rows=arrange(dict(axis='x',items=[dict(row,scope={'id':'panel','title':'Compare'})],
                              pad=4,scope={'id':'outer'}),parts)
        self.assertEqual((w,h),(26+9+55+8,14+13+8))
        desk=Score({'label':'texgyreheros','title':'texgyretermes'},{'ink':'#143647'},150,80)
        desk.draw(rows,parts)
        self.assertEqual(desk.hierarchy()['panel'],'outer')
        desk.draw([['scope','left',5,48,20,18,{}],['scope','wall',60,45,15,22,{}],
                   ['scope','right',100,48,20,18,{}],['link','left.E','right.W','ink',1,4,'auto']])
        desk.route()
        self.assertEqual(desk.paths[-1]['ends'],[[25,57],[100,57]])
        self.assertTrue(any(y>=69 or y<=43 for x,y in desk.paths[-1]['bends']))
        from harness.composition import fit_sources,print_choices
        result=print_choices(dict(type_height=670,columns=[dict(width_pt=210)]*2,width_pt=440),
                             [440,350],8.4,11)
        self.assertEqual(result['recommend'],'spread')
        with TemporaryDirectory() as tmp:
            src=Path(tmp)/'main.tex'
            tex='Start\n\\begin{figure}[t]\n\\blank\n\\caption{Text}\\label{fig:s}\n\\end{figure}\n'
            src.write_text(tex)
            fit_sources(src.parent,{'s':dict(file=src.name,slot=r'\blank',label='fig:s',
                                            before=dict(file=src.name,line='Start'))},
                        {'s':result},src.parent/'fit')
            trial=(src.parent/'fit/preferred/main.tex').read_text()
            self.assertTrue(trial.startswith(r'\begin{figure*}'))
            self.assertIn(r'\caption{Text}\label{fig:s}',trial)
            self.assertEqual(src.read_text(),tex)

    def test_concept_layer_and_replay(self):
        from harness.concept_art import direct, mount
        from PIL import Image
        import fitz
        with TemporaryDirectory() as d:
            root=Path(d)
            source=root/'paper.pdf'
            with fitz.open() as doc:
                pg=doc.new_page()
                for y in range(50,300,13):
                    pg.insert_text((60,y),'Material states can be combined with a separate illustration.')
                doc.save(source)
            desk=root/'desk'
            start(source,desk)
            with self.assertRaises(ValueError):
                direct(desk,dict(art={'a':'microscopy photograph'},medium='red chalk'))
            self.assertNotIn('prompt',direct(desk,{'art':{}}))
            intent=dict(art={'closed':'a closed sketchbook','open':'an open sketchbook'},
                        columns=2,medium='red chalk',focus='unpublished local detail')
            self.assertNotIn(intent['focus'],direct(desk,intent)['prompt'])
            swatch=Image.new('RGBA',(480,240),(230,20,40,221))
            swatch.paste((16,100,180,255),(240,0,480,240))
            image=root/'sample.png'
            swatch.save(image)
            # The same desk can explain one operation in ink and commission only
            # the visible surface of a second. Local evidence stays on the desk.
            mixed=root/'mixed'
            start(source,mixed)
            native=dict(figure='F',part='tile',node='left',offset=[3,3],
                        action='private reading',source=[1,'Material states can be combined'],
                        drawing=dict(w=28,h=24,marks=[['dot','token',12,12,3,'ink']]))
            plan=dict(objects={'shape':native},palette={'ink':'#193855'},
                      press={'main':'#193855','frames':{'F':{'left':'focus','right':'aside'}}})
            self.assertNotIn('prompt',direct(mixed,plan))
            self.assertTrue((mixed/'objects/shape.ink.png').exists())
            plan.update(medium='Flat ink',inks=['ink','print.focus'],columns=2)
            plan['objects']['sample']=dict(native,node='right',subject='an unmarked cloth',
                                           surface=dict(view='folded edge',window=[0,0,28,24]))
            commission=direct(mixed,plan)
            self.assertEqual(commission['subjects'],['sample'])
            self.assertIn('#193855',commission['prompt'])
            self.assertNotIn(native['action'],commission['prompt'])
            self.assertNotIn(native['source'][1],commission['prompt'])
            from harness.figures import command
            detail_spec=root/'one-piece.json'
            detail_spec.write_text(json.dumps(dict(art={'piece':'an unmarked cloth'},
                medium='Flat ink',bindings={'piece':dict(node='tile_right',action='fold')})))
            piece=command(NS(action='direct',desk=mixed,part='edge',spec=detail_spec))
            self.assertIn('#193855',piece['prompt'])
            self.assertNotIn(native['source'][1],piece['prompt'])
            mount(mixed,image,{})
            pair=dict(w=100,h=40,marks=[['scope','left',2,2,36,34,{}],
                                        ['scope','right',55,2,36,34,{}]])
            trial=studies(mixed,dict(figures={'F':{'tile':pair}},layout={'F':dict(items=['tile'])}))
            made=paint(mixed,dict(study=trial['study']))
            self.assertEqual(made['figures']['F']['art'],['sample'])
            notes=json.loads(Path(trial['editorial']).read_text())['F']
            self.assertEqual(notes['artist']['objects_in_use'][0]['in_frame'],'tile_right')
            report=notes['artist']
            self.assertIn(report['press']['inks']['focus'],commission['prompt'])
            self.assertIn(report['press']['inks']['focus'],piece['prompt'])
            self.assertEqual(report['press']['anchor']['reason'],'theme_fallback')
            self.assertEqual(report['scopes']['tile_left']['fill'],report['press']['inks']['paper'])
            self.assertEqual(report['scopes']['tile_left']['ink'],report['press']['inks']['focus'])
            self.assertEqual(report['scopes']['tile_right']['dash'],'3 2')
            self.assertEqual(notes['researcher']['sources'][0]['at'],'tile_left_shape')
            self.assertTrue(selected(mixed,made['edition'],source)[0].exists())
            patch=root/'replace.json'
            patch.write_text(json.dumps(dict(objects={'sample':dict(native,node='right')},
                                          press={'mode':'single','frames':{'F':{'*':'plain'}}})))
            revised=studies(mixed,patch,made['edition'])
            proof=json.loads(Path(revised['editorial']).read_text())['F']['artist']
            self.assertEqual(proof['scopes']['tile_left']['fill'],'#FFFFFF')
            self.assertEqual(proof['press']['mode'],'single')
            revised_art=paint(mixed,dict(study=revised['study']))
            self.assertFalse(revised_art['figures']['F'].get('art'))
            self.assertTrue(selected(mixed,made['edition'],source)[0].exists())
            self.assertRaises(ValueError,direct,mixed,dict(plan,objects={
                'orphan':dict(native,source=[1,'unsubstantiated claim'])}))
            # A press-sized repeat is commissioned once. A tiny version, an exact
            # mark and an unused design must not generate extra requests.
            mini=root/'mini'
            start(source,mini)
            face=dict(subject='an unprinted folded leaf',view='edge in profile',feature=.07)
            def unit(n,role='carrier'):
                return dict(w=n,h=n,role=role,under=[['box','-',0,0,n,n,'print.paper','ink']],
                            marks=[],surface=face)
            forms=dict(large=unit(14),tiny=unit(6),exact=unit(14,'measurement'),spare=unit(14))
            tile=dict(native,drawing=dict(w=31,h=23,marks=[
                ['row','a',0,0,'large',14,14,16,0,['ink','ink']],['mark','d',2,16,'tiny',6,6,'ink']]))
            second=dict(native,node='right',drawing=dict(w=22,h=22,marks=[['mark','q',0,0,'exact',14,14,'ink']]))
            brief=dict(objects=dict(tile=tile,other=second),glyphs=forms)
            options=direct(mini,brief)['miniatures']
            self.assertEqual([k for k,v in options.items() if 'prompt' in v],['large'])
            self.assertNotIn(native['action'],options['large']['prompt'])
            spec=dict(figures={'F':{'tile':json.loads(json.dumps(pair))}},layout={'F':dict(items=['tile'])})
            for m in spec['figures']['F']['tile']['marks']:m[-1]={}
            def proof():
                return paint(mini,dict(study=studies(mini,json.loads(json.dumps(spec)))['study']))
            unmounted=proof()
            self.assertNotIn('art',unmounted['figures']['F'])
            part=options['large']['part']
            mount(mini/'details'/part,image,{'large':[0,0,.5,1]})
            self.assertNotIn('prompt',direct(mini,brief)['miniatures']['large'])
            stamped=proof()
            self.assertEqual(stamped['figures']['F']['art'],['large','large'])
            self.assertTrue(selected(mini,stamped['edition'],source))
            edit=root/'change-glyph.json'
            edit.write_text(json.dumps({'glyphs':{'large':unit(14,'measurement')}}))
            replacement=studies(mini,edit,stamped['edition'])
            self.assertNotIn('art',paint(mini,dict(study=replacement['study']))['figures']['F'])
            self.assertTrue(selected(mini,unmounted['edition'],source))
            self.assertTrue(selected(mini,stamped['edition'],source))
            from harness.concept_art import fit_miniature
            crop=dict(options['large'],letter_space=[3,3,11,11])
            self.assertEqual(fit_miniature(crop,dict(path=image,size=[480,240]))['reason'],
                             'trimmed detail below print stroke')
            self.assertEqual(fit_miniature(crop,dict(path=image,size=[240,240]))['reason'],
                             'ink inside lettering reserve')
            # No direct objects and no author-supplied list of marks. Discover
            # a shared form across reordered series and its key before paint.
            whole=root/'whole'
            start(source,whole)
            marks=[['track',name,5,y,'leaf',14,14,21,0,[[i,'ink'] for i in ids]]
                   for name,y,ids in [('first',6,'ab'),('other',32,'ca')]]
            marks.append(['accent',['first','other'],'match'])
            plain=dict(w=14,h=14,marks=[['box','-',0,0,14,14,'ink']])
            badge=dict(w=4,h=4,marks=[['dot','-',2,2,1.5,'ink']])
            signals=dict(kind=dict(shape='leaf',label='Unit',ink='ink'),match=dict(shape='badge',ink='ink'))
            initial=studies(whole,dict(glyphs=dict(leaf=plain,badge=badge),logic={'F':dict(signals=signals)},
                layout={'F':dict(items=['body'],over=[['key',60,22,'kind']])},
                figures={'F':dict(body=dict(w=120,h=52,marks=marks))}))
            index=json.loads(Path(initial['overview']['index']).read_text())
            self.assertEqual(index['families']['leaf']['uses'],5)
            self.assertTrue(index['families']['leaf']['in_key'])
            self.assertEqual([a['at'][0] for a in index['instances']['badge']],[10,31])
            self.assertFalse(index['commissions'])
            revised=studies(whole,dict(glyphs=dict(leaf=unit(14))),draft=initial['study'])
            self.assertEqual(revised['overview']['optional'],['leaf'])
            info=json.loads(Path(revised['overview']['index']).read_text())
            mount(whole/'details'/info['commissions']['leaf']['part'],image,{'leaf':[0,0,.5,1]})
            applied=studies(whole,{},draft=revised['study'])
            self.assertEqual(json.loads(Path(applied['overview']['index']).read_text())['families']['leaf']['route'],'mounted')
            self.assertFalse((whole/'editions').exists() and list((whole/'editions').iterdir()))
            # Ordinary entry: a focal operation plus two icons, one shared.
            # Use the existing two-colour asset to detect swapped or stale cells.
            art=root/'artwork'
            start(source,art)
            def carrier(subject):
                return dict(w=16,h=16,under=[['box','-',0,0,16,16,'ink']],marks=[],illustrate=subject)
            public=dict(zeta=carrier('an unmarked linen pouch'),alpha=carrier('a folded blank leaf'),
                        scale=dict(carrier('a private observation'),role='measurement'))
            piece=dict(native,illustrate='an open cloth pouch',drawing=dict(w=30,h=27,
                under=[['box','-',0,1,28,24,'ink']],marks=[['dot','fixed',10,10,2,'ink']]))
            direct(art,dict(objects=dict(bundle=piece),glyphs=public))
            def plan():
                return studies(art,dict(layout={'F':dict(items=['tile'])},
                    figures={'F':dict(tile=dict(w=136,h=40,marks=[
                    ['scope','left',1,1,36,36,{}],['row','one',42,9,'zeta',16,16,21,0,['ink','ink']],
                    ['mark','two',84,9,'alpha',16,16,'ink'],['mark','three',105,9,'scale',16,16,'ink']]))}))
            sketch=plan()
            requests=sketch['overview']['image_requests']
            self.assertEqual(requests,plan()['overview']['image_requests'])
            self.assertEqual(len(requests),2)
            self.assertNotIn('private',json.dumps(requests))
            body,sheet=requests
            self.assertTrue(sheet['part'].startswith('sheet'))
            mount(art/'details'/body['part'],image,{})
            group=art/'details'/sheet['part']
            self.assertRaises(ValueError,mount,group,image,{'alpha':[1,0,0,1]})
            mount(group,image,{})
            result=studies(art,{},draft=sketch['study'])
            self.assertFalse(result['overview']['image_requests'])
            self.assertTrue(Path(result['overview']['comparison']).exists())
            notes=json.loads(Path(result['editorial']).read_text())['F']['artist']['miniatures']
            self.assertEqual(notes['zeta']['mounted'],2)
            self.assertEqual(notes['alpha']['mounted'],1)
            for k,x in [('zeta',0),('alpha',240)]:
                index=art/'details'/notes[k]['part']/'art/index.json'
                self.assertEqual(json.loads(index.read_text())['assets'][k]['window'][0],x)
            withdrawn=studies(art,dict(illustrate=dict(bundle=None),details=dict(zeta=None)),draft=result['study'])
            chosen=paint(art,dict(study=withdrawn['study']))
            self.assertEqual(chosen['figures']['F']['art'],['alpha'])
            self.assertTrue(selected(art,chosen['edition'],source))
            mount(desk,image,{})
            source_file=root/'source.json'
            glyph=dict(w=82,h=34,marks=[['art','book','closed',0,1,30,30],
                       ['box','point',57,10,12,12,'ink'],['link','book.E','point.W']])
            source_file.write_text(json.dumps(dict(palette={'ink':'#283445'},
                figures=dict(stage=dict(start=glyph,end=dict(glyph,w=84))))))
            key=studies(desk,source_file)['study']
            scene=dict(w=220,h=65,marks=[['use','start',10,11],
                 ['use','start',116,11,'next',{'closed':'open'}],['t',23,55,'Material']])
            source_file.write_text(json.dumps(dict(study=key,figures=dict(stage=scene))))
            r=paint(desk,source_file)
            self.assertEqual(r['figures']['stage']['art'],['closed','open'])
            path=selected(desk,r['edition'],source)[0]
            with fitz.open(path.with_suffix('.pdf')) as doc:
                self.assertTrue(doc[0].get_images())
            with Image.open(path) as im:
                self.assertGreater(im.getpixel((70,70))[0],im.getpixel((70,70))[2])
                self.assertLess(im.getpixel((380,70))[0],im.getpixel((380,70))[2])
            with Image.open(path.with_suffix('.vector.png')) as im:
                self.assertEqual(im.getpixel((50,50)),(255,255,255))
            basic=dict(w=66,h=40,actor='closed',marks=[['t',6,38,'Cell']])
            ex=dict(palette={'ink':'#283445'},figures={'stage':dict(a=basic,b=dict(basic,actor='open'))},
                    layout={'stage':dict(axis='x',items=['a','b'],gap=12,pad=3,
                           over=[['link','a_face.E','b_face.W']])})
            source_file.write_text(json.dumps(ex))
            chosen=studies(desk,source_file)
            self.assertEqual(chosen['print_pt']['stage'],[150,46])
            source_file.write_text(json.dumps({'study':chosen['study']}))
            receipt=paint(desk,source_file)
            self.assertEqual(receipt['figures']['stage']['art'],['closed','open'])
            self.assertTrue(selected(desk,receipt['edition'],source)[0].is_file())
            # Revise the same illustration with scientific links and real type metrics.
            text={'forms':['Material 2 at an unusually long distance','One','Cell 2'],'width':33}
            change=dict(figures={'stage':{'a':{'marks':[['t',4,39,text,9]]}}},
                        layout={'stage':dict(over=[])},
                        logic={'stage':dict(inputs=['a_face'],outputs=['b_face'],
                         facts={'operation':{'from':'a_face.E','to':'b_face.W',
                             'via':{'x':.4},'source':[1,'Material states can be combined'],
                             'meaning':'A change of state'}})})
            source_file.write_text(json.dumps(change))
            version=studies(desk,source_file,receipt['edition'])
            roles=json.loads(Path(version['editorial']).read_text())['stage']
            self.assertFalse(roles['reviewer']['unreachable'])
            self.assertEqual(roles['copyeditor']['edits'][0]['printed'],'Cell 2')
            self.assertEqual(len(roles['artist']['art']),2)
            source_file.write_text(json.dumps({'study':version['study']}))
            final=paint(desk,source_file)
            self.assertTrue(selected(desk,final['edition'],source)[0].is_file())
            from harness.plates import editable
            edit={'from':final['edition'],'figures':{'stage':{'b':{'wording':{'Cell':'Result'}}}},
                  'logic':{'stage':{'facts':{'note':{'at':'b_face'}}}}}
            res=editable(desk,edit,study=True)
            self.assertEqual(res['figures']['stage']['b']['marks'][0][3],'Result')
            self.assertEqual(set(res['logic']['stage']['facts']),{'operation','note'})
            change['logic']['stage']['facts']['operation']['source'][1]='No such assertion'
            source_file.write_text(json.dumps(change))
            with self.assertRaisesRegex(ValueError,'missing excerpt'):
                studies(desk,source_file,receipt['edition'])
            # Editing the original after assembly must not silently change the proof.
            (desk/'art'/'open.png').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Material changed'):
                selected(desk,r['edition'],source)

    def test_print_collision(self):
        with TemporaryDirectory() as d:
            p=Plate(120,60)
            p.text(12,20,"Rain")
            p.text(13,20,"Mist")
            p.text(13,40,"Flow")
            self.assertEqual(p.export(Path(d)/"print")["collisions"], ["Mist / Rain"])

    def test_ordinary(self):
        import fitz
        from PIL import Image
        with TemporaryDirectory() as d:
            root=Path(d)
            source=root/'src.pdf'
            with fitz.open() as doc:
                p=doc.new_page()
                for y in range(60,420,14):
                    p.insert_text((60,y),'rain falls on the old city, then passes through the beds of reeds.')
                doc.save(source)
            desk=root/'desk'
            start(source,desk)
            tiny={'w':100,'h':44,'marks':[['mark','rain',2,4,'grain',22,25,'a'],
                       ['mark','rain2',67,4,'disc',22,22,'a'],['link','rain.E','rain2.W']]}
            other={'w':125,'h':45,'marks':[['row','b',3,3,'leaf',20,24,26,0,['a','ink']]]}
            source_file=root/'objects.json'
            source_file.write_text(json.dumps(dict(palette=dict(ink='#332211',a='#46834a'),
                figures={'water':dict(x=tiny,y=other)})))
            token=studies(desk,source_file)['study']
            spec=root/'paint.json'
            plan=dict(study=token,figures={'water':dict(w=220,h=80,marks=[
                ['use','x',8,8],['t',40,70,'Rain'],['scale','v',[0,2],[0,86]],
                ['box','q',110,20,'@v:1',20,'a']])})
            spec.write_text(json.dumps(plan))
            receipt=paint(desk,spec)
            self.assertEqual(paint(desk,spec),receipt)
            detail=Path(receipt['folder'])/'water.details.html'
            self.assertIn('data-kind="box"',detail.read_text())
            self.assertIn('<use href="#im"',detail.read_text())
            delta=root/'delta.json'
            delta.write_text(json.dumps({'from':receipt['edition'],'figures':{'water':{
                'x':dict(tiny,marks=tiny['marks']+[['t',36,40,'Drop']])}}}))
            updated=studies(desk,delta)['study']
            self.assertNotEqual(updated,token)
            delta.write_text(json.dumps({'from':receipt['edition'],'study':updated}))
            edited=paint(desk,delta)
            self.assertNotEqual(edited['edition'],receipt['edition'])
            self.assertTrue(selected(desk,edited['edition'],source)[0].exists())
            images=selected(desk,receipt['edition'],source)
            self.assertTrue(images[0].is_file())
            plan['figures']['water']['marks'].pop(0)
            spec.write_text(json.dumps(plan))
            with self.assertRaises(ValueError):
                paint(desk,spec)
            def fake(out,role,prompt,images=(),resume=None):
                if not resume:
                    self.assertNotIn('rain falls',prompt)
                    self.assertEqual(len(images),1)
                    return role,json.dumps(dict(readings=[dict(seen=['rainfall'])]))
                self.assertEqual(len(list(out.glob('*-first.json'))),2)
                self.assertIn('rain falls',prompt)
                v=verdict()
                if role=='audit-visual':
                    v['omissions'].append('evaporation')
                return resume,json.dumps(dict(figures=[v]))
            r=jury(source,images,root/'test',caller=fake)
            self.assertEqual(r['draft_decision'],'revise')
            from harness.figures import recheck
            def follow(out,role,prompt,images,resume):
                self.assertEqual(resume,role.replace('recheck-','blind-'))
                return resume,json.dumps({'figures':[{'resolved':[],'remaining':['gap'],'decision':'revise'}]})
            revised=selected(desk,edited['edition'],source)
            followup=recheck(source,revised,root/'test',caller=follow)
            self.assertFalse(followup['blind'] or followup['approved'])
            self.assertEqual(followup['informed_decision'],'revise')
            self.assertFalse(r['approved'])
            self.assertIn('evaporation',(root/'test/redesign.md').read_text())
            images[0].write_bytes(b'swapped')
            with self.assertRaises(ValueError):
                selected(desk,receipt['edition'],source)
            from harness.plates import handoff
            handoff(desk,receipt['edition'],root/'handoff')
            self.assertEqual(json.loads((root/'handoff/studies.json').read_text()),
                             json.loads(source_file.read_text()))
            target=images[0].parent/'edition.json'
            changed=json.loads(target.read_text())
            self.assertEqual(json.loads((root/'handoff/plates.json').read_text()),changed['source'])
            # A replacement preview must still fail, even with its new checksum.
            changed['files'][images[0].name]=hashlib.sha256(b'swapped').hexdigest()
            target.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError,'Replayed marks'):
                selected(desk,receipt['edition'],source)
