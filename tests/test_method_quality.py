"""Synthetic method gate cases. No real author or reviewer receipts."""
from pathlib import Path
import json
import tempfile
import unittest

from harness.composition import print_choices
from harness.lettering import scale_policy
from harness.method_quality import (DIMENSIONS, assessed, chain_audit, check_pair,
                                    inspect_method, score_gaps)
from harness.review_contracts import sha
from harness.scientific_typesetting import figure_sizes, formula


def observed():
    return dict(data='token rows',architecture='split and rejoin',direction='left to right',recognizable=True)


def synthetic_scores():
    return {k:dict(score=8, finding="Test finding "+k) for k in DIMENSIONS}


class MethodQuality(unittest.TestCase):
    def test_open_design_questions(self):
        from harness.method_quality import design_questions
        prompts=design_questions(dict(purpose='unseen operation', invariant='order',
            ports=dict(inputs=[1,2],outputs=[3,4]),states={'a':{}}))
        self.assertEqual(prompts['invariant'],'order')
        self.assertIn('conditional split',' '.join(prompts['questions']))
        self.assertIn('joint input',' '.join(prompts['questions']))
        self.assertIn('aligned states',' '.join(prompts['questions']))

    def test_free_desk_explores_relations_not_network_names(self):
        from harness.method_quality import design_questions
        def prompts(subject, relation):
            return design_questions(dict(topics=[subject], relations=relation,
                                         invariant='same trial'))['questions']
        self.assertEqual(prompts('vision',['update']),prompts('ecology',['update']))
        self.assertNotEqual(prompts('vision',['update']),prompts('vision',['merge']))
        self.assertIn('neutral replacement',' '.join(prompts('unseen','替换')))
        self.assertIn('new-action',' '.join(prompts('unseen',['new-action'])))
        self.assertIn('same trial',' '.join(prompts('unseen',['new-action'])))

    def test_representation_trials(self):
        from harness.method_quality import representation_audit
        plan=dict(family='novel operation',phrase='replace',depict='aligned cells',
                  why='keep identity',avoid='extra time step',retain='id',frames=['pair'],
                  alternatives=[dict(depict='inset',risk='loss of scale'),
                                dict(depict='separate copies',risk='looks parallel')])
        module=dict(visual_plan=plan,native_reason='exact positions')
        proof=dict(scopes={'pair':{},'cell':{'parent':'pair'},'other':{}},objects_in_use=[])
        def gaps(**kw):
            return representation_audit({'op':dict(module,visual_plan=dict(plan,**kw))},proof)[1]
        self.assertFalse(gaps())
        self.assertTrue(gaps(alternatives=[]))
        self.assertTrue(gaps(alternatives=[plan['alternatives'][0]]*2))
        self.assertTrue(gaps(alternatives=[dict(depict='Aligned   Cells',risk='x'),{}]))
        self.assertTrue(gaps(frames=['absent']))
        self.assertTrue(gaps(why=' '))
        self.assertTrue(representation_audit({'op':{}})[1])
        module.update(appearances={'sample':dict(allow_generation=True)})
        proof['objects_in_use']=[dict(material='sample',in_frame='other')]
        self.assertTrue(gaps())
        self.assertFalse(gaps(fallback={'sample':'failed print test, use exact native grid'}))
        proof['objects_in_use'][0]['in_frame']='cell'
        self.assertFalse(gaps())

    def test_reference_gray_is_not_a_theme_ink(self):
        from harness.plates import Score, JADE_INKS
        score=Score.__new__(Score)
        score.academic={}
        score.swatches=JADE_INKS
        self.assertEqual(score.color("reference.gray128"), "#808080")
        self.assertEqual(score.color("ink"), JADE_INKS["ink"])

    def test_floor_per_dimension(self):
        self.assertIn("inner_logic", DIMENSIONS)
        self.assertIn("notation", DIMENSIONS)
        self.assertEqual(score_gaps(synthetic_scores()), [])
        for key in DIMENSIONS:
            for valid in (8, 9, 10):
                scores=synthetic_scores()
                scores[key]["score"]=valid
                self.assertEqual(score_gaps(scores), [])
            for invalid in (True, 0, 5, 6, 7, 7.9, 8.5, 11, "8", None):
                scores=synthetic_scores()
                scores[key]["score"]=invalid
                self.assertTrue(score_gaps(scores))
            del scores[key]
            self.assertTrue(score_gaps(scores))
        scores=synthetic_scores()
        scores["layout"]=scores["artwork"]
        self.assertTrue(score_gaps(scores))

    def test_no_compensation(self):
        def check(scores, problems, original=True):
            result=dict(figures=[dict(gaps=[],accepted=original)])
            return assessed(result,[dict(scores=scores,blind_read=observed())],{0:problems})["accepted"]
        scores=synthetic_scores()
        self.assertTrue(check(scores,[]))
        self.assertFalse(check(scores,["clipping"]))
        self.assertFalse(check(scores,[],False))
        for entry in scores.values():
            entry["score"]=10
        scores["inner_logic"]["score"]=7
        self.assertFalse(check(scores,[]))

    def test_separate_current_reviews(self):
        with tempfile.TemporaryDirectory() as folder:
            image=Path(folder)/'test.image'
            paper=Path(folder)/'test.paper'
            image.write_bytes(b'synthetic image')
            paper.write_bytes(b'synthetic paper')
            files=[Path(folder)/f'{i}.json' for i in range(2)]
            for i,path in enumerate(files):
                record=dict(reviewer=f'fixture-{i}',image_sha256=sha(image),source_sha256=sha(paper),
                            decision='accept',blind_read=observed(),scores=synthetic_scores())
                path.write_text(json.dumps(record))
            self.assertEqual(check_pair(files,image,paper,[])['status'],'pass')
            with self.assertRaises(ValueError):
                check_pair([files[0]]*2,image,paper,[])
            record['scores']['layout']['score']=7
            files[1].write_text(json.dumps(record))
            self.assertEqual(check_pair(files,image,paper,[])['status'],'fail')
            image.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                check_pair(files,image,paper,[])

    def test_compound(self):
        scopes=dict(P=dict(parent=None),A=dict(parent='P'),B=dict(parent='P'),
                    C=dict(parent='P'),D=dict(parent=None))
        review=dict(walk=[dict(start='A',end='C',connections=[0])],
                    local_steps=[dict(ports=['B.E','C.W.0.75'])])
        def problems(paths):
            return chain_audit(dict(chains={'P':paths}),scopes,review)[1]
        self.assertFalse(problems([['A','C'],['B','C']]))
        for paths in ([],[['A','C']],[['C','A'],['B','C']],[['A','B','C']],
                      [['P','A']],[['D','A']],[['A']]):
            self.assertTrue(problems(paths))
        self.assertTrue(chain_audit(dict(atomic_reason="one"),scopes,review)[1])
        self.assertFalse(chain_audit(dict(atomic_reason="one"),scopes,{})[1])

    def test_print_ceiling(self):
        for body in (8.5, 9, 10, 11, 12, 16):
            sizes=figure_sizes(body)
            self.assertLess(sizes['body'], sizes['title'])
            self.assertLess(sizes['title'], body)
            with self.assertRaises(ValueError):
                scale_policy(body, None, body)
        for scale, ok in ((1.0,True),(1.1,False),(1.2,False)):
            result=print_choices(dict(columns=[dict(width_pt=100)]),(100,50),9,11,
                                 dict(slot_pt=[100*scale,100],largest_pt=10))
            self.assertEqual(result["options"][0]["usable"],ok)
            self.assertEqual(result["options"][0]["below_body"],ok)

    def test_notation_and_titles(self):
        def gaps(text,size=9.5,body=11,**kw):
            return inspect_method(dict(atomic_reason='test',**kw),
                      dict(reviewer={},artist=dict(print_pt=(100,70))),
                      [(text,size,(0,0,5,5))],body)['gaps']
        self.assertTrue(gaps("Title",11))
        self.assertTrue(gaps("Title",body=None))
        self.assertTrue(gaps("Input Q"))
        self.assertTrue(gaps("M_0"))
        self.assertFalse(gaps("Q",literal_labels={'Q':'literal answer token'}))
        self.assertFalse(gaps(r'Query $Q_{t}$ and $\mathcal{M}$'))
        self.assertFalse(gaps("QA model"))
        self.assertTrue(gaps("a\ufffd"))
        formula(dict(id='test',latex=r'\ell(I_{\varnothing})+\mathbf{Q}_{i}^{\top}\mathcal{M}'))
        with self.assertRaises(ValueError):
            formula(dict(id='test',latex=r'\input{a}'))

    def test_jury_and_recheck_require_fresh_independent_scores(self):
        import fitz
        from PIL import Image
        from harness.figures import jury, recheck
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            pdf=root/'test.pdf'
            with fitz.open() as doc:
                page=doc.new_page()
                for i in range(6):
                    page.insert_text((20,50+20*i),"Synthetic example with parallel steps and a single decision.")
                doc.save(pdf)
            image=root/'sample.png'
            Image.new('RGB',(64,64),'white').save(image)

            Image.new('RGB',(64,64),'green').save(image.with_suffix('.ink.png'))

            def fake(out,role,prompt,images=(),resume=None):
                if not resume:
                    self.assertNotIn("scores",prompt)
                    return role,json.dumps(dict(readings=[dict(seen=['two inputs'],blind_read=observed())]))
                self.assertIn("inner_logic",prompt)
                self.assertIn("below 8/10",prompt)
                record=dict(requirements=[dict(page="1",quote="example with parallel steps",
                             rule="parallel",refs=[1],result="clear")],omissions=[],
                             decision="accept",art="fixture",fix="none",scores=synthetic_scores())
                if role=="audit-visual":
                    record["scores"]["inner_logic"]["score"]=7
                if role.startswith("recheck"):
                    record.update(remaining=[],resolved=[],blind_read=observed())
                    if role=="recheck-science":
                        del record["scores"]["notation"]
                return resume,json.dumps(dict(figures=[record]))
            review=root/'review'
            result=jury(pdf,[image],review,caller=fake,methods={0:[]})
            self.assertEqual(result['draft_decision'],'revise')
            self.assertTrue(result['readers']['science']['accepted'])
            self.assertIn('inner_logic 7/10', (review/'redesign.md').read_text())
            Image.new('RGB',(64,64),'blue').save(image)
            result=recheck(pdf,[image],review,caller=fake,methods={0:[]})
            self.assertEqual(result['informed_decision'],'revise')
            self.assertIn('Missing score notation',result['readers']['science']['figures'][0]['quality_gaps'])

