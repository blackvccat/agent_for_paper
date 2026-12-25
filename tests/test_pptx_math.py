"""PPTX editable formula tests, without requiring LuaTeX or installed fonts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree as ET

from pptx import Presentation

from harness.pptx_exporter import export_pptx
from harness.pptx_math import prepare_math


def _svg(latex, count):
    root = ET.Element('svg', xmlns='http://www.w3.org/2000/svg',
                      width='240pt', height='90pt', viewBox='0 0 240 90')
    group = ET.SubElement(root, 'g', {'id': 'formula-1', 'data-latex': latex,
                                      'transform': 'translate(10 30)', 'fill': '#123456'})
    for n in range(count):
        ET.SubElement(group, 'path', d=f'M{n*4} -5h3v5h-3Z')
    return ET.fromstring(ET.tostring(root))


class TestPptxMath(TestCase):
    def test_bar_is_an_editable_mean(self):
        root = _svg(r'\bar a', 2)
        self.assertEqual(prepare_math(root)['live_math'], 1)
        self.assertEqual(root[0][0].text, 'ā')

    def test_bold_greek_vector(self):
        root = _svg(r'\symbf{\mu}', 1)
        self.assertEqual(prepare_math(root)['live_math'], 1)
        self.assertEqual(root[0][0].get('font-weight'), 'bold')
        self.assertEqual(root[0][0].text, 'μ')

    def test_formula_anchor_accent_and_nested_script(self):
        root = _svg(r'\widetilde{\mathbf{k}}_{i_r}', 4)
        before = dict(root[0].attrib)
        report = prepare_math(root)
        self.assertEqual(report, {'live_math': 1, 'outlined_math': []})
        self.assertEqual(root[0].attrib, before)
        k, i, r = root[0]
        self.assertEqual(k.get('font-weight'), 'bold')
        self.assertEqual(k.text, 'k\u0303')
        self.assertEqual(i.get('font-style'), 'italic')
        self.assertGreater(float(i.get('y')), 0)
        self.assertGreater(float(r.get('y')), float(i.get('y')))
        self.assertLess(float(r.get('font-size')), float(i.get('font-size')))
        original = ET.tostring(root)
        self.assertEqual(prepare_math(root), report)
        self.assertEqual(ET.tostring(root), original)

    def test_conditional_and_script_letters(self):
        root = _svg(r'\log P(\mathrm{UNMATCHED}\mid I,q,\mathcal{D})', 21)
        self.assertEqual(prepare_math(root)['live_math'], 1)
        words = [c.text for c in root[0]]
        self.assertIn('UNMATCHED', words)
        self.assertEqual(''.join(words), 'logP(UNMATCHED∣I,q,𝒟)')

    def test_typed_operators_and_scripts(self):
        root = _svg(r'\hat{p}_{\mathrm{err}}=\sigma(w^\top z+b)', 14)
        root[0].set('data-math-size', '9')
        self.assertEqual(prepare_math(root)['live_math'], 1)
        runs = {c.text: c for c in root[0]}
        self.assertIn('p\u0302', runs)
        self.assertIn('σ', runs)
        self.assertEqual(float(runs['w'].get('font-size')), 9)
        self.assertGreater(float(runs['err'].get('y')), 0)
        self.assertLess(float(runs['⊤'].get('y')), 0)

    def test_unsupported_or_unmatched_keep_original_paths(self):
        for expr, count in [(r'\frac{a}{b}', 3), (r'\badcommand', 1),
                            ('x=0', 2), (r'\hat{xy}', 3), (r'\sqrt{y}', 2)]:
            with self.subTest(expr=expr):
                root = _svg(expr, count)
                before = ET.tostring(root)
                self.assertEqual(prepare_math(root), {'live_math': 0, 'outlined_math': [expr]})
                self.assertEqual(ET.tostring(root), before)

    def test_reopened_text_and_common_baseline(self):
        root = _svg(r't_r=p+r-1', 8)
        self.assertEqual(prepare_math(root)['live_math'], 1)
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'live.svg'
            deck = source.with_suffix('.pptx')
            source.write_bytes(ET.tostring(root, encoding='utf-8'))
            self.assertEqual(export_pptx(source, deck)['text_shapes'], 8)
            shapes = list(Presentation(deck).slides[0].shapes)
            self.assertEqual([s.text for s in shapes], list('tr=p+r−1'))
            self.assertTrue(shapes[0].text_frame.paragraphs[0].runs[0].font.italic)
            self.assertGreater(shapes[1].top, shapes[0].top)
            tops = [s.top for i, s in enumerate(shapes) if i != 1]
            self.assertLessEqual(max(tops) - min(tops), 1)
