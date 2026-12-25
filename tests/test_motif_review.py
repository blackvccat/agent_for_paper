"""Local synthetic SVG probes. No calls to generation providers."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from harness.figures import command
from harness.interior import prepare, prompt
from harness.motif_review import compare, inspect
from harness.asset_policy import icon_treatment


class MotifReview(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.card='<g id="relief-first" data-level="L2"><rect width="30" height="40" id="relief-first--face" stroke-width="1.06"/></g>'
        self.sheet='<path d="M1 1h6l3 3v8h-9Z" fill="#ce7341"/>'
        self.flow=dict(version=1,edges={'r':{'from':'first','to':'next','page':1,'when':'always','signal':'item'}})
        self.plan=dict(version=1,cards=['first','next'],mechanism='order',object='record',
                       invariant='identity',change='position',test='Where is it?')
        self.motif=dict(family='notched',role='identity',cards=['first','next'],reason='same ID')

    def svg(self,name,body):
        path=self.root/(name+'.svg')
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg">'+body+'</svg>')
        return path

    def test_recolor_move_and_resize(self):
        a=self.svg('a',self.card+self.sheet)
        b=self.svg('b',self.card+'<g transform="translate(2 4)"><path fill="red" d="M0 0L10 0L14 4L14 17L0 17Z"/></g>')
        result=compare([a,b])
        self.assertEqual(result['cross_figure']['cut-top-right'],{'1':{'first':1},'2':{'first':1}})
        self.assertFalse(result['approved'])

    def test_real_flow_and_coverage_are_distinct(self):
        brief=prepare(dict(flow=dict(self.flow,emphasis=['first']),
                           illustration=dict(self.plan,motifs=[self.motif])),{})
        self.assertEqual(brief['flow']['emphasis'],['first'])
        self.assertEqual(brief['flow']['illustration']['cards'],['first','next'])
        self.assertIn('same ID',str(prompt(brief['illustration'],repr)))
        self.assertNotIn('跨图复用',str(prompt(self.plan,repr)))

    def test_bad_declarations(self):
        for change in (dict(cards=['missing']),dict(role='adornment'),dict(cards=[]),dict(reason=' ')):
            with self.assertRaises(ValueError):
                prepare(dict(flow=self.flow,illustration=dict(self.plan,motifs=[dict(self.motif,**change)])),{})

    def test_skip_formula_and_paper_edge(self):
        path=self.svg('x',self.card+'<g data-latex="p">'+self.sheet+'</g><defs>'+self.sheet+'</defs>')
        self.assertEqual(inspect(path)['silhouettes'],{})
        self.assertEqual(inspect(path)['heavy_cards'],['first'])

    def test_counts_are_not_generic_icons(self):
        a=self.svg('a',self.card+''.join(f'<rect x="{x}" width="2" height="2"/>' for x in range(8)))
        q=inspect(a,{'motifs':[dict(self.motif,role='count')]})
        self.assertEqual(q['repeated_units'][0]['count'],8)
        self.assertFalse(q['silhouettes'])
        self.assertEqual(q['declarations'][0]['role'],'count')

    def test_unsupported_is_visible(self):
        a=self.svg('a','<g transform="rotate(90)">'+self.sheet+'</g><image/>')
        self.assertEqual(inspect(a)['omitted'],{'transform':1,'image':1})

    def test_cli_new_output_only(self):
        a=self.svg('x',self.sheet)
        args=argparse.Namespace(action='motifs',svg=[a],out=self.root/'out.json')
        self.assertEqual(command(args)['decision'],'review')
        with self.assertRaises(ValueError):
            command(args)
        with self.assertRaises(ValueError):
            compare([a,a])

    def test_concept_silhouette_prompt(self):
        self.assertIn('distinct silhouettes',icon_treatment())
