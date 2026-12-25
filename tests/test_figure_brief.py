"""Local prompt generation is an authoring aid, not a publication or model call."""
from pathlib import Path
import tempfile
import unittest

from harness.figure_brief import save_brief


class Brief(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.book = dict(style=dict(label='Serif',source_sha256='1234'),
                         layout=dict(width_pt=449,columns=[dict(width_pt=215)]))
        self.reading = dict(figure='F2', profile=dict(source=[1,'secret passage'],purpose='Which fields change?'),
                            modules={'A':dict(source=[5,'sensitive'],invariant='value',visual_plan=dict(
                                depict='move key',avoid='rotate value'))},
                            examples=[dict(title='uncurated suggestion')])

    def make(self, **brief):
        return Path(save_brief(self.root, self.book, self.reading, brief))

    def test_replay_and_separation(self):
        a = self.make()
        self.assertEqual(a,self.make())
        b = self.make(palette='X07',request='只改颜色')
        self.assertNotEqual(a,b)
        self.assertEqual(len(list(self.root.rglob('*.md'))),2)
        text = b.read_text(encoding='utf8')
        self.assertTrue(all(s in text for s in ['X07','只改颜色','449','215','move key','rotate value','5']))
        self.assertFalse(any(s in text for s in ['uncurated suggestion','secret passage','sensitive']))

    def test_grouping_applies_to_all_briefs(self):
        for mode in ('draw', 'revise', 'review', 'layout', 'plot', 'prompt'):
            with self.subTest(mode=mode):
                task=self.make(mode=mode).read_text(encoding='utf8')
                self.assertIn('禁用装饰性横线和竖线',task)
                self.assertIn('闭合框',task)
                self.assertIn('误差棒',task)

    def test_scope(self):
        review = self.make(mode='review')
        self.assertNotEqual(review,self.make(mode='prompt'))
        self.assertNotIn('SVG',review.read_text(encoding='utf8'))
        with self.assertRaises(ValueError):
            self.make(mode='publish')
        self.reading['figure']='../bad'
        with self.assertRaises(ValueError):
            self.make()

    def test_edits_are_not_overwritten(self):
        task=self.make()
        task.write_text('reviewer notes',encoding='utf8')
        with self.assertRaises(ValueError):
            self.make()
        self.assertEqual(task.read_text(encoding='utf8'),'reviewer notes')
