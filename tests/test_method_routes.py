"""Public synthetic fixtures only. No author, manuscript or network dependency."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from harness.figure_brief import bind_prompts, save_brief
from harness.plates import Score
from harness.relief import audit as layers, plate_face, plate_ink
from harness.route_audit import audit, compare
from harness.scientific_color import contrast, luminance


def poly(a, b, *via):
    return dict(ports=['a.E','b.W'], ends=[a,b], bends=list(via))


class Routes(unittest.TestCase):
    def test_shared_port_and_turn(self):
        a,b = poly((0,0),(0,5)), poly((0,0),(7,6),(7,0))
        r = audit([a,b], {}, owners={1:'bypass'})
        self.assertFalse(r['failures'])
        self.assertEqual((r['straight'],r['bends']),(1,1))
        self.assertEqual(r['paths'][1]['id'],'bypass')

    def test_crossing_overlap_and_hairpin(self):
        a = poly((0,1),(7,1))
        for b,problem in [(poly((2,0),(2,5)),'crossing'),
                          (poly((7,1),(2,1)),'overlap')]:
            self.assertEqual(audit([a,b],{})['failures'][0][1],problem)
        self.assertTrue(audit([poly((0,0),(1,0),(2,0))],{})['failures'])

    def test_blockers_after_layout(self):
        obj = dict(card=dict(level='L3',bounds=[5,1,3,4]),
                   stage=dict(level='L1',bounds=[2,1,7,4]))
        self.assertEqual(audit([poly((0,2),(5,2))],obj)['failures'],[])
        r = audit([poly((0,2),(9,2))], obj, [('x',8.5,[1,1,2,3])])
        self.assertEqual({e[1] for e in r['failures']},{'through card','through label'})

    def test_curve_requires_readback(self):
        r = audit([dict(ends=[[1,2],[3,4]],ports=['a.E','b.W'])],{})
        self.assertTrue(r['warnings'])
        self.assertEqual(r['straight'],0)

    def test_visual_drift(self):
        data = dict(format='method-replay-v1',paper='same',figures={'F':dict(
            visual='same',prompt='same',files={'png':'same','pptx':'same'})})
        compare(data,data)
        changed = json.loads(json.dumps(data))
        changed['figures']['F']['files']['pptx']='different'
        with self.assertRaisesRegex(ValueError,'F/pptx'):
            compare(data,changed)
        with self.assertRaisesRegex(ValueError,'PDF changed'):
            compare(data,dict(data,paper='other'))


class Contract(unittest.TestCase):
    def test_brief_first(self):
        with TemporaryDirectory() as folder:
            desk=Path(folder)
            path=Path(save_brief(desk, dict(style={}), dict(figure='F',
                      profile=dict(purpose='Test',source=[1,'s'])), dict(route_plan=['a to b'])))
            self.assertIn('a to b',path.read_text(encoding='utf8'))
            self.assertIn('所有语义卡片',path.read_text(encoding='utf8'))
            (desk/'references').mkdir()
            h=hashlib.sha256(path.read_bytes()).hexdigest()
            (desk/'references/F.json').write_text(json.dumps(dict(task_prompt_sha256=h)))
            data=dict(figures={'F':{}})
            bind_prompts(desk,data)
            self.assertEqual(data['task_prompt_sha256'],dict(F=h))
            path.write_text('changed')
            with self.assertRaises(ValueError):
                bind_prompts(desk,data)

    def test_tone_and_ink(self):
        ink=plate_ink('#4B565B')
        self.assertLess(luminance(ink),luminance('#4B565B'))
        for seed in ['#E7EAE5','#FAEEEE','#355E21','#384453','#EEEEEE']:
            cards=[plate_face(seed,ink,size) for size in [250,1500,2100,3500,6500,45200]]
            self.assertEqual(sorted(cards,key=luminance),cards)
            self.assertLess(luminance(cards[-1]),luminance(plate_face(seed,ink,2100,True)))
            self.assertTrue(all(contrast(ink,x)>=4.5 for x in cards))

    def test_all_cards_and_one_backing(self):
        score=Score(dict(label='texgyreheros',title='texgyretermes'),{'ink':'#223344'},180,100)
        score.studio(dict(directed=['F'],structure_version=1,relief_version=1,card_depth_version=2,
                          academic={'F':dict(layered_cards=1, groups=['s'],secondary_groups=['b'])}),'F')
        score.enclosure('s',1,1,178,98,{})
        for k,x,shape in [('a',10,{}),('b',60,{'cut':3}),('c',110,{'taper':['E',.1]})]:
            score.enclosure(k,x,10,42,32,shape)
        scopes={k:dict(v,bounds=list(vars(score.refs[k]).values())) for k,v in score.frames.items()}
        check=layers(scopes,score.ink)['card_depth']
        self.assertEqual(check['raised'],['a','b','c'])
        self.assertEqual(check['flat_cards'],[])
        self.assertEqual([len(x) for x in score.p.layers[0]],[1,4,4,4])
