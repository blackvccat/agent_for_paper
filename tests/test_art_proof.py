"""Art Proof Communication Signal Audit regression cases."""
import copy
import json
import sys
import tempfile
import unittest
from harness import art_proof as ap, studio
from harness import communication as c
from harness.review_contracts import sha
from harness.signal_audit import audit_signals
from pathlib import Path
from types import SimpleNamespace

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


# Communication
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


# Signal audit
def sample():
    return dict(theme="acl_compact", palette={"swatch": "#FF0000"},
                connectors=[dict(id="a", color="#f00", semantics={"phase": "training"}),
                            dict(id="b", color="#006A00")],
                color_intent={"signals": {"a": "input", "b": "result"}})


class SignalAuditTests(unittest.TestCase):
    def test_legacy_and_inferred_groups(self):
        self.assertEqual(audit_signals({})["groups"], {})
        self.assertEqual(audit_signals({}, {})["total_length_pt"], 0)
        report = audit_signals(dict(connectors=[
            dict(id="a", semantics={"phase": "training"}, dashed=True),
            dict(id="b", dash_array="2,3"), dict(id="c"), dict(id="d")],
            color_profile={"roles": {"c": "focus"}}))
        self.assertEqual(set(report["groups"]), {"training", "dashed", "focus", "solid"})
        self.assertEqual(report["groups"]["solid"]["styles"][0]["width_pt"], 1.3)
        self.assertEqual(len(report["pairs"]), 6)

    def test_pure_replay_and_independent_simulations(self):
        scene = sample()
        previous = copy.deepcopy(scene)
        report = audit_signals(scene)
        self.assertEqual(scene, previous)
        self.assertEqual(json.loads(json.dumps(report, allow_nan=False)), report)
        self.assertNotIn("total_length_pt", report)
        self.assertEqual(report["pairs"][0]["classes"], ["input", "result"])
        self.assertEqual(report["pairs"][0]["risks"], ["protanopia_delta_e76"])
        self.assertGreater(report["pairs"][0]["delta_lstar"], 10)
        self.assertEqual(report["review_count"], 1)
        self.assertTrue(report["warnings"])
        scene["connectors"].reverse()
        self.assertEqual(audit_signals(scene), report)
        scene["connectors"][0]["color"] = "#0A0"
        self.assertEqual(audit_signals(scene)["pairs"][0]["risks"],
                         ["delta_lstar", "deuteranopia_delta_e76"])
        scene["connectors"][0]["color"] = "white"
        self.assertEqual(audit_signals(scene)["review_count"], 0)

    def test_multiple_styles_and_redundancy(self):
        scene = sample()
        scene["connectors"][1].update(color="black")
        scene["connectors"].append(dict(id="c", color="#000"))
        scene["color_intent"]["signals"]["c"] = "input"
        pair = audit_signals(scene)["pairs"][0]
        self.assertEqual(pair["delta_lstar"], 0)
        self.assertEqual(pair["unencoded_example"], ["c", "b"])
        scene["connectors"][1].update(width_pt=1.25)
        pair = audit_signals(scene)["pairs"][0]
        self.assertTrue(pair["review"])
        self.assertIsNone(pair["unencoded_example"])
        scene["connectors"][1].update(width_pt=1, dashed=True)
        pair = audit_signals(scene)["pairs"][0]
        self.assertTrue(pair["dash_distinct"])
        self.assertIsNone(pair["unencoded_example"])

    def test_nested_legend_matches_rendered_defaults(self):
        scene = sample()
        divider = dict(type="divider", id="key", color="swatch", bbox=[0, 0, 12, 2])
        scene.update(groups=[dict(objects=[dict(type="box", objects=[divider])])])
        scene["color_intent"]["legend"] = {"key": "a"}
        with self.assertRaisesRegex(ValueError, "Legend"):
            audit_signals(scene)
        scene["connectors"][0]["dash_array"] = "3,2"
        self.assertEqual(audit_signals(scene)["legend"], {"key": "a"})
        divider["bbox"][2] = 6
        with self.assertRaisesRegex(ValueError, "too short"):
            audit_signals(scene)
        divider.update(color="white")
        with self.assertRaisesRegex(ValueError, "color"):
            audit_signals(scene)

    def test_bad_intent(self):
        for field, value in [("legend", {"missing": "a"}), ("legend", {"key": "missing"}),
                             ("signals", {"key": "input"}), ("signals", {"a": " "}),
                             ("signals", []), ("legend", {"key": 0})]:
            scene = sample()
            scene.update(objects=[dict(id="key", type="text")])
            scene["color_intent"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                audit_signals(scene)

    def test_measured_lengths_require_complete_matching_ids(self):
        scene = sample()
        rows = {"a": {"total_length_pt": 12}, "b": {"total_length_pt": 36}}
        result = audit_signals(scene, {"per_connector": rows})
        self.assertEqual(result["total_length_pt"], 48)
        self.assertEqual(result["groups"]["input"]["length_pt"], 12)
        self.assertEqual(result["groups"]["result"]["length_share"], .75)
        for bad in [{}, {**rows, "other": {}}, {**rows, "b": {"total_length_pt": float("nan")}}]:
            with self.assertRaises(ValueError):
                audit_signals(scene, {"per_connector": bad})
