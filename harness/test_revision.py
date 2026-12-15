"""Isolated redraw regressions. No manuscript history or peer approvals required."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import revision as rv


class RevisionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.run = self.base / "next"
        self.folder = self.run / rv.LAYOUT
        self.old = self.base / "history" / rv.LAYOUT
        for folder in (self.old, self.folder):
            (folder / "native/proof").mkdir(parents=True)

    def test_never_reuse_or_nest_runs(self):
        prior = self.base / "history"
        for dest in (prior, prior / "draft", self.base, self.run):
            with self.assertRaises(ValueError):
                rv.prepare(prior, dest, rv.RULES, "artist")
        self.assertFalse((self.run / rv.PLAN).exists())

    def test_no_unsigned_input(self):
        prior = self.base / "history"
        rv.write(prior / rv.PLAN, dict(scope=dict(mode="figures_only"), steps=[]))
        target = self.base / "unused"
        with self.assertRaisesRegex(ValueError, "signed manuscript"):
            rv.prepare(prior, target, rv.RULES, "artist")
        self.assertFalse(target.exists())

    def test_label_or_colour_change_cannot_replace_geometry(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">'
               '<path id="witness" stroke="#114422" stroke-width="3" d="M12 20 L85 40"/>'
               '<circle cx="12" cy="20" r="6" fill="#114422"/></svg>')
        name = "native/proof/method.svg"
        (self.old / name).write_text(svg)
        new = self.folder / name
        new.write_text(svg.replace("#114422", "#225566"))
        with self.assertRaisesRegex(ValueError, "geometry"):
            rv._compare_native(self.folder, self.old)
        new.write_text(svg.replace("L85 40", "L55 20 L55 40 L85 40"))
        rv._compare_native(self.folder, self.old)
        record = rv.read(self.folder / "prior-native.json")
        self.assertEqual(record["previous"], rv._ref(self.old / name))
        self.assertEqual(record["previous_blind"], rv._ref(self.folder / "prior-native-blind.png"))

    def test_review_is_not_overwritten(self):
        path = self.folder / "science-blind.json"
        rv._store(path, {"first_read": "anonymous"})
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            rv._store(path, {"first_read": "changed"})
        self.assertEqual(rv.read(path), {"first_read": "anonymous"})

    def test_no_unread_or_self_approval(self):
        with self.assertRaises(ValueError):
            rv.submit(self.run, "author", {})
        gate = SimpleNamespace(steps={"reflow": {"status": "in_progress"}, "patch": {"status": "planned"}})
        with patch.object(rv, "_open", return_value=(gate, self.folder, self.old, {})):
            with self.assertRaisesRegex(ValueError, "sealed"):
                rv.submit(self.run, "visual", {})
            with self.assertRaisesRegex(ValueError, "audited patch"):
                rv.finish(self.run, {})
            gate.steps["reflow"]["status"] = "review_pending"
            with self.assertRaisesRegex(ValueError, "Both independent"):
                rv.patch(self.run)
        self.assertFalse((self.run / "deliverables").exists())

    def test_require_actual_observations(self):
        keys = ("placement", "continuity", "references")
        for notes in ({}, dict.fromkeys(keys, "pass"), dict.fromkeys(keys, "repeated observation")):
            with self.assertRaises(ValueError):
                rv._observations(notes, keys)

    def test_physical_worker_guard_is_batch_only(self):
        gate = SimpleNamespace(plan={"authorization": {}})
        with patch("harness.production.join") as join, patch("harness.production.current", return_value="worker"):
            self.assertEqual(rv._actor(gate, "design"), {})
            join.assert_not_called()
            manifest = self.base / "batch.json"
            rv.write(manifest, dict(thread="root", turn="turn"))
            gate.plan = dict(authorization=dict(batch=str(manifest)), scope=dict(protected_inputs=[rv._ref(manifest)]))
            gate.base = self.base / "jobs" / "example" / ".workflow"
            self.assertEqual(rv._actor(gate, "science"), {"physical_thread": "worker"})
            join.assert_called_once_with(self.base, "example", "science")
            rv.write(self.folder / "reflow-self.json", dict(physical_thread="other"))
            with patch("harness.production.binding_record", return_value={"workers": {"design": "worker"}}):
                with self.assertRaisesRegex(ValueError, "worker mismatch"):
                    rv._check_threads(gate, self.folder)
            manifest.write_text("{}")
            with self.assertRaisesRegex(ValueError, "Unbound production"):
                rv._actor(gate, "visual")

    def test_preview_matches_new_increment_and_six_checks(self):
        source = self.run / "input/paper.pdf"
        source.parent.mkdir()
        folder = self.folder
        art = folder / "native/proof/figure.pdf"
        with fitz.open() as doc:
            page = doc.new_page(width=240, height=160)
            page.insert_text((15, 20), "Synthetic manuscript")
            page.insert_text((15, 120), "Figure S. Segment")
            doc.save(source)
        with fitz.open() as doc:
            doc.new_page(width=80, height=40).draw_line((4, 4), (76, 36))
            doc.save(art)
        for where in (self.old, folder):
            shutil.copyfile(source, where / "blank.pdf")
        rv.write(folder / "layout.json", dict(source=rv.sha(source), anchor=1))
        rv.write(self.old / "finalcheck.json", dict(source_sha256=rv.sha(source),
                 base_sha=rv.sha(source), pdf_hash="synthetic-control"))
        rv.write(folder / "placements.json", dict(source_sha256=rv.sha(source), placements=[
            dict(figure_id="Supplement", page=1, roi_pt=[15, 40, 95, 80],
                 figure_pdf="native/proof/figure.pdf", figure_sha256=rv.sha(art))]))
        preview = folder / "preview.pdf"
        rv._render(folder, preview)
        gate = SimpleNamespace(plan=dict(task_id="synthetic", authorization=dict(prior_release="fixture")))
        rv._audit(gate, folder, self.old, preview, True)
        rv._render(folder, folder / "other.pdf")
        self.assertEqual(rv.sha(preview), rv.sha(folder / "other.pdf"))
        self.assertTrue((folder / "candidate.png").is_file())
        self.assertEqual(len(rv.read(folder / "precheck.json")["checks"]), 6)
        (folder / "blank.pdf").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            rv._render(folder, folder / "unverified.pdf")
        self.assertFalse((folder / "unverified.pdf").exists())


if __name__ == "__main__":
    unittest.main()
