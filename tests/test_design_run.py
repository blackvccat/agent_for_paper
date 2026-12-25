import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.design_run import Chain, stats, sketches, pick, propose
from harness.atelier import draw, object_proof, validate_decision, print_report, enforce_print
import fitz

STYLE=dict(title='texgyretermes',label='texgyreheros',body_pt=10)
def mark(x):return [['c',x,22,8,'#aabbcc','#553311'],['c',x,22,3,'#006655','none']]

class Tests(unittest.TestCase):
    def test_live_usage(self):
        from harness.production import usage_live
        from uuid import uuid4
        key=str(uuid4())
        rows=[dict(type='session_meta',payload=dict(id=key,source='exec')),
              dict(type='event_msg',payload=dict(type='task_started',turn_id='a',root_turn_id='a'))]
        for i in (5,5,14):
            usage=dict(input_tokens=i,total_tokens=i+2)
            rows.append(dict(type='event_msg',payload=dict(type='token_count',info=dict(total_token_usage=usage))))
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/(key+'.jsonl')).write_text(''.join(json.dumps(i)+'\n'for i in rows))
            t=usage_live(Path(d),key)
            self.assertEqual((t['calls'],t['first'],t['peak'],t['total']),(2,5,9,16))

    def test_relay_defers(self):
        from harness.concept_batch import before_selection
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory()as d:
            j=SimpleNamespace(relay=True,f=Path(d))
            self.assertRaises(ValueError,before_selection,j,'<svg/>',composing=True)
            before_selection(j,lambda:'<svg/>',composing=True)
            (j.f/'figure.svg').touch()
            self.assertRaises(ValueError,before_selection,j)

    def test_read_both_legs(self):
        from harness.atelier import workflow_read
        import xml.etree.ElementTree as ET
        from harness.concept_batch import svg, group
        raw,editable,_=draw(118,74,dict(first=mark(23),second=mark(74),lab=[['t',60,60,'Example',11,'223344']]),STYLE)
        raw=svg(118,74,group('wrapper',*(ET.tostring(e,encoding='unicode')for e in ET.fromstring(raw))))
        answer=dict(states=['first','second'],decision='PASS',fixes=[],
                    tests={k:True for k in 'logic survives route letters composition color fidelity'.split()},
                    **{k:k+' distinct relationship seen at the right edge' for k in 'change loss misread art type alternative'.split()})
        row=dict(focus='first',studio=dict(method_read=answer))
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'method.svg'
            f.write_text(raw)
            f.with_name('editable.svg').write_text(editable)
            for pt in (11,7):
                f.with_name('lettering.json').write_text(json.dumps(dict(labels=1,body_pt=10,label_pt=pt)))
                if pt==11:
                    workflow_read(row,'science',raw,f)
                    workflow_read(row,'visual',raw,f)
                else:
                    with self.assertRaisesRegex(ValueError,'small_labels'):workflow_read(row,'visual',raw,f)

    def test_local_corrections(self):
        from harness.design_run import amend
        before=dict(groups=dict(shapes=mark(10),letters=[['t',16,45,'t',10,'334455']]))
        corrected=amend(before,dict(changes=[['letters',0,['t',29,47,'z',11,'334455']]]))
        self.assertEqual(before['groups']['letters'][0][3],'t')
        self.assertEqual(corrected['groups']['letters'][0][3],'z')
        self.assertEqual(corrected['groups']['shapes'],before['groups']['shapes'])
        for patch in (dict(changes=[]),dict(changes=[['shapes',-1,None]]),dict(groups={})):
            self.assertRaises(ValueError,amend,before,patch)

    def test_aggregate_diagnostics(self):
        with self.assertRaisesRegex(ValueError,'Replace prose.*overlap'):
            draw(320,100,dict(legend=[['t',160,40,'one two three four five six seven',10,'123456'],
                                       ['t',160,40,'over',10,'123456']]),STYLE)

    def test_syntax_tolerance(self):
        from harness.design_run import parse
        self.assertEqual(parse('{"p":["a",2,8.7"]}'),dict(p=['a',2,8.7]))
        self.assertRaises(ValueError,parse,'{"p":["a",2,8 7]}')
        self.assertRaises(ValueError,parse,'{"p":["a",2,"8.7]}')

    def test_ordinary_stroke_crossing(self):
        group=dict(rule=[['l','333333',1,5,34,110,34]],text=[['t',60,38,'Object',11,'223344']])
        with self.assertRaisesRegex(ValueError,'rule through Object'):
            draw(120,60,group,STYLE)
        group['rule'][0][4]=group['rule'][0][6]=15
        draw(120,60,group,STYLE)

    def test_recheck_needs_revision(self):
        from harness.design_run import REV_STAGES
        with tempfile.TemporaryDirectory()as d:
            c=Chain(Path(d),REV_STAGES)
            c.seal('brief',{'reference':'old'})
            self.assertRaises(ValueError,c.next,'recheck')
            c.seal('canvas',{'figure.svg':'new'})
            c.next('recheck')
            (Path(d)/'brief/reference').write_text('swapped')
            self.assertRaises(ValueError,c.next,'recheck')

    def test_missing_script_glyphs(self):
        a,b,c=draw(150,60,dict(letter=[['t',60,29,'qᵢ + pⱼ',12,'223344']]),STYLE)
        self.assertIn('qᵢ + pⱼ',b)
        self.assertIn('path',a)
        self.assertEqual(c['labels'][0]['text'],'qᵢ + pⱼ')
        self.assertRaises(ValueError,draw,150,60,dict(letter=[['t',60,29,'\u0378',12,'223344']]),STYLE)

    def test_pair_formats(self):
        from harness.design_run import sealed_pair
        for fn in (lambda k:(k,'text'),lambda k:dict(reader=k,answer={})):
            self.assertEqual(set(sealed_pair(None,fn)),{'science','art'})
        self.assertRaises(ValueError,sealed_pair,None,lambda k:dict(reader='same',answer={}))

    def test_stacked_prose(self):
        from harness.atelier import margin_notes
        a=dict(pt=11,text="Estimate the remaining share",box=[23,9,182,19])
        b=dict(pt=11,text="Divide each term again",box=[20,24,182,34])
        self.assertTrue(margin_notes([a,b],280))
        self.assertFalse(margin_notes([a,dict(b,text="Input")],280))
        self.assertFalse(margin_notes([a,dict(b,box=[230,24,405,34])],280))

    def test_free_drawing(self):
        from harness.illustration import program
        spec={'was':['L','R'],'now':['R']}
        code="""def make(x,y,s=3):
    c(x,y,7,'#bb3344','none')
    l('#112233',1,x-s,y,x+s,y)
for j,row in enumerate(['was','now']):
    for i,key in enumerate(['L','R'] if j==0 else ['R']):
        member(row,key)
        make(24+i*30,15+j*27)
group('lens')
d('M80 20 L88 23 L83 25 Z','#e0ab46','none',1)
finish(70,'was','lens','removed one','match identity')"""
        a=program(code,spec)
        self.assertEqual(len(a['members']),3)
        self.assertEqual(a['members'][1],['was','R',2])
        raw=draw(120,70,{**a['groups'],'lab':[['t',87,55,'Group',10,'223344']]},STYLE)[0]
        object_proof(raw,a['states'])
        for bad in ({'was':['L','R'],'now':['L','R']},{'was':['R','L'],'now':['R']}):
            self.assertRaisesRegex(ValueError,'Member mismatch',program,code,bad)
        self.assertRaisesRegex(ValueError,'illustrated mark',program,code.replace("    c(x,y,7,'#bb3344','none')","    t(x,y,'X',11,'#223344')"),spec)

    def test_closed_language(self):
        from harness.illustration import program
        for bad in ['import os','open("test")','(1).__class__','while True: pass',
                    'for i in range(10000): pass','__import__("pathlib")','eval("1+1")']:
            self.assertRaisesRegex(ValueError,'Drawing line',program,bad,{'a':['z'],'b':['x']})

    def test_receipt(self):
        from harness.design_run import short_receipt
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            for p,name in [(d,'main'),(d/'refinement','canvas1')]:
                (p/'meter').mkdir(parents=True)
                (p/'meter/c.json').write_text(json.dumps(dict(role=name,complete=True,
                    input_tokens=20,cached_input_tokens=16,output_tokens=3)))
            r=short_receipt(d,None)
            self.assertEqual((r['status'],r['main']['total_tokens'],r['observed']['total_tokens'],
                              r['observed']['noncached_plus_output']),('blocked',23,46,14))
            self.assertTrue((d/'stages.csv').is_file())

    def test_math_spacing_keeps_prose_limit(self):
        from harness.atelier import prose_label
        self.assertFalse(prose_label('f(x | a, b, c) = 0.85'))
        self.assertFalse(prose_label('y = x + b + c + d'))
        self.assertTrue(prose_label('A value = the resulting number of objects'))
        self.assertTrue(prose_label('The larger area under the curve wins'))

    def test_path_obstruction(self):
        from harness.illustration import safe_paths
        # Two alternative terminals, with an author arrow occluded by the first.
        diagram=dict(height=180,groups=dict(routes=[['a','293344',1,86,16,86,108,38,108,38,136,66,136]],
                        first=[['r',66,52,40,30,'eeeeee','123456',0]],
                        second=[['r',66,120,40,30,'eeeeee','123456',0]]),
                     members=[['first','one',0],['second','two',0]])
        edits=safe_paths(diagram,190)
        self.assertEqual(edits[0]['blocked'],['first/one'])
        after=edits[0]['after']
        self.assertEqual((after[0],after[-1]),([86,16],[66,136]))
        self.assertEqual(after[-2][1],136)
        self.assertLess(after[-2][0],66)
        self.assertEqual(safe_paths(diagram,190),[])

    def test_alternate_art_field(self):
        from harness.design_run import complete_choice
        class Collector:
            def seal(self,stage,row):
                self.row=row['choice.json']['decision']
        c=Collector()
        data=dict(chosen='B',alternative='A',costs=dict(A='scale',B='clutter',C='angle'),
                  retain='direction of change',reason='clearer at this scale',inventory=dict(start=['L','R'],end=['R']),
                  explanation='The first item is removed and the second persists.',
                  change='Carry the actual edge and the original contour to the second view, using an illuminated fracture surface to show the material removed.')
        complete_choice(c,json.dumps(data),'editor',True)
        self.assertEqual(c.row['art'],data['change'])
        self.assertRaises(ValueError,complete_choice,c,json.dumps(dict(data,change='missing')),'editor',True)

    def test_cancel_mark_does_not_cut_connectors(self):
        from harness.illustration import optical_fit
        mark=[['r',5,5,28,28,'eeeeee','223344',1],['t',19,23,'F',10,'333333'],['l','888888',1,7,31,31,7]]
        data=dict(height=50,members=[],groups=dict(piece=mark))
        self.assertEqual(optical_fit(data,STYLE,100)[0]['knockout'],'F')
        draw(100,50,data['groups'],STYLE)
        for row in (['a','888888',1,7,31,31,7],['l','333333',1,0,19,88,19]):
            item=dict(height=50,members=[],groups=dict(piece=mark[:2]+[row]))
            self.assertEqual(optical_fit(item,STYLE,100),[])
            self.assertRaisesRegex(ValueError,'through F',draw,100,50,item['groups'],STYLE)

    def test_style_evidence_and_concept_boundary(self):
        from harness.concept_art import request,profile
        terms=['folded paper','brass stamp','ribbon','lamp']
        self.assertNotEqual(request(terms,'linocut in black ink'),request(terms,'colored pencils'))
        for prohibited in ['photograph','measured data','experimental results','real measurements','https://example.org']:
            self.assertRaises(ValueError,request,[prohibited]+terms[1:],'ink')
        self.assertRaises(ValueError,request,terms,'screenshot')
        with tempfile.TemporaryDirectory()as tmp:
            d=fitz.open()
            pg=d.new_page()
            pg.insert_text((52,41),'Headline',fontname='tiro',fontsize=17,color=(0,1,0))
            f=Path(tmp)/'page.pdf'
            d.save(f)
            pr=profile(f)
            self.assertIn('#00FF00',pr['inks'])
            self.assertEqual(pr['fonts'][0][1],17)

    def test_optional_art_is_removable(self):
        from harness.concept_art import place,inspect
        from harness.illustration import program
        source="""member('start','S')
c(26,42,9,'113344','none')
c(26,42,3,'ffeecc','none')
member('end','S')
r(77,36,17,16,'ccbbaa','113344',1)
c(85,43,3,'339922','none')
vignette(1,165,60,40)
finish(120,'start','end','move','visible')"""
        art=program(source,dict(start=['S'],end=['S']))
        self.assertEqual(art['spots'],[[1,165,60,40]])
        with tempfile.TemporaryDirectory() as tmp:
            d=fitz.open();pg=d.new_page(width=520,height=520)
            for x,y in [(130,130),(390,130),(130,390),(390,390)]:
                pg.draw_circle((x,y),75,fill=(.2,.5,.4))
            sheet=Path(tmp)/'test.png'
            pg.get_pixmap().save(sheet)
            self.assertEqual(inspect(sheet.read_bytes()),[520,520])
            doc=fitz.open()
            doc.new_page(width=200,height=120).draw_line((15,10),(45,50))
            svg='<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120"></svg>'
            pdf=doc.tobytes()
            files={'figure.svg':svg,'editable.svg':svg,'figure.pdf':pdf,
                   'figure.png':doc[0].get_pixmap(dpi=180).tobytes('png')}
            self.assertRaises(ValueError,place,dict(files),sheet,[[1,10,10,50]])
            self.assertRaises(ValueError,place,dict(files),sheet,art['spots']*2)
            result=place(dict(files),sheet,art['spots'])
            self.assertEqual(files['figure.png'],result['native.png'])
            self.assertIn('concept-sheet',result['figure.svg'])
            self.assertNotEqual(files['figure.png'],result['figure.png'])
            self.assertFalse(result['placement.json']['evidence'])

    def test_order(self):
        with tempfile.TemporaryDirectory()as t:
            d=Path(t)
            chain=Chain(d)
            with self.assertRaisesRegex(ValueError,'prerequisite'):chain.next('canvas')
            chain.seal('source',{'paper':b'sample'})
            (d/'canvas').mkdir()
            with self.assertRaisesRegex(ValueError,'Premature'):chain.next('explore')
            (d/'canvas').rmdir()
            chain.seal('explore',{'board':b'paper'})
            (d/'explore/board').write_bytes(b'different')
            with self.assertRaisesRegex(ValueError,'Stale'):chain.next('critique')

    def test_text_and_arrows(self):
        txt=['t',45,30,'object',10,'#101010']
        for rows in ([txt,txt],[txt,['a','#aaaaaa',1,14,26,80,26]],
                     [txt[:4]+[7,txt[5]]],[txt[:3]+['a full sentence is too long here']+txt[4:]]):
            with self.assertRaises(ValueError):draw(100,60,{'main':rows},STYLE)

    def test_cards_cannot_be_registered_as_state(self):
        cards={k:[['r',x,10,35,30,'#eeffff','#118822',3]] for k,x in [('left',5),('right',55)]}
        raw,_,_=draw(100,60,cards,STYLE,sketch=True)
        with self.assertRaisesRegex(ValueError,'internal marks'):object_proof(raw,list(cards))
        items={'left':mark(20),'right':mark(80)}
        raw,_,_=draw(100,60,items,STYLE,sketch=True)
        self.assertEqual(set(object_proof(raw,list(items))[1]),set(items))

    def test_previous_format(self):
        with fitz.open()as doc:
            page=doc.new_page(width=300,height=200)
            for y in range(10,130,30):
                page.draw_rect((8,y,290,y+21),color=(.1,.1,.3))
            page.insert_text((12,24),'This row is a long explanation in small print.',fontsize=7)
            report=print_report(page,10)
            self.assertEqual(set(report['flags']),{'small_labels','explanatory_lines','frame_only'})
            with self.assertRaises(ValueError):enforce_print(report)

    def test_incised_faces_and_plain_frames(self):
        with fitz.open() as doc:
            page=doc.new_page(width=280,height=120)
            for x in range(10,210,50):
                page.draw_rect((x,30,x+30,60),fill=(.5,.6,.7))
                page.draw_line((x+3,33),(x+26,33))
            self.assertIn('frame_only',print_report(page,10)['flags'])
            for x in range(10,210,50):page.draw_line((x+3,35),(x+3,55))
            self.assertEqual(print_report(page,10)['internal_marks'],4)

    def test_artist_layers(self):
        from harness.illustration import program
        p="""group('mark')
etch('#123456',.5,4,0,0,0,6,7,0,8,6)
member('mark','x')
c(30,30,8,'#123456','none')
c(30,30,3,'#ffffff','none')
member('end','x')
c(80,30,8,'#123456','none')
c(80,30,3,'#ffffff','none')
group('cut')
c(45,50,5,'#123456','none')
finish(100,'mark','cut','craft','seen')"""
        d=program(p,{'mark':['x'],'end':['x']})
        self.assertEqual([len(x) for x in d['groups'].values()],[4,2,2,1])
        self.assertEqual(d['members'],[['mark','x',0],['end','x',0]])
        with self.assertRaises(ValueError):program(p.replace('.5,4,','.5,32,'),{'mark':['x'],'end':['x']})

    def test_art_locations_and_source_ink(self):
        import copy
        from harness.concept_art import assign,materials
        data=dict(height=180,spots=[[0,246,90,32],[2,230,40,32]],
                  groups={'object':mark(75),'note':[['t',130,130,'Notes',11,'#123456']]})
        original=copy.deepcopy(data['groups'])
        style=dict(layout=dict(width_pt=300),style=STYLE,visual_profile={'local_art':True})
        records=assign(data,style,['object','note'])
        self.assertTrue(records[1]['omitted'])
        self.assertEqual(len(data['spots']),1)
        self.assertLess(records[0]['object_gap_pt'],records[0]['before_pt'])
        self.assertEqual(data['groups'],original)
        t={'studies':[mark(12),[['d','M1 1L5 8L1 8Z','#112233','none',1]],[]]}
        self.assertNotEqual(materials(t,'A')['inks'],materials(t,'B')['inks'])
        self.assertEqual(materials(t,'B')['contours'],['M1 1L5 8L1 8Z'])

    def test_inlay_resolves_only_unambiguous_neighbours(self):
        from harness.concept_art import assign
        s=dict(layout=dict(width_pt=300),style=STYLE,visual_profile={'local_art':True})
        def layout(x):
            return dict(height=180,spots=[[0,35,25,32]],states=['alpha','other'],
                        groups={'alpha':mark(85),'other':mark(x),'note':[['t',150,110,'Notes',11,'#123456']]})
        self.assertEqual(assign(layout(250),s,['note'])[0]['nearby_state'],'alpha')
        with self.assertRaisesRegex(ValueError,'clear space'):assign(layout(87),s,['note'])

    def test_print_frame_respects_face_width(self):
        from harness.print_design import frame,label_width
        self.assertGreater(label_width(STYLE,'WWW',11),label_width(STYLE,'iii',11))
        self.assertRaises(ValueError,frame,STYLE,10,14,21,35,'Impossible width','#445566')
        rows=frame(STYLE,5,13,154,65,'Shared', '#334455')
        self.assertEqual(rows[1][3],'Shared')
        draw(165,88,{'framing':rows},STYLE)

    def test_registered_paths_preserve_ends(self):
        from harness.illustration import program
        source="""group('Cut')
frame(4,14,230,82,'Cut', '#123456')
member('start',items('start')[0])
relief([13,31,33,31,40,41,33,51,13,51],2,2,'#ffffff','#abcdef','#234567')
port('left',42,41)
member('after','m')
c(205,41,12,'#123456','none')
c(205,41,6,'#ffffff','none')
port('right',193,41)
group('Route')
wire('left','right','#234567',1)
t(113,44,'Choice',11,'#123456')
finish(105,'after','Cut','carve','see')"""
        meta=dict(style=STYLE,layout=dict(width_pt=240))
        spec={'start':['m'],'after':['m']}
        result=program(source,spec,meta,optical=True)
        arr=result['groups']['Route'][0]
        self.assertEqual((arr[3:5],arr[-2:]),([42,41],[193,41]))
        self.assertGreater(len(arr),7)
        self.assertTrue(result['links'])
        for bad in (source.replace("port('right'","port('left'"),source.replace("wire('left'","wire('missing'")):
            self.assertRaises(ValueError,program,bad,spec,meta)

    def test_all_visible_occurrences(self):
        from harness.print_design import journey
        result=journey(dict(left=['p','p','q'],right=['p','s']))
        self.assertEqual(result,{'p':{'left':2,'right':1},'q':{'left':1},'s':{'right':1}})

    def test_optional_study_does_not_force_inlay(self):
        from harness.concept_art import place
        with tempfile.TemporaryDirectory() as root:
            img=Path(root)/'illustration'
            img.write_bytes(b'test-only')
            files={'drawing.json':{'reference_only':True},'figure.svg':'native'}
            place(files,img,None)
            self.assertEqual(files['figure.svg'],'native')
            self.assertEqual(files['placement.json']['slots'],[])
            self.assertRaises(ValueError,place,{},img,[])

    def test_shape_rejects_degeneracy(self):
        from harness.print_design import relief
        for points in [[1,1],[0,0,1,1,2,2],[0,1,2,4,1,float('nan')]]:
            self.assertRaises(ValueError,relief,points,1,2,'#aabbcc','#bbccdd','#112233')
        from harness.print_design import wire
        with self.assertRaises(ValueError):
            wire({'a':[1,2],'b':[5,2]},'a','b','#000000',1,10,2)

    def test_symbolic_guard(self):
        from harness.atelier import prose_label
        self.assertFalse(prose_label('u ∼ U[0,1]; gate: u < min(1, a/b)'))
        self.assertTrue(prose_label('w < 3; show the other branch here'))
        self.assertTrue(prose_label('r ~ 3; pass: r < 4 more words'))
        self.assertTrue(prose_label('plot a few words under every title'))

    def test_contour_ownership(self):
        from harness.illustration import program
        source="""group('Edges')
link('one/F:R','two/J:L','#112233',1)
member('one','F')
c(26,21,10,'#123456','none')
c(26,21,4,'#abcdef','none')
member('two','J')
r(160,60,20,20,'#123456','none')
c(170,70,5,'#ffffff','none')
finish(100,'one','two','crop','rule')"""
        def render(text):
            return program(text,{'one':['F'],'two':['J']},dict(style=STYLE,layout={'width_pt':210}),optical=True)
        d=render(source)
        edge=d['groups']['Edges'][0]
        self.assertAlmostEqual(edge[3],36,delta=.6)
        self.assertAlmostEqual(edge[-2],160,delta=.6)
        self.assertEqual(d['links'][0]['target_object'],'two/J:L')
        moved=render(source.replace('160,60','145,60').replace('170,70','155,70'))
        self.assertAlmostEqual(moved['groups']['Edges'][0][-2],145,delta=.6)
        self.assertRaises(ValueError,render,source.replace('one/F','one/J'))

    def test_early_exit_expansion(self):
        from harness.print_design import enumerate_cases
        for n in (1,2,5,12):
            seq=[str(x) for x in range(n)]
            record=dict(first_stop='inputs',inventory=dict(inputs=seq))
            cases=enumerate_cases(record)
            self.assertEqual(len(cases),n+1)
            for i,c in enumerate(cases):
                self.assertEqual(c['before']+c['stop']+c['unvisited'],seq)
                self.assertEqual(len(c['before']),i)
                self.assertEqual(len(c['stop']),int(i<n))
            self.assertEqual(enumerate_cases(dict(record,first_stop=None)),[])

    def test_new_engine_uses_outer_edge(self):
        from harness.illustration import program
        code="""group('Wiring')
link('pair/A:R','end/Z:L','#314159',1)
member('pair','A')
r(10,50,20,20,'#123456','none')
c(20,60,2,'#ffffff','none')
member('pair','B')
r(30,50,20,20,'#123456','none')
c(40,60,2,'#ffffff','none')
member('end','Z')
r(150,50,20,20,'#123456','none')
c(160,60,2,'#ffffff','none')
finish(120,'pair','end','key','state')"""
        meta=dict(style=STYLE,layout=dict(width_pt=200),visual_profile=dict(edge_clearance=True))
        d=program(code,dict(pair=['A','B'],end=['Z']),meta,optical=True)
        self.assertEqual(d['links'][0]['source_object'],'pair/A:R')
        self.assertIn(d['links'][0]['exposed_sides'][0],['T','B','L'])

    def test_type_clearance_after_recovery(self):
        from harness.illustration import program
        source="""group('Note')
t(55,35,'Conditional',10,'#123456')
group('Edge')
link('Note','right/B','#123456',1)
member('left','A')
c(12,65,7,'#123456','none')
l('#333333',0.25,10,64,14,64)
member('right','B')
c(170,35,12,'#123456','none')
c(170,35,4,'#ffffff','none')
finish(90,'right','left','shape','key')"""
        meta=dict(style=STYLE,layout=dict(width_pt=200),visual_profile=dict(edge_clearance=True))
        d=program(source,dict(left=['A'],right=['B']),meta,optical=True)
        self.assertEqual(d['groups']['left'][1][2],.4)
        self.assertGreater(d['groups']['Edge'][0][3],74)
        draw(200,90,d['groups'],STYLE)

    def test_veto(self):
        d=dict(decision='PASS',fixes=[],tests={k:True for k in ['logic','survives','route','letters','composition','color','fidelity']})
        for i,k in enumerate(['change','loss','misread','art','type','alternative']):d[k]='distinct observation '+str(i)
        validate_decision(d,'science')
        for k in d['tests']:
            with self.assertRaises(ValueError):validate_decision(dict(d,tests=dict(d['tests'],**{k:False})),'art')
        with self.assertRaises(ValueError):validate_decision(dict(d,fixes=['route crosses label']),'science')

    def test_budget(self):
        r=stats([dict(input_tokens=20,cached_input_tokens=14,output_tokens=3)]*2)
        self.assertEqual((r['total_tokens'],r['noncached_plus_output']),(46,18))

    def test_no_shortcut(self):
        info=dict(text={'1':'Different visible evidence from the method.'},style=STYLE)
        raw=dict(facts=[dict(page=1,quote='visible evidence',rule='Test')]*3,ideas=list('abcdef'),
                 studies=[mark(20)+mark(55)]*3)
        with self.assertRaisesRegex(ValueError,'similar'):sketches(info,json.dumps(raw))
        with self.assertRaisesRegex(ValueError,'Explore only'):sketches(info,json.dumps(dict(raw,final='x')))

    def test_role_geometry(self):
        from harness.iconography import Identity,translate
        kit=Identity(STYLE)
        kit.role('a','#F1CC23',0)
        kit.role('b','#398259',1)
        self.assertEqual(kit.pigment('a','accent'),'#F1CC23')
        self.assertNotEqual(kit.pigment('a','ink'),kit.pigment('a','accent'))
        self.assertNotEqual(kit.pigment('a','line'),kit.pigment('b','line'))
        self.assertRaises(ValueError,kit.role,'bad','#202020',0)
        self.assertRaises(ValueError,kit.role,'a','#BB1100')
        self.assertEqual(translate('M0 0H100V100Z',12,20,20),'M 2.0 10.0 H 22.0 V 30.0 Z')
        for bad in ('M0 0V150','M0H60','M0 0L1 2Q3 4Z','M0 0z','M0 0<script>'):
            self.assertRaises(ValueError,translate,bad,30,40,30)
        self.assertRaises(ValueError,kit.field,'b',0,0,50,60,'Too wide','tab')
        for cut in ('tab','arch','rail'):
            rows=kit.field('a',4,4,136,77,'Source',cut,24)
            self.assertEqual(len({k[0] for k in rows}),3)
            draw(148,90,{'ground':rows},STYLE)
        line=kit.pinpoint('a',20,25,81,25,'Edge')[0]
        self.assertEqual(line[0],'l')
        self.assertTrue(20<line[-2]<81 and line[-1]==25)
        self.assertRaises(ValueError,kit.pinpoint,'a',20,25,21,23,'Edge')

    def test_role_proof(self):
        from harness.illustration import program
        from harness.concept_art import place
        code="""role('a','#00B190',0)
group('ground')
field('a',4,5,168,108,'Source','arch',26)
def leaf(x):
    motif('a',x,80,36,'M5 85Q10 10 94 8Q85 80 5 85Z','tone','line')
    l(pigment('a','ink'),1,x-14,92,x+11,71)
member('before','one')
leaf(40)
member('after','one')
leaf(120)
group('icons')
icon('a',145,22,24)
group('labels')
pinpoint('a',46,78,69,55,'Tip')
finish(120,'before','after','outline','tip')"""
        data=program(code,{'before':['one'],'after':['one']},dict(style=STYLE,layout=dict(width_pt=180)),optical=True)
        self.assertEqual([s[0] for s in data['spots']],[0,0])
        self.assertNotIn('icons',data['groups'])
        svg,live,_=draw(180,120,data['groups'],STYLE)
        with tempfile.TemporaryDirectory() as tmp:
            sheet=Path(tmp)/'test.png'
            with fitz.open() as doc:
                pg=doc.new_page(width=512,height=512)
                pg.draw_circle((128,128),82,fill=(.9,.4,.1))
                pg.get_pixmap().save(sheet)
            with fitz.open(stream=svg.encode(),filetype='svg') as doc:pdf=doc.convert_to_pdf()
            with fitz.open(stream=pdf,filetype='pdf') as doc:png=doc[0].get_pixmap(dpi=180).tobytes('png')
            files={'figure.pdf':pdf,'figure.png':png,'figure.svg':svg,'editable.svg':live,'drawing.json':data}
            proof=place(dict(files),sheet,data['spots'])
            self.assertEqual(proof['native.svg'],svg)
            self.assertGreater(proof['editable.svg'].find('concept-sheet'),proof['editable.svg'].find('Tip'))
            self.assertNotEqual(proof['figure.png'],png)
            self.assertRaises(ValueError,place,dict(files),sheet,[[0,33,80,30]])
            data['spots'][0][1:3]=[40,80]
            self.assertRaisesRegex(ValueError,'collides',place,dict(files),sheet,data['spots'])

    def test_method_evidence_separates_gutter_from_numbers(self):
        from harness.design_run import method_text
        with fitz.open() as doc:
            page=doc.new_page(width=500,height=240)
            for i in range(8):
                page.insert_text((75,24+18*i),str(126+i) if i==3 else 'word',fontsize=10)
                page.insert_text((9,24+18*i),str(126+i),fontsize=8)
                page.insert_text((462,24+18*i),str(56+i),fontsize=8)
            page.insert_text((12,195),'45',fontsize=8)
            self.assertEqual(method_text(page),'word word word 129 word word word word 45')

    def test_identity_in_formal_source(self):
        from harness.iconography import Identity
        from harness.concept_batch import svg
        from harness.divergence import vector
        kit=Identity(STYLE)
        kit.role('sample','#0C7276')
        raw=svg(200,120,kit.fragment('pool','field','sample',4,4,184,100,'Mix & test','rail'),
                kit.fragment('wave','motif','sample',42,43,22,'M5 50 Q50 0 95 50V93H5Z'),
                kit.fragment('point','pinpoint','sample',42,46,108,67,'Source'))
        vector(raw)
        self.assertIn('id="label-pool"',raw)
        self.assertIn('Mix &amp; test',raw)
        self.assertRaises(ValueError,kit.fragment,'pool','pinpoint','sample',40,41,81,44,'Sample')
        self.assertRaises(ValueError,kit.fragment,'other','field','sample',4,4,174,97,'Role','tab',24)

    def test_prebound_cast(self):
        from harness.iconography import commission_roles,bind_roles
        pick={'cast':[{'role':'Blue','ink':'#0CAA92'},{'role':'B','ink':'#AC4477'},
                      {'role':'invalid()','ink':'#0A1314'}]}
        slots=commission_roles(pick,True)
        text=bind_roles("role('Blue','#AA8833',0)\ngroup('fields')",slots)
        self.assertEqual(text.count('role('),2)
        self.assertNotIn('invalid',text)
        self.assertIn("role('B','#AC4477',1)",text)
        self.assertEqual(bind_roles(text,slots),text)
        self.assertNotIn(',0)',commission_roles(pick,False))
        self.assertEqual(commission_roles({},True),'')
        self.assertEqual(bind_roles("role(s,c)",slots),"role(s,c)")

    def test_commission_do_not_lose_slots(self):
        from harness.iconography import commission_roles,bind_roles
        from harness.illustration import program
        sample=dict(cast=[dict(role='a',ink='#F0B83A'),dict(role='b',ink='#00818C')])
        prep=commission_roles(sample,True)
        script="""role('a','#157859')
group('legend')
signatures(4,5,212,28,[('a','Actor'),('b','Scene')])
member('before','1')
c(50,76,9,'#F0B83A','none')
c(50,76,3,'#FFFFFF','none')
member('after','1')
c(146,76,9,'#00818C','none')
c(146,76,3,'#FFFFFF','none')
finish(110,'before','after','spot','together')"""
        result=bind_roles(script,prep)
        self.assertEqual(result,bind_roles(result,prep))
        spec={'before':['1'],'after':['1']}
        data=program(result,spec,dict(style=STYLE,layout=dict(width_pt=220)),optical=True)
        self.assertEqual([s[0] for s in data['spots']],[0,1])
        self.assertEqual(data['identity']['roles']['a']['colors']['accent'],'#157859')
        _,live,_=draw(220,110,data['groups'],STYLE)
        self.assertIn('Actor',live)
        self.assertRaisesRegex(ValueError,'illustrated key',program,result.replace('212,28','68,28'),spec)
        self.assertRaises(ValueError,program,bind_roles(script,commission_roles(sample,False)),spec)
        explicit=bind_roles("role('a','#F1DFE3',None)",prep)
        self.assertIn("role('a','#F1DFE3',None)",explicit)

    def test_resolve_editor_key(self):
        from harness.iconography import recover_key
        previous="""group('art')
signatures(5,3,90,26,[('r','item')])
group('arrow')
a('#333333',1,44,80,124,80)"""
        repl="""group('art')
motif('r',15,16,24,'M1 2L50 40Z')
t(63,23,'item',10,'#111122')
group('arrow')
a('#333333',1,44,80,124,80)"""
        self.assertEqual(recover_key(previous,repl),previous)
        for changed in (repl.replace('124','125'),repl.replace('item','other'),repl.replace("'r'","'a'")):
            self.assertEqual(recover_key(previous,changed),changed)

    def test_render_boundaries(self):
        from harness.illustration import attach_contours,align_headers,fit_rules
        a=['d','M8 16L22 16L29 8L39 8L45 16L138 16L138 88L8 88Z','#FFFFCC','#464169',.8]
        title=['t',69,22,'Item',10,'#555577']
        rule=['l','#555577',.6,11,28,135,28]
        intro=[a,title,rule]
        parts=[['l','#555577',.6,13,40,132,40],['l','#555577',.6,15,41,15,82]]
        item=mark(55)
        groups=dict(face=intro,records=parts+item)
        entries=[['records','folio',0],['records','leaf',2]]
        self.assertEqual(len(attach_contours(groups,entries,[],[])),1)
        self.assertEqual(groups['records'],intro+parts+item)
        self.assertEqual(entries[-1][2],5)
        labels=[(1,dict(text='Item',pt=10),fitz.Rect(58,15,86,23))]
        self.assertTrue(align_headers(intro,labels,STYLE))
        self.assertGreater(title[2],22)
        self.assertEqual(attach_contours(dict(face=[['r',8,6,120,82,'#FFFFDD','none'],title,rule],
            records=parts+item),[['records','folio',0],['records','leaf',2]],[],[]),[])
        line=['l','#555577',.7,12,35,135,35]
        rows=[line,['a','#555577',1,12,35,135,35]]
        self.assertTrue(fit_rules(rows,[(2,{},fitz.Rect(52,34,83,42))],[fitz.Rect(8,8,138,88)],'body'))
        self.assertLess(line[4],34)
        self.assertEqual(rows[1][4],35)

    def test_six_proofs(self):
        from harness.design_run import proof_inputs,review_images,proof_sheet
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'canvas').mkdir()
            with fitz.open() as doc:
                page=doc.new_page(width=160,height=100)
                for i,f in enumerate(review_images(root)):
                    page.draw_circle((30+15*i,30),7,fill=(.1,.5,.4))
                    page.get_pixmap().save(f)
            images=review_images(root)
            p=root/'review-print.png'
            p.write_bytes(proof_sheet(images))
            self.assertEqual(proof_inputs(root),[p])
            images[-1].write_bytes(images[0].read_bytes())
            self.assertRaises(ValueError,proof_inputs,root)

    def test_carry_operand_only(self):
        from harness.illustration import program
        from harness.iconography import carry
        source="""member('A','x')
d('M5 12 H86 V43 H5 Z','#FFEEDD','#113355',1)
c(17,28,3,'#223355','none')
l('#113355',.7,8,39,77,39)
t(32,30,'id',10,'#113355')
t(60,30,'edit',10,'#113355')
member('B','x')
carry('A',0,50,{'edit':['cover','#113355']})
finish(110,'A','B','trace','key')"""
        inventory={'A':['x'],'B':['x']}
        data=program(source,inventory)
        items=data['groups']['B']
        self.assertEqual(items[1][1:3],[17,78])
        self.assertEqual(items[2][3:],[8,89,77,89])
        self.assertTrue(items[0][1].startswith('M 5.0 62.0 H 86.0 V 93.0'))
        self.assertEqual(items[3][2:4],[80,'id'])
        self.assertEqual(items[4][0],'r')
        self.assertEqual(len(data['continuity']),1)
        pairs=source.replace("{'edit':['cover','#113355']}","[['edit',['cover','#113355']]]")
        self.assertEqual(program(pairs,inventory)['groups'],data['groups'])
        dupe=source.replace("{'edit':['cover','#113355']}","[['edit','old'],['edit','new']]")
        self.assertRaisesRegex(ValueError,'one edit per',program,dupe,inventory)
        _,svg,_=draw(120,110,data['groups'],STYLE)
        self.assertEqual(svg.count('>id<'),2)
        self.assertEqual(svg.count('>edit<'),1)
        self.assertRaisesRegex(ValueError,'unique',program,source.replace("'edit':","'wrong':"),inventory)
        self.assertRaises(ValueError,program,source.replace("'B','x'","'B','y'"),{'A':['x'],'B':['y']})
        self.assertRaises(ValueError,carry,[['a','#004455',1,0,0,10,0]],STYLE,5,15)
        self.assertRaises(ValueError,carry,[['d','m0 0h12','none','#113355',1]],STYLE,15,0)

    def test_junction_has_a_real_receiver(self):
        from harness.illustration import program
        source="""member('orig','q')
c(20,20,9,'#CCDD33','none')
c(20,20,3,'#113344','none')
member('target','q')
carry('orig',120,0)
group('wires')
port('branch',80,76)
port('start',29,20)
port('end',131,20)
junction('join',80,20,'#204060')
wire('start','join','#204060',1)
wire('branch','join','#204060',1)
wire('join','end','#204060',1)
finish(96,'orig','target','flow','merge')"""
        spec={'orig':['q'],'target':['q']}
        data=program(source,spec)
        self.assertEqual(data['junctions'],['join'])
        self.assertEqual(data['ports']['join'],[80,20])
        self.assertRaisesRegex(ValueError,'distinct inputs',program,source.replace(
            "wire('join','end','#204060',1)",''),spec)

    def test_integrated_subject_repeated_and_evidence_protected(self):
        from harness.illustration import program
        from harness.concept_art import place
        import copy
        profile=dict(style=STYLE,layout=dict(width_pt=280),visual_profile={'art_study':True,'edge_clearance':True})
        script="""role('actor','#207A5C',0)
carve('actor','M12 50Q12 10 52 10H91V90H12Z','M20 60L60 30L89 68')
member('a','one')
depict('actor',32,46,38)
r(58,28,34,36,'#DEEDF4','#3D6784')
t(75,50,'item',10,'#294B59')
member('b','one')
carry('a',154,0,{'item':'out'})
group('path')
port('src',92,46)
port('dst',161,46)
wire('src','dst','#414A59',1)
finish(90,'a','b','trace','match')"""
        def compile(code):
            return program(code,{'a':['one'],'b':['one']},profile,optical=True)
        data=compile(script)
        self.assertEqual([s['group'] for s in data['subjects']['sites']],['a','b'])
        self.assertEqual(data['spots'],[[0,32,46,38],[0,186,46,38]])
        self.assertRaises(ValueError,compile,script.replace("member('a','one')","group('decor')"))
        self.assertRaises(ValueError,compile,script.replace("group('path')","group('path')\nicon('actor',140,70,26)"))
        def native(d):
            svg,live,_=draw(280,90,d['groups'],STYLE)
            with fitz.open(stream=svg.encode(),filetype='svg')as doc:pdf=doc.convert_to_pdf()
            with fitz.open(stream=pdf,filetype='pdf')as doc:rgb=doc[0].get_pixmap(dpi=180).tobytes('png')
            return {'drawing.json':d,'figure.svg':svg,'editable.svg':live,'figure.png':rgb,'figure.pdf':pdf}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.png'
            with fitz.open() as doc:
                page=doc.new_page(width=512,height=512)
                page.draw_circle((128,128),100,fill=(.9,.6,.1))
                page.get_pixmap().save(path)
            orig=native(data)
            final=place(dict(orig),path,data['spots'])
            self.assertEqual(final['native.svg'],orig['figure.svg'])
            self.assertEqual(len(final['placement.json']['hosts']),2)
            self.assertNotEqual(orig['figure.png'],final['figure.png'])
            self.assertIn('>out<',final['editable.svg'])
            clash=copy.deepcopy(data)
            clash['groups']['other']=[['l','#223344',.65,22,46,42,46]]
            self.assertRaisesRegex(ValueError,'collides',place,native(clash),path,clash['spots'])
            tamper=copy.deepcopy(data)
            tamper['groups']['a'][0][1]='M30 22 L23 43 H12 Z'
            self.assertRaisesRegex(ValueError,'exact native',place,native(tamper),path,tamper['spots'])
        fallback=compile(script.replace("'#207A5C',0","'#207A5C'"))
        self.assertNotIn('spots',fallback)
        self.assertIn('>out<',native(fallback)['editable.svg'])

    def test_rough_draft_reports_multiple_independent_faults(self):
        from harness.illustration import program
        src="""member('a','case')
r(15,20,12,11,'#005577','none')
member('b','second')
r(270,220,13,20,'#BB548F','none')
group('join')
link('a/case:R','b/second:L','#344556')
finish(875,'a','b','a','b')"""
        spec={'a':['case'],'b':['second']}
        profile=dict(style=STYLE,layout=dict(width_pt=300))
        img,issues=program(src,spec,profile,rough=True)
        self.assertIn('a/case',issues)
        self.assertIn('b/second',issues)
        self.assertIn('height',issues)
        self.assertIn('pending',issues)
        self.assertTrue(img.startswith(b'\x89PNG'))
        self.assertRaises(ValueError,program,src,spec,profile,optical=True)

    def test_automatic_illustrated_contacts(self):
        from harness.illustration import program
        src="""role('x','#AC3544',1)
carve('x','M10 10H90V90H10Z','M30 50H70')
member('a','case')
depict('x',30,44,32)
member('b','case')
carry('a',120,0)
group('edges')
link('a/case:R','b/case:L','#AA3355')
finish(95,'a','b','a','b')"""
        spec={'a':['case'],'b':['case']}
        data=program(src,spec,dict(style=STYLE,layout=dict(width_pt=180)),optical=True)
        self.assertEqual(data['groups']['edges'][0][3:],[48,44,132,44])
        self.assertEqual(len(data['groups']['edges']),3)


    def test_action_index_has_no_implied_copies(self):
        from harness.pictorial import action_map,art_space,print_delta
        choice={'inventory':{'sky':['ridge'],'range':['a','b']},'focus':'sky/ridge',
                'connections':[{'at':'sky/ridge'},{'at':['sky/ridge','range/b']},{'at':'range/c'}]}
        self.assertEqual(action_map(choice),dict(visible={'sky/ridge':[1,2],'range/a':[],'range/b':[2]},unlocated=[3]))
        shares=art_space(choice,461)['visible']
        self.assertGreater(shares['sky/ridge']['share'],shares['range/b']['share'])
        self.assertAlmostEqual(sum(r['share']for r in shares.values()),100,delta=.2)
        data={'members':[['sky','ridge',0]],'groups':{'sky':[['t',50,50,'ridge'],['l']]}}
        self.assertEqual(print_delta(data,choice)['ink']['sky/ridge'],dict(text=['ridge'],geometry=1))

    def test_layers_at_print_scale_and_spare_frame_ink(self):
        from harness.pictorial import relief_layers
        from harness.iconography import Identity
        from harness.print_design import frame
        kit=Identity(STYLE);kit.role('seed','#284772')
        mark,=relief_layers(kit,'seed',10,20,140,30,[['M0 0 H100 V100 Q50 10 0 100Z','tone','ink',1]])
        self.assertEqual(mark[1],'M 10.0 20.0 H 150.0 V 50.0 Q 80.0 23.0 10.0 50.0 Z')
        self.assertEqual(mark[-1],1)
        self.assertRaises(ValueError,list,relief_layers(kit,'seed',10,20,140,30,[['M0 0 H200Z','tone','ink']]))
        self.assertLess(frame(STYLE,5,18,300,100,'Sites','#304554',clear=[155])[1][1],155)

    def test_inset_needs_visible_identical_source(self):
        from harness.pictorial import identify_insets,trim_empty_footer
        example={'states':['g'],'detail':'close','subjects':{'sites':[
            dict(group='g',role='blue',member='b'),dict(group='close',role='blue',member='echo')]},
            'links':[dict(source_object='g/b:R',target_object='close:L',group='edges')]}
        identify_insets(example,{'close':('g','echo')})
        self.assertEqual(example['subjects']['sites'][1]['sources'],['g/b'])
        example['links'][0]['source_object']='g/o:R'
        self.assertRaises(ValueError,identify_insets,example,{'close':('g','echo')})
        example['links']=[]
        self.assertRaises(ValueError,identify_insets,example,{'close':('g','echo')})
        case={'height':790,'groups':{'g':[['c',54,776,6,'#589233','none']]}}
        self.assertRaises(ValueError,trim_empty_footer,case,450,STYLE)
        case['groups']['g'][0][2]=740
        trim_empty_footer(case,450,STYLE)
        self.assertEqual(case['blank_footer_removed'],10)


    def test_unique_detail_and_run_in_heading(self):
        from harness.illustration import program
        from harness.atelier import margin_notes
        script="""role('actor','#207A5C',0)
carve('actor','M12 50Q12 10 52 10H91V90H12Z','M20 60L60 30L89 68')
member('a','inlet')
r(5,10,230,80,'#FFFFFF','#3D6784')
t(120,27,'Upper layer',11,'#223344','bold')
t(120,43,'Depth at rest',10,'#223344')
depict('actor',38,69,28)
member('b','outlet')
r(245,10,30,50,'#E0EEFF','#445566')
c(260,30,6,'#445566','none')
finish(100,'a','inlet','valve','open')"""
        info=dict(style=STYLE,layout=dict(width_pt=280))
        obj=program(script,{'a':['inlet'],'b':['outlet']},info,optical=True)
        self.assertEqual(obj['detail_member'],['a','inlet'])
        self.assertTrue(obj['clearance'][0]['run_in'])
        self.assertEqual(obj['groups']['a'][1][2],obj['groups']['a'][2][2])
        raw,_,_=draw(280,100,obj['groups'],STYLE,detail_range=obj['detail_range'])
        self.assertIn('id="memberDetail"',raw)
        labels=[dict(box=(20,90+i*14,170,100+i*14),pt=10,text=t)for i,t in enumerate(
           ('During the first step','a useful shape appears','inside the second stage','to explain the result'))]
        self.assertTrue(margin_notes(labels,310))
        self.assertFalse(margin_notes(labels[:2],310))


    def test_case_proofs_never_match_substrings_or_assume_equivalence(self):
        from harness.pictorial import case_book
        plan={'traces':[dict(id='tilt',symbols=['X1','Y','+5']),dict(id='level',symbols=['X10'])]}
        findings=case_book(plan,{'r/a':dict(text=['X10','Y=2']),'s/b':dict(text=['Y', 'X1','+5'])})
        self.assertEqual(findings[0]['visible_at'],{'X1':['s/b'],'Y':['r/a','s/b'],'+5':['s/b']})
        self.assertEqual(findings[1]['visible_at'],{'X10':['r/a']})
        self.assertNotIn('visible_at',plan['traces'][0])
        self.assertFalse(case_book({}))


