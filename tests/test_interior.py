from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from math import hypot
from PIL import Image
from harness.figure_brief import render
from harness.interior import prepare, inspect_proof
from harness.method_flow import validate
from harness.relief import print_face, _ab
from harness.scientific_color import contrast,luminance


class InteriorStudy(unittest.TestCase):
    def setUp(self):
        self.brief={'flow':{'version':1,'edges':{
            'approve':dict(page=2,signal='document',when='allowed',**{'from':'input','to':'gate'})}}}
        self.reading=dict(profile=dict(purpose='Compare records',source=[2,'figure']),figure='F',
                          modules={'m':dict(invariant='stamp',visual_plan=dict(
                              depict='align rows',retain='earmark',avoid='skipping test'))})
        self.short=prepare(self.brief,self.reading)
        self.plan=self.short['flow']['illustration']

    def test_auto_from_local_evidence(self):
        self.assertNotIn('illustration',self.brief['flow'])
        self.assertEqual(self.plan['cards'],['gate'])
        doc=render(dict(style={}),self.reading,self.short)
        for s in ('Compare records','stamp','align rows','earmark','skipping test','paper-4','PPTX'):
            self.assertIn(s,doc)
        self.assertEqual(self.short,prepare(self.short,self.reading))

    def test_requests_keep_scope(self):
        for mode in ('prompt','review','layout','plot'):
            spec=dict(self.brief,mode=mode)
            self.assertIs(prepare(spec,self.reading),spec)
        spec=dict(self.brief,interior_version=0)
        self.assertIs(prepare(spec,self.reading),spec)
        self.assertIn('paper-3',render(dict(style={}),self.reading,spec))

    def test_wrong_card_and_missing_question(self):
        for change in (dict(cards=['missing']),dict(quiet=['missing']),dict(peers=[['gate','gate']]),
                       dict(cards=[]),dict(test=' '),dict(change=None)):
            with self.assertRaises(ValueError):
                validate(dict(self.brief['flow'],illustration=dict(self.plan,**change)))

    def test_plan_binding(self):
        plan=dict(self.plan,cards=['input','gate'],peers=[['input','gate']],draft=False)
        self.assertEqual(prepare(dict(self.brief,illustration=plan),self.reading)['flow']['illustration'],plan)

    def test_print_balance(self):
        ink='#24313F'
        f=print_face('#DCEAEC',ink,4250,interior=True,peer=True,emphasis=True)
        g=print_face('#E7EAE5',ink,9500,interior=True,peer=True,emphasis=True)
        self.assertLess(abs(hypot(*_ab(f))-hypot(*_ab(g))),.012)
        self.assertLess(hypot(*_ab(f)),hypot(*_ab(print_face('#DCEAEC',ink,4250,False,False,True))))
        for hue in ['#CEB58B','#E7EAE5','#990054','#FFFFFF']:
            tones=[print_face(hue,ink,area,interior=True) for area in [350,950,2200,5600,11000]]
            self.assertEqual(tones,sorted(tones,key=luminance))
            self.assertTrue(all(contrast(ink,c)>=4.5 for c in tones))

    def test_blank_interior_and_visible_evidence(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/'sample.png'
            a=dict(print_pt=[60,30],scopes={'gate':dict(bounds=[5,3,50,24],fill='#E3E3E3')},
                   relief=dict(frames=[dict(frame='gate',oklab_chroma=0)]))
            im=Image.new('RGB',(120,60),'#E3E3E3')
            im.paste('#112233',(10,6,110,9))
            im.save(path)
            self.assertTrue(inspect_proof(self.plan,a,path)['warnings'])
            im.paste('#112233',(35,15,44,23))
            im.save(path)
            r=inspect_proof(self.plan,a,path)
            self.assertFalse(r['warnings'])
            self.assertEqual(r['cards']['gate']['dark_px'],72)

    def test_user_text_cannot_inject_headers(self):
        plan=dict(self.plan,object='Current record\n# Another heading')
        generated=prepare(dict(self.brief,illustration=plan),self.reading)
        self.assertNotIn('\n# Another',render(dict(style={}),self.reading,generated))
