"""Method Reading Method Options Method Design regression cases."""
import shutil
from harness import lettering
from harness.review_contracts import read, sha
from harness.workflow_helpers import _package_approved, _ref, _story_dependencies, _workflow_gate
import fitz
import json
import sys
import unittest
from argparse import Namespace
from harness.method_options import propose
from harness.method_reading import read_pages, compile_study, validate, check_binding
from harness.review_contracts import reference
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

class Reading(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name)
        self.p=p
        self.a=Namespace(source=p/"paper.pdf",reading=p/"reading.json",story=p/"story.json",
                         svg=p/"method.svg",out_dir=p/"result",summary=True,backend="mupdf")
        with fitz.open() as doc:
            page=doc.new_page()
            for i,t in enumerate(["Figure 7. Summary of the method.",
                                  "At dusk the left lobe folds inward.",
                                  "After cooling, the tip returns to its original position."]):
                page.insert_text((26,40+i*60),t)
            doc.save(self.a.source)
        self.data=read_pages(self.a.source,"1")
        self.a.reading.write_text(json.dumps(self.data))
        self.story=dict(version=1,source_sha256=self.data["source_sha256"],question="When does the tip return?",
                        answer="After cooling",scope="Cycle",language="en",omissions="Duration",
                        selection_reason="See both registrations",selected="overlay",
                        alternatives=[dict(id=i,entry="tip",visual_relation=s,risk="Shape ambiguity")
                                      for i,s in [("overlay","overlap"),("pair","pair against baseline")]],
                        evidence=[dict(id=str(i),block=f"p1b{i}",quote=self.data["blocks"][f"p1b{i}"]["text"],
                                       role="body",section="Method") for i in [1,2]],
                        claims=[dict(id="tip",subject="tip",change="return",condition="cooled",
                                     cannot_infer="duration",evidence=["1","2"],ink_ids=["trace"])])
        self.a.story.write_text(json.dumps(self.story))
        self.svg=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60" width="120pt" height="60pt"><g id="trace"><path d="M8 8 L30 40 L48 9" fill="none" stroke="#334477"/></g></svg>'
        self.a.svg.write_bytes(self.svg)

    def test_unfamiliar_method_without_carrier_lookup(self):
        with patch("harness.object_exploration.choose",side_effect=AssertionError):
            report=compile_study(self.a)
        self.assertTrue(report["independent_review_required"])
        self.assertEqual(report["body_blocks"],["p1b1","p1b2"])
        with self.assertRaises(ValueError):
            compile_study(self.a)

    def test_caption_cannot_supply_prose(self):
        a=self.story["evidence"][1]
        a.update(block="p1b0",quote=self.data["blocks"]["p1b0"]["text"])
        for role in ("caption","body"):
            a["role"]=role
            with self.assertRaises(ValueError):
                validate(self.data,self.story,self.svg)

    def test_wrong_quote(self):
        self.story["evidence"][0]["quote"]="This passage is invented."
        with self.assertRaises(ValueError):
            validate(self.data,self.story,self.svg)

    def test_no_hidden_marks(self):
        for change in [b'id="missing"',b'id="trace" display="none"',b'id="trace" style="opacity:0"']:
            with self.assertRaises(ValueError):
                validate(self.data,self.story,self.svg.replace(b'id="trace"',change))

    def test_cannot_relabel_same_relation(self):
        self.story["alternatives"][1]["visual_relation"]="  OVERLAP"
        with self.assertRaises(ValueError):
            validate(self.data,self.story,self.svg)

    def test_mutated_index_and_wrong_source(self):
        self.data["blocks"]["p1b1"]["text"]="altered"
        self.a.reading.write_text(json.dumps(self.data))
        with self.assertRaises(ValueError):
            compile_study(self.a)
        self.assertFalse(self.a.out_dir.exists())
        with self.assertRaises(ValueError):
            read_pages(self.a.source,"1-12")

    def test_actual_scene_and_proof_replay(self):
        compile_study(self.a)
        b={key:reference(getattr(self.a,key)) for key in ["source","story","reading","svg"]}
        b.update(report=reference(self.a.out_dir/"report.json"),
                 realization={"tip":dict(node_id="mechanism",scene_ids=["drawing"])})
        m={"sources":[b["source"]]}
        check_binding(b,self.p,m,{"mechanism":["drawing"]})
        with self.assertRaises(ValueError):
            check_binding(b,self.p,m,{"mechanism":["other"]})
        (self.a.out_dir/"figure.pdf").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            check_binding(b,self.p,m,{"mechanism":["drawing"]})