class SurfaceTest(unittest.TestCase):
    @staticmethod
    def plate():
        return dict(ink='#222932',values={'k':'Lime'},
            forms={'leaf':dict(tile=0,color='#008469',shape='M2 87 Q3 18 94 5 Q100 90 2 87 Z',
                detail='M6 85 L90 9 M30 63 L28 42 M52 44 L71 46',inset='M12 77Q67 80 88 15L12 77Z')},
            layout={'down':[{'across':['Tree','Process']},'Result']},
            nodes=dict(Tree=dict(title='Vine',color='#016446',rows=[['@leaf:42','[A]'],['@leaf:25','[B]']]),
                Process=dict(title='Transform',color='#854428',rows=[['$k','->','~k'],['?In shade','&','water']]),
                Result=dict(title='Growth',color='#335069',rows=[['-Dry','->','@leaf:32','!New'] ])),
            edges=[['Tree/1','Process/1'],['Tree/2','Process/2'],['Process','Result']],
            focus='Tree',detail='Process',keys='colour',retention='vein')

    def test_surface_single_ink_and_local_mask(self):
        from harness.engraving import compose
        s=self.plate()
        data=compose(s,dict(style=STYLE,layout={'width_pt':385}))
        self.assertEqual(len(data['masks']),1)
        self.assertEqual(len(data['materials']),3)
        self.assertEqual(len(data['links']),3)
        raw,live,_=draw(385,data['height'],data['groups'],STYLE)
        self.assertEqual(live.count('>Lime<'),1)
        self.assertNotIn('~k',live)
        s['nodes']['Process']['rows'][0]=['~k']
        data=compose(s,dict(style=STYLE,layout={'width_pt':354}))
        self.assertNotIn('Lime',str(data))
        self.assertNotIn('Lime',draw(354,data['height'],data['groups'],STYLE)[1])

    def test_reroute_and_reflow_not_same_template(self):
        from harness.engraving import compose
        s=self.plate()
        s['layout']={'across':[{'down':['Tree','Result']},'Process']}
        for width in (238,355,480):
            d=compose(s,dict(style=STYLE,layout={'width_pt':width}))
            self.assertEqual(len(d['fields']),3)
            self.assertTrue(all(x+w<=width and y+h<=d['height'] for x,y,w,h in [r['bounds'] for r in d['fields']]))
            self.assertEqual(d,compose(s,dict(style=STYLE,layout={'width_pt':width})))
            draw(width,d['height'],d['groups'],STYLE)
            for i,r in enumerate(d['groups']['Connections'][:len(d['links'])]):
                self.assertEqual(r[3:5],d['ports']['e'+str(i)+'s'])
                self.assertEqual(r[-2:],d['ports']['e'+str(i)+'t'])

    def test_material_clipped_and_reversible(self):
        from harness.engraving import compose,material_print
        import fitz
        from pathlib import Path
        import tempfile
        data=compose(self.plate(),dict(style=STYLE,layout={'width_pt':385}))
        raw,live,_=draw(385,data['height'],data['groups'],STYLE)
        with tempfile.TemporaryDirectory() as folder:
            ink=Path(folder)/'swatch.png'
            with fitz.open()as doc:
                p=doc.new_page(width=512,height=512)
                p.draw_rect(p.rect,fill=(.2,.2,.3))
                p.get_pixmap().save(ink)
            with fitz.open(stream=raw.encode(),filetype='svg')as doc:
                source=doc.convert_to_pdf()
            with fitz.open(stream=source,filetype='pdf')as doc:
                before=doc[0].get_pixmap(dpi=180).tobytes('png')
            f={'figure.pdf':source,'drawing.json':data,'figure.svg':raw,'editable.svg':live,'figure.png':before}
            material_print(f,ink)
            self.assertEqual(f['native.png'],before)
            self.assertNotEqual(before,f['figure.png'])
            self.assertIn('<clipPath',f['editable.svg'])
            with fitz.open(stream=f['figure.pdf'],filetype='pdf')as doc:
                self.assertEqual(f['figure.png'],doc[0].get_pixmap(dpi=180).tobytes('png'))
            import io
            from PIL import Image,ImageChops,ImageDraw
            diff=ImageChops.difference(Image.open(io.BytesIO(f['figure.png'])),Image.open(io.BytesIO(before)))
            for m in data['materials']:
                x,y,w,h=m['box']
                b=[x*2.5-1,y*2.5-1,(x+w)*2.5+1,(y+h)*2.5+1]
                self.assertTrue(diff.crop(tuple(b)).getbbox())
                ImageDraw.Draw(diff).rectangle(b,fill='black')
            # MuPDF's transparent group changes RGB rounding by up to two levels.
            self.assertTrue(all(hi<=2 for lo,hi in diff.getextrema()))


    def test_explicit_neutral_value_and_annotation_leader(self):
        from harness.engraving import compose
        spec=self.plate()
        spec['values']['k']={'before':'Lime','replacement':'neutral'}
        spec['edges'][-1].extend(['#234567','reference'])
        info=dict(style=STYLE,layout={'width_pt':385})
        data=compose(spec,info)
        raw,live,_=draw(385,data['height'],data['groups'],STYLE)
        self.assertEqual(live.count('>Lime<'),1)
        self.assertEqual(live.count('>neutral<'),1)
        self.assertEqual(data['masks'][0]['replacement'],'neutral')
        self.assertEqual(data['groups']['Connections'][2][0],'l')
        self.assertEqual(data['groups']['Connections'][1][0],'a')
        self.assertEqual(data['links'][2]['kind'],'reference')

    def test_context_can_move_beside_operands_without_editing_ink(self):
        from harness.engraving import compose
        spec=self.plate()
        spec['nodes']['Result']['rows']=[['@leaf:40','Shade'],['A','->','!left'],['B','->','!right']]
        info=dict(style=STYLE,layout={'width_pt':385})
        old,new=[compose(spec,info,elastic=e)for e in (False,True)]
        def labels(scene):
            return [x[3] for obj in scene['groups'].values() for x in obj if x[0]=='t']
        self.assertEqual(labels(old),labels(new))
        self.assertLess(new['height'],old['height'])
        self.assertEqual(new['masks'][0]['node'],old['masks'][0]['node'])
        draw(385,new['height'],new['groups'],STYLE)


