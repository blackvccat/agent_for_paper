"""Guard the compact route without manufacturing review signatures."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from harness.compact import start, read, sha, SCI, VIS, COVER, STORY


class CompactTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"new-run"
        (self.root/"input").mkdir(parents=True)
        (self.root/"input/paper.pdf").write_bytes(b"scope-test")

    def begin(self, slug="unit"):
        return start(self.root,slug,"2-4,6","method only",[350,180],"scientist","isolated test")

    def test_start_only_and_preserve_roles(self):
        job = self.begin()
        self.assertEqual(job.state()["state"], "in_progress")
        self.assertEqual(job.step("canvas")["required_reviewers"],[SCI,VIS])
        self.assertEqual(job.step("mechanism")["required_reviewers"],[COVER])
        self.assertEqual(sha(job.src),sha(job.f/"evidence/original.pdf"))
        for name in STORY:
            self.assertTrue(any(x.endswith("/story/"+name) for x in job.step("blueprint")["outputs"]))
            self.assertTrue(any(x.endswith("/story/"+name) for x in job.step("approved_figures")["outputs"]))
        self.assertRaises(ValueError,job.release)
        self.assertRaises(ValueError,job.package)
        self.assertRaises(ValueError,job.finish,"survey",{},"pass")
        self.assertRaises(ValueError,job.begin,"canvas")
        self.assertRaises(ValueError,self.begin)
        self.assertEqual(read(job.plan)["revision"],1)

    def test_transient_style_preserves_local_references(self):
        from unittest.mock import patch
        job = self.begin()
        raw = job.f/"draft.json"
        raw.write_text("{}")
        def trace(cmd,*args):
            paths = [Path(args[args.index(key)+1]) for key in ("--scene","--out")]
            self.assertTrue(all(p.parent==job.f for p in paths))
            paths[1].write_text("{}")
            if cmd=="match-color":
                raise ValueError("deliberate failure")
        with patch.object(job,"require"), patch("harness.compact.cli",side_effect=trace):
            with self.assertRaisesRegex(ValueError,"deliberate failure"):
                job.render(raw)
        self.assertEqual(list(job.f.glob("*.json")), [raw])

    def test_discovery_matches_cli(self):
        import argparse
        from harness import cli
        action = next(item for item in cli._parser()._actions if isinstance(item,argparse._SubParsersAction))
        published = read(cli.ROOT/"module.json")["cli"]["commands"]
        self.assertCountEqual(published, list(action.choices))

    def test_original_inventory_and_no_guessed_edges(self):
        from harness.compact import inventory, crosswalk, graph
        job = self.begin()
        original = inventory(job,job.f,job.owner,"one observed relation",
            {"token":("node","p.1","tokens"),"join":("dependency","p.1","join tokens")})
        mapping = {"token":(["x"],"source object"),"join":(["link"],"joint operation")}
        self.assertRaises(ValueError,crosswalk,original,job.f,"wrong",mapping)
        self.assertRaises(ValueError,crosswalk,original,job.f,job.owner,{})
        detail = crosswalk(original,job.f,job.owner,mapping)
        self.assertEqual(detail["source_coverage"][1]["dependency_ids"],["link"])
        from unittest.mock import patch
        with patch.object(job,"require"):
            args = (job,"inspect","local",{"a":("p.1","tokens are joined")},
                {"x":("data","Tokens","separate",["a"]),"y":("output","Union","joint",["a"])},
                {"link":("x","y","join","units","both",["a"])},{"c":("joint",["a"],["path"])})
            with self.assertRaises(ValueError):
                graph(*args, {"path":("c","both",["y","x"],["link"],"order")})
            self.assertFalse((job.f/"mechanism.json").exists())
            result = graph(*args, {"path":("c","both",["x","y"],["link"],"order")})
            self.assertEqual(read(result)["required_paths"][0]["node_ids"],["x","y"])

    def test_shared_objects_but_distinct_connector_namespace(self):
        from harness.mechanism_contracts import check_binding_ids
        nodes = [{"scene_ids":["marker","shared"]},{"scene_ids":["shared","point"]}]
        operation = dict(representation="internal_operation",container_id="frame",label_ids=["label"])
        for item in ("marker","frame","label"):
            with self.subTest(item=item), self.assertRaisesRegex(ValueError,"distinct: "+item):
                check_binding_ids(nodes,[operation,dict(representation="connector",connector_ids=[item])])
        both = dict(representation="connector",connector_ids=["route"])
        check_binding_ids(nodes,[operation,both,both])

    def test_no_path_injection(self):
        for key in ("../escape", "survey", "a/../b", "reviews"):
            self.assertRaises(ValueError,self.begin,key)
        self.assertFalse((self.root/".workflow").exists())


if __name__=="__main__":
    unittest.main()
