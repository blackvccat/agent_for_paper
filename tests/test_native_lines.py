"""Regression coverage for primary and fine-grained editable PPTX drawing objects."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from pptx.util import Pt

from harness.pptx_exporter import export_pptx


class NativeLines(unittest.TestCase):
    def compile(self, body):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        svg = Path(folder.name)/'test.svg'
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200pt" height="120pt" '
                       'viewBox="0 0 200 120">' + body + '</svg>', encoding='utf-8')
        self.file = svg.with_suffix('.pptx')
        self.audit = export_pptx(svg, self.file)
        self.assertTrue(self.audit['reopened'])
        self.assertEqual(self.audit['image_shapes'], 0)
        self.assertEqual(self.audit['vector_shapes'], self.audit['connector_shapes'] +
                         self.audit['preset_shapes'] + self.audit['freeform_shapes'])
        self.deck = Presentation(self.file)
        self.shapes = {sh.name: sh for sh in self.deck.slides[0].shapes}

    def test_round_card_and_shaft_before_or_after_tip(self):
        self.compile('''
         <g id="A" transform="translate(2,3)">
          <rect id="face" x="1" y="5" width="30" height="20" rx="4" fill="#eaeceb"/>
          <path id="end" d="M60 15l-4 1.76v-3.52Z" fill="#224466"/>
          <path id="shaft" d="M31 15H56.32" fill="none" stroke="#224466" stroke-width="1"/>
          <rect id="cell" x="60" y="5" width="30" height="20" fill="#ddeedd"/>
          <circle id="dot" cx="80" cy="15" r="2"/>
         </g>
         <line x1="110" y1="15" x2="135" y2="15" id="link" stroke="black"/>
         <polygon points="135,15 131,13 131,17" fill="black"/>
         <polygon points="110,15 114,13 114,17" fill="black"/>
        ''')
        self.assertEqual(self.audit['z_order'], ['A/face','A/shaft','A/cell','A/dot','link'])
        self.assertEqual(self.audit['preset_shapes'], 3)
        self.assertEqual(self.audit['connector_shapes'], 2)
        self.assertEqual(self.audit['arrow_shapes'], 2)
        self.assertEqual(len(self.audit['merged_arrowheads']), 3)
        self.assertAlmostEqual(self.shapes['A/face'].adjustments[0], .2)
        line = self.shapes['A/shaft']
        self.assertEqual((line.begin_x,line.begin_y,line.end_x,line.end_y), tuple(map(Pt,(33,18,62,18))))
        self.assertEqual(line.shape_type, MSO_SHAPE_TYPE.LINE)
        for tag in ('headEnd','tailEnd'):
            self.assertEqual(self.shapes['link']._element.spPr.ln.find(qn('a:'+tag)).get('type'), 'triangle')
        # Make an actual, persistent edit. Changing the line carries the arrow with it.
        line.end_x = Pt(65)
        line.line.width = Pt(1.75)
        line.line.color.rgb = RGBColor(0x20, 0x40, 0x88)
        self.shapes['A/face'].adjustments[0] = .15
        self.deck.save(self.file)
        restored = Presentation(self.file).slides[0].shapes
        self.assertAlmostEqual(restored[0].adjustments[0], .15)
        self.assertEqual(restored[1].end_x, Pt(65))
        self.assertEqual(restored[1].line.width, Pt(1.75))
        self.assertEqual(str(restored[1].line.color.rgb), '204088')
        self.assertEqual(restored[1]._element.spPr.ln.find(qn('a:tailEnd')).get('type'), 'triangle')

    def test_elbow_guides_flips_and_vertical_first(self):
        self.compile('''
        <g id="R" fill="none" stroke="#555">
          <path id="two" d="M100 10 H40 V20"/>
          <path id="three" d="M10 30 V50 H110 V110"/>
          <path id="four" d="M100 30 H120 V50 H180 V70"/>
          <path id="five" d="M160 10 V20 H100 V70 H60 V110"/>
        </g>''')
        self.assertEqual(self.audit['elbow_shapes'], 4)
        for i,(key,rotation,guides) in enumerate([
                ('two',0,[]), ('three',90,[25000]), ('four',0,[25000,50000]),
                ('five',90,[10000,60000,60000])],2):
            shape = self.shapes['R/'+key]
            self.assertEqual(shape.rotation, rotation)
            geom = shape._element.spPr.prstGeom
            self.assertEqual(geom.get('prst'), 'bentConnector'+str(i))
            vals = [int(g.get('fmla').split()[-1]) for g in geom.find(qn('a:avLst'))]
            self.assertEqual(vals, guides)
        self.assertTrue(self.shapes['R/two']._element.spPr.xfrm.flipH)

    def test_same_edge_return_and_exact_curve(self):
        self.compile('''
          <path fill="#234" d="M160 35L158 31H162Z"/>
          <path id="return" d="M20 35V10H160V31.32" fill="none" stroke="#234"/>
          <path id="curve" d="M26 55C26 95 80 65 100 65" fill="none" stroke="#123"/>
          <polygon points="100,65 96,63 96,67" fill="#123"/>
        ''')
        self.assertEqual(self.audit['custom_connectors'], 0)
        self.assertEqual(self.audit['freeform_arrows'], 1)
        self.assertEqual(self.audit['arrow_shapes'], 2)
        names = ['return--route-1', 'return--route-2']
        self.assertEqual(self.audit['split_routes'], [{'shaft': 'return', 'parts': names}])
        self.assertEqual(self.audit['z_order'], names + ['curve'])
        first, last = (self.shapes[key] for key in names)
        self.assertEqual(first.rotation, 90)
        self.assertEqual(first._element.spPr.prstGeom.get('prst'), 'bentConnector2')
        self.assertEqual(last._element.spPr.prstGeom.get('prst'), 'bentConnector2')
        self.assertEqual((last.begin_x,last.begin_y,last.end_x,last.end_y), tuple(map(Pt,(90,10,160,35))))
        self.assertIsNone(first._element.spPr.ln.find(qn('a:tailEnd')))
        self.assertEqual(last._element.spPr.ln.find(qn('a:tailEnd')).get('type'), 'triangle')
        self.assertEqual(self.shapes['curve'].shape_type, MSO_SHAPE_TYPE.FREEFORM)
        self.assertEqual(self.shapes['curve']._element.spPr.ln.find(qn('a:tailEnd')).get('type'), 'triangle')
        self.assertTrue(self.shapes['curve']._element.spPr.custGeom.xpath('.//a:cubicBezTo'))

    def test_standard_dash_in_presentation_viewers(self):
        self.compile('<path id="lane" d="M15 35H50" fill="none" stroke="#234" stroke-width="2" stroke-dasharray="8 6"/>')
        ln=self.shapes['lane']._element.spPr.ln
        self.assertEqual(ln.find(qn('a:prstDash')).get('val'), 'dash')
        self.assertIsNone(ln.find(qn('a:custDash')))

    def test_dashes_and_stroked_chevron(self):
        self.compile('''
          <path id="a" d="M15 35H50" fill="none" stroke="#234" stroke-width="2" stroke-dasharray="6 2"/>
          <path id="b" d="M15 45H21 M23 45H29 M31 45H35" fill="none" stroke="#234" stroke-width="2"/>
          <path id="c" d="M15 55h8l-2 -2m2 2l-2 2" fill="none" stroke="black"/>
        ''')
        self.assertEqual(self.audit['connector_shapes'], 3)
        self.assertEqual(self.audit['arrow_shapes'], 1)
        for key in ('a','b'):
            self.assertEqual(self.shapes[key]._element.spPr.ln.xpath('./a:custDash/a:ds')[0].attrib,
                             dict(d='300000',sp='100000'))
        self.assertEqual(self.shapes['c']._element.spPr.ln.find(qn('a:tailEnd')).get('type'), 'arrow')

    def test_evenodd_intersections_must_lie_on_both_segments(self):
        from harness.pptx_exporter import _segments_intersect
        self.assertFalse(_segments_intersect(((0,0),(5,5)), ((1,0),(5,3))))
        self.assertTrue(_segments_intersect(((0,0),(5,5)), ((1,0),(4,5))))
        self.assertTrue(_segments_intersect(((0,0),(5,5)), ((1,1),(3,3))))
        self.assertTrue(_segments_intersect(((0,0),(5,5)), ((5,5),(6,4))))
        with self.assertRaisesRegex(ValueError, "Intersecting even-odd"):
            self.compile('<path fill-rule="evenodd" d="M1 1H11V11H1Z M6 6H16V16H6Z"/>')

    def test_nearby_triangle_is_not_automatically_an_arrow(self):
        self.compile('''
          <path d="M15 35H50" stroke="#234" fill="none"/>
          <path d="M56 35L52 33V37Z" fill="#234"/>
          <path d="M15 45H50" stroke="#234" fill="none"/>
          <path d="M54 45L50 43V47Z" fill="#456"/>
          <path d="M15 55H50" stroke="#234" fill="none"/>
          <path d="M50 55L48 51H52Z" fill="#234"/>
          <path d="M35 65L40 68L45 66L50 75" stroke="#234" fill="none"/>
        ''')
        self.assertEqual(self.audit['arrow_shapes'], 0)
        self.assertEqual(self.audit['freeform_shapes'], 4)
        self.assertEqual(self.audit['connector_shapes'], 3)


if __name__ == '__main__':
    unittest.main()