class ObjectHistoryTest(unittest.TestCase):
    @staticmethod
    def design():
        return dict(ink='#182A30',pieces={'first':['A','high','12'],'other':['B','mid'],'pair':['M','N']},
            forms={'leaf':dict(color='#297F68',shape='M1 90Q6 10 90 2Q95 83 1 90Z',detail='M2 89L90 4M52 41H72')},
            nodes={'before':dict(title='Inspect',color='#36665F',rows=[
                  {'use':'pair','op':'keep'},{'use':'other','op':'drop'},['@leaf:30','One']]),
                'edit':dict(title='Recode',color='#915218',rows=[{'use':'first','op':'replace','field':'high','to':'NA'},['#pair','&','#first']]),
                'result':dict(boundary='scope',title='Conclusion',color='#664D60',rows=[['#first','->','!known'],['@leaf:40','@leaf:27']])},
            edges=[['before','edit'],['edit/2','result/1']],focus='edit',detail='before',
            layouts=[{'down':[{'across':['before','edit']},'result']},{'across':['before',{'down':['edit','result']}]}])

    def test_trace_conservation_and_source_not_mutated(self):
        from harness.process_art import derive
        from copy import deepcopy
        spec=self.design();original=deepcopy(spec)
        result=derive(spec)
        self.assertEqual(spec,original)
        book=result['object_history']
        self.assertEqual(book['live']['pair'],['M','N'])
        self.assertNotIn('other',book['live'])
        self.assertEqual(book['original']['first'],['A','high','12'])
        self.assertNotIn('high',str(result['nodes']['result']))
        self.assertEqual(book['live']['first'],['A','~transition2','12'])
        self.assertEqual(result['values']['transition2']['replacement'],'NA')
        spec['nodes']['result']['rows'].append(['#other'])
        with self.assertRaisesRegex(ValueError,'live pieces'):derive(spec)

    def test_ambiguous_field_and_versioned_objects(self):
        from harness.process_art import derive
        s=self.design()
        s['nodes']['edit']['rows'][0]['as']='second'
        d=derive(s)['object_history']
        self.assertNotEqual(d['live']['first'],d['live']['second'])
        s['pieces']['first'].append('high')
        with self.assertRaisesRegex(ValueError,'one actual token'):derive(s)

    def test_no_panel_grid_and_physical_contacts(self):
        from harness.process_art import candidates
        s=self.design()
        for w in (313,454):
            choices=candidates(s,dict(style=STYLE,layout=dict(width_pt=w)))
            self.assertEqual(len(choices),2)
            for data in choices:
                _,svg,_=draw(w,data['height'],data['groups'],STYLE)
                self.assertEqual(svg.count('>high<'),1)
                self.assertEqual(svg.count('>NA<'),3)
                self.assertNotIn('>other<',svg)
                self.assertEqual(len(data['links']),2)
                for link in data['links']:
                    path=data['groups']['Connections'][link['row']]
                    self.assertEqual(path[3:5],data['ports'][link['source']])
                    self.assertEqual(path[-2:],data['ports'][link['target']])
                self.assertEqual(sum(bool(n.get('boundary')) for n in s['nodes'].values()),1)


    def test_script_comes_from_source(self):
        from harness.process_art import language
        self.assertIn('Latin',language({'text':{'7':'Methods with variables. '*12}}))
        self.assertNotIn('Latin',language({'text':{'5':'论文方法与结果'*35}}))

    def test_reused_rows_keep_first_reference_and_distinguish_same_prefix(self):
        from harness.process_art import compact,derive
        spec=self.design()
        spec['pieces']['other']=['A','low','13']
        spec['nodes']['before']['rows']=[dict(use='first'),dict(use='other'),dict(use='other',op='drop')]
        original=derive(spec);result=compact(original)
        self.assertEqual(original['object_history'],result['object_history'])
        self.assertEqual(result['nodes']['before']['rows'][1],['A','low','13'])
        self.assertEqual(result['nodes']['before']['rows'][2][:2],['A','low'])
        self.assertEqual(original['nodes']['before']['rows'][2][2],'13')

    def test_nonlayered_cycles_and_leaders(self):
        from harness.process_art import alternatives,connections
        from harness.pictorial import action_map
        spec=self.design()
        index=action_map(dict(connections=connections(spec),inventory={k:[k] for k in spec['nodes']}))
        self.assertFalse(index['unlocated'])
        self.assertEqual(index['visible']['edit/edit'],[1,2])
        spec['edges'].append(['result','before'])
        self.assertFalse(list(alternatives(spec)))
        spec['edges'][-1]=['before','result','#703055','reference']
        self.assertFalse(list(alternatives(spec)))

    def test_split_destinations_have_distinct_sockets_and_preserve_content(self):
        from harness.process_art import candidates,derive
        spec=self.design()
        spec['nodes']['before']['rows']=[['?state'],['!hot'],['!cold','->','low']]
        spec['edges']=[['before/2','edit'],['before/3','result']]
        spec['layouts']=[{'down':['before',{'across':['edit','result']}]}]
        orig=derive(spec)['object_history']
        data=candidates(spec,dict(style=STYLE,layout=dict(width_pt=450)),continuous=True)
        self.assertTrue(data)
        found=False
        for d in data:
            self.assertEqual(orig,d['object_history'])
            self.assertEqual(len(d['links']),2)
            if d['reflow'] is False:
                left,right=[d['ports'][l['source']] for l in d['links']]
                self.assertLess(left[0],right[0])
                self.assertEqual(left[1],right[1])
                found=True
                draw(450,d['height'],d['groups'],STYLE)
        self.assertTrue(found)


