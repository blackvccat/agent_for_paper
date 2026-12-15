"""Synthetic ink, review and manuscript regressions; no peer decisions are created."""
import sys
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness import communication as c

INK = '''<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">
<path id="edge" stroke="#145577" stroke-width="3" d="M12 20 L85 40"/>
<g id="label-curve"><rect width="40" height="8"/></g>
<circle id="origin" cx="12" cy="20" r="6" fill="#114422"/></svg>'''


class InkTests(unittest.TestCase):
    def test_remove_letters_even_as_paths(self):
        imgs, measurements=c.probes(INK,['edge'],INK.replace('#114422','#551111'))
        self.assertEqual(measurements['shape_distance'],0)
        self.assertGreater(measurements['features']['edge']['changed'],100)
        self.assertNotEqual(imgs['blind.png'],imgs['without-edge.png'])
        self.assertNotIn('label-curve',[x.get('id') for x in c.strip_labels(INK).iter()])

    def test_hidden_offpage_and_label_only(self):
        for mark in ('label-curve','missing','../bad'):
            with self.assertRaises(ValueError):
                c.probes(INK,[mark])
        with self.assertRaises(ValueError):
            c.probes(INK.replace('cx="12"','cx="-50"'),['origin'])
        with self.assertRaises(ValueError):
            c.probes(INK.replace('id="edge"','id="label-edge"').replace('id="origin"','id="label-start"'))

    def test_whole_plate_and_wrong_witness(self):
        enclosed=INK.replace('<path id="edge"','<g id="whole"><path id="edge"').replace('</svg>','</g></svg>')
        with self.assertRaisesRegex(ValueError,'entire drawing'):
            c.probes(enclosed,['whole'])
        for row in ({},{'focus':'origin'}):
            with self.assertRaisesRegex(ValueError,'declared focus'):
                c.check_focus(row,{'focus':'edge'})

    def test_veto(self):
        d=dict(critique=dict(observations=[dict(id='A',verdict='reject')]),
               deck=dict(drafts=[dict(id='a')]),decision=dict(primary='a'))
        with self.assertRaises(ValueError):
            c.require_choice(d)
        d['critique']['observations'][0]['verdict']='keep'
        d['critique']['preference']='none'
        with self.assertRaises(ValueError):
            c.require_choice(d)

    def test_no_automatic_approval(self):
        row={k:k+' observation' for k in ('first_read','lost_relation','surviving_relation')+c.COMMON+c.ART}
        row.update(role='visual',reader='v',verdict='pass',unresolved=[],prefer='candidate',
            label_dependency='identification_only',blind_sha256='a',witness_sha256='b',
            claims={'A':dict(visible='One rising line',risk='unclear direction')})
        def validate(**delta):
            c.validate_read(dict(row,**delta),'visual','v','a','a','b',['A'])
        validate()
        for change in [dict(reader='a'),dict(claims={}),dict(encoding='ok'),dict(witness_sha256='z'),
                       dict(unresolved=['button has no target']),dict(label_dependency='captions'),
                       dict(prefer='neither'),dict(encoding=row['print']),dict(role='science')]:
            with self.assertRaises(ValueError):
                validate(**change)

    def test_revision_without_review(self):
        old={'figure_reviews':[dict(figure_id='x')]}
        gate=SimpleNamespace(steps={'c':old},mode=lambda:'manuscript_revision',
                             plan={'scope':{'preservation':{'outputs':['x']}}},key=str)
        with self.assertRaises(ValueError):
            c.declared(gate)

    def test_publication_replaces_prior_and_excludes_strays(self):
        from harness.workflow_helpers import _workflow_gate
        import json
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            plan=root/'plan.json'
            plan.write_text(json.dumps(dict(scope=dict(deliverables_root='deliverables'),
                figure_review_contract_version=2,steps=[
                dict(id='old',status='passed',figure_reviews=[dict(figure_id='f',scene='scene.json')]),
                dict(id='new',status='passed',publications=[dict(id='f',study='art',
                    final='deliverables/patched_paper/text.pdf')])])))
            gate=_workflow_gate(plan)
            out=root/'deliverables'
            plate=out/'figures/test.pdf'
            pdf=out/'patched_paper/text.pdf'
            extra=pdf.with_name('other.pdf')
            proof=root/'art/proof'
            for d in (proof,plate.parent,pdf.parent):
                d.mkdir(parents=True)
            for name in ('figure.pdf','figure.png','method.svg'):
                (proof/name).write_bytes(name.encode())
            pdf.write_bytes(b'manuscript')
            def verify():
                return gate.deliverables([dict(artifact_hashes={str(x):'' for x in (pdf,plate,extra)})],
                                        out/'qa_and_advisory/release.json')
            plate.write_bytes(b'old')
            with self.assertRaisesRegex(ValueError,'approved figure'):
                verify()
            plate.write_bytes(b'figure.pdf')
            verify()
            extra.write_bytes(b'stray')
            with self.assertRaisesRegex(ValueError,'reviewed manuscript'):
                verify()

    def test_true_page_and_false_claims(self):
        import fitz
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)
            src,art,final=[base/n for n in ('src.pdf','art.pdf','final.pdf')]
            with fitz.open() as d:
                p=d.new_page(width=300,height=400)
                for y in (28,48,68,88):
                    p.insert_text((30,y),'A real example in the body',fontsize=10)
                x=p.search_for('A real example in the body')[0].x1
                d.save(src)
            with fitz.open() as d:
                p=d.new_page(width=x-30,height=55)
                p.draw_line((10,8),(88,31),color=(.8,.1,.2),width=4)
                d.save(art)
            with fitz.open(src) as d, fitz.open(art) as f:
                p=d[0];slot=fitz.Rect(30,120,x,175)
                p.show_pdf_page(slot,f,0)
                p.insert_text((30,190),'An invented caption',fontsize=10)
                d.save(final)
            settings=dict(format_evidence='sampled equal line widths',purpose='identify a change',
                reading_order='first discussed here',alternative='earlier above the heading',
                decision='after the example',page=1,roi=list(slot),permitted_widths=[slot.width],
                protected=[dict(page=1,rect=[0,0,250,90])],caption_rect=[30,176,x,196],
                reference_page=1,reference='A real example',sample_pages=[1])
            def check(**changes):
                c.validate_placement(src,final,art,dict(settings,**changes))
            check()
            for changes in [dict(roi=list(slot+(10,0,10,0))),dict(roi=list(slot+(0,99,0,99))),
                            dict(reference='missing quote'),dict(permitted_widths=[120]),
                            dict(protected=[]),dict(protected=[dict(page=1,rect=list(slot))]),
                            dict(caption_rect=list(slot)),dict(reference_page=0)]:
                with self.assertRaises(ValueError):
                    check(**changes)


if __name__=='__main__':
    unittest.main()
