"""Native lettering at publication size with real PDF evidence and verified fonts."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from argparse import Namespace
from xml.etree import ElementTree as ET

import fitz

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.lettering import run, replay, match, review_labels, compile_labels
from harness.method_reading import compile_study
from harness import test_method_reading as fixture


def label(line="Input", x=40, extra=""):
    return f'<text id="label-a" x="{x}" y="30" text-anchor="middle" {extra}>{line}</text>'


def art(content):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="200pt" height="100pt" '
            'viewBox="0 0 200 100">'+content+'</svg>').encode()


class TestLettering(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        self.args=Namespace(source=p/"paper.pdf",svg=p/"draft.svg",width_pt=200.0,
                            out_dir=p/"result",minimum_pt=None,label_pt=None,family="label")
        with fitz.open() as doc:
            pg=doc.new_page()
            pg.insert_text((20,45),"The controls use the same reference.",fontname="tiro",fontsize=10)
            doc.save(self.args.source)
        self.style=match(self.args.source)
        self.args.svg.write_bytes(art(label()))

    def test_replay_and_outlines(self):
        res=run(self.args)
        out=self.args.out_dir
        self.assertEqual(res["font"],"TeX Gyre Heros")
        svg=(out/"method.svg").read_bytes()
        self.assertNotIn(b"<text",svg)
        self.assertIn(b"<path",svg)
        self.assertEqual(replay(self.args.source,out/"lettering.json",svg)["label_pt"],10.0)
        with self.assertRaisesRegex(ValueError,"fresh"):
            run(self.args)

    def test_final_width_changes_units(self):
        for width in (100,200,380):
            live,svg,report=compile_labels(art(label()),self.style,width,family="title")
            label_size=float(ET.fromstring(live)[0].get("font-size"))
            self.assertAlmostEqual(label_size*width/200,10.0)
            self.assertEqual(report["font"],"TeX Gyre Termes")
            with fitz.open(stream=svg,filetype="svg") as d:
                self.assertAlmostEqual(d[0].rect.width,width,places=2)

    def test_match_body_and_explicit_journal_size(self):
        from harness.lettering import scale_policy
        self.assertEqual(scale_policy(None,None,None),(9,10))
        self.assertEqual(scale_policy(11,None,None),(9,11))
        self.assertEqual(scale_policy(16,None,None),(9,12))
        self.assertEqual(scale_policy(10,7,8),(7,8))
        with self.assertRaisesRegex(ValueError,'minimum'):
            scale_policy(10,None,8)

    def test_below_final_size(self):
        with self.assertRaisesRegex(ValueError,"minimum"):
            compile_labels(art(label()),self.style,200,7.5,6)
        self.assertEqual(compile_labels(art(label()),self.style,200,5,6)[2]["label_pt"],6)

    def test_empty_manuscript_is_flagged(self):
        _,_,r=compile_labels(art(label()),dict(self.style,body_pt=None,fallback=True),200)
        self.assertTrue(r["fallback"])

    def test_clipping_and_overlap(self):
        for text,issue in [(label(x=1),"outside"),(label()+label(x=42).replace("label-a","label-b"),"Overlapping")]:
            with self.assertRaisesRegex(ValueError,issue):
                compile_labels(art(text),self.style,200)

    def test_unsafe_hidden_or_unmeasurable_content(self):
        for text in [label("x=y"),label("𐀀"),'<g transform="scale(.1)">'+label()+'</g>',
                     label(extra='opacity="0"'),label(extra='style="font-size:1"'),
                     label().replace('label-a','a'),label("")]:
            with self.subTest(text=text),self.assertRaises(ValueError):
                compile_labels(art(text),self.style,200)

    def test_prose_review_preserves_evidence(self):
        lines=dict(a="The left view sees all earlier samples.",b="需要特别说明的是这里使用了所有历史样本",
                   c="Feature map",d="feature map",e="10 ms")
        r=review_labels(lines)
        self.assertEqual(r["review_for_caption"],["a","b"])
        self.assertEqual(r["review_repeated_phrases"],["d"])
        self.assertEqual(len(lines),5)

    def test_no_substitution(self):
        run(self.args)
        out=self.args.out_dir
        path=out/"lettering.json"
        svg=(out/"method.svg").read_bytes()
        with self.assertRaisesRegex(ValueError,"does not match"):
            replay(self.args.source,path,svg+b" ")
        (out/"editable.svg").write_bytes(art(label("Output")))
        with self.assertRaisesRegex(ValueError,"does not match"):
            replay(self.args.source,path,svg)

    def test_no_deceptive_report(self):
        run(self.args)
        out=self.args.out_dir
        path=out/"lettering.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text()),label_pt=12)))
        with self.assertRaisesRegex(ValueError,"does not match"):
            replay(self.args.source,path,(out/"method.svg").read_bytes())

    def test_colocated_report_discovery_and_replay(self):
        case=fixture.Reading()
        case.setUp()
        self.addCleanup(case.doCleanups)
        a=case.a
        a.svg.write_bytes(case.svg.replace(b"</svg>",label().encode()+b"</svg>"))
        self.args.source=a.source
        self.args.svg=a.svg
        run(self.args)
        a.svg=self.args.out_dir/"method.svg"
        compile_study(a)
        self.assertTrue((a.out_dir/"lettering.json").is_file())
        self.assertEqual(json.loads((a.out_dir/"report.json").read_text())["lettering"]["labels"],1)

    def test_compose_fails_unverified_label(self):
        case=fixture.Reading()
        case.setUp()
        self.addCleanup(case.doCleanups)
        args=case.a
        args.svg.write_bytes(case.svg.replace(b"</svg>",label().encode()+b"</svg>"))
        with self.assertRaisesRegex(ValueError,"letter-method"):
            compile_study(args)
        self.assertFalse(args.out_dir.exists())


if __name__=="__main__":
    unittest.main()