class VisualLanguageTest(unittest.TestCase):
    info=dict(style=STYLE,layout=dict(width_pt=350))
    def illustration(self):
        return dict(height=116,ink='#223544',palette={'shell':'#20639A','seed':'#CE5C30'},
            nodes={'inlet':[['show','item',48,34],['t',48,93,'First',11,'$shell']],
                   'outlet':[['replace','item',236,34,'core',[['c',0,0,7,'$seed','none']]],
                             ['t',236,93,'Second',11,'$seed']]},
            pieces={'item':dict(skin=[['d','M-26 0Q-16 -45 29 -6Q4 36 -26 0Z','$shell/18','$shell',1.3]],
                     core=[['c',0,0,10,'$shell','#FFFFFF']])},
            edges=[['inlet','outlet',[77,34,208,34]]],focus='outlet',detail='inlet')

    def test_identity_and_recolour(self):
        from harness.visual_language import compile_art,swatch,revise
        s=self.illustration()
        d=compile_art(s,self.info,{})
        self.assertEqual(swatch('$seed',s['palette']),'#CE5C30')
        self.assertEqual(swatch('$seed/0',s['palette']),'#FFFFFF')
        with self.assertRaises(ValueError):swatch('$seed/110',s['palette'])
        old,new=d['object_history']['actions']
        self.assertEqual(old['result']['skin'],new['result']['skin'])
        self.assertEqual(old['result']['core'][0][3],10)
        self.assertEqual(new['result']['core'][0][3],7)
        self.assertNotEqual(d['groups']['outlet'][0][1],d['groups']['inlet'][0][1])
        changed=revise(s,dict(palette=dict(seed='#FFCC00')))
        self.assertEqual(changed['palette']['shell'],s['palette']['shell'])
        self.assertNotEqual(changed['palette']['seed'],s['palette']['seed'])
        self.assertEqual(d['ports']['e0t'],[208,34])
        self.assertEqual(d['groups']['Connections'][0][3:],[77,34,208,34])
        draw(350,d['height'],d['groups'],STYLE)

    def test_editor_sees_invalid_first_layout(self):
        from harness.visual_language import rough,compile_art
        s=self.illustration()
        s['nodes']['outlet'].append(['t',238,93,'Long overlap',12,'$seed'])
        d=compile_art(s,self.info,{})
        with self.assertRaisesRegex(ValueError,'overlap'):draw(350,d['height'],d['groups'],STYLE)
        self.assertTrue(rough(s,self.info,{}).startswith(b'\x89PNG'))

    def test_actual_study_and_clip(self):
        from harness.visual_language import catalog,compile_art,transform_path
        row=['d','M2 2 L24 2 L24 21 Z','#202020','none',1]
        bank=catalog([[row],[],[]])
        s=self.illustration()
        s['nodes']['outlet']+=[['borrow','A1',63,66,1.1],['image',0,90,5,21]]
        d=compile_art(s,self.info,bank)
        self.assertEqual(len(d['design']['contours']),1)
        self.assertFalse(d['spots'])
        live=compile_art(s,self.info,bank,True)
        self.assertEqual(live['groups'],d['groups'])
        self.assertEqual(live['spots'],[[0,90,5,21,21]])
        self.assertEqual(transform_path('M0 4h3V5',2,4,2),'M 2.0 12.0 h 6.0 V 14.0')

    def test_cut_off_is_absent(self):
        from harness.visual_language import compile_art
        s=self.illustration()
        s['nodes']['inlet'][0][0]='drop'
        with self.assertRaisesRegex(ValueError,'unavailable'):compile_art(s,self.info,{})

    def test_true_interval_and_coordinates(self):
        from harness.visual_language import compile_art,project
        s=self.illustration()
        s['nodes']['inlet']+=[['scale','x',-1,1,40,20,120,20],
             ['span','x',-.5,.25,'$seed',3],['at','x',0,[['c',0,0,2,'$shell','none']]]]
        d=compile_art(s,self.info,{})
        self.assertEqual(d['groups']['inlet'][-1][1:3],[80,20])
        self.assertEqual(d['groups']['inlet'][-2][3:],[60,20,90,20])
        self.assertEqual(project([10,0,0,100,0,0],4),(0,40))
        with self.assertRaises(ValueError):project([0,1,1,2,3,4],2)

    def test_actual_filter_and_field_mask_do_not_overlay_hidden_glyphs(self):
        from harness.visual_language import compile_art
        s=self.illustration()
        s['pieces']['item'].update(rate=[['t',0,15,'PRIVATE',11,'$shell']],detour=[['t',0,25,'obsolete',10,'$shell']])
        s['nodes']['outlet']=[['select','item',143,34,['skin','core','rate']]]
        s['nodes']['tail']=[['veil','item',239,34,'rate','$shell']]
        s['nodes']['end']=[['show','item',301,34]]
        d=compile_art(s,self.info,{})
        last=d['object_history']['live']['item']
        self.assertNotIn('detour',last)
        self.assertEqual(last['core'],s['pieces']['item']['core'])
        self.assertNotIn('PRIVATE',str(last))
        self.assertNotIn('obsolete',str(d['groups']['outlet']))
        for k in ('tail','end'):
            _,svg,_=draw(350,116,{k:d['groups'][k]+[['t',55,86,'After',11,'#222222']]},STYLE)
            self.assertNotIn('PRIVATE',svg)
            self.assertNotIn('obsolete',svg)
        s['nodes']['end']=[['select','item',310,30,['detour']]]
        with self.assertRaisesRegex(ValueError,'existing named'):compile_art(s,self.info,{})

    def test_crossing_respects_a_visible_joint(self):
        from harness.visual_language import crossovers
        lines=[['a','#112233',1,0,30,60,30],['a','#772222',1,30,0,30,65]]
        self.assertEqual(len(crossovers({'p':lines},[])[1]),1)
        lines.append(['c',30,30,2,'#224466','none'])
        self.assertFalse(crossovers({'p':lines},[])[1])

    def test_only_changed_fragments_and_historical_render(self):
        from harness.visual_language import compile_art
        s=self.illustration()
        s['pieces']['item']['core']=[['t',0,17,'A 68 mm',10,'$shell']]
        s['nodes']['outlet'][0][5]=[['t',0,17,'A 59 mm',10,'$seed']]
        d=compile_art(s,self.info,{})
        self.assertEqual([k['range'] for k in d['design']['differences']],[[2,4],[2,4]])
        old=compile_art(s,self.info,{},edition=1)
        self.assertNotIn('differences',old['design'])
        for k in ('inlet','outlet'):
            self.assertEqual([m for m in old['groups'][k] if m[0]=='t'],[m for m in d['groups'][k] if m[0]=='t'])
        self.assertEqual(old['ports'],d['ports'])

    def test_evidence_combines_neighboring_ranges_without_losing_later_stage(self):
        from harness.visual_language import source_spread,storyboard
        info={'text':{'1':'start evidence. '+('short science '*70)+'later event.', '2':'next destination.'}}
        facts=[dict(page=1,quote='start evidence',rule='keep',owner='set',effect='seen',next='edit')]*3+[dict(page=2,quote='next destination',rule='publish')]
        s=source_spread(info,facts,240)
        self.assertLessEqual(len(s),240)
        self.assertEqual(s.count('start evidence'),1)
        self.assertIn('next destination',s)
        self.assertIn('seen',storyboard({'facts':facts,'ideas':['a','b','c']},{}))


