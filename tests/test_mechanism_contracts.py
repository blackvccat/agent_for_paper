"""Source-derived positive and omission/adversarial fixtures, entirely temporary."""
from copy import deepcopy
from harness.method_options import propose
from harness.method_design import REVIEW, audit_expression
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from harness.review_contracts import reference, validate_bundle
from harness.mechanism_contracts import (validate_mechanism, validate_mechanism_review,
    validate_blueprint, validate_scene_contract, validate_final_completeness, validate_art_review)


def save(p,v): Path(p).write_text(json.dumps(v,indent=2),encoding="utf-8")


def fixture(base):
    """Synthetic training method includes a non-forward prerequisite and a feedback loop."""
    base=Path(base)
    (base/'source.txt').write_text('Historical records X enter a shared encoder. Predictions and daily whole-group cutoff k determine ranking loss. Loss enters a gradient-balancing update that changes shared parameters. Labels are training-only.',encoding='utf-8')
    names=[('records','data'),('model','operation'),('cutoff','condition'),('loss','objective'),('update','operation')]
    edges=[('encode','records','model'),('predict','model','loss'),('select-k','cutoff','loss'),('differentiate','loss','update'),('feedback','update','model')]
    m={'schema_version':1,'status':'ready','figure_id':'Figure 1','purpose':'Explain ranking and shared training updates','scope_boundary':'Entire synthetic method paragraph; no excluded method logic',
       'sources':[reference(base/'source.txt')],'source_anchors':[{'id':'paragraph','source_index':0,'locator':'Synthetic paragraph 1','statement':'Ranking depends on predictions and whole-group k; the loss drives shared updates.'}],
       'nodes':[{'id':i,'kind':kind,'label':i,'description':'Source-defined '+i,'critical':True,'source_anchors':['paragraph']} for i,kind in names],
       'dependencies':[{'id':i,'source':s,'target':t,'action':i,'signal':'Source-defined quantity for '+i,'phase':'training','critical':True,'source_anchors':['paragraph']} for i,s,t in edges],
       'contributions':[{'id':'ranking-training','statement':'Daily cutoff and training update work together','source_anchors':['paragraph'],'required_path_ids':['train-loop','daily-k']}],
       'required_paths':[{'id':'train-loop','contribution_id':'ranking-training','phase':'training','node_ids':['records','model','loss','update','model'],'dependency_ids':['encode','predict','differentiate','feedback'],'reason':'Full forward and update chain'},
                         {'id':'daily-k','contribution_id':'ranking-training','phase':'training','node_ids':['cutoff','loss'],'dependency_ids':['select-k'],'reason':'Cutoff must actually enter ranking loss'}], 'unresolved_questions':[]}
    save(base/'mechanism.json',m)
    inv={'schema_version':1,'basis':'source_before_author_graph','reviewer':'reader','sources':m['sources'],'scope_observation':'Read the full raw paragraph independently before the author graph.',
         'obligations':[{'id':'daily-cutoff','kind':'dependency','description':'Whole-group cutoff controls ranking loss','source_locator':'Raw paragraph sentence 2'},
                        {'id':'training-chain','kind':'path','description':'The loss drives a shared update','source_locator':'Raw paragraph sentences 1–3'}]}
    save(base/'inventory.json',inv)
    review={'schema_version':1,'status':'pass','reviewer':'reader','mechanism':reference(base/'mechanism.json'),'source_inventory':reference(base/'inventory.json'),
            'source_coverage':[{'id':'daily-cutoff','disposition':'covered','node_ids':['cutoff','loss'],'dependency_ids':['select-k'],'path_ids':['daily-k'],'observation':'Required cutoff-to-loss dependency is present'},
                               {'id':'training-chain','disposition':'covered','node_ids':['model','loss','update'],'dependency_ids':['differentiate','feedback'],'path_ids':['train-loop'],'observation':'The entire update path is source-supported'}],
            'missing_logic':[],'unsupported_logic':[],'unresolved_questions':[]}
    save(base/'mechanism-review.json',review)
    b={'schema_version':2,'figure_id':'Figure 1','mechanism':reference(base/'mechanism.json'),'node_bindings':[{'id':i,'scene_ids':[i]} for i,_ in names],
       'dependency_bindings':[{'id':i,'representation':'connector','connector_ids':[i],'reason':'Explicit source-defined '+i+' relation'} for i,_,_ in edges],
       'art_direction':{'visual_thesis':'Cutoff selection is a prerequisite, with a separate shared-parameter training loop','focus_contribution_ids':['ranking-training'],'reading_order':['records','model','cutoff','loss','update'],
                        'layout_rationale':'Connect the side prerequisite to the objective and return the update to the model','hierarchy':'Overview plus focused daily-cutoff operation','negative_space':'Reserved input art is allocated before labels','style_id':'flat-v2','palette_reason':'Blue data, teal control and update',
                        'visual_treatments':[{'id':i,'mode':'asset_slot' if i=='records' else 'native_schematic','reason':'Represent the scientific '+i+' entity or operation',**({'slot_ids':['records']} if i=='records' else {})} for i,_ in names],
                        'asset_slots':[{'id':'records','parent':'input','bbox_pt':[10,10,34,34],'min_size_pt':[24,24],'semantic_subject':'Historical record sheets with neutral time series','purpose':'Identify temporal observations rather than generic storage','mechanism_node_ids':['records'],'style_id':'flat-v2'}]}}
    save(base/'blueprint.json',b)
    scene={'canvas_pt':[250,160],'style_policy':'publication_flat','scientific_contract':{'version':2,'mechanism':reference(base/'mechanism.json'),'blueprint':reference(base/'blueprint.json')},
           'groups':[{'id':'input','bbox':[5,5,40,40]},{'id':'ranking','bbox':[70,40,180,120]}],
           'objects':[{'id':'records','type':'image','parent':'input','bbox':[10,10,34,34],'path':'records.png','asset_slot':{'semantic_subject':b['art_direction']['asset_slots'][0]['semantic_subject']}},
                      {'id':'model','type':'encoder_block','bbox':[50,10,80,40]}, {'id':'cutoff','type':'math','text':'k','parent':'ranking','bbox':[80,50,100,65]},
                      {'id':'loss','type':'math','text':'L(k,p)','parent':'ranking','bbox':[120,50,170,65]}, {'id':'update','type':'operator','bbox':[190,50,210,70]}],
           'connectors':[{'id':i,'from':{'id':s,'port':'right'},'to':{'id':t,'port':'left'},'semantics':{'source_object':s,'target_object':t,'action':i,'signal':'Scientific '+i,'phase':'training','source_locator':'Synthetic paragraph'}} for i,s,t in edges]}
    save(base/'scene.json',scene)
    final={**review,'final_scene':reference(base/'scene.json')}
    for field,items in [('mechanism_coverage',m['nodes']),('dependency_coverage',m['dependencies']),('path_readback',m['required_paths'])]:
        final[field]=[{'id':v['id'],'visual_evidence':'Actual visible '+v['id'],'source_verification':'Matches raw source paragraph and independent inventory','complete':True} for v in items]
    save(base/'semantic.json',final)
    art={'blueprint':reference(base/'blueprint.json'),'art_assessments':[{'id':i,'observation':'Distinct visible structure supports '+i,'evidence':'Observed full print view and detail region','acceptable':True} for i in ['hierarchy','mechanism_visuals','composition','icon_integration','print_readability']],
         'visual_treatment_review':[{'id':i,'observation':'Planned expression matches actual scientific role','adequate':True} for i,_ in names]}
    save(base/'art.json',art)
    return m,b,scene,review,final,art


class MechanismTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='mechanism-contract-');self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.m,self.b,self.scene,self.review,self.final,self.art=fixture(self.base)

    def refresh(self):
        save(self.base/'mechanism.json',self.m)
        self.b['mechanism']=reference(self.base/'mechanism.json');save(self.base/'blueprint.json',self.b)
        self.scene['scientific_contract'].update(mechanism=reference(self.base/'mechanism.json'),blueprint=reference(self.base/'blueprint.json'));save(self.base/'scene.json',self.scene)
        self.review['mechanism']=reference(self.base/'mechanism.json');save(self.base/'mechanism-review.json',self.review)
        self.final['mechanism']=reference(self.base/'mechanism.json');save(self.base/'semantic.json',self.final)
        self.art['blueprint']=reference(self.base/'blueprint.json');save(self.base/'art.json',self.art)

    def test_scientific_publication_limits_only_allow_stricter_overrides(self):
        self.scene["style_policy"]="publication_flat"
        for key,value in (("style_policy","legacy"),("enforce_stage_envelope",False),("max_connector_backtrack_pt",13),
                          ("max_connector_backtrack_pt",float("nan")),("max_crossings_per_connector",5)):
            candidate=copy.deepcopy(self.scene);candidate[key]=value;save(self.base/'scene.json',candidate)
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                validate_scene_contract(self.base/'scene.json',final=True)
        self.scene.update(enforce_stage_envelope=True,max_connector_backtrack_pt=8,max_crossings_per_connector=2)
        save(self.base/'scene.json',self.scene)
        validate_scene_contract(self.base/'scene.json',final=True)

    def test_full_source_to_art_contract_passes(self):
        validate_mechanism_review(self.base/'mechanism.json',self.base/'mechanism-review.json','reader')
        validate_final_completeness(self.base/'scene.json',self.base/'semantic.json','reader')
        validate_art_review(self.base/'scene.json',self.base/'art.json')

    def test_old_arrow_checks_on_v2_cannot_bypass_completeness(self):
        from tests.test_review_contracts import png
        png(self.base/'figure.png')
        from harness.method_quality import DIMENSIONS
        self.final['scores']={k:dict(score=8,finding='Synthetic fixture '+k) for k in DIMENSIONS}
        self.final.update(final_scene=reference(self.base/'scene.json'),final_figure=reference(self.base/'figure.png'),
                          blind_read_summary='Source records, prediction, cutoff-conditioned objective, update and feedback are visible.',arrows=[])
        for c in self.scene['connectors']:
            sem=c['semantics'];self.final['arrows'].append({'id':c['id'],'read_source':sem['source_object'],'read_target':sem['target_object'],
                'read_action':sem['action'],'read_signal':sem['signal'],'phase':'training','visual_evidence':'Visible named relation in synthetic fixture',
                'source_verification':'Independent paragraph comparison','unambiguous':True,'matches_source':True})
        save(self.base/'semantic.json',self.final)
        result=validate_bundle(self.base/'scene.json',self.base/'figure.png','reader',{'connector_semantics'},self.base/'semantic.json')
        self.assertEqual(result['checks']['source_completeness']['dependencies'],5)
        self.final.pop('dependency_coverage');save(self.base/'semantic.json',self.final)
        with self.assertRaisesRegex(ValueError,'Missing dependency_coverage'):
            validate_bundle(self.base/'scene.json',self.base/'figure.png','reader',{'connector_semantics'},self.base/'semantic.json')

    def test_coordinates_cannot_enter_source_reconstruction(self):
        self.m['nodes'][0]['bbox']=[1,1,2,2];self.refresh()
        with self.assertRaisesRegex(ValueError,'precede coordinates'):validate_mechanism(self.base/'mechanism.json')

    def test_disconnected_or_reversed_critical_path_rejected(self):
        self.m['required_paths'][1]['node_ids'].reverse();self.refresh()
        with self.assertRaisesRegex(ValueError,'Disconnected or reversed'):validate_mechanism(self.base/'mechanism.json')

    def test_critical_logic_cannot_be_left_off_contribution_paths(self):
        self.m['nodes'].append({'id':'new-critical','kind':'condition','label':'threshold','description':'A necessary source condition','critical':True,'source_anchors':['paragraph']});self.refresh()
        with self.assertRaisesRegex(ValueError,'Critical mechanism node'):validate_mechanism(self.base/'mechanism.json')

    def test_unresolved_evidence_stops_layout(self):
        self.m['unresolved_questions']=['Cannot determine which prediction supplies ranking scores'];self.refresh()
        with self.assertRaisesRegex(ValueError,'Unresolved scientific'):validate_blueprint(self.base/'blueprint.json')

    def test_source_tampering_rejected(self):
        (self.base/'source.txt').write_text('Changed source')
        with self.assertRaisesRegex(ValueError,'Stale or empty'):validate_mechanism(self.base/'mechanism.json')

    def test_author_derived_inventory_not_independent_coverage(self):
        p=self.base/'inventory.json';inv=json.loads(p.read_text());inv['basis']='author_graph';save(p,inv)
        self.review['source_inventory']=reference(p);self.refresh()
        with self.assertRaisesRegex(ValueError,'before the author'):validate_mechanism_review(self.base/'mechanism.json',self.base/'mechanism-review.json','reader')

    def test_source_discovered_missing_logic_rejected_even_if_author_graph_consistent(self):
        inv=json.loads((self.base/'inventory.json').read_text());inv['obligations'].append({'id':'omitted-label-construction','kind':'dependency','description':'Raw-source label construction also required','source_locator':'Source sentence 4'});save(self.base/'inventory.json',inv)
        self.review['source_inventory']=reference(self.base/'inventory.json');self.refresh()
        with self.assertRaisesRegex(ValueError,'independently discovered'):validate_mechanism_review(self.base/'mechanism.json',self.base/'mechanism-review.json','reader')

    def test_dependency_cannot_pass_as_a_word_mention(self):
        self.review['source_coverage'][0]['dependency_ids']=[];self.refresh()
        with self.assertRaisesRegex(ValueError,'only mentioned'):validate_mechanism_review(self.base/'mechanism.json',self.base/'mechanism-review.json','reader')

    def test_essential_obligation_cannot_be_excluded(self):
        self.review['source_coverage'][0].update(disposition='out_of_scope',exclusion_reason='To fit the figure',changes_figure_claim=True);self.refresh()
        with self.assertRaisesRegex(ValueError,'Cannot exclude'):validate_mechanism_review(self.base/'mechanism.json',self.base/'mechanism-review.json','reader')

    def test_missing_cutoff_loss_dependency_binding_rejected(self):
        self.b['dependency_bindings']=[v for v in self.b['dependency_bindings'] if v['id']!='select-k'];self.refresh()
        with self.assertRaisesRegex(ValueError,'omits a source mechanism or dependency'):validate_blueprint(self.base/'blueprint.json')

    def test_all_existing_arrows_correct_but_critical_arrow_absent_rejected(self):
        self.scene['connectors']=[v for v in self.scene['connectors'] if v['id']!='select-k'];self.refresh()
        with self.assertRaisesRegex(ValueError,'realized connectors'):validate_scene_contract(self.base/'scene.json')

    def test_mapping_k_to_an_unrelated_existing_arrow_rejected(self):
        next(v for v in self.b['dependency_bindings'] if v['id']=='select-k')['connector_ids']=['encode'];self.refresh()
        with self.assertRaisesRegex(ValueError,'disconnected dependency'):validate_scene_contract(self.base/'scene.json')

    def test_detached_note_cannot_claim_internal_dependency(self):
        self.b['dependency_bindings'][2].update(representation='internal_operation',container_id='ranking',label_ids=['relation'])
        self.scene['objects'].append({'id':'relation','type':'text','text':'uses k','bbox':[210,120,240,140]});self.refresh()
        with self.assertRaisesRegex(ValueError,'Detached notes'):validate_scene_contract(self.base/'scene.json')

    def test_visible_formula_inside_actual_operation_is_supported(self):
        self.b['dependency_bindings'][2].update(representation='internal_operation',container_id='ranking',label_ids=['loss'])
        self.scene['connectors']=[v for v in self.scene['connectors'] if v['id']!='select-k'];self.refresh()
        validate_scene_contract(self.base/'scene.json')

    def test_invisible_internal_computation_container_rejected(self):
        self.b['dependency_bindings'][2].update(representation='internal_operation',container_id='ranking',label_ids=['loss'])
        next(v for v in self.scene['groups'] if v['id']=='ranking').update(fill='none',stroke='none');self.refresh()
        with self.assertRaisesRegex(ValueError,'invisible anchor'):validate_scene_contract(self.base/'scene.json')

    def test_extra_scientific_arrow_needs_source_dependency(self):
        extra=copy.deepcopy(self.scene['connectors'][0]);extra['id']='unsupported-extra';self.scene['connectors'].append(extra);self.refresh()
        with self.assertRaisesRegex(ValueError,'no source-derived'):validate_scene_contract(self.base/'scene.json')

    def test_bidirectional_arrow_cannot_introduce_an_unsupported_reverse_relation(self):
        self.scene['connectors'][0].update(bidirectional=True)
        self.scene['connectors'][0]['semantics']['reverse_action']='request more records';self.refresh()
        with self.assertRaisesRegex(ValueError,'direction has no source-derived'):validate_scene_contract(self.base/'scene.json')

    def test_bidirectional_arrow_can_realize_both_source_dependencies(self):
        self.scene['connectors'][0].update(bidirectional=True)
        self.scene['connectors'][0]['semantics']['reverse_action']='request more records'
        self.m['dependencies'].append({'id':'request-records','source':'model','target':'records','action':'request more records','signal':'batch request','phase':'training','critical':True,'source_anchors':['paragraph']})
        self.m['required_paths'].append({'id':'reverse-request','contribution_id':'ranking-training','phase':'training','node_ids':['model','records'],'dependency_ids':['request-records'],'reason':'A separate source-defined reverse direction'})
        self.m['contributions'][0]['required_path_ids'].append('reverse-request')
        self.b['dependency_bindings'].append({'id':'request-records','representation':'connector','connector_ids':['encode'],'connector_directions':['reverse'],'reason':'Native single-line bidirectional scientific exchange'})
        self.refresh();validate_scene_contract(self.base/'scene.json')

    def test_full_path_review_not_just_arrow_review_required(self):
        self.final['path_readback'].pop();self.refresh()
        with self.assertRaisesRegex(ValueError,'source-derived path_readback'):validate_final_completeness(self.base/'scene.json',self.base/'semantic.json','reader')

    def test_reviewer_cannot_pass_missing_logic(self):
        self.final['missing_logic']=['A necessary source dependency is absent'];self.refresh()
        with self.assertRaisesRegex(ValueError,'Unresolved missing_logic'):validate_final_completeness(self.base/'scene.json',self.base/'semantic.json','reader')

    def test_all_text_core_contribution_is_not_art_direction(self):
        for v in self.b['art_direction']['visual_treatments']:v.update(mode='text')
        self.b['art_direction']['asset_slots']=[];self.refresh()
        with self.assertRaisesRegex(ValueError,'text-only'):validate_blueprint(self.base/'blueprint.json')

    def test_declaring_a_plain_box_to_be_a_schematic_is_rejected(self):
        next(v for v in self.scene['objects'] if v['id']=='model')['type']='box';self.refresh()
        with self.assertRaisesRegex(ValueError,'plain text box'):validate_scene_contract(self.base/'scene.json')

    def test_visual_treatments_must_cover_all_mechanisms(self):
        self.b['art_direction']['visual_treatments'].pop();self.refresh()
        with self.assertRaisesRegex(ValueError,'consider all mechanisms'):validate_blueprint(self.base/'blueprint.json')

    def test_postage_stamp_reservation_rejected(self):
        self.b['art_direction']['asset_slots'][0]['bbox_pt']=[10,10,18,18];self.refresh()
        with self.assertRaisesRegex(ValueError,'squeezed'):validate_blueprint(self.base/'blueprint.json')

    def test_unrealized_or_moved_reserved_art_rejected(self):
        self.scene['objects'][0]['bbox']=[12,12,30,30];self.refresh()
        with self.assertRaisesRegex(ValueError,'moved, shrank'):validate_scene_contract(self.base/'scene.json',final=True)

    def test_v35_reserved_art_allows_same_parent_nudge_above_min_size(self):
        self.scene['objects'][0]['bbox']=[12,12,36,36];self.refresh()
        validate_scene_contract(self.base/'scene.json',final=True)
        self.scene['objects'][0]['parent']='ranking';self.refresh()
        with self.assertRaisesRegex(ValueError,'changed parent'):validate_scene_contract(self.base/'scene.json',final=True)

    def test_v35_measure_text_catches_nested_subscript_floor(self):
        from harness.workflow_helpers import measure_scene_typography
        self.scene['min_math_pt']=6.0
        self.scene['objects'].append({'id':'bad_math','type':'math','latex':r'$\beta_n=\beta^{\sigma(V_n)}$','font_size':8.6,'bbox':[10,80,70,95]})
        self.refresh()
        res=measure_scene_typography(self.base/'scene.json')
        self.assertEqual(res['status'],'fail')
        self.assertTrue(any(i['code']=='math_glyph_below_minimum' and i['id']=='bad_math' for i in res['issues']))

    def test_scientific_limits_are_one_way(self):
        for key, value in {"max_connector_bends":3,"min_parallel_gap_pt":0,"min_text_pt":7.8,
                           "max_group_radius_pt":9,"min_math_pt":False,"min_connector_length_pt":11,
                           "max_head_ratio":.37,"min_arrowhead_pt":2,"min_bend_segment_pt":-1}.items():
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,key):
                save(self.base/"weaker.json", {**self.scene,key:value})
                validate_scene_contract(self.base/"weaker.json")
        save(self.base/"stricter.json", {**self.scene, "max_connector_bends":1, "min_parallel_gap_pt":7})
        validate_scene_contract(self.base/"stricter.json")

    def test_placeholder_allowed_for_skeleton_but_not_final(self):
        self.scene['objects'][0]['type']='icon';self.refresh();validate_scene_contract(self.base/'scene.json')
        with self.assertRaisesRegex(ValueError,'still a placeholder'):validate_scene_contract(self.base/'scene.json',final=True)

    def test_one_icon_does_not_waive_whole_figure_art_review(self):
        self.art['art_assessments']=[self.art['art_assessments'][3]];self.refresh()
        with self.assertRaisesRegex(ValueError,'whole figure'):validate_art_review(self.base/'scene.json',self.base/'art.json')

    def test_cli_accepts_complete_graph_and_rejects_omitted_dependency(self):
        cli=[sys.executable,str(ROOT/'harness/cli.py')]
        good=subprocess.run(cli+['check-mechanism','--mechanism',str(self.base/'mechanism.json'),'--review',str(self.base/'mechanism-review.json'),'--reviewer','reader'],capture_output=True,text=True)
        self.assertEqual(good.returncode,0,good.stdout+good.stderr)
        self.scene['connectors'].pop(2);self.refresh()
        bad=subprocess.run(cli+['check-blueprint','--blueprint',str(self.base/'blueprint.json'),'--scene',str(self.base/'scene.json')],capture_output=True,text=True)
        self.assertEqual(bad.returncode,2,bad.stdout+bad.stderr)


