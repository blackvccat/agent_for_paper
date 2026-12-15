"""Exercise portable study references and figure IDs using only temporary evidence."""
import json
import shutil
import sys
import unittest
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import lettering, test_method_reading
from harness.method_reading import check_binding, compile_study
from harness.review_contracts import read, sha
from harness.workflow_helpers import _package_approved, _ref, _story_dependencies, _workflow_gate


class PackageStory(unittest.TestCase):
    def setUp(self):
        case = test_method_reading.Reading()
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


if __name__ == "__main__":
    unittest.main()