class CreativeDirectionTest(unittest.TestCase):
    def study(self):
        return dict(studies=[[['c',20,20,11,'#a23411','none'],['t',18,19,'content',11,'#222222'],
                        ['l','#202020',1,20,14,24,21],['a','#202020',1,37,12,55,14]],[],[]],
                    atelier=dict(motifs=dict(seed=dict(study='A',marks=[1,2,3,4])),medium='linework',spots=[]))

    def blob(self):
        import fitz
        with fitz.open() as f:
            p=f.new_page(width=600,height=600)
            for x,y in ((0,0),(300,0),(0,300),(300,300)):
                p.draw_rect([x+60,y+90,x+240,y+210],color=None,fill=(.75,.4,.2))
            return p.get_pixmap().tobytes('png')

    def test_lift_keeps_strokes_not_type_or_connections(self):
        from harness.art_direction import lift,motifs
        seed=motifs(self.study())['seed']
        self.assertEqual([a[0] for a in seed['items']],['c','l'])
        copy=lift(seed,110,12,50)
        self.assertAlmostEqual(copy[0][1],135,places=2)
        self.assertAlmostEqual(copy[1][3],135,places=2)
        self.assertEqual(seed['items'][0][1],20)
        self.assertTrue(23<copy[0][3]<26)

    def test_registration_respects_material_aspect_and_measured_crop(self):
        from harness.art_direction import palette_and_bounds,fit_subject
        tiles=palette_and_bounds(self.blob())
        for i,sample in enumerate(tiles):
            self.assertAlmostEqual(sample['aspect'],1.5,delta=.08)
            box,m=fit_subject(i,[30,10,60,80],tiles)
            self.assertAlmostEqual(box[2],60)
            self.assertAlmostEqual(box[3],40,delta=2)
            a,b,c,d=sample['crop']
            self.assertAlmostEqual(m[0]+a*m[2],box[0])
            self.assertAlmostEqual(m[1]+b*m[3],box[1])
            self.assertAlmostEqual((c-a)*m[2],box[2])
            self.assertTrue(sample['inks'])

    def test_no_generation_when_disabled(self):
        from unittest.mock import patch
        from harness.art_direction import workshop
        with patch('harness.concept_art.commission') as gen:
            self.assertIn('motifs.json',workshop(None,self.study(),False))
            gen.assert_not_called()

    def test_selection_can_see_measured_source_before_paint(self):
        from unittest.mock import patch
        from harness.art_direction import workshop
        from pathlib import Path
        packet={'commission.json':{'status':'available'},'sheet.png':self.blob()}
        with patch('harness.concept_art.commission',return_value=packet) as gen:
            full=workshop(Path('/unused'),self.study(),True)
            gen.assert_called_once()
            self.assertEqual(full['sheet.png'],packet['sheet.png'])
            self.assertEqual(len(full['registration.json']),4)

    def test_editor_reproduces_shared_art_and_generated_layer_is_removable(self):
        from harness.art_direction import motifs,palette_and_bounds
        from harness.visual_language import compile_art
        spec=VisualLanguageTest().illustration()
        spec['nodes']['inlet'].extend([['lift','seed',106,40,22],['image',3,156,12,60,70]])
        bank={'_motifs':motifs(self.study()),'_samples':palette_and_bounds(self.blob())}
        a=compile_art(spec,VisualLanguageTest.info,bank,True,edition=3)
        b=compile_art(spec,VisualLanguageTest.info,bank,False,edition=3)
        self.assertEqual(a['groups'],b['groups'])
        self.assertEqual(a['object_history'],b['object_history'])
        self.assertEqual(a['direction']['motifs_used'],1)
        self.assertEqual(a['direction']['painted_parts'],1)
        self.assertFalse(b['materials'])
        self.assertAlmostEqual(a['materials'][0]['box'][3],40,delta=2)
        self.assertEqual(len(a['materials'][0]['registration']),4)


    def test_inline_pair_does_not_shrink_or_delete_values(self):
        from harness.art_direction import align_fields
        rows=[['r',45,10,190,34,'#FFFFFF','#223344',2],
              ['t',140,23,'sample one of six',10,'#123456'],['t',140,39,'sample two of six',10,'#123456']]
        info=dict(layout=dict(width_pt=300),style=STYLE)
        self.assertEqual(len(align_fields({'g':rows},info,300)),2)
        self.assertEqual(rows[1][3:],['sample one of six',10,'#123456'])
        self.assertLess(rows[1][1],rows[2][1])
        self.assertEqual([row[0] for row in rows], ['r', 't', 't'])
        draw(300,300,{'g':rows},STYLE)

    def test_field_reflow_does_not_displace_routes_or_touch_other_art(self):
        from harness.art_direction import align_fields
        rows=[['r',45,10,190,34,'#FFFFFF','#223344',2],
              ['t',140,23,'sample one of six',10,'#123456'],['t',140,39,'sample two of six',10,'#123456'],
              ['a','#124444',1,10,30,45,30]]
        info=dict(layout=dict(width_pt=300),style=STYLE)
        self.assertFalse(align_fields({'g':rows},info,300))
        self.assertEqual(rows[1][1],rows[2][1])

    def test_only_matching_public_editor_output_is_restorable(self):
        from harness.art_direction import saved_reply
        from pathlib import Path
        import hashlib,tempfile,json,uuid
        sid=str(uuid.uuid4())
        ans='{"edits":{"height":205}}'
        with tempfile.TemporaryDirectory() as folder:
            record=dict(role='canvas1',thread=sid,response=hashlib.sha256(ans.encode()).hexdigest())
            f=Path(folder)/(sid+'.jsonl')
            f.write_text(json.dumps(dict(type='event_msg',payload=dict(type='task_complete',last_agent_message=ans))))
            self.assertEqual(saved_reply(Path(folder),record),ans)
            f.write_text(f.read_text().replace('205','206'))
            with self.assertRaises(ValueError):saved_reply(Path(folder),record)

    def test_sheet_level_veto_and_individual_acceptance(self):
        from harness.concept_art import approved_views
        views=[dict(tile=i,usable=i in (0,2),inspection='view '+str(i)) for i in range(4)]
        review=dict(usable=True,inspection='isolated entire shapes',views=views)
        self.assertEqual(approved_views(review),[0,2])
        self.assertFalse(approved_views(dict(review,usable=False)))
        self.assertFalse(approved_views(dict(review,views=views[:3])))
        self.assertFalse(approved_views(dict(review,views=views[:3]+[views[0]])))
        self.assertFalse(approved_views(dict(review,views=views[:3]+[dict(views[3],inspection='')])))

    def test_rejected_view_has_no_colour_and_no_position(self):
        from harness.art_direction import available_paint
        from harness.visual_language import compile_art
        obs=[dict(tile=i,usable=i==2,inspection='view '+str(i)) for i in range(4)]
        rec=dict(status='available',inspection='clean',approved_views=[2],observations=obs)
        bank={'_samples':available_paint(self.blob(),rec)}
        self.assertIsNone(bank['_samples'][0])
        spec=VisualLanguageTest().illustration()
        spec['nodes']['inlet']+=[['image',0,109,20,35,45],['image',2,158,20,45,53]]
        result=compile_art(spec,VisualLanguageTest.info,bank,True,edition=4)
        self.assertEqual([m['tile'] for m in result['materials']],[2])
        with self.assertRaises(ValueError):available_paint(self.blob(),dict(rec,approved_views=[0,2]))

