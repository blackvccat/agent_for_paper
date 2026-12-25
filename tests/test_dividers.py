"""Native figure rule rejection without using manuscript content."""
import unittest

from harness.dividers import audit, collect
from harness.figure_studio import Bounds
from harness.plates import Score


def line(x,y,u,v):
    return ['line','ink',.6,0,[[x,y],[u,v]]]


def check(*rows):
    strokes = []
    for op,*args in rows:
        collect(strokes,op,args)
    return audit(strokes,{},{})


class Dividers(unittest.TestCase):
    def test_columns_cards_footer_and_choice(self):
        for mark in (line(35,5,35,31),line(3,24,29,24),line(10,80,208,80),line(50,10,60,10)):
            with self.subTest(mark=mark), self.assertRaisesRegex(ValueError,'isolated dividers'):
                check(mark)
        with self.assertRaisesRegex(ValueError,'y=35.*x=50'):
            check(line(0,35,100,35),line(50,0,50,70))

    def test_dashes_paths_and_painted_rules(self):
        for mark in (line(0,2,25,2)+['2 3'], ['path','M20 4 h-15','-','ink',.4],
                     ['pen',5,7,'M8 20 V0','#333333',.5], ['box','-',3,6,.8,40,'ink'],
                     ['path','M0 2 h60 v1 H0 Z','ink']):
            with self.subTest(mark=mark), self.assertRaisesRegex(ValueError,'isolated dividers'):
                check(mark)
        with self.assertRaisesRegex(ValueError,'isolated dividers'):
            check(*[line(i,2,i+3,2) for i in range(0,21,5)])

    def test_preserve_scientific_marks(self):
        self.assertFalse(check(['box','-',6,6,20,31,'paper','ink'],
                               ['path','M8 3 H40 v20 H8 Z','-','ink'],
                               ['line','ink',.6,3,[[8,40],[41,40]]],
                               ['path','M3 51 H33 m-2 -2 l2 2 l-2 2','-','ink'])['issues'])
        check(line(0,0,0,60),line(0,60,80,60))
        check(line(2,4,2,50),line(0,4,4,4),line(0,50,4,50))
        check(line(1,8,32,8),line(9,6,9,9),line(17,6,17,9))
        check(line(10,3,30,3),line(10,6,34,6),line(10,9,24,9))

    def test_resolved_projection_and_offset(self):
        score=Score(dict(label='texgyreheros',title='texgyretermes'),{'ink':'#112233'},120,80)
        score.studio(dict(divider_version=1),'F')
        with score.p.group('sample',10,5):
            score.draw([['scale','x',[0,1],[3,60]],line('@x:0',3,'@x:1',3)])
        with self.assertRaisesRegex(ValueError,r'y=8 \(13 to 70\)'):
            audit(score.strokes,{},{})

    def test_scientific_reference_bound_to_actual_object(self):
        strokes=[]
        collect(strokes,'line',line(5,8,35,8)[1:]+[dict(science='threshold')])
        facts={'threshold':dict(at='plot',meaning='cutoff',source=[1,'cutoff'])}
        refs={'plot':Bounds(2,3,40,20)}
        self.assertEqual(audit(strokes,facts,refs)['cited'],['threshold'])
        with self.assertRaisesRegex(ValueError,'local fact'):
            audit(strokes,{},refs)
        with self.assertRaisesRegex(ValueError,'outside'):
            audit(strokes,facts,{'plot':Bounds(40,4,10,20)})

    def test_old_sources_are_not_rewritten(self):
        score=Score(dict(label='texgyreheros',title='texgyretermes'),{'ink':'#112233'},120,80)
        score.studio({},'F')
        score.draw([line(3,5,45,5)])
        self.assertFalse(score.strokes)