class PrimitiveGate(unittest.TestCase):
    def test_mapping(self):
        from harness.method_quality import primitive_gaps, blind_gaps
        row=dict(source='Eq. 2',primitive='KV stack',input='all rows',output='selected rows',operator='gather',color_role='keys')
        self.assertFalse(primitive_gaps({'kv':row},['kv']))
        self.assertTrue(primitive_gaps({'kv':row},['kv','rotate']))
        self.assertTrue(primitive_gaps({'kv':dict(row,primitive='icon')},['kv']))
        self.assertTrue(blind_gaps({}))
        self.assertTrue(blind_gaps(dict(blind_read=dict(observed(),recognizable=False))))
        self.assertFalse(blind_gaps(dict(blind_read=observed())))

class StageCardGate(unittest.TestCase):
    def test_preserve_inner_cards(self):
        from harness.method_quality import stage_card_gaps
        scopes={'stage':{'role':'group'},'A':{'parent':'stage'}}
        self.assertTrue(stage_card_gaps(scopes,[]))
        scopes['B']={'parent':'stage'}
        self.assertFalse(stage_card_gaps(scopes,['stage']))
        self.assertTrue(stage_card_gaps({'a':{},'b':{}},[]))
        self.assertFalse(stage_card_gaps({'a':{}},[],True))