class TransferTests(unittest.TestCase):
    info=VisualLanguageTest.info

    def test_original_fragments_and_authored_selection(self):
        from harness.visual_studies import handoff,plate
        self.assertEqual(plate(),plate())
        blank=handoff(dict(atelier={}))
        self.assertEqual(blank,{'principles.json':{}})
        take=handoff(dict(atelier=dict(lessons=['gap','lens','gap','bad'])))
        self.assertEqual(take['fragments.png'],plate(['gap','lens']))
        self.assertNotEqual(plate(['lens','gap']),take['fragments.png'])
        self.assertEqual(list(take['principles.json']),['gap','lens'])
        self.assertNotIn('fragments.png',handoff({'atelier':{'lessons':'contact'}}))

    def test_shifted_subset_preserves_coordinates_not_rank(self):
        from harness.visual_language import compile_art
        s=VisualLanguageTest().illustration()
        s['pieces']={k:{'root':[['c',0,0,4+i,'$shell','none']]} for i,k in enumerate('abc')}
        s['nodes']={'inlet':[['register','axis',15,24,25,5,list('abc')]],
                 'outlet':[['subset','axis',177,50,['c','a'],[['l','#323232',1,-3,0,3,0]]]]}
        s['edges']=[]
        d=compile_art(s,self.info,{},edition=5)
        self.assertEqual([m[1:4] for m in d['groups']['outlet'] if m[0]=='c'],[[177,50,4],[227,60,6]])
        self.assertEqual(d['groups']['outlet'][1][3:],[199,55,205,55])
        self.assertEqual(len(d['design']['views']),2)
        s['nodes']['outlet'][0][4]=['d']
        with self.assertRaises(ValueError):compile_art(s,self.info,{},edition=5)

    def test_enlarged_detail_has_only_live_fields(self):
        from harness.visual_language import compile_art
        s=VisualLanguageTest().illustration()
        s['pieces']['item']['word']=[['t',0,1,'secret',11,'$shell']]
        s['nodes']['outlet']=[['veil','item',150,34,'word','$shell'],
                              ['echo','item',254,40,1.4,['word','core']]]
        s['edges']=[]
        d=compile_art(s,self.info,{},edition=5)
        self.assertNotIn('secret',str(d['groups']['outlet']))
        self.assertIn('secret',str(d['groups']['inlet']))
        self.assertEqual([m[3] for m in d['groups']['outlet'] if m[0]=='c'],[10,14])
        s['nodes']['outlet'][0]=['drop','item',150,34]
        with self.assertRaises(ValueError):compile_art(s,self.info,{},edition=5)

    def test_study_part_in_a_reused_object(self):
        from harness.art_direction import motifs
        from harness.visual_language import compile_art
        s=VisualLanguageTest().illustration()
        s['pieces']['item']['detail']=[['lift','seed',-8,-8,16]]
        art=compile_art(s,self.info,{'_motifs':motifs(CreativeDirectionTest().study())},edition=5)
        self.assertEqual([m['ref'] for m in art['lifted']],['seed','seed'])
        self.assertNotIn('content',str(art['groups']))

    def test_empty_view_is_distinct_from_deletion(self):
        from harness.visual_language import compile_art
        s=VisualLanguageTest().illustration()
        s['nodes']['inlet']=[['register','set',41,37,9,0,['item']]]
        s['nodes']['outlet']=[['subset','set',160,32,[],[['c',0,0,9,'none','none']]],
                              ['show','item',240,36]]
        s['edges']=[]
        d=compile_art(s,self.info,{},edition=5)
        self.assertEqual(d['groups']['outlet'][-1][1:3],[240,36])
        s['nodes']['outlet'][0][-1]=[['t',0,1,'extra',10,'$shell']]
        with self.assertRaises(ValueError):compile_art(s,self.info,{},edition=5)

    def test_custom_author_terms_and_closeup(self):
        from harness.visual_studies import handoff
        study=CreativeDirectionTest().study()
        study['atelier']['lessons']=['unfold','gap','local aperture']
        f=handoff(study,6)
        self.assertEqual(f['invention.json']['authored'],study['atelier']['lessons'])
        self.assertEqual(f['invention.json']['references'],['gap'])
        self.assertEqual(list(f['authors.json'].values()),['seed'])
        self.assertEqual(f['authors.png'],handoff(study,6)['authors.png'])
        self.assertNotIn('authors.png',handoff(study,5))

    def test_editor_sees_real_state_evidence(self):
        from harness.visual_studies import comparison
        s=VisualLanguageTest().illustration()
        a=comparison(s,self.info,{},6)
        self.assertTrue(a.startswith(b'\x89PNG'))
        self.assertEqual(a,comparison(s,self.info,{},6))
        self.assertIsNone(comparison(s,self.info,{},5))
        s['nodes']['outlet'][0][-1][0][3]=3
        self.assertNotEqual(a,comparison(s,self.info,{},6))
        s['nodes']['outlet'][0]=['show','item',222,33]
        self.assertIsNone(comparison(s,self.info,{},6))

    def test_wire_clearance_protects_bound_operands(self):
        from harness.visual_studies import clear_leaders
        import copy
        groups={'specimen':[['r',10,40,118,40,'#dceeea','#29244a',0],
                            ['t',68,34,'Intake',10,'#223344']],
                'links':[['a','#112233',1,68,5,68,40]]}
        before=copy.deepcopy(groups)
        self.assertFalse(clear_leaders(groups,[dict(node='specimen',marks=[0,2])],[],self.info,100))
        self.assertEqual(groups,before)
        self.assertEqual(len(clear_leaders(groups,[],[],self.info,100)),1)
        self.assertEqual(groups['links'],before['links'])
        self.assertEqual(groups['specimen'][1][3:],before['specimen'][1][3:])
        draw(350,100,groups,STYLE)

    def test_rough_composite_is_the_actual_commission(self):
        from harness.visual_language import rough
        from harness.art_direction import palette_and_bounds
        s=VisualLanguageTest().illustration()
        s['nodes']['inlet'].append(['image',1,105,30,32,32])
        blob=CreativeDirectionTest().blob()
        bank={'_samples':palette_and_bounds(blob)}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'art.png'
            path.write_bytes(blob)
            painted=rough(s,self.info,bank,edition=6,sheet=path)
            self.assertEqual(painted,rough(s,self.info,bank,edition=6,sheet=path))
            self.assertNotEqual(painted,rough(s,self.info,bank,edition=6))
            self.assertEqual(rough(s,self.info,bank,edition=5),rough(s,self.info,bank,edition=5,sheet=path))

