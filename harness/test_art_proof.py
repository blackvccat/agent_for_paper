"""Synthetic fixtures only. Never write production sign-offs."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import art_proof as ap, studio
from harness.review_contracts import sha


def svg(content):
    return '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" viewBox="0 0 200 100">'+content+'</svg>'


A='<circle id="signal" cx="48" cy="45" r="31" fill="#EE0000"/>'
B='<rect id="joint" x="110" y="21" width="35" height="48" fill="#007900"/>'
ALT=svg('<path d="M8 5L120 90L192 5Z" fill="#326439"/>')
RAW=svg(A+B)


class Proof(unittest.TestCase):
    def build(self, raw=RAW, other=ALT, focus="signal", detail="joint"):
        return ap.build(raw, other, focus, detail)

    def test_achromatic_collision(self):
        files,info,key=self.build()
        self.assertIn('grey_neighbours',info['inspect'])
        self.assertEqual(len(info['near_grey']),1)
        self.assertEqual(len(info['files']),6)
        self.assertEqual(studio.digest(files['proof.json']),key)
        self.assertEqual(key,self.build()[2])

    def test_colour_and_label_swap(self):
        other=RAW.replace('#EE0000','#236295').replace('</svg>','<text x="3" y="75">Changed</text></svg>')
        with self.assertRaisesRegex(ValueError,'geometry change'):self.build(other=other)

    def test_visible_lettering_and_occlusion(self):
        label='<path id="label-token" d="M10 10H28V16H10Z" fill="#122442"/>'
        files,report,_=self.build(svg(A+B+label))
        self.assertIn("lettering_dependence",report["inspect"])
        self.assertIn("lettering.png",files)
        self.assertEqual(report["files"]["lettering.png"],studio.digest(files["lettering.png"]))
        self.assertIsNone(report["lettering"]["alternate"])
        self.assertLess(report["lettering"]["current"]["densest_rect"][0],.15)
        self.assertNotIn("lettering",self.build(svg(A+B+label+'<rect width="32" height="18" fill="white"/>'))[1])

    def test_knockout_lettering(self):
        knockout='<path id="label-a" d="M39 33H54V45H39Z" fill="#ffffff"/>'
        files,report,_=self.build(svg(A+B+knockout),svg(A+knockout))
        self.assertGreater(report["lettering"]["alternate"]["changed_area_pct"],0)
        self.assertIn("alternate-lettering.png",files)

    def test_hidden_geometry(self):
        first=svg(A+B+'<rect x="0" y="80" width="200" height="20" fill="#FFFFFF"/>')
        other=first.replace(B,B+'<path d="M1 81L140 98L198 81Z" fill="#225588"/>')
        with self.assertRaises(ValueError):self.build(first,other)

    def test_faint_or_absent(self):
        with self.assertRaisesRegex(ValueError,'grey proof'):self.build(RAW.replace('#EE0000','#FCFCFC'))
        with self.assertRaises(ValueError):self.build(focus='absent')
        with self.assertRaises(ValueError):self.build(detail='signal')

    def test_isoluminant_signal(self):
        backdrop='<rect width="200" height="100" fill="#007900"/>'
        with self.assertRaisesRegex(ValueError,'grey proof'):
            self.build(svg(backdrop+A+B))

    def test_hidden_detail(self):
        cover='<rect x="106" y="15" width="50" height="60" fill="#FFFFFF"/>'
        with self.assertRaisesRegex(ValueError,'hidden local'):self.build(svg(A+B+cover))

    def test_panel_repetition_requests_inspection(self):
        cards=''.join('<rect x="%d" y="5" width="36" height="35" fill="#555555"/>'%x for x in [7,75,152])
        info=self.build(svg(cards+A+B))[1]
        self.assertIn('repeated_frames',info['inspect'])

    def test_colourful_and_monochrome_can_both_pass_preflight(self):
        self.assertEqual(len(self.build()[1]['swatches']),2)
        mono=RAW.replace('#EE0000','#242424').replace('#007900','#474747')
        self.assertFalse(self.build(mono)[1]['swatches'])

    def test_reject_explanatory_tier(self):
        lines='<text x="10" y="75" textLength="40" font-weight="bold" font-size="13">Focus</text>'
        lines+='<text x="10" y="88" textLength="51" font-size="9">Extra words here</text>'
        with self.assertRaisesRegex(ValueError,'explanatory'):self.build(svg(A+B+lines))

    def test_cli_no_overwrite_or_approval(self):
        with tempfile.TemporaryDirectory()as tmp:
            d=Path(tmp)
            args=SimpleNamespace(svg=d/'a.svg',alternate=d/'b.svg',out_dir=d/'proof',focus='signal',detail='joint')
            args.svg.write_text(RAW)
            args.alternate.write_text(ALT)
            result=ap.command(args)
            self.assertFalse(result['approved'])
            self.assertTrue(result['review_required'])
            with self.assertRaises(ValueError):ap.command(args)

    def test_current_independent_review_contract(self):
        from harness.composition import FACETS
        with tempfile.TemporaryDirectory()as tmp:
            d=Path(tmp)
            alt=d/'alt.svg'
            alt.write_text(ALT)
            primary=d/'main.svg'
            primary.write_text(RAW)
            gate=SimpleNamespace(art_proof=True,composition=True,key=str,path=Path,
                  plan={'scope':{'protected_inputs':[dict(path=str(alt),sha256=sha(alt))]}})
            _,info,key=self.build()
            notes=dict(proof_sha256=key,decision='accept',detail='joint',
                       gain='Connect the isolated marks',tradeoff='The compact outline is lost',
                       grey_read='The round silhouette remains',close_read='The join is unobscured',
                       restraint='Additional framing would crowd it',
                       ink_roles={k:'Distinct source signal '+k for k in info['swatches']},
                       findings={k:'Review finding at '+k for k in info['inspect']})
            record=dict(art_proof=notes,alternate_svg=str(alt),facets={k:dict(mark='signal',finding='Observation on '+k) for k in FACETS},
                      decision='accept',view=studio.proofs(RAW)[1],first_fixation='The round mark',next_relation='Neighbouring rectangle',
                      strongest_alternative='Triangle comparison',reason_to_keep='Position is clearer',negative_space='Room on the right',
                      print_risk='Shape equivalence in grey',evidence_mode='concept')
            def read(art,role='visual'):
                studio.check_review(gate,dict(studio=art,focus='signal'),role,primary)
            read(record)
            science=dict(record,comparison_basis='Equal counts in both images',unsupported_inference='No numerical values')
            with self.assertRaises(ValueError):read(science,'science')
            read(dict(science,art_proof=dict(notes,misreading='Area could be read as mass')),'science')
            for change in [dict(proof_sha256='old'),dict(decision='reject'),dict(findings={}),
                           dict(ink_roles={}),dict(close_read=notes['gain']),dict(tradeoff='')]:
                with self.assertRaises(ValueError):read(dict(record,art_proof=dict(notes,**change)))
            alt.write_text(ALT.replace('#326439','#232323'))
            with self.assertRaisesRegex(ValueError,'Unprotected'):read(record)


if __name__=='__main__':
    unittest.main()
