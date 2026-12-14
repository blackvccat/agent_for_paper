"""Independent synthetic mechanism, explanation, scene, and review regression tests."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.test_mechanism_contracts import fixture, save
from harness.review_contracts import reference
from harness.mechanism_contracts import (validate_blueprint, validate_scene_contract,
                                        validate_final_completeness, validate_art_review)
from harness.method_options import propose
from harness.method_design import REVIEW, audit_expression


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


if __name__ == "__main__":
    unittest.main()
