"""Controlled negative cases for pre-drawing briefs and evidence-bound routes."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from harness.figure_brief import bind_prompts, save_brief
from harness.method_flow import trace, validate, reading_warnings
from harness.relief import print_face, _ab
from harness.scientific_color import contrast,luminance
from math import hypot


class FlowPlan(unittest.TestCase):
    def setUp(self):
        self.plan={'version':1,'edges':{},'terminal':['stop']}
        self.rows=[]
        for k,a,b in [('x','input','decide'),('y','decide','stop')]:
            self.plan['edges'][k]={'from':a,'to':b,'signal':'a quantity','when':'on rejection','page':2}
            self.rows.append(dict(id=k,ports=[a+'.S',b+'.N'],page='2',points=[[0,0],[0,10]]))

    def test_correct_path_and_plan_signature(self):
        result=trace(self.plan,self.rows)
        self.assertEqual(result['checked'],2)
        self.assertEqual(self.rows[0]['when'],'on rejection')
        self.assertEqual(len(result['sha256']),64)

    def test_missing_or_repeated(self):
        for bad in (self.rows[:1],self.rows*2):
            with self.assertRaises(ValueError):
                trace(self.plan,bad)

    def test_wrong_id_and_endpoint(self):
        for change in (dict(id='extra'),dict(ports=['decide.N','input.S']),dict(page='1')):
            with self.assertRaises(ValueError):
                trace(self.plan,[dict(self.rows[0],**change),self.rows[1]])

    def test_dead_stop(self):
        self.plan['terminal'].append('decide')
        with self.assertRaisesRegex(ValueError,'Terminal'):
            trace(self.plan,self.rows)

    def test_forbidden_transitive_path(self):
        self.plan['forbid']=[['input','stop']]
        with self.assertRaisesRegex(ValueError,'Forbidden'):
            trace(self.plan,self.rows)

    def test_bad_input(self):
        for bad in (None,dict(version=1,edges={}),dict(self.plan,forbid=[['input','missing']])):
            with self.assertRaises(ValueError):
                validate(bad)
        self.plan['edges']['x']['when']=' '
        with self.assertRaisesRegex(ValueError,'when'):
            validate(self.plan)

    def test_prompt_tampering(self):
        with TemporaryDirectory() as name:
            desk=Path(name)
            doc=Path(save_brief(desk,dict(style={}),dict(figure='F',profile=dict(
                purpose='Decide',source=[2,'p'])),dict(flow=self.plan)))
            key=hashlib.sha256(doc.read_bytes()).hexdigest()
            index=desk/'references/F.json'
            index.parent.mkdir()
            spec=dict(task_prompt_sha256=key,flow=self.plan)
            index.write_text(json.dumps(spec))
            d=dict(figures={'F':{}})
            bind_prompts(desk,d)
            self.assertEqual(d['method_flow']['F'],self.plan)
            spec['flow']['edges']['x']['signal']='replacement'
            index.write_text(json.dumps(spec))
            with self.assertRaisesRegex(ValueError,'differs'):
                bind_prompts(desk,d)
            del spec['flow']
            index.write_text(json.dumps(spec))
            with self.assertRaises(ValueError):
                bind_prompts(desk,d)

    def test_distance_warning(self):
        a=dict(self.rows[0],length_pt=160,points=[[160,0],[0,0]])
        self.assertEqual(len(reading_warnings([a],dict(c=dict(bounds=[4,1,5,5])))),3)

    def test_false_parallel_reading(self):
        def paths(src,dst,x,y):
            return dict(id=src+dst,ports=[src+'.S',dst+'.N'],points=[[x,y],[x,y+5]])
        items=[paths('a','g',10,1), paths('b','g',20,1), paths('g','p',10,20), paths('g','r',20,20)]
        self.assertIn('parallel lanes',str(reading_warnings(items,{})))

    def test_chroma_and_luminance(self):
        for color in ['#DCEAEC','#E9CED0','#995655','#FEFDFD','#000000','#FFFFFF']:
            shades=[print_face(color,'#122B37',area) for area in (200,700,2400,4600,9000,45000)]
            self.assertEqual(shades,sorted(shades,key=luminance))
            self.assertTrue(all(contrast('#122B37',c)>=4.5 for c in shades))
            self.assertLess(luminance(shades[-1]),luminance(print_face(color,'#122B37',11000,True)))
        a,b=[print_face('#B6C7CE','#142035',2000,False,f,not f) for f in (False,True)]
        self.assertLess(abs(luminance(a)-luminance(b)),.002)
        self.assertGreater(hypot(*_ab(a)),hypot(*_ab(b))+.01)
