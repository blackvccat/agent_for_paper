"""Delivery Page Press Portable regression cases."""
import fitz
import json
import paper
import subprocess
import sys
import tempfile
import unittest
from harness import logic_layout as layout
from harness import press as p
from harness.delivery_page import compose, read, scan, sha, verify
from pathlib import Path
from tempfile import TemporaryDirectory
from tests import test_logic_layout as test_flow
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"paper-figure-workflow/scripts"))
from workflow_guard import Gate

root=Path(__file__).resolve().parents[1]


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


# Press


class Press(unittest.TestCase):
    def test_preserve_ideas(self):
        concepts=[('question '+str(i),'first','free relation '+str(i),'risk','reason')for i in range(6)]
        sketches=[('move','<path/>')]*3
        d=p.concept_set(concepts,sketches,['move','test'],'x'*64)
        self.assertEqual([r['visual_relation']for r in d['concepts']],[v[2]for v in concepts])
        self.assertRaises(ValueError,p.concept_set,concepts,sketches,['test'],'x'*64)
        self.assertRaises(ValueError,p.concept_set,concepts[:3],sketches,['move'],'x'*64)

    def test_veto_not_automatic_selection(self):
        votes=[('reject','A pale circle','No visible movement','Looks like a button')]*3
        self.assertRaises(ValueError,p.validate_critique,votes,'A',3)
        self.assertEqual(len(p.validate_critique(votes,'none',3)),3)
        self.assertRaises(ValueError,p.validate_critique,votes[:1],'none',3)
        self.assertRaises(ValueError,p.validate_critique,[('keep','pass','pass','pass')]*3,'B',3)


# Portable
ROOT = Path(__file__).resolve().parents[1]


class Bundle(unittest.TestCase):
    def test_hosts(self):
        index = paper.index(ROOT)
        for host, path in [('codex', '.agents/plugins'), ('claude', '.claude-plugin')]:
            manifest = json.loads((ROOT/f'.{host}-plugin/plugin.json').read_text())
            market = json.loads((ROOT/path/'marketplace.json').read_text())
            item, = market['plugins']
            self.assertEqual(index['version'], manifest['version'])
            self.assertEqual(index['package'], manifest['name'])
            self.assertEqual(index['package'], item['name'])
            self.assertEqual('./', item['source'] if host=='claude' else item['source']['path'])
            self.assertEqual(manifest['skills'], './'+paper.SKILL)

    def test_copy_relocate_and_detect_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()/'新 skills'
            data = paper.index(ROOT)
            paper.install(ROOT, data, parent)
            with self.assertRaisesRegex(ValueError, 'replace'):
                paper.install(ROOT, data, parent)
            stage = (parent/paper.SKILL).rename(parent/'renamed')
            bundle = stage/'.runtime'
            files = {p.relative_to(bundle).as_posix() for p in bundle.rglob('*') if p.is_file()}
            self.assertEqual(files, set(data['files']) | {paper.INDEX})
            proc = subprocess.run([sys.executable, str(bundle/'paper.py'), 'verify'],
                                  cwd=tmp, capture_output=True, text=True, check=True)
            self.assertFalse(json.loads(proc.stdout)['approved'])
            (bundle/'requirements.txt').write_text('wrong')
            with self.assertRaisesRegex(ValueError, 'requirements.txt'):
                paper.index(bundle)


class PrintReading(unittest.TestCase):
    def test_close_reverse_and_parallel(self):
        def pairs(a, b, **extra):
            return layout.parallel_routes([dict(id='a',points=a),dict(id='b',points=b,**extra)])
        a = [(0,0),(12,0)]
        risk = pairs(a, [(12,1),(3,1)])
        self.assertEqual(risk, [dict(edges=['a','b'],separation_pt=1,length_pt=9)])
        self.assertTrue(pairs(a, [(12,2),(3,2)]))
        self.assertFalse(pairs(a, [(12,2.2),(3,2.2)]))
        self.assertTrue(pairs(a, [(12,2.2),(3,2.2)],width=3))
        self.assertFalse(pairs(a, [(13,1),(10,1)]))
        self.assertFalse(pairs(a, [(7,8),(7,-2)]))
        self.assertTrue(pairs([(0,0),(4,4)], [(6,5),(1,0)]))
        self.assertFalse(pairs(a, [(12,1),(3,1),(8,9),(8,17)],curve=True))

    def test_attribution_and_legacy(self):
        case = test_flow.Route()
        case.setUp()
        spec = case.s
        row = {'trace': {'walks': [['first','next']], 'layout': dict(
            grouping='Rain to filter to grid', route_space='Above the baseline',
            reference_key='The grid is directly labelled')}}
        layout.check_read(row, spec)
        with self.assertRaisesRegex(ValueError,'each output'):
            layout.check_read(row, spec, print_read=True)
        trace = row['trace']
        trace['outcomes'] = dict(map=dict(step='next', finding='Filtered water enters the grid'))
        layout.check_read(row, spec, print_read=True)
        spec['outputs'].append('alarm')
        spec['links'].append(test_flow.edge('alarm_line','rain','alarm',[(40,31),(55,31)]))
        trace['walks'].append(['alarm_line'])
        trace['outcomes']['alarm'] = dict(step='next', finding='Raw rainfall triggers a warning')
        result = layout.structure(spec)
        with self.assertRaisesRegex(ValueError,'decisive step'):
            layout.check_print(trace,spec,result)
        trace['outcomes']['alarm']['step'] = 'alarm_line'
        with self.assertRaisesRegex(ValueError,'parallel runs'):
            layout.check_print(trace,spec,result)
        note = dict(edges=['first','alarm_line'], relation='unclear', reading='Alarm separates before filtering')
        trace['layout']['parallel_routes'] = [note]
        with self.assertRaisesRegex(ValueError,'Unresolved'):
            layout.check_print(trace,spec,result)
        note['relation'] = 'separate'
        layout.check_print(trace,spec,result)
        trace['outcomes']['alarm']['finding'] = trace['outcomes']['map']['finding']
        with self.assertRaisesRegex(ValueError,'Individual'):
            layout.check_print(trace,spec,result)