class SpatialArrangementTests(unittest.TestCase):
    info=dict(style=STYLE,layout=dict(width_pt=310))

    def specimen(self):
        return dict(ink='#123144',nodes={
            'seed':[['c',31,31,28,'#DAEAD4','#257060'],['c',31,31,7,'#257060','none']],
            'mid':[['d','M0 0H63L90 31L63 62H0Z','#FFEEC1','#433326',1],
                   ['l','#91522a',2,10,22,43,22],['l','#91522a',2,10,34,32,34]],
            'out':[['r',0,0,72,62,'#E2F2FA','#154560',2],['c',35,31,16,'#167779','none']]},
            edges=[['seed','mid'],['mid','out']],focus='seed',detail='out',
            flow={'walks':[['seed','mid','out']],'scopes':[{'members':['seed','mid'],'title':'Uptake'}]})

    def test_actual_measured_alternatives(self):
        from harness.spatial import assemble,arrange,montage
        m=arrange(self.specimen(),self.info,{},False)
        self.assertGreaterEqual(len(m[2]),2)
        self.assertTrue(montage(m,self.info).startswith(b'\x89PNG'))
        d=assemble(m);space=d['design']['space']
        self.assertLessEqual(space['choices'][0]['cost'],space['choices'][1]['cost'])
        self.assertGreater(space['choices'][0]['content_fraction'],0)
        self.assertEqual(d['groups']['seed'][0][3],28)
        self.assertEqual(space['walks'],[['seed','mid','out']])
        self.assertNotIn('ScopeFrames',d['states'])
        self.assertTrue(d['groups']['ScopeFrames'])
        for e in d['links']:
            m=d['groups']['Connections'][e['row']]
            self.assertEqual([m[3:5],m[-2:]],[d['ports'][e['source']],d['ports'][e['target']]])
        draw(310,d['height'],d['groups'],STYLE)

    def test_frame_holes_and_contour_contacts(self):
        from harness.spatial import boundary
        profile,at=boundary(self.specimen()['nodes']['seed'],[3,3,59,59],STYLE)
        self.assertIsNone(at('L',1))
        self.assertGreater(at('L',9)[1],10)
        for _,x,y in profile:self.assertAlmostEqual(((x-31)**2+(y-31)**2)**.5,28,delta=.2)
        _,contact=boundary(self.specimen()['nodes']['mid'],[0,0,90,62],STYLE)
        self.assertAlmostEqual(contact('R',15.5)[1],76.5,places=2)

    def test_different_span_and_no_fake_ports(self):
        from harness.spatial import assemble,arrange
        s=self.specimen()
        s['flow']['ports']={'seed/wrong':['R',31,31]}
        s['edges'][0][0]='seed/wrong'
        with self.assertRaisesRegex(ValueError,'touch exposed ink'):arrange(s,self.info,{},False)
        s['flow']['ports']={'seed/wrong':['R',59,31]}
        a=arrange(s,self.info,{},False)
        s['flow']['scopes']=[]
        narrow=arrange(s,dict(self.info,layout={'width_pt':185}),{},False)
        self.assertGreater(assemble(narrow)['height'],assemble(a)['height'])
        self.assertEqual(assemble(narrow)['groups']['seed'][0][3],28)

    def test_reference_cannot_invent_flow(self):
        from harness.spatial import topology
        s=self.specimen()
        s['edges'][1].extend(['#345555','reference'])
        with self.assertRaisesRegex(ValueError,'Unconnected'):topology(s)

    def test_one_copy_per_state_and_budget(self):
        from harness.spatial import arrange
        s=self.specimen()
        s['flow']['height_pt']=52
        with self.assertRaisesRegex(ValueError,'No fit'):arrange(s,self.info,{},False)
        s['flow']['scopes'].append(dict(members=['seed']))
        with self.assertRaisesRegex(ValueError,'disjoint'):arrange(s,self.info,{},False)

    def test_action_chronology_not_placement_order(self):
        from harness.visual_language import compile_art
        s=VisualLanguageTest().illustration()
        s['flow']={'order':['outlet','inlet']}
        s['edges']=[['inlet','outlet']]
        a=compile_art(s,self.info,{},edition=7)
        self.assertEqual(a['object_history']['live']['item']['core'][0][3],7)
        self.assertEqual([x['op'] for x in a['object_history']['actions']],['show','replace'])
        self.assertEqual(a['groups']['outlet'][1][3],7)
        self.assertEqual(a['groups']['inlet'][1][3],10)

    def test_measured_blank(self):
        from harness.spatial import empty_area
        self.assertEqual(empty_area([(0,0,20,30),(80,0,20,30)],100,30),.60)
        self.assertEqual(empty_area([(0,0,100,30)],100,30),0)

    def test_local_comparison_and_edit(self):
        from harness.spatial import proof
        from harness.visual_language import revise,compile_art
        s=self.specimen()
        self.assertTrue(proof(s,self.info,{}))
        self.assertEqual(compile_art(revise(s,{'take':1}),self.info,{},edition=7)['design']['space']['selected'],1)
        self.assertNotIn('take',s)

