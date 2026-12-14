#!/usr/bin/env python3
"""Acceptance tests for the Plan gate; every mutable fixture is temporary."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("workflow_guard.py")
SPEC = importlib.util.spec_from_file_location("workflow_guard", SCRIPT)
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="workflow-guard-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ledger = self.root / ".workflow"
        self.receipts = self.ledger / "receipts"
        self.outdir = self.root / "outputs"
        self.receipts.mkdir(parents=True)
        self.outdir.mkdir()
        self.source = self.root / "source.pdf"
        self.source.write_bytes(b"%PDF-baseline-fixture\n")
        self.flow = self.root / "workflow.md"
        self.flow.write_text("fixture pinned workflow\n")
        self.artifact = self.outdir / "figure.pdf"
        self.release_file = self.receipts / "release.json"
        self.plan_path = self.ledger / "plan.json"
        self.proof = self.receipts / "observations.txt"
        self.proof.write_text("Actual isolated fixture observation evidence.\n")
        inventory = self.receipts / "inventory.json"
        inventory.write_text('{"read_only_inventory": true}\n')
        self.plan = {
            "schema_version": 1,
            "task_id": "isolated-guard-test",
            "revision": 1,
            "plan_owner": "coordinator",
            "workflow": {"path": str(self.flow), "sha256": guard.digest(self.flow)},
            "authorization": {"source": "explicit isolated acceptance-test scope"},
            "scope": {
                "mode": "workflow_maintenance",
                "allowed_write_paths": [
                    {"path": str(self.ledger), "kind": "directory"},
                    {"path": str(self.outdir), "kind": "directory"},
                ],
                "allowed_delete_paths": [{"path": str(self.outdir), "kind": "directory"}],
                "protected_inputs": [{"path": str(self.source), "sha256": guard.digest(self.source)}],
            },
            "bootstrap": "Only read-only inventory during gate installation.",
            "steps": [
                {"id": "inventory", "owner": "coordinator", "status": "passed", "outputs": [],
                 "depends_on": [], "required_checks": ["classified"], "evidence": [str(inventory)]},
                {"id": "draw", "owner": "author", "status": "planned", "outputs": [str(self.artifact)],
                 "depends_on": ["inventory"], "required_checks": ["verified"]},
                {"id": "release", "owner": "coordinator", "status": "planned", "outputs": [str(self.release_file)],
                 "depends_on": ["draw"], "required_checks": ["current-artifacts"]},
            ],
        }
        self.save()

    def save(self):
        guard.save_json(self.plan_path, self.plan)

    def gate(self):
        return guard.Gate(self.plan_path)

    def reload(self):
        self.plan = guard.load_json(self.plan_path)

    def step(self, sid="draw"):
        return next(s for s in self.plan["steps"] if s["id"] == sid)

    def evidence(self):
        return [{"path": str(self.proof), "sha256": guard.digest(self.proof),
                 "summary": "Observed the actual temporary fixture and current artifact identities."}]

    def report(self, reviewer="author", name="self.json", sid="draw"):
        g = self.gate()
        s = g.steps[sid]
        report = {"task_id": g.plan["task_id"], "step_id": sid, "reviewer": reviewer,
                  "status": "pass", "artifact_hashes": g.outputs(s),
                  "checks": [{"id": v, "status": "pass", "evidence": self.evidence()}
                             for v in g.required(s)]}
        path = self.receipts / name
        guard.save_json(path, report)
        return path

    def started(self):
        self.gate().begin("draw", "author", [], [])
        self.artifact.write_bytes(b"actual editable-figure fixture\n")

    def finished(self):
        self.started()
        self.gate().finish("draw", "author", self.report())

    def reviewed(self):
        self.finished()
        self.gate().review("draw", "independent", self.report("independent", "review.json"))

    def figures_plan(self):
        self.plan["scope"]["mode"] = "figures_only"
        self.plan["scope"]["preservation"] = {
            "source": str(self.source), "outputs": [str(self.artifact)], "incremental_pdf": True}
        # Installation bootstrap is explicitly unavailable for manuscript work.
        self.plan["steps"] = [s for s in self.plan["steps"] if s["id"] != "inventory"]
        self.step()["depends_on"] = []
        self.save()

    def figures_reviewed(self):
        self.figures_plan()
        self.gate().begin("draw", "author", [], [])
        self.artifact.write_bytes(self.source.read_bytes() + b"incremental figure addition\n")
        self.gate().finish("draw", "author", self.report())
        self.gate().review("draw", "independent", self.report("independent", "review.json"))

    def preservation(self):
        r = {"task_id": self.plan["task_id"], "status": "pass", "reviewer": "preservation-auditor",
             "source_sha256": guard.digest(self.source),
             "outputs": [{"path": str(self.artifact), "sha256": guard.digest(self.artifact),
                          "checks": [{"id": v, "status": "pass", "evidence": self.evidence()}
                                     for v in sorted(guard.PRESERVATION_CHECKS)]}]}
        if "figures" in self.plan:
            blocked = {row["figure_id"] for row in self.plan["scope"].get("blocked_figures", [])}
            r["outputs"][0]["figure_ids"] = [row["id"] for row in self.plan["figures"] if row["id"] not in blocked]
        p = self.receipts / "preservation.json"
        guard.save_json(p, r)
        return p

    def edit_json(self, path, change):
        value = guard.load_json(path)
        change(value)
        guard.save_json(path, value)

    def v2_plan(self):
        self.plan.pop("bootstrap", None)
        self.plan["scope"]["mode"] = "standalone_figures"
        self.plan["figures"] = [{"id":"Figure 1"}]
        self.plan["figure_review_contract_version"] = 2
        mechanism=str(self.outdir/'mechanism.json'); blueprint=str(self.outdir/'blueprint.json')
        scene=str(self.outdir/'scene.json'); figure=str(self.outdir/'figure.png')
        self.plan["steps"] = [
            {"id":"mechanism","owner":"scientist","status":"planned","depends_on":[],"outputs":[mechanism],
             "required_checks":["source_reconstruction","mechanism_completeness","dependency_coverage"],"required_reviewers":["source-reader"],
             "mechanism_reviews":[{"figure_id":"Figure 1","mechanism":mechanism}]},
            {"id":"blueprint","owner":"designer","status":"planned","depends_on":["mechanism"],"outputs":[blueprint],
             "required_checks":["semantic_layout","art_direction","visual_slot_reservation"],"required_reviewers":["design-reader"],
             "blueprint_contracts":[{"figure_id":"Figure 1","mechanism":mechanism,"blueprint":blueprint}]},
            {"id":"canvas","owner":"artist","status":"planned","depends_on":["blueprint"],"outputs":[scene,figure],
             "required_checks":["connector_semantics","visual_inventory","beautification_comparison","icon_enrichment","mechanism_completeness","dependency_coverage","art_direction","visual_slot_fulfillment"],
             "required_reviewers":["science-reader","visual-reader"],"figure_reviews":[{"figure_id":"Figure 1","mechanism":mechanism,"blueprint":blueprint,"scene":scene,"figure":figure}]}]
        self.save()

    def test_v2_plan_requires_source_before_layout_before_canvas(self):
        self.v2_plan();self.gate().validate()
        with self.assertRaisesRegex(guard.GateError,"Dependency not passed"):
            self.gate().begin("blueprint","designer",[],[])

    def test_final_figure_cannot_drop_or_collapse_independent_reviewers(self):
        for reviewers in (None, ["only-reader"]):
            with self.subTest(reviewers=reviewers):
                self.v2_plan()
                if reviewers is None:
                    self.step("canvas").pop("required_reviewers")
                else:
                    self.step("canvas")["required_reviewers"] = reviewers
                self.save()
                with self.assertRaisesRegex(guard.GateError, "two independent"):
                    self.gate().validate()

    def test_two_names_without_distinct_science_visual_coverage_rejected(self):
        self.v2_plan()
        checks = self.step("canvas")["required_checks"]
        self.step("canvas")["reviewer_checks"] = {
            "science-reader": checks,
            "visual-reader": ["connector_semantics"],
        }
        self.save()
        with self.assertRaisesRegex(guard.GateError, "distinct science and visual"):
            self.gate().validate()

    def test_v2_layout_cannot_bypass_independent_mechanism_stage(self):
        self.v2_plan();self.step("blueprint")["depends_on"]=[];self.save()
        with self.assertRaisesRegex(guard.GateError,"before layout"):
            self.gate().validate()

    def test_v2_source_review_and_blueprint_are_bound_before_canvas_begin(self):
        root=Path(__file__).resolve().parents[2]
        if str(root) not in sys.path: sys.path.insert(0,str(root))
        from harness.test_mechanism_contracts import fixture,save
        from harness.review_contracts import reference
        self.v2_plan();m,b,scene,review,_,_=fixture(self.outdir)
        self.plan['scope']['protected_inputs'].append(reference(self.outdir/'source.txt'));self.save()
        g=self.gate();g.begin('mechanism','scientist',[],[])
        def mechanism_report(role,name):
            inv=json.loads((self.outdir/'inventory.json').read_text());inv['reviewer']=role
            invpath=self.outdir/(role+'-inventory.json');save(invpath,inv)
            mr=dict(review,reviewer=role,source_inventory=reference(invpath));mrpath=self.outdir/(role+'-mechanism-review.json');save(mrpath,mr)
            reportpath=self.report(role,name,sid='mechanism');r=guard.load_json(reportpath)
            r['mechanism_reviews']=[{'mechanism':str(self.outdir/'mechanism.json'),'review':str(mrpath)}]
            for check in r['checks']:check['evidence'].append(dict(reference(mrpath),summary='Source-first obligation and full dependency-path review'))
            guard.save_json(reportpath,r);return reportpath
        author=mechanism_report('scientist','source-self.json');g.finish('mechanism','scientist',author)
        reader=mechanism_report('source-reader','source-reader.json');g.review('mechanism','source-reader',reader)
        g.begin('blueprint','designer',[],[])
        author=self.report('designer','design-self.json',sid='blueprint');g.finish('blueprint','designer',author)
        reader=self.report('design-reader','design-reader.json',sid='blueprint');g.review('blueprint','design-reader',reader)
        g.begin('canvas','artist',[],[])
        self.assertEqual(guard.load_json(self.plan_path)['steps'][-1]['status'],'in_progress')

    def test_current_rules_cannot_omit_explanation(self):
        root = Path(__file__).resolve().parents[2]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from harness.test_mechanism_contracts import fixture
        self.v2_plan()
        fixture(self.outdir)
        self.flow.write_text("---\nmetadata:\n  figure_review_contract_version: 2\n  explanation_contract: 1\n---\n")
        self.plan["workflow"]["sha256"] = guard.digest(self.flow)
        self.save()
        gate = self.gate()
        gate.validate()
        with self.assertRaisesRegex(guard.GateError, "explanation design"):
            gate.planning_reports(self.step("blueprint"), {"checks":[]}, "designer")

    def test_v2_canvas_cannot_skip_art_blueprint(self):
        self.v2_plan();self.step("canvas")["depends_on"]=["mechanism"];self.save()
        with self.assertRaisesRegex(guard.GateError,"blueprint must precede canvas"):
            self.gate().validate()

    def test_v2_mechanism_cannot_be_assigned_to_another_figure(self):
        root=Path(__file__).resolve().parents[2]
        if str(root) not in sys.path: sys.path.insert(0,str(root))
        from harness.test_mechanism_contracts import fixture
        from harness.review_contracts import reference
        self.v2_plan();fixture(self.outdir)
        for step in self.plan['steps']:
            for field in ('mechanism_reviews','blueprint_contracts','figure_reviews'):
                for row in step.get(field,[]):row['figure_id']='Figure 99'
        self.plan['figures']=[{'id':'Figure 99'}];self.save();g=self.gate();g.validate()
        proof=self.outdir/'mechanism-review.json'
        report={'mechanism_reviews':[{'mechanism':str(self.outdir/'mechanism.json'),'review':str(proof)}],
                'checks':[{'evidence':[dict(reference(proof),summary='Independent source-first review')]}]}
        with self.assertRaisesRegex(guard.GateError,'targets another Plan figure'):
            g.planning_reports(g.steps['mechanism'],report,'reader')

    def test_v2_release_checks_formal_planning_copies_and_local_scene_refs(self):
        import shutil
        root=Path(__file__).resolve().parents[2]
        if str(root) not in sys.path: sys.path.insert(0,str(root))
        from harness.test_mechanism_contracts import fixture,save
        from harness.review_contracts import reference
        self.v2_plan();m,b,scene,*_=fixture(self.outdir)
        (self.outdir/'figure.png').write_bytes(b'Isolated identity-only preview fixture')
        b['mechanism']['path']='mechanism.json';save(self.outdir/'blueprint.json',b)
        scene['scientific_contract'].update(mechanism=dict(reference(self.outdir/'mechanism.json'),path='mechanism.json'),
                                            blueprint=dict(reference(self.outdir/'blueprint.json'),path='blueprint.json'))
        save(self.outdir/'scene.json',scene)
        formal=self.outdir/'deliverables'/'editable_sources';formal.mkdir(parents=True)
        for n in ('scene.json','mechanism.json','blueprint.json'):shutil.copyfile(self.outdir/n,formal/n)
        self.plan['scope']['deliverables_root']=str(formal.parent)
        for step in self.plan['steps']:step['status']='passed'
        self.save();g=self.gate()
        def checked():return [{'artifact_hashes':{str(x.resolve()):guard.digest(x) for x in formal.iterdir()}}]
        self.assertIsNotNone(g.deliverables(checked(),self.release_file))
        changed=dict(m,purpose='Unreviewed changed source graph');save(formal/'mechanism.json',changed)
        with self.assertRaisesRegex(guard.GateError,'Formal (mechanism|scene)'):
            g.deliverables(checked(),self.release_file)

    def test_v2_missing_logic_and_art_checks_cannot_be_omitted(self):
        self.v2_plan();self.step("canvas")["required_checks"].remove("mechanism_completeness");self.save()
        with self.assertRaisesRegex(guard.GateError,"lacks source completeness"):
            self.gate().validate()

    def test_v35_survey_amend_preserves_passed_survey_and_fast_gates(self):
        self.figures_plan()
        self.plan["workflow_profile"] = "fast"
        self.plan["figure_review_contract_version"] = 2
        self.plan["figures"] = []
        survey_out = self.outdir / "survey.json"
        self.plan["steps"] = [{
            "id": "survey", "owner": "survey-author", "status": "planned",
            "outputs": [str(survey_out)], "required_checks": ["measured"], "deterministic_gate": True
        }]
        self.save()
        g = self.gate()
        g.begin("survey", "survey-author", [], [])
        survey_out.write_text('{"status":"pass"}', encoding="utf-8")
        sc = self.report("survey-author", "survey-self.json", sid="survey")
        g.finish("survey", "survey-author", sc)
        self.reload()
        self.assertEqual(self.step("survey")["status"], "passed")
        # Amend adds figures + downstream steps; survey must remain passed without re-running.
        mech = self.outdir / "mechanism.json"; bp = self.outdir / "blueprint.json"
        scene = self.outdir / "scene.json"; fig = self.outdir / "figure.png"
        changes = {
            "figures": [{"id": "Figure 1"}],
            "steps": {
                "mechanism": {
                    "owner": "science-author", "depends_on": ["survey"], "outputs": [str(mech)],
                    "required_checks": ["source_reconstruction", "mechanism_completeness", "dependency_coverage"],
                    "required_reviewers": ["science-mechanism-reviewer"],
                    "mechanism_reviews": [{"figure_id": "Figure 1", "mechanism": str(mech)}],
                },
                "blueprint": {
                    "owner": "design-author", "depends_on": ["mechanism"], "outputs": [str(bp)],
                    "required_checks": ["semantic_layout", "art_direction", "visual_slot_reservation"],
                    "deterministic_gate": True,
                    "blueprint_contracts": [{"figure_id": "Figure 1", "mechanism": str(mech), "blueprint": str(bp)}],
                },
                "canvas": {
                    "owner": "figure-author", "depends_on": ["blueprint"], "outputs": [str(scene), str(fig)],
                    "required_checks": ["connector_semantics", "visual_inventory", "beautification_comparison",
                                        "icon_enrichment", "mechanism_completeness", "dependency_coverage",
                                        "art_direction", "visual_slot_fulfillment"],
                    "required_reviewers": ["science-blind-reader", "visual-geometry-reviewer"],
                    "reviewer_checks": {
                        "science-blind-reader": ["connector_semantics", "mechanism_completeness", "dependency_coverage"],
                        "visual-geometry-reviewer": ["visual_inventory", "beautification_comparison", "icon_enrichment", "art_direction", "visual_slot_fulfillment"],
                    },
                    "figure_reviews": [{"figure_id": "Figure 1", "scene": str(scene), "figure": str(fig), "mechanism": str(mech), "blueprint": str(bp)}],
                },
            },
        }
        res = self.gate().amend("coordinator", "Add measured figures", ["mechanism"], changes)
        self.assertNotIn("survey", res["invalidated"])
        self.reload()
        self.assertEqual(self.step("survey")["status"], "passed")
        # Independent scientific/canvas steps can never use deterministic_gate.
        self.step("mechanism")["deterministic_gate"] = True
        self.step("mechanism").pop("required_reviewers")
        self.save()
        with self.assertRaisesRegex(guard.GateError, "require independent reviewers"):
            self.gate().validate()

    def test_happy_path_actual_receipts_and_release(self):
        self.reviewed()
        result = self.gate().release("release", "coordinator", str(self.release_file))
        self.assertEqual(result["sha256"], guard.digest(self.release_file))
        r = guard.load_json(self.release_file)
        self.assertEqual(r["status"], "pass")
        self.assertEqual({s["step_id"] for s in r["checked_steps"]}, {"inventory", "draw"})

    def test_released_state_is_verified_without_rewriting_receipts(self):
        self.reviewed()
        result = self.gate().release("release", "coordinator", str(self.release_file))
        frozen = self.release_file.stat().st_mtime_ns
        self.assertEqual(self.gate().verify_release()["sha256"], result["sha256"])
        self.assertEqual(frozen, self.release_file.stat().st_mtime_ns)
        stale = guard.load_json(self.release_file)
        stale["checked_steps"] = []
        guard.save_json(self.release_file, stale)
        with self.assertRaisesRegex(guard.GateError, "no longer matches"):
            self.gate().verify_release()

    def test_historical_verification_requires_exact_rules(self):
        self.reviewed()
        self.gate().release("release", "coordinator", str(self.release_file))
        gate = self.gate()
        rules = gate.path(gate.plan["workflow"]["path"])
        archive = self.release_file.with_suffix(".archived")
        archive.write_bytes(rules.read_bytes())
        rules.write_text("a newer workflow")
        with self.assertRaisesRegex(guard.GateError, "Workflow changed"):
            gate.verify_release()
        with self.assertRaisesRegex(guard.GateError, "Archived rules"):
            gate.verify_release(workflow_snapshot=rules)
        self.assertEqual(gate.verify_release(workflow_snapshot=archive)["workflow_evidence"], "pinned_snapshot")

    def test_verify_release_checks_actual_output_bytes(self):
        self.reviewed()
        self.gate().release("release", "coordinator", str(self.release_file))
        self.gate().path(self.step("draw")["outputs"][0]).write_bytes(b"after release")
        with self.assertRaisesRegex(guard.GateError, "Stale artifact"):
            self.gate().verify_release()

    def test_dependency_not_passed_rejected(self):
        self.step("inventory")["status"] = "in_progress"
        self.save()
        with self.assertRaisesRegex(guard.GateError, "Dependency not passed"):
            self.gate().begin("draw", "author", [], [])

    def test_unassigned_agent_rejected(self):
        with self.assertRaisesRegex(guard.GateError, "not step owner"):
            self.gate().begin("draw", "stranger", [], [])

    def test_outside_write_and_delete_rejected(self):
        outside = self.root / "unassigned.txt"
        for operation in (self.gate().write_allowed, self.gate().delete_allowed):
            with self.subTest(operation=operation.__name__):
                with self.assertRaisesRegex(guard.GateError, "outside allowlist"):
                    operation(str(outside))

    def test_other_step_output_not_authorized(self):
        with self.assertRaisesRegex(guard.GateError, "not assigned"):
            self.gate().begin("draw", "author", [str(self.release_file)], [])

    def test_protected_input_direct_and_ancestor_operations_rejected(self):
        self.plan["scope"]["allowed_write_paths"].append({"path": str(self.root), "kind": "directory"})
        self.plan["scope"]["allowed_delete_paths"].append({"path": str(self.root), "kind": "directory"})
        self.save()
        for value in (self.source, self.root):
            for operation in (self.gate().write_allowed, self.gate().delete_allowed):
                with self.subTest(path=value, operation=operation.__name__):
                    with self.assertRaisesRegex(guard.GateError, "protected input or its ancestor"):
                        operation(str(value))

    def test_symlink_escape_rejected(self):
        outside = self.root / "outside"
        outside.mkdir()
        (self.outdir / "escape").symlink_to(outside, target_is_directory=True)
        for operation in (self.gate().write_allowed, self.gate().delete_allowed):
            with self.subTest(operation=operation.__name__):
                with self.assertRaisesRegex(guard.GateError, "outside allowlist"):
                    operation(str(self.outdir / "escape" / "file.txt"))

    def test_symlink_alias_of_protected_input_rejected(self):
        alias = self.outdir / "source-alias.pdf"
        alias.symlink_to(self.source)
        with self.assertRaisesRegex(guard.GateError, "protected input"):
            self.gate().write_allowed(str(alias))

    def test_changed_protected_input_rejected(self):
        self.source.write_bytes(b"changed original")
        with self.assertRaisesRegex(guard.GateError, "Protected input changed"):
            self.gate().begin("draw", "author", [], [])

    def test_changed_workflow_pin_rejected(self):
        self.flow.write_text("changed workflow")
        with self.assertRaisesRegex(guard.GateError, "Workflow changed"):
            self.gate().validate()

    def test_resume_in_progress_creates_new_receipt(self):
        self.step()["status"] = "in_progress"
        self.save()
        first = self.gate().begin("draw", "author", [], [])
        second = self.gate().begin("draw", "author", [], [])
        self.assertNotEqual(first["path"], second["path"])
        self.assertEqual(guard.load_json(second["path"])["event"], "begin")
        self.reload()
        self.assertEqual(self.step()["begin"], second)

    def test_finish_without_preflight_rejected(self):
        self.step()["status"] = "in_progress"
        self.save()
        self.artifact.write_bytes(b"unpreflighted")
        with self.assertRaisesRegex(guard.GateError, "Receipt missing"):
            self.gate().finish("draw", "author", self.report())

    def test_contract_change_after_begin_rejected(self):
        self.started()
        self.reload()
        self.step()["required_checks"].append("new-requirement")
        self.save()
        with self.assertRaisesRegex(guard.GateError, "contract changed since begin"):
            self.gate().finish("draw", "author", self.report())

    def test_missing_self_check_evidence_rejected(self):
        self.started()
        report = self.report()
        self.edit_json(report, lambda r: r["checks"][0].update(evidence=[]))
        with self.assertRaisesRegex(guard.GateError, "no evidence"):
            self.gate().finish("draw", "author", report)

    def test_empty_all_pass_report_rejected(self):
        self.started()
        report = self.report()
        self.edit_json(report, lambda r: r.update(checks=[]))
        with self.assertRaisesRegex(guard.GateError, "Empty all-PASS"):
            self.gate().finish("draw", "author", report)

    def test_geometry_pass_cannot_bypass_structured_figure_review(self):
        scene, preview = self.outdir / "scene.json", self.outdir / "figure.png"
        self.step()["outputs"] += [str(scene), str(preview)]
        self.step()["required_checks"] = ["connector_semantics", "visual_inventory", "beautification_comparison", "icon_enrichment"]
        self.step()["figure_reviews"] = [{"scene": str(scene), "figure": str(preview)}]
        self.step()["required_reviewers"] = ["science", "visual"]
        self.save()
        self.started()
        scene.write_text('{"canvas_pt":[100,60],"objects":[],"connectors":[]}')
        preview.write_bytes(b"isolated evidence fixture")
        with self.assertRaisesRegex(guard.GateError, "structured per-figure"):
            self.gate().finish("draw", "author", self.report())

    def test_new_figure_plan_cannot_omit_review_contract(self):
        self.figures_plan()
        self.plan["figure_review_contract_version"] = 1
        self.save()
        with self.assertRaisesRegex(guard.GateError, "require semantic"):
            self.gate().validate()

    def test_current_workflow_cannot_downgrade_to_legacy_plan(self):
        self.figures_plan()
        self.flow.write_text("---\nmetadata:\n  figure_review_contract_version: 1\n---\nFixture")
        self.plan["workflow"]["sha256"] = guard.digest(self.flow)
        self.save()
        with self.assertRaisesRegex(guard.GateError, "requires figure_review_contract_version"):
            self.gate().validate()

    def test_every_active_figure_requires_a_review_contract(self):
        self.figures_plan()
        self.plan["figure_review_contract_version"] = 1
        self.plan["figures"] = [{"id": "Figure 1"}, {"id": "Figure 2"}]
        scene = self.outdir / "scene.json"
        preview = self.outdir / "figure.png"
        self.step()["outputs"] += [str(scene), str(preview)]
        self.step()["required_checks"] = ["connector_semantics", "visual_inventory", "beautification_comparison", "icon_enrichment"]
        self.step()["figure_reviews"] = [{"figure_id": "Figure 1", "scene": str(scene), "figure": str(preview)}]
        self.step()["required_reviewers"] = ["science", "visual"]
        self.save()
        with self.assertRaisesRegex(guard.GateError, "Every active figure"):
            self.gate().validate()

    def test_narrow_survey_can_precede_measured_figure_contract(self):
        self.figures_plan()
        self.plan["figure_review_contract_version"] = 1
        self.plan["figures"] = []
        self.plan["steps"] = [{"id": "survey", "owner": "surveyor", "status": "planned", "outputs": [], "required_checks": ["measured"]}]
        self.save()
        self.gate().validate()
        self.plan["steps"].append({"id": "release", "owner": "coordinator", "status": "planned", "outputs": [], "required_checks": ["verified"]})
        self.save()
        with self.assertRaisesRegex(guard.GateError, "require semantic"):
            self.gate().validate()

    def test_stale_report_artifact_hash_rejected(self):
        self.started()
        report = self.report()
        self.artifact.write_bytes(b"artifact changed after reported check")
        with self.assertRaisesRegex(guard.GateError, "artifact hashes"):
            self.gate().finish("draw", "author", report)

    def test_stale_evidence_hash_rejected(self):
        self.started()
        report = self.report()
        self.proof.write_text("changed after observation")
        with self.assertRaisesRegex(guard.GateError, "Evidence changed"):
            self.gate().finish("draw", "author", report)

    def test_not_applicable_without_plan_permission_rejected(self):
        self.started()
        report = self.report()
        self.edit_json(report, lambda r: r["checks"][0].update(status="not_applicable", reason="author preference"))
        with self.assertRaisesRegex(guard.GateError, "explicit Plan allowance"):
            self.gate().finish("draw", "author", report)

    def test_pending_check_rejected(self):
        self.started()
        report = self.report()
        self.edit_json(report, lambda r: r["checks"][0].update(status="pending"))
        with self.assertRaisesRegex(guard.GateError, "FAIL/PENDING"):
            self.gate().finish("draw", "author", report)

    def test_self_review_cannot_impersonate_independent_review(self):
        self.finished()
        with self.assertRaisesRegex(guard.GateError, "author self-review"):
            self.gate().review("draw", "author", self.report("author", "fake-independent.json"))

    def test_declared_reviewer_must_match_report(self):
        self.finished()
        with self.assertRaisesRegex(guard.GateError, "reviewer must match"):
            self.gate().review("draw", "independent", self.report("author", "wrong-reviewer.json"))

    def test_unassigned_independent_reviewer_rejected(self):
        self.step()["reviewers"] = ["assigned-reviewer"]
        self.plan["steps"].append({"id": "review", "owner": "designated-review-owner", "status": "planned",
                                   "outputs": [], "depends_on": [], "required_checks": ["reviewed"],
                                   "review_targets": ["draw"], "required": False})
        self.save()
        self.finished()
        with self.assertRaisesRegex(guard.GateError, "not assigned by the Plan"):
            self.gate().review("draw", "independent", self.report("independent", "unassigned.json"))
        self.gate().review("draw", "designated-review-owner", self.report("designated-review-owner", "assigned.json"))

    def test_artifact_changed_after_selfcheck_rejected(self):
        self.finished()
        self.artifact.write_bytes(b"modified after self-check")
        with self.assertRaisesRegex(guard.GateError, "Artifacts changed since self-check"):
            self.gate().review("draw", "independent", self.report("independent", "review.json"))

    def test_review_before_finish_rejected(self):
        self.started()
        with self.assertRaisesRegex(guard.GateError, "review_pending"):
            self.gate().review("draw", "independent", self.report("independent", "review.json"))

    def test_unreviewed_work_cannot_release(self):
        self.finished()
        with self.assertRaisesRegex(guard.GateError, "Dependency not passed"):
            self.gate().release("release", "coordinator", str(self.release_file))

    def test_artifact_changed_after_review_rejected_at_release(self):
        self.reviewed()
        self.artifact.write_bytes(b"modified after independent review")
        with self.assertRaisesRegex(guard.GateError, "Stale artifact hash"):
            self.gate().release("release", "coordinator", str(self.release_file))

    def test_changed_review_report_invalidates_pass(self):
        self.reviewed()
        self.edit_json(self.receipts / "review.json", lambda r: r.update(note="modified report"))
        with self.assertRaisesRegex(guard.GateError, "Receipt missing or modified"):
            self.gate().release("release", "coordinator", str(self.release_file))

    def test_release_rechecks_unrelated_required_branch(self):
        self.reviewed()
        self.reload()
        self.plan["steps"].append({"id": "unfinished", "owner": "another", "status": "planned",
                                   "outputs": [], "depends_on": [], "required_checks": ["needed"]})
        self.save()
        with self.assertRaisesRegex(guard.GateError, "Required step not passed: unfinished"):
            self.gate().release("release", "coordinator", str(self.release_file))

    def test_bootstrap_cannot_pass_noninventory_step(self):
        self.plan["steps"].append({"id": "fake", "owner": "author", "status": "passed", "outputs": [],
                                   "required_checks": ["needed"], "evidence": [str(self.proof)]})
        self.save()
        with self.assertRaisesRegex(guard.GateError, "Receipt missing"):
            self.gate().verify_passed(self.gate().steps["fake"])

    def test_bootstrap_cannot_be_used_for_figures_only(self):
        self.plan["scope"]["mode"] = "figures_only"
        self.save()
        with self.assertRaisesRegex(guard.GateError, "Receipt missing"):
            self.gate().verify_passed(self.gate().steps["inventory"])

    def test_stale_dependency_rejected_before_begin(self):
        self.reviewed()
        self.reload()
        follow = self.outdir / "follow.pdf"
        self.plan["steps"].append({"id": "follow", "owner": "author", "status": "planned", "outputs": [str(follow)],
                                   "depends_on": ["draw"], "required_checks": ["needed"]})
        self.save()
        self.artifact.write_bytes(b"modified dependency artifact")
        with self.assertRaisesRegex(guard.GateError, "Stale artifact hash"):
            self.gate().begin("follow", "author", [], [])

    def test_release_requires_plan_write_permission(self):
        self.reviewed()
        self.reload()
        self.plan["scope"]["allowed_write_paths"] = [
            {"path": str(self.outdir), "kind": "directory"}, str(self.release_file)]
        self.save()
        with self.assertRaisesRegex(guard.GateError, "Write outside allowlist"):
            self.gate().release("release", "coordinator", str(self.release_file))

    def test_deletion_must_be_preflighted_and_completed(self):
        doomed = self.outdir / "obsolete.txt"
        doomed.write_text("obsolete")
        self.step()["deletes"] = [str(doomed)]
        self.save()
        self.started()
        with self.assertRaisesRegex(guard.GateError, "deletion not preflighted/completed"):
            self.gate().finish("draw", "author", self.report())
        self.gate().begin("draw", "author", [], [str(doomed)])
        doomed.unlink()
        self.gate().finish("draw", "author", self.report())

    def test_figures_only_missing_preservation_evidence_rejected(self):
        self.figures_reviewed()
        with self.assertRaisesRegex(guard.GateError, "independent preservation report"):
            self.gate().release("release", "coordinator", str(self.release_file))

    def test_figures_only_metadata_and_roi_checks_required(self):
        self.figures_reviewed()
        for missing in ("links_bookmarks_metadata_ids", "outside_roi_pixels"):
            with self.subTest(missing=missing):
                report = self.preservation()
                self.edit_json(report, lambda r: r["outputs"][0].update(
                    checks=[c for c in r["outputs"][0]["checks"] if c["id"] != missing]))
                with self.assertRaisesRegex(guard.GateError, "omits protected manuscript properties"):
                    self.gate().release("release", "coordinator", str(self.release_file), str(report))

    def test_preservation_reviewer_must_be_independent(self):
        self.figures_reviewed()
        report = self.preservation()
        self.edit_json(report, lambda r: r.update(reviewer="author"))
        with self.assertRaisesRegex(guard.GateError, "independent of manuscript producer"):
            self.gate().release("release", "coordinator", str(self.release_file), str(report))

    def test_preservation_source_and_output_hashes_required(self):
        self.figures_reviewed()
        for field in ("source", "output"):
            with self.subTest(field=field):
                report = self.preservation()
                if field == "source":
                    self.edit_json(report, lambda r: r.update(source_sha256="0" * 64))
                else:
                    self.edit_json(report, lambda r: r["outputs"][0].update(sha256="0" * 64))
                with self.assertRaisesRegex(guard.GateError, "hash"):
                    self.gate().release("release", "coordinator", str(self.release_file), str(report))

    def test_input_unchanged_does_not_certify_rewritten_output(self):
        self.figures_plan()
        self.gate().begin("draw", "author", [], [])
        self.artifact.write_bytes(b"rewritten manuscript even though source input is unchanged")
        self.gate().finish("draw", "author", self.report())
        self.gate().review("draw", "independent", self.report("independent", "review.json"))
        with self.assertRaisesRegex(guard.GateError, "byte prefix is not preserved"):
            self.gate().release("release", "coordinator", str(self.release_file), str(self.preservation()))

    def test_preservation_fail_pending_and_na_rejected(self):
        self.figures_reviewed()
        for state in ("fail", "pending", "not_applicable"):
            with self.subTest(state=state):
                report = self.preservation()
                self.edit_json(report, lambda r: r["outputs"][0]["checks"][0].update(status=state))
                with self.assertRaisesRegex(guard.GateError, "FAIL/PENDING/N/A"):
                    self.gate().release("release", "coordinator", str(self.release_file), str(report))

    def test_figures_only_complete_identity_evidence_happy_path(self):
        self.figures_reviewed()
        self.gate().release("release", "coordinator", str(self.release_file), str(self.preservation()))
        r = guard.load_json(self.release_file)
        self.assertEqual(len(r["preservation"]), 1)
        self.assertEqual(r["preservation"][0]["sha256"], guard.digest(self.artifact))

    def test_cli_rejects_changed_input_with_nonzero_exit(self):
        self.source.write_bytes(b"changed input")
        r = subprocess.run([sys.executable, str(SCRIPT), "--plan", str(self.plan_path), "check-plan"],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(json.loads(r.stdout)["status"], "fail")

    def cli(self, *args):
        result = subprocess.run([sys.executable, str(SCRIPT), "--plan", str(self.plan_path), *args],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)["result"]

    def failure_report(self, agent, attempt=1):
        path = self.receipts / f"failure-{attempt}.json"
        guard.save_json(path, {"task_id": self.plan["task_id"], "step_id": "draw", "reviewer": agent,
                               "attempt": attempt, "status": "fail",
                               "checks": [{"id": "verified", "status": "fail", "evidence": self.evidence()}]})
        return path

    def test_author_fail_reopen_and_retry_reports_are_bound_to_attempt(self):
        self.started()
        stale = self.report()
        first = self.cli("fail", "--step", "draw", "--agent", "author",
                         "--report", str(self.failure_report("author")))
        self.reload()
        self.assertEqual(self.step()["status"], "failed")
        self.assertEqual(self.step()["failure_history"], [first])
        with self.assertRaisesRegex(guard.GateError, "cannot begin"):
            self.gate().begin("draw", "author", [], [])
        retry = self.cli("reopen", "--step", "draw", "--agent", "author", "--reason", "Move the card")
        self.assertEqual(retry["attempt"], 2)
        with self.assertRaisesRegex(guard.GateError, "Report attempt"):
            self.gate().finish("draw", "author", stale)
        self.edit_json(stale, lambda row: row.update(attempt=2))
        self.gate().finish("draw", "author", stale)
        fail_again = self.gate().fail("draw", "independent", self.failure_report("independent", 2))
        self.gate().reopen("draw", "author")
        self.reload()
        self.assertEqual(self.step()["attempt"], 3)
        self.assertEqual(self.step()["failure_history"], [first, fail_again])
        self.assertEqual([r["status"] for r in self.step()["attempt_history"]], ["failed", "failed"])
        self.assertEqual(guard.load_json(first["path"])["report_snapshot"]["checks"][0]["status"], "fail")
        report = self.report()
        self.edit_json(report, lambda row: row.update(attempt=3))
        self.gate().finish("draw", "author", report)
        review = self.report("independent", "attempt-3-review.json")
        self.edit_json(review, lambda row: row.update(attempt=3))
        self.gate().review("draw", "independent", review)
        self.gate().release("release", "coordinator", self.release_file)

    def test_failure_checks_caller_state_and_evidence(self):
        self.step()["required_reviewers"] = ["assigned"]
        self.save()
        with self.assertRaisesRegex(guard.GateError, "cannot fail"):
            self.gate().fail("draw", "author", self.failure_report("author"))
        self.finished()
        with self.assertRaisesRegex(guard.GateError, "not assigned"):
            self.gate().fail("draw", "outsider", self.failure_report("outsider"))
        report = self.failure_report("assigned")
        self.edit_json(report, lambda row: row["checks"][0].update(evidence=[]))
        with self.assertRaisesRegex(guard.GateError, "no evidence"):
            self.gate().fail("draw", "assigned", report)
        with self.assertRaisesRegex(guard.GateError, "not step owner"):
            self.gate().reopen("draw", "assigned")
        self.gate().fail("draw", "assigned", self.failure_report("assigned"))
        self.reload()
        self.assertEqual(self.step()["status"], "failed")

    def test_multireview_requires_each_reviewer_and_their_checks(self):
        step = self.step()
        step["required_checks"] = ["science", "geometry"]
        step["required_reviewers"] = ["scientist", "visual"]
        step["reviewer_checks"] = {"scientist": ["science"], "visual": ["geometry"]}
        self.save()
        self.finished()
        scientific = self.report("scientist", "science.json")
        visual = self.report("visual", "geometry.json")
        self.edit_json(scientific, lambda row: row.update(checks=row["checks"][:1]))
        self.edit_json(visual, lambda row: row.update(checks=row["checks"][:1]))
        self.gate().review("draw", "scientist", scientific)
        self.reload()
        self.assertEqual(self.step()["status"], "review_pending")
        with self.assertRaisesRegex(guard.GateError, "not passed"):
            self.gate().release("release", "coordinator", self.release_file)
        with self.assertRaisesRegex(guard.GateError, "already signed"):
            self.gate().review("draw", "scientist", scientific)
        with self.assertRaisesRegex(guard.GateError, "Missing required"):
            self.gate().review("draw", "visual", visual)
        visual = self.report("visual", "geometry.json")
        self.edit_json(visual, lambda row: row.update(checks=row["checks"][1:]))
        self.gate().review("draw", "visual", visual)
        self.gate().release("release", "coordinator", self.release_file)
        checked = guard.load_json(self.release_file)["checked_steps"]
        self.assertEqual(set(checked[-1]["reviews"]), {"scientist", "visual"})

    def test_reopen_pending_clears_previous_cosignatures(self):
        self.step()["required_reviewers"] = ["science", "geometry"]
        self.save()
        self.finished()
        self.gate().review("draw", "science", self.report("science", "science.json"))
        self.gate().reopen("draw", "author")
        self.reload()
        self.assertNotIn("reviews", self.step())
        self.assertNotIn("finish", self.step())
        self.assertEqual(set(self.step()["attempt_history"][0]["reviews"]), {"science"})
        self.assertEqual(self.step()["status"], "in_progress")

    def test_multireviewer_updates_are_serialized_and_reloaded(self):
        self.step()["required_reviewers"] = ["science", "geometry"]
        self.save()
        self.finished()
        args = [sys.executable, str(SCRIPT), "--plan", str(self.plan_path), "review", "--step", "draw"]
        reviewers = ["science", "geometry"]
        paths = [self.report(agent, f"{agent}.json") for agent in reviewers]
        processes = [subprocess.Popen(args + ["--agent", agent, "--report", str(path)],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                     for agent, path in zip(reviewers, paths)]
        for process in processes:
            out, err = process.communicate(timeout=10)
            self.assertEqual(process.returncode, 0, out + err)
        self.reload()
        self.assertEqual(self.step()["status"], "passed")
        self.assertEqual(set(self.step()["reviews"]), set(reviewers))

    def test_required_reviews_cannot_be_authorized_without_coverage(self):
        step = self.step()
        step["required_checks"] = ["science", "geometry"]
        step["required_reviewers"] = ["scientist"]
        step["reviewer_checks"] = {"scientist": ["science"]}
        self.save()
        with self.assertRaisesRegex(guard.GateError, "lack independent reviewer coverage"):
            self.gate().validate()
        step["required_reviewers"] = ["author"]
        self.save()
        with self.assertRaisesRegex(guard.GateError, "unique, nonempty and independent"):
            self.gate().validate()

    def test_amend_invalidates_transitive_descendants_but_preserves_disjoint_receipts(self):
        branch = self.outdir / "branch.txt"
        self.plan["steps"].extend([
            {"id": "branch", "owner": "author", "status": "planned", "outputs": [str(branch)],
             "required_checks": ["verified"], "depends_on": ["inventory"]},
            {"id": "downstream", "owner": "author", "status": "planned", "outputs": [],
             "required_checks": ["verified"], "depends_on": ["release"]},
        ])
        self.save()
        self.reviewed()
        self.gate().begin("branch", "author", [], [])
        branch.write_text("Unrelated branch")
        self.gate().finish("branch", "author", self.report(sid="branch", name="branch-self.json"))
        self.gate().review("branch", "independent", self.report("independent", "branch-review.json", "branch"))
        changes = self.receipts / "changes.json"
        guard.save_json(changes, {"steps": {"draw": {"required_checks": ["verified", "more"]}}})
        result = self.cli("amend", "--agent", "coordinator", "--reason", "Clarify rendering contract",
                          "--invalidate", "draw", "--changes", str(changes))
        self.assertEqual(result["invalidated"], ["downstream", "draw", "release"])
        self.reload()
        self.assertEqual(self.plan["revision"], 2)
        self.assertEqual(self.step()["status"], "planned")
        self.assertEqual(self.step()["attempt"], 2)
        self.assertEqual(self.step()["attempt_history"][0]["status"], "passed")
        self.assertEqual(self.step("branch")["status"], "passed")
        self.gate().verify_passed(self.gate().steps["branch"])

    def test_amend_refreshes_rules_and_may_add_step(self):
        self.reviewed()
        self.flow.write_text("new workflow rules")
        added = {"owner": "coordinator", "required_checks": ["new-check"], "depends_on": ["draw"]}
        with self.assertRaisesRegex(guard.GateError, "Only Plan owner"):
            self.gate().amend("author", "Update current workflow", ["draw"], refresh_workflow=True)
        result = self.gate().amend("coordinator", "Update current workflow", ["added"],
                                   {"steps": {"added": added}}, refresh_workflow=True)
        self.assertEqual(result["workflow"]["sha256"], guard.digest(self.flow))
        self.assertEqual(set(result["invalidated"]), {"inventory", "draw", "release", "added"})
        self.assertEqual(self.gate().validate()["revision"], 2)

    def test_amend_cannot_rebase_changed_protected_input(self):
        self.source.write_text("Modified source")
        changes = {"scope": {"protected_inputs": [{"path": str(self.source), "sha256": guard.digest(self.source)}]}}
        with self.assertRaisesRegex(guard.GateError, "Protected input changed"):
            self.gate().amend("coordinator", "Attempt to rebase", ["draw"], changes)

    def test_standalone_figures_requires_no_manuscript_audit(self):
        self.plan["scope"]["mode"] = "standalone_figures"
        self.plan["steps"] = [step for step in self.plan["steps"] if step["id"] != "inventory"]
        self.step()["depends_on"] = []
        self.save()
        self.reviewed()
        self.gate().release("release", "coordinator", self.release_file)
        self.assertEqual(guard.load_json(self.release_file)["preservation"], [])

    def strict_figures(self, fully_blocked=False, extra_active=False):
        self.figures_plan()
        self.plan["scope"].pop("mode")
        root = self.outdir / "deliverables"
        patch = root / "patched_paper" / "patch.pdf"
        patch.parent.mkdir(parents=True)
        self.release_file = root / "qa_and_advisory" / "release.json"
        self.plan["scope"]["deliverables_root"] = str(root)
        self.plan["scope"]["blocked_figures"] = [
            {"figure_id": "figure-2", "status": "blocked_missing_data", "reason": "No experiment logs"},
        ]
        self.plan["figures"] = [{"id": "figure-2"}]
        if fully_blocked:
            self.plan["scope"]["preservation"]["outputs"] = []
        else:
            self.plan["figures"].append({"id": "figure-1"})
            if extra_active:
                self.plan["figures"].append({"id": "figure-3"})
            self.artifact = patch
            self.step()["outputs"] = [os.path.relpath(patch, self.ledger)]
            self.plan["scope"]["preservation"]["outputs"] = [os.path.relpath(patch, self.ledger)]
        self.step("release")["outputs"] = [str(self.release_file)]
        self.save()
        self.gate().begin("draw", "author", [], [])
        self.artifact.write_bytes(self.source.read_bytes() + b"reviewed output")
        self.gate().finish("draw", "author", self.report())
        self.gate().review("draw", "independent", self.report("independent", "review.json"))
        return root

    def test_blocked_figure_preserves_audit_requirement_for_partial_patch(self):
        self.strict_figures()
        with self.assertRaisesRegex(guard.GateError, "independent preservation report"):
            self.gate().release("release", "coordinator", self.release_file)
        self.gate().release("release", "coordinator", self.release_file, self.preservation())
        result = guard.load_json(self.release_file)
        self.assertEqual(result["blocked_figures"][0]["figure_id"], "figure-2")
        self.assertEqual(set(result["deliverables"]), {str(self.artifact.resolve())})
        self.assertEqual(result["preservation"][0]["figure_ids"], ["figure-1"])

    def test_release_rejects_blocked_undeclared_or_missing_installed_figures(self):
        self.strict_figures(extra_active=True)
        for ids, error in ((["figure-1", "figure-2"], "blocked or undeclared"),
                           (["figure-1", "some-unknown"], "blocked or undeclared"),
                           (["figure-1"], "misses one or more active"),
                           (["figure-1", "figure-1"], "unique audited figure_ids")):
            with self.subTest(ids=ids):
                report = self.preservation()
                self.edit_json(report, lambda row: row["outputs"][0].update(figure_ids=ids))
                with self.assertRaisesRegex(guard.GateError, error):
                    self.gate().release("release", "coordinator", self.release_file, report)

    def test_all_blocked_can_release_advisory_but_not_extra_deliverables(self):
        root = self.strict_figures(fully_blocked=True)
        rogue = root / "patched_paper" / "unreviewed.pdf"
        rogue.write_text("unauthorized release candidate")
        with self.assertRaisesRegex(guard.GateError, "Unreviewed deliverable"):
            self.gate().release("release", "coordinator", self.release_file)
        rogue.unlink()
        self.gate().release("release", "coordinator", self.release_file)
        result = guard.load_json(self.release_file)
        self.assertEqual(result["preservation"], [])
        self.assertEqual(result["blocked_figures"][0]["figure_id"], "figure-2")

    def test_out_of_partition_debug_and_withdrawn_files_reject_release(self):
        root = self.strict_figures()
        (root / "figures").mkdir()
        for forbidden_name in ("debug_overlay.png", "micro_crops.png"):
            bad = root / "figures" / forbidden_name
            bad.write_bytes(b"debug preview")
            with self.assertRaisesRegex(guard.GateError, "Draft, withdrawn"):
                self.gate().release("release", "coordinator", self.release_file, self.preservation())
            bad.unlink()
        (root / "withdrawn").mkdir()
        with self.assertRaisesRegex(guard.GateError, "Unexpected deliverable partition"):
            self.gate().release("release", "coordinator", self.release_file, self.preservation())


if __name__ == "__main__":
    unittest.main(verbosity=2)