# Method options
def sample(links, purpose="Explain the method"):
    nodes = [dict(id=k, label=k, kind=kind, critical=k != "z") for k, kind in
             zip("abcz", ("data", "operation", "output", "entity"))]
    edges = [dict(id=str(i), source=a, target=b, phase=p, critical=i < 2)
             for i, (a, b, p) in enumerate(links)]
    path = dict(id="walk", contribution_id="one", node_ids=list("abc"),
                dependency_ids=["0", "1"], phase="training")
    return dict(figure_id="figure", purpose=purpose, nodes=nodes, dependencies=edges, required_paths=[path])


class MethodOptionsTests(unittest.TestCase):
    def test_complete_graph_with_shared_nodes_cycle_and_convergence(self):
        m = sample([("a", "b", "both"), ("b", "c", "training"), ("c", "b", "training"),
                    ("b", "a", "inference")])
        original = json.dumps(m)
        report = propose(m)
        self.assertEqual(json.dumps(m), original)
        self.assertEqual(report, propose(m))
        self.assertEqual(report["required_paths"], m["required_paths"])
        self.assertEqual(report["dependencies"], [{k: e[k] for k in ("id", "source", "target", "phase")}
                                                  for e in m["dependencies"]])
        by_id = {c["id"]: c["groups"] for c in report["candidates"]}
        self.assertEqual(set(by_id), {"branches", "cycle", "phase_lanes"})
        self.assertEqual([g["dependency_ids"] for g in by_id["cycle"][:2]], [["1"], ["2"]])
        self.assertEqual([g["dependency_ids"] for g in by_id["branches"][:2]], [["0"], ["2"]])
        for groups in by_id.values():
            self.assertCountEqual([k for g in groups for k in g["dependency_ids"]], list("0123"))
            self.assertEqual({n for g in groups for n in g["node_ids"]}, set("abcz"))
            for group in groups:
                for k in group["dependency_ids"]:
                    edge = m["dependencies"][int(k)]
                    self.assertTrue({edge["source"], edge["target"]} <= set(group["node_ids"]))

    def test_no_mixed_cycle_or_fan_from_parallel_signals(self):
        m = sample([("a", "b", "training"), ("b", "c", "training"),
                    ("a", "b", "training"), ("c", "a", "inference")])
        self.assertEqual([c["id"] for c in propose(m)["candidates"]], ["phase_lanes", "path", "detail"])
        with self.assertRaises(ValueError):
            propose(m, limit=1)

    def test_deduplicate_focus_and_partition_across_different_names(self):
        m = sample([("a", "b", "both"), ("b", "c", "training")])
        self.assertEqual([c["id"] for c in propose(m)["candidates"]], ["phase_lanes", "path"])

    def test_math_and_metadata_only_references(self):
        m = sample([("a", "b", "training"), ("b", "c", "training")], "纯数学算法推导")
        rows = [dict(code="M01", domain="A", pattern="总览拆解", title="unused"),
                dict(code="M02", domain="A", pattern="过程总览", file="unused"),
                dict(code="M03", domain="B", pattern="过程总览", note="unused")]
        with patch("pathlib.Path.read_text", return_value=json.dumps(rows)) as read:
            options = propose(m, atlas="index.json", limit=2)["candidates"]
            read.assert_called_once()
        self.assertEqual([c["id"] for c in options], ["detail", "path"])
        self.assertTrue(all("公式" in c["carrier"] for c in options))
        self.assertEqual([c["references"][0]["code"] for c in options], ["M01", "M03"])
        self.assertNotIn("unused", json.dumps(options))


    def test_symbolic_node_names_do_not_force_equations(self):
        m = sample([("a", "b", "training"), ("b", "c", "training")], "Overview")
        for n in m["nodes"]:
            n["label"] = "f(x)=y"
        self.assertFalse(any("公式关系" in c["carrier"] for c in propose(m)["candidates"]))