class LocalDetailTests(unittest.TestCase):
    info=SpatialArrangementTests.info

    def specimen(self):
        s=SpatialArrangementTests().specimen()
        s.update(palette={'edge':'#165273'},hand={'types':{'term':[10,'$edge','bold']},
            'forms':{'grain':[['c',0,0,5,'$edge','none'],['d','M-2 0H2','none','#FFFFFF',1]]}},
            details={'transfer':{'shows':'One part of a paired sample passes','source':[1],
              'marks':[['stamp','grain',5,5],['type','term',24,9,'Fe']]}})
        s['nodes']['mid'].append(['unfold','transfer',10,70])
        return s
    def compile(self,s):
        from harness.visual_language import compile_art
        return compile_art(s,self.info,{'_facts':[19]},edition=8)

    def test_local_ink_is_measured_with_owner(self):
        d=self.compile(self.specimen())
        self.assertEqual(d['design']['studies']['transfer']['source'],[dict(fact=1,page=19)])
        self.assertEqual(d['design']['studies']['transfer']['owner'],'mid')
        self.assertGreater(d['design']['space']['positions']['mid'][3],75)
        self.assertEqual(d['groups']['mid'][-1][3:],['Fe',10,'#165273','bold'])
        self.assertEqual(len(d['links']),2)
        self.assertEqual(d['states'],['seed','mid','out'])
        self.assertNotIn('paired sample',json.dumps(d['groups']))
        draw(310,d['height'],d['groups'],STYLE)

    def test_local_operations_share_live_state_and_coordinates(self):
        s=self.specimen()
        s['pieces']={'grain':{'centre':[['c',4,4,3,'$edge','none']],'shell':[['c',4,4,4,'none','$edge']]}}
        s['details']['transfer']['marks']=[['show','grain',5,1],['select','grain',25,1,['centre']]]
        s['nodes']['out'].append(['show','grain',10,45])
        d=self.compile(s)
        acts=d['object_history']['actions']
        self.assertEqual([a['op'] for a in acts],['show','select','show'])
        self.assertAlmostEqual(acts[1]['position'][0]-acts[0]['position'][0],20)
        self.assertEqual(list(acts[2]['result']),['centre'])

    def test_same_paper_vocabulary_is_decoupled_from_layout(self):
        from harness.detail_art import inherit,library
        s=self.specimen()
        asset=library(s,'doc')
        self.assertEqual(set(asset),{'version','source','ink','palette','hand'})
        self.assertNotIn('transfer',json.dumps(asset))
        fresh={'nodes':{'alternate':[]},'palette':{'new':'#123987'}}
        new=inherit(fresh,asset,'doc')
        self.assertEqual(new['nodes'],fresh['nodes'])
        self.assertEqual(new['palette']['edge'],'#165273')
        self.assertEqual(new['palette']['new'],'#123987')
        self.assertNotIn('edge',fresh['palette'])
        for trial,lib,doc in [(fresh,asset,'other'),({'palette':{'edge':'#ABCDEF'}},asset,'doc'),
                              (fresh,dict(asset,nodes=s['nodes']),'doc')]:
            with self.assertRaises(ValueError):inherit(trial,lib,doc)

    def test_no_text_or_fact_operations_in_reusable_strokes(self):
        from harness.detail_art import library
        for op in ('t','unfold','select','image','a'):
            s=self.specimen()
            s['hand']['forms']['grain']=[[op,0,0,'evidence']]
            with self.assertRaises(ValueError):library(s,'doc')

    def test_local_cleanup_keeps_other_styles(self):
        from harness.visual_language import revise
        s=self.specimen()
        s['take']=2
        note=dict(s['details']['transfer'],source='Section 4',marks=[['type','term',17,10,'Cu']])
        result=revise(s,{'details':{'transfer':note},'hand':{'types':{'alt':[11,'$edge','serif']}}})
        self.assertNotIn('take',result)
        self.assertEqual(result['hand']['forms'],s['hand']['forms'])
        self.assertEqual(result['hand']['types']['term'],s['hand']['types']['term'])
        self.assertEqual(s['details']['transfer']['source'],[1])
        self.assertEqual(self.compile(result)['groups']['mid'][-1][3],'Cu')

    def test_credit_and_study_placement(self):
        for key in ['unknown','duplicate','omitted','nested']:
            s=self.specimen()
            if key=='unknown':s['details']['transfer']['source']=[2]
            if key=='duplicate':s['nodes']['out'].append(s['nodes']['mid'][-1])
            if key=='omitted':s['nodes']['mid'].pop()
            if key=='nested':s['details']['transfer']['marks']=[s['nodes']['mid'][-1]]
            with self.subTest(key=key),self.assertRaises(ValueError):self.compile(s)

    def test_trace_preserves_interleaved_owners(self):
        from harness.detail_art import trace
        study=dict(ideas=['a','b','c'],facts=[dict(owner=k,page=8,rule='r') for k in ['a','b','a','b','c']])
        packet=json.loads(trace(study,{}))
        self.assertEqual(packet['shared_owners'],[[1,3],[2,4]])
        self.assertEqual([r[0] for r in packet['trace']],[1,2,3,4,5])

    def test_old_scene_prints_unchanged(self):
        from harness.visual_language import compile_art
        s=SpatialArrangementTests().specimen()
        self.assertEqual(compile_art(s,self.info,{},edition=7),self.compile(s))

class MechanismDepthTests(unittest.TestCase):
    info=SpatialArrangementTests.info

    def paper(self):
        facts=[dict(page=1,owner='population',quote=q,rule='sample a population',
                    effect='keep the selected identities',next='detector')
               for q in ['the first sample','the last sample','eligible members']]
        return dict(facts=facts,atelier=dict(depth=dict(sample=[[1,2,3],'available points','select on the same axis','retained points'])))

    def board(self):
        from harness.mechanism_depth import context
        s=SpatialArrangementTests().specimen()
        s['pieces']={k:{'point':[['c',0,0,4,'#335577','none']]} for k in 'abc'}
        s['nodes']['mid'].append(['unfold','sample',10,70])
        s['details']={'sample':{'marks':[['sift','cells',17,0,list('abc'),[0,0],
             [0,15,list('ac'),[['c',0,0,4,'none','#678899']]],[0,30,['c']]]]}}
        return s,context(self.paper())

    def compile(self,s,b):
        from harness.visual_language import compile_art
        return compile_art(s,self.info,b,edition=9)

    def test_evidence_not_just_citations(self):
        from harness.mechanism_depth import context
        s=self.paper()
        manuscript={'text':{'1':'the first sample the last sample eligible members'}}
        self.assertEqual(context(s,manuscript)['_facts'],[1,1,1])
        s['facts'][1]['quote']='an invented claim'
        with self.assertRaisesRegex(ValueError,'Unknown manuscript'):context(s,manuscript)

    def test_precomposition_omission(self):
        from harness.mechanism_depth import plan
        for ids in [[1,2],[1,2,4],[True,2,3],[1,2,3,3]]:
            s=self.paper()
            s['atelier']['depth']['sample'][0]=ids
            with self.assertRaises(ValueError):plan(s)
        with self.assertRaises(ValueError):plan(dict(facts=self.paper()['facts']))

    def test_same_origin_three_phases(self):
        s,b=self.board()
        d=self.compile(s,b)
        m=d['design']['studies']['sample']
        self.assertEqual((m['owner'],m['after']),('mid','retained points'))
        self.assertEqual([q['fact'] for q in m['source']],[1,2,3])
        self.assertEqual([q[1] for q in d['design']['views']],['register','subset','subset'])
        acts=d['object_history']['actions']
        self.assertEqual([a['source']for a in acts],list('abcacc'))
        self.assertEqual(len(set(a['position'][0]for a in acts if a['source']=='c')),1)
        self.assertEqual(acts[-1]['position'][1]-acts[2]['position'][1],30)
        self.assertEqual(len(d['links']),2)
        draw(310,d['height'],d['groups'],STYLE)

    def test_no_reintroduction_within_selection(self):
        s,b=self.board()
        s['details']['sample']['marks'][0][-1][2]=['b']
        with self.assertRaisesRegex(ValueError,'restore'):self.compile(s,b)

    def test_text_is_not_a_local_operation(self):
        for rows in [[['t',10,5,'Sample',10,'#224466']], [['a','#112233',1,0,0,35,0]]]:
            s,b=self.board()
            s['details']['sample']['marks']=rows
            with self.assertRaisesRegex(ValueError,'visible operation'):self.compile(s,b)

    def test_editor_cannot_discard_plan_or_change_evidence(self):
        from harness.visual_language import revise
        s,b=self.board()
        altered=revise(s,{'details':{'sample':dict(s['details']['sample'],source=[1])}})
        with self.assertRaisesRegex(ValueError,'Changed evidence'):self.compile(altered,b)
        s.pop('details')
        with self.assertRaisesRegex(ValueError,'Missing internal'):self.compile(s,b)

    def test_turn_preserves_colocated_parts(self):
        s,b=self.board()
        s['pieces']['a']['word']=[['t',13,3,'Fe',10,'#112233']]
        s['details']['sample']['marks']=[['turn','a',0,0,35,0,'veil','word','#123456']]
        d=self.compile(s,b)
        old,new=d['object_history']['actions']
        self.assertEqual(old['result']['point'],new['result']['point'])
        self.assertNotIn('Fe',json.dumps(new['result']))
        self.assertEqual(new['position'][0]-old['position'][0],35)

    def test_no_after_the_fact_blind_evidence(self):
        from harness.mechanism_depth import reconcile,plan
        depth=plan(self.paper())
        first={'recall':'The points a and c stay in their columns.'}
        for row in [[],['Different points','in the matrix',True],['','missing',False],['','unchanged',True]]:
            with self.assertRaises(ValueError):reconcile(dict(decision='PASS',mechanisms={'sample':row}),depth,first)
        reconcile(dict(decision='REVISE',mechanisms={'sample':['','missing',False]}),depth,first)
        reconcile(dict(decision='PASS',mechanisms={'sample':['points a and c','same columns',True]}),depth,first)
        with self.assertRaises(ValueError):reconcile(dict(decision='PASS',mechanisms={}),depth,first)
        reconcile(dict(decision='PASS',mechanisms={'sample':['same columns',True]}),depth)
        reconcile({},{})

    def test_design_direction_and_anonymous_ids(self):
        from harness.mechanism_depth import context,audit_prompt,BLIND
        from harness.art_direction import guides
        b=context(self.paper())
        b['_motifs']={}
        doc=guides(self.info,b)
        self.assertIn('select on the same axis',doc)
        self.assertIn('sift',doc)
        self.assertNotIn('select on the same axis',BLIND)
        self.assertIn('select on the same axis',audit_prompt(b['_depth']))