class MethodStructure(unittest.TestCase):
    def test_structure_ids_and_coverage(self):
        from harness.method_quality import STRUCTURE_CHECKS, require_structure_checks
        root=Path(__file__).resolve().parents[1]/'paper-figure-workflow'
        plan=json.loads((root/'templates/plan.template.json').read_text())
        steps=plan['steps']
        saved=json.dumps(steps)
        require_structure_checks(steps)
        self.assertEqual(saved,json.dumps(steps))
        for step in steps:
            if step['id'] in ('blueprint','canvas'):
                self.assertTrue(set(STRUCTURE_CHECKS)<=set(step['required_checks']))
            if step['id']=='canvas':
                self.assertEqual(set(step['required_checks']),set().union(*step['reviewer_checks'].values()))
        text=(root/'references/method-quality.md').read_text()
        for key in STRUCTURE_CHECKS:
            self.assertIn('- [ ] `'+key+'`',text)

    def test_new_method_plans(self):
        from harness.method_quality import require_structure_checks
        steps=[dict(id='blueprint',required_checks=[]),
               dict(id='canvas',required_checks=['connector_semantics','art_direction'],
                    reviewer_checks=dict(science=['connector_semantics'],visual=['art_direction'])),
               dict(id='patch',required_checks=['placement'])]
        require_structure_checks(steps)
        self.assertEqual(len(steps[0]['required_checks']),4)
        self.assertEqual(steps[2]['required_checks'],['placement'])
        self.assertIn('example_binding',steps[1]['reviewer_checks']['science'])
        self.assertIn('frame_hierarchy',steps[1]['reviewer_checks']['visual'])
        self.assertTrue(all('port_convergence' in v for v in steps[1]['reviewer_checks'].values()))

    def test_three_stroke_levels(self):
        from harness.plates import structural_stroke
        stage,core,secondary=[structural_stroke(level,'#142437',.9) for level in ('L1','L2','L3')]
        self.assertTrue(stage[2])
        self.assertFalse(core[2] or secondary[2])
        self.assertLess(secondary[1],stage[1])
        self.assertLess(stage[1],core[1])
        self.assertEqual(core[0],'#142437')
        self.assertEqual(len({s[0] for s in (stage,core,secondary)}),3)