class PackageStory(unittest.TestCase):
    def setUp(self):
        case = Reading()
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.root = case.p.resolve()
        self.args = case.a
        # On macOS /var and /private/var identify the same temporary tree.
        for name, path in vars(self.args).items():
            if isinstance(path, Path):
                setattr(self.args,name,path.resolve())
        self.bp = self.root / "design" / "plan.json"
        self.bp.parent.mkdir()

    def prepare(self, labels=False):
        a = self.args
        if labels:
            source = a.svg.read_bytes().replace(
                b"</svg>", b'<text id="label-a" x="40" y="30">Input</text></svg>')
            a.svg.write_bytes(source)
            lettering.run(Namespace(source=a.source, svg=a.svg, out_dir=self.root / "type",
                                    width_pt=200, minimum_pt=None, label_pt=None, family="label"))
            a.svg = self.root / "type" / "method.svg"
        compile_study(a)
        self.assertEqual((a.out_dir/"method.svg").read_bytes(),a.svg.read_bytes())
        self.report = a.out_dir / "report.json"
        self.binding = {key: _ref(getattr(a, key), self.bp.parent)
                        for key in ("source", "reading", "story", "svg")}
        self.binding.update(report=_ref(self.report, self.bp.parent),
                            realization={"tip": dict(node_id="site", scene_ids=["mark"])})
        self.artifacts = {str(p): sha(p) for p in self.root.rglob("*")
                          if p.is_file() and p != a.source}

    def dependencies(self):
        return _story_dependencies(self.binding, self.bp, self.root, self.artifacts)

    def replay(self, count):
        (self.args.out_dir / "unlisted.svg").write_text("not a proof")
        files = self.dependencies()
        self.assertEqual(len(files), count)
        target = self.root / "moved"
        (target / "design").mkdir(parents=True)
        for path in files:
            out = target / path.relative_to(self.root)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, out)
            path.unlink()
        result = check_binding(self.binding, target / "design", {"sources": [self.binding["source"]]},
                               {"site": ["mark"]})
        self.assertEqual(result["claims"], ["tip"])

    def test_replay_from_nested_blueprint(self):
        self.prepare()
        self.replay(8)

    def test_replay_outline_and_editable_labels(self):
        self.prepare(labels=True)
        self.replay(10)

    def test_missing_modified_or_unsigned_proof(self):
        self.prepare()
        path = self.report.parent / "grey.png"
        self.artifacts.pop(str(path))
        with self.assertRaisesRegex(ValueError, "signed method"):
            self.dependencies()
        path.write_bytes(b"stale")
        self.artifacts[str(path)] = sha(path)
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.dependencies()
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.dependencies()

    def test_invalid_report_manifest(self):
        self.prepare()
        report = read(self.report)
        for change in (dict(story_sha256="0"*64), dict(outputs={}),
                       dict(outputs={**report["outputs"], "../private.txt": "0"*64})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.report.write_text(json.dumps({**report, **change}))
                self.binding["report"] = _ref(self.report, self.bp.parent)
                self.artifacts[str(self.report)] = sha(self.report)
                self.dependencies()

    def test_no_absolute_paths_escape_or_link(self):
        self.prepare()
        (self.bp.parent / "link").symlink_to(self.args.story)
        for raw in (str(self.args.story), "C:/input.json", "../../file.json", "link"):
            with self.subTest(path=raw), self.assertRaises(ValueError):
                self.binding["story"]["path"] = raw
                self.dependencies()

    def test_standalone_ids_independent_of_placements_and_no_collisions(self):
        self.prepare()
        out = self.root / "delivery"
        manifest = self.root / "placements.json"
        config = self.root / "scope.json"
        config.write_text(json.dumps(dict(scope=dict(mode="standalone_figures", deliverables_root=str(out),
            allowed_write_paths=[dict(kind="directory", path=str(self.root))]))))
        figure = self.report.parent / "figure.png"
        svg = figure.with_suffix(".svg")
        shutil.copyfile(self.args.svg, svg)
        self.artifacts[str(svg)] = sha(svg)
        self.bp.write_text("{}")
        rows = [dict(figure_id=name, scene=str(self.bp), figure=str(figure)) for name in ("A", "B")]
        def package(target=manifest):
            return _package_approved(_workflow_gate(config), [dict(figure_reviews=rows)], target, self.artifacts)
        rows[1]["figure_id"] = "a"
        with self.assertRaisesRegex(ValueError, "colliding"):
            package()
        self.assertFalse(out.exists() or manifest.exists())
        rows[1]["figure_id"] = "B"
        for collision in ("A.PDF", "a.pdf/nested.json"):
            with self.subTest(target=collision), self.assertRaisesRegex(ValueError, "collide"):
                package(out / "figures" / collision)
            self.assertFalse(out.exists())
        self.assertEqual(package()["figures"], ["A", "B"])
        self.assertEqual(read(manifest)["placements"], [])
        for name in ("a", "b"):
            self.assertEqual(sha(out / "figures" / (name + ".pdf")), sha(figure.with_suffix(".pdf")))
