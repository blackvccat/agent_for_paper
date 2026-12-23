from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from xml.etree import ElementTree as ET

import fitz
from PIL import Image,ImageDraw

from harness import hybrid as h


class Hybrid(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.root=self.folder/'run'
        self.source=self.folder/'sheet.png'
        self.layout=self.folder/'layout.svg'
        self.spec=json.loads((h.ROOT/'paper-figure-workflow/templates/hybrid.template.json').read_text())
        self.svg=(h.ROOT/'paper-figure-workflow/templates/hybrid.structure.svg').read_text()
        self.layout.write_text(self.svg)
        image=Image.new('RGB',(320,320),'white')
        d=ImageDraw.Draw(image)
        for x,y in ((0,0),(160,0),(0,160),(160,160)):
            d.ellipse((x+20,y+30,x+140,y+130),fill='#8CB9BB',outline='#00232D',width=6)
            d.rectangle((x+54,y+60,x+90,y+85),fill='white')
        image.save(self.source)

    def test_sheet(self):
        plan=h.plan(self.spec,self.root)
        self.assertEqual(plan['mode'],'B')
        prompt=plan['image_requests'][0]['arguments']['prompt']
        self.assertIn(h.config()['style'],prompt)
        self.assertIn('#C9DEDA',prompt)
        self.assertNotIn('labels / flow',prompt)
        result=h.extract(self.root,self.source,'Four synthetic ellipses')
        self.assertEqual(len(result['assets']),4)
        with Image.open(self.root/'2_assets/camera.png') as im:
            self.assertEqual(im.getpixel((0,0))[3],0)
            self.assertEqual(im.getpixel((50,40)),(255,255,255,255))
        h.template(self.root,self.layout)
        report=h.finish(self.root)
        self.assertEqual(report['raster_images'],0)
        self.assertEqual(report['text_objects'],5)
        self.assertFalse(report['approved'])
        with fitz.open(self.root/'4_final.pdf') as doc:
            self.assertAlmostEqual(doc[0].rect.width,160*72/25.4,places=3)
            self.assertFalse(doc[0].get_images())
        svg=ET.parse(self.root/'4_final.svg')
        self.assertEqual(len(svg.findall('.//*[@data-concept]')),4)
        self.assertFalse(svg.findall('.//{*}image'))

    def test_draft_and_drift(self):
        self.spec['items']=self.spec['items'][:1]
        self.assertEqual(h.plan(self.spec,self.root)['mode'],'A')
        with self.assertRaises(ValueError):h.extract(self.root,self.source,'reviewed')
        roi=self.folder/'bounds.json'
        h.save(roi,{'camera':[0,0,.5,.5]})
        h.extract(self.root,self.source,'test only',roi)
        self.layout.write_text(self.svg.replace('data-slot="microphone"','').replace('data-slot="storage"','').replace('data-slot="recorder"',''))
        h.template(self.root,self.layout)
        (self.root/'2_assets/camera.svg').write_text('<svg/>')
        with self.assertRaises(ValueError):h.finish(self.root)

    def test_no_raster_structure(self):
        for blob in (b'<image/>',b'<script/>',b'<use href="https://example.com"/>'):
            with self.assertRaises(ValueError):
                h.parse_svg(b'<svg xmlns="http://www.w3.org/2000/svg">'+blob+b'</svg>')
        self.spec['items']=self.spec['items'][-2:]
        self.assertFalse(h.plan(self.spec,self.root)['image_requests'])
        with self.assertRaises(ValueError):h.template(self.root,self.layout)
        self.layout.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="448pt" height="252pt" viewBox="0 0 448 252"><path d="M1 1 H200" stroke="#123456"/></svg>')
        h.template(self.root,self.layout)
        self.assertFalse(h.finish(self.root)['assets'])

    def test_route(self):
        self.assertEqual(h.route('photograph'),'source_only')
        for kind in ['formula','matrix','logic_gate','arrow','dimension']:
            self.assertEqual(h.route(kind),'native')
        for kind in ['agent','multimodal_input','apparatus','visual_enrichment']:
            self.assertEqual(h.route(kind),'image_gen')
        mapping={'main':dict(asset_kind='agent',material='agent1')}
        self.assertTrue(h.route_frames(mapping,set())[1])
        self.assertFalse(h.route_frames(mapping,{'agent1'})[1])
        self.spec['items'][0]['allow_generation']=False
        with self.assertRaises(ValueError):h.plan(self.spec,self.root)

    def test_desk_layers(self):
        from harness.figure_studio import Plate
        p=Plate(448,252)
        p.hybrid_palette=self.spec['palette']
        p.hybrid_assets={}
        p.icon_cutout=True
        with Image.open(self.source) as sheet:sheet.crop((0,0,160,160)).save(self.folder/'a.png')
        asset=dict(name='camera',path=self.folder/'a.png',size=(160,160))
        p.rect(1,1,444,248,'#CCDDEE')
        p.illustration(asset,15,15,50,50)
        p.export(self.folder/'F')
        root=Path(h.export_desk(self.folder,'F',p,{'camera':asset}))
        self.assertIn('data-slot="camera"',(root/'3_template.svg').read_text())
        self.assertNotIn('<image',(root/'4_final.svg').read_text())
        self.assertNotIn(b'data-concept',p.withdrawn())
        self.assertTrue((root/'2_assets/camera.svg').is_file())
