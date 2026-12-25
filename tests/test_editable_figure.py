import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from harness.editable_figure import export_figure, SLIDE, P, A
from harness.figure_brief import render


class EditableCompanion(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'figure.svg'
        self.path.write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="448pt" height="252pt" viewBox="0 0 448 252">
        <g id="part0"><g id="relief-select" data-level="L2">
         <rect id="relief-select--edge" x="11" y="12" width="80" height="30" fill="#133644"/>
         <rect id="relief-select--face" x="10" y="10" width="80" height="30" rx="2" fill="#cadeea"/>
        </g><text font-family="Times New Roman" font-size="8.5" x="20" y="29">Choose</text>
        <path d="M90 25H127" stroke="#142332" fill="none"/>
        <path d="M127 23L131 25L127 27Z" fill="#142332"/></g></svg>''')

    def test_real_groups_and_route(self):
        source=self.path.read_bytes()
        a=export_figure(self.path)
        b=export_figure(self.path,self.path.with_name('second.pptx'))
        self.assertEqual(a['sha256'],b['sha256'])
        self.assertEqual(a['source_sha256'],hashlib.sha256(source).hexdigest())
        self.assertEqual(source,self.path.read_bytes())
        self.assertEqual(a['card_groups'],['select'])
        self.assertEqual(a['image_shapes'],0)
        with ZipFile(self.path.with_suffix('.pptx')) as z:
            tree=ET.fromstring(z.read(SLIDE)).find('.//'+P+'spTree')
            self.assertIsNotNone(tree.find(P+'cxnSp'))
            self.assertEqual(tree.find(P+'grpSp'+'//'+A+'t').text,'Choose')
            self.assertIsNone(tree.find(P+'grpSp'+'//'+P+'cxnSp'))

    def test_no_output_replacement_on_invalid_input(self):
        dest=self.path.with_suffix('.pptx')
        dest.write_bytes(b'keep me')
        self.path.write_text('<svg><script/></svg>')
        with self.assertRaises(ValueError):
            export_figure(self.path)
        self.assertEqual(dest.read_bytes(),b'keep me')

    def test_mode_scope(self):
        for mode in ('draw','revise','review','layout','plot','prompt'):
            brief=render(dict(style={}), dict(profile=dict(purpose='test',source=[1]),figure='F'),dict(mode=mode))
            self.assertEqual('PPTX' in brief,mode in ('draw','revise','plot'))
            self.assertEqual('接触影' in brief,mode in ('draw','revise'))
