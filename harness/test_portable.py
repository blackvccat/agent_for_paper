"""Synthetic host parity, route separation and output ownership regressions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import paper
from harness import logic_layout as layout, test_flow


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


if __name__ == '__main__':
    unittest.main()