class Design(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bp, self.scene = self.root/"blueprint.json", self.root/"scene.json"
        m,b,s,_,self.sem,self.art = fixture(self.root)
        self.b,self.s = b,s
        art = b["art_direction"]
        art["asset_slots"] = []
        art["visual_treatments"][0].update(mode="native_schematic")
        art["visual_treatments"][0].pop("slot_ids")
        for row in art["visual_treatments"]:
            if row["id"] in ("cutoff", "loss"):
                row["mode"] = "text"
        s["objects"][0] = dict(id="records",type="tensor_stack",bbox=[10,10,34,34],parent="input")
        for o in s["objects"]:
            if o["type"] == "math":
                o.update(type="text",text="Group cutoff" if o["id"]=="cutoff" else "Ranking loss")
        self.x = b["explanation"] = dict(schema_version=1, purpose="overview",
            language=dict(source="en",target="en",anchor="paragraph"),
            question="What controls the ranking loss?", takeaway="Cutoff controls which predictions contribute.",
            reading_path_ids=["daily-k"], candidates=propose(m)["candidates"], selection_reason="Stress the feedback path",
            formulae=[],legend=dict(reason="All arrows are training dependencies",entries=[]))
        self.x["selected"] = self.x["candidates"][0]["id"]
        self.write()

    def write(self):
        save(self.bp,self.b)
        self.s["scientific_contract"]["blueprint"]=reference(self.bp)
        save(self.scene,self.s)

    def test_optional_math_full_path_review(self):
        report = {}
        validate_scene_contract(self.scene, final=True, method_report=report)
        self.assertEqual(report["expression"]["math_objects"], 0)
        self.assertTrue(report["independent_review_required"])
        self.sem["final_scene"] = reference(self.scene)
        self.art["blueprint"] = reference(self.bp)
        for kind,review,validate in (("semantic",self.sem,validate_final_completeness),("visual",self.art,validate_art_review)):
            path = self.root/(kind+".json")
            args = (self.scene,path,self.sem["reviewer"]) if kind=="semantic" else (self.scene,path)
            save(path,review)
            with self.assertRaisesRegex(ValueError,"explanation review"):
                validate(*args)
            review["explanation_review"]=dict({k:"Observed and tested "+k for k in REVIEW[kind]},acceptable=True)
            save(path,review)
            self.assertEqual(validate(*args)["status"],"pass")

    def test_cosmetic_duplicates_and_fixed_reproduction(self):
        first = self.x["candidates"][0]
        self.x["candidates"] = [first, dict(deepcopy(first), id="different", carrier="New palette")]
        self.write()
        with self.assertRaisesRegex(ValueError,"Duplicate structure"):
            validate_blueprint(self.bp)
        self.x["candidates"].pop()
        self.write()
        with self.assertRaisesRegex(ValueError,"Compare distinct"):
            validate_blueprint(self.bp)
        self.x.update(purpose="reproduction", constraint="Preserve supplied diagram layout")
        self.write()
        validate_blueprint(self.bp)

    def test_candidate_edges_cannot_drop_feedback(self):
        groups = self.x["candidates"][0]["groups"]
        next(g for g in groups if "feedback" in g["dependency_ids"])["dependency_ids"].remove("feedback")
        self.write()
        with self.assertRaisesRegex(ValueError,"partition"):
            validate_blueprint(self.bp)

    def test_preserve_language_unless_authorized(self):
        self.x["language"]["target"]="zh-Hans"
        self.write()
        with self.assertRaisesRegex(ValueError,"Language override"):
            validate_blueprint(self.bp)
        self.x["language"]["override_reason"]="User asked for a translated diagram"
        self.write()
        report={}
        validate_scene_contract(self.scene,method_report=report)
        self.assertIn("review_language_mix",report["expression"]["flags"])

    def test_native_math_needs_reason_and_real_source(self):
        o=next(o for o in self.s["objects"] if o["id"]=="cutoff")
        o.update(type="math",latex="$k$")
        self.write()
        with self.assertRaisesRegex(ValueError,"visible formula"):
            validate_scene_contract(self.scene)
        f=dict(object_id="cutoff",node_id="cutoff",source_anchor="invented",purpose="Name cutoff",
               loss_if_removed="Cannot identify k")
        self.x["formulae"]=[f]
        self.write()
        with self.assertRaisesRegex(ValueError,"source anchor"):
            validate_blueprint(self.bp)
        f["source_anchor"]="paragraph"
        self.write()
        validate_scene_contract(self.scene)

    def test_math_advisory_and_text_bypass(self):
        obj={"x":dict(type="text",text="y=x")}
        with self.assertRaisesRegex(ValueError,"native math"):
            audit_expression(obj,self.x)
        obj["x"].update(type="math",latex="$y=x$")
        self.x["formulae"]=[dict(object_id="x")]
        self.assertIn("review_equation_dominance",audit_expression(obj,self.x)["flags"])
        self.x["purpose"]="mathematical"
        self.assertFalse(audit_expression(obj,self.x)["flags"])
