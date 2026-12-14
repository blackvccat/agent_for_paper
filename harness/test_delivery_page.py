"""Synthetic whole-page failures independent of any real paper or approval."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import fitz

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
sys.path.insert(0,str(root/"paper-figure-workflow/scripts"))
from workflow_guard import Gate
from harness.delivery_page import compose, read, scan, sha, verify


class Sheet(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p=Path(temp.name)
        self.panel=self.p/"input.pdf"
        with fitz.open() as doc:
            page=doc.new_page(width=240,height=80)
            page.insert_text((18,46),"Input")
            page.draw_line((62,44),(146,44),width=1.2)
            page.insert_text((158,46),"Output")
            doc.save(self.panel)
        self.spec=dict(width_pt=240,panels=[dict(pdf=dict(path="input.pdf",sha256=sha(self.panel.read_bytes())),
                                               heading="A  Baseline")])
        self.out=self.p/"delivery"
        self.layout=self.p/"panels.json"
        self.report=self.out/"page.json"
        self.pdf=self.out/"comparison.pdf"
        self.html=self.out/"comparison.html"

    def run_sheet(self):
        self.layout.write_text(json.dumps(self.spec))
        return compose(SimpleNamespace(layout=self.layout,out_dir=self.out))

    def gate(self):
        rule=self.p/"rule.md"
        rule.write_text("---\n  delivery_page_contract: 1\n---\n")
        step=dict(id="canvas",status="planned",owner="author",required_reviewers=["science","visual"],
                  required_checks=["whole_page"],delivery_pages=["delivery/page.json"],depends_on=[],
                  outputs=["delivery/"+name for name in ("page.json","comparison.pdf","comparison.html","page.png")])
        record=dict(schema_version=1,task_id="sheet",plan_owner="coordinator",authorization=dict(source="test"),
                    workflow=dict(path="rule.md",sha256=sha(rule.read_bytes())),steps=[step],
                    scope=dict(mode="workflow_maintenance",allowed_write_paths=[dict(path="delivery",kind="directory")],
                               protected_inputs=[dict(path="input.pdf",sha256=sha(self.panel.read_bytes()))]))
        file=self.p/"plan.json"
        file.write_text(json.dumps(record))
        return Gate(file)

    def test_clean_repeat_and_exact_preview(self):
        self.spec["panels"].append(dict(self.spec["panels"][0],heading="B  Revision"))
        self.run_sheet()
        self.assertEqual(verify(self.report,self.pdf)["panels"],2)
        self.assertTrue(verify(self.report,self.pdf)["whole_page_review_required"])
        with self.assertRaisesRegex(ValueError,"fresh"):
            self.run_sheet()

    def test_legacy_caption_rejected_before_manifest(self):
        with fitz.open() as doc:
            page=doc.new_page()
            page.insert_text((10,660),"This figure shows the procedure and explains each of its many stages below.")
            old=self.p/"old.pdf"
            doc.save(old)
        with self.assertRaisesRegex(ValueError,"paragraph"):
            verify(self.report,old)

    def test_header_cannot_become_caption(self):
        self.spec["panels"][0]["heading"]="This is really a note"
        with self.assertRaisesRegex(ValueError,"short"):
            self.run_sheet()
        self.spec["panels"][0]["heading"]="A"
        self.spec["caption"]="extra"
        with self.assertRaisesRegex(ValueError,"only"):
            self.run_sheet()
        self.assertFalse(self.out.exists())

    def test_rehashed_footer_or_outlines_do_not_pass(self):
        self.run_sheet()
        original=self.pdf.read_bytes()
        for mode in ("text","shapes","image"):
            with fitz.open(stream=original,filetype="pdf") as doc:
                p=doc[0]
                if mode=="text":
                    p.insert_text((8,133),"short note",fontsize=6)
                elif mode=="shapes":
                    for x in range(12,169,6):
                        p.draw_rect((x,126,x+3,130),fill=(0,0,0))
                else:
                    p.insert_image((12,124,112,135),stream=p.get_pixmap().tobytes("png"))
                self.pdf.write_bytes(doc.tobytes())
            r=read(self.report)
            r["outputs"]["comparison.pdf"]=sha(self.pdf.read_bytes())
            self.report.write_text(json.dumps(r))
            with self.assertRaisesRegex(ValueError,"differs"):
                verify(self.report)

    def test_html_appendix_rejected_even_with_new_hash(self):
        self.run_sheet()
        self.html.write_text(self.html.read_text()+"<p>explanation</p>")
        r=read(self.report)
        r["outputs"]["comparison.html"]=sha(self.html.read_bytes())
        self.report.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError,"HTML"):
            verify(self.report)

    def test_source_changed(self):
        self.run_sheet()
        self.panel.write_bytes(self.panel.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"Stale"):
            verify(self.report)

    def test_page_break_and_annotation(self):
        with fitz.open() as doc:
            p=doc.new_page()
            p.add_text_annot((10,10),"note")
            with self.assertRaisesRegex(ValueError,"annotated"):
                scan(doc.tobytes())
            doc.new_page()
            with self.assertRaisesRegex(ValueError,"one static"):
                scan(doc.tobytes())

    def test_native_lettering_not_lost_on_outline_conversion(self):
        panel=self.panel.with_name("figure.pdf")
        panel.write_bytes(self.panel.read_bytes())
        self.spec["panels"][0]["pdf"]["path"]=panel.name
        text=dict(review_for_caption=["label-footer"])
        (self.p/"lettering.json").write_text(json.dumps(text))
        (self.p/"report.json").write_text(json.dumps(dict(lettering=text,outputs={
            panel.name:sha(panel.read_bytes())})))
        with self.assertRaisesRegex(ValueError,"flagged panel"):
            self.run_sheet()

    def test_guard_requires_page_and_two_readers(self):
        gate=self.gate()
        gate.validate()
        stage=gate.steps["canvas"]
        stage["required_reviewers"].pop()
        with self.assertRaisesRegex(ValueError,"two independent"):
            gate.validate()
        stage.pop("delivery_pages")
        with self.assertRaisesRegex(ValueError,"whole-page"):
            gate.validate()

    def test_source_only_review_is_insufficient(self):
        self.run_sheet()
        gate=self.gate()
        stage=gate.steps["canvas"]
        check=dict(id="whole_page",status="pass",evidence=[dict(path="input.pdf")])
        with self.assertRaisesRegex(ValueError,"final PDF and HTML"):
            gate.delivery_page_reports(stage,[check])
        check["evidence"]=[dict(path="delivery/comparison."+ext) for ext in ("pdf","html")]
        gate.delivery_page_reports(stage,[check])
        (self.out/"page.png").write_bytes(b"unreviewed")
        with self.assertRaisesRegex(ValueError,"Delivery page check failed"):
            gate.delivery_page_reports(stage,[check])


if __name__=="__main__":
    unittest.main()
