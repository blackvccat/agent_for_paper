"""Synthetic invariants for native method anchors; no private paper fixtures."""
import copy
import json
from pathlib import Path
import unittest

from harness.relief import audit, bind, face, freeze, geometry, scaffold, validate
from harness.scientific_color import contrast, luminance


def sample():
    a = ['scope', 'a', 0, 1, 90, 70, {'title': 'REDACT ME', 'inside': [
        ['scope', 'slot', 2, 1, 20, 18, {}]], 'transfers': [
        {'from': 'one.E', 'to': 'two.W', 'action': 'REDACT ME'}]}]
    b = ['scope', 'b', 92, 1, 30, 70, {}]
    return {'figures': {'F': {'p': {'w': 124, 'h': 77, 'marks': [a, b, ['t', 1, 8, 'REDACT ME']]}}},
            'layout': {'F': {'items': ['p']}},
            'logic': {'F': {'facts': {'step': {'from': 'p_a.E', 'to': 'p_b.W',
                        'signal': 's', 'source': [1, 'REDACT ME']}}}}}


class Relief(unittest.TestCase):
    def test_evidence_is_separate(self):
        data = sample()
        key = freeze(data)
        self.assertNotIn('REDACT ME', json.dumps(key))
        self.assertEqual(freeze({'data': data}), key)
        data['figures']['F']['p']['marks'][-1][-1] = 'different'
        bind(data, key)
        self.assertEqual(data['geometry_anchor']['sha256'], key['sha256'])
        self.assertEqual(freeze(data), key)

    def test_tamper_or_unrelated_parent(self):
        data = sample()
        key = freeze(data)
        bind(data, key)
        data['figures']['F']['p']['marks'][0][2] = 1
        with self.assertRaises(ValueError):
            bind(data, key)
        with self.assertRaises(ValueError):
            bind(data, freeze(data))
        new = freeze(data, key)
        self.assertEqual(new['changes'], ['F/p/a'])
        bind(data, new)
        new['changes'] = []
        with self.assertRaises(ValueError):
            validate(new)

    def test_shape_and_nested_scope_changes(self):
        data = sample()
        for mutate in (
            lambda style: style.update(taper=['E', .12]),
            lambda style: style['inside'][0].__setitem__(2, 4),
            lambda style: style['transfers'][0].update(via=[[3, 5]]),
        ):
            other = copy.deepcopy(data)
            mutate(other['figures']['F']['p']['marks'][0][6])
            with self.assertRaises(ValueError):
                bind(other, freeze(data))
        key = freeze(data)
        data['layout']['F']['over'] = [['scope', 'overlay', 0, 1, 8, 9, {}]]
        with self.assertRaises(ValueError):
            bind(data, key)

    def test_auto_direct_and_signal(self):
        data = sample()
        key = freeze(data)
        data['logic']['F']['facts']['step']['via'] = []
        with self.assertRaises(ValueError):
            bind(data, key)
        direct = freeze(data)
        data['logic']['F']['signals'] = {'s': {'via': {'x': .3}}}
        with self.assertRaises(ValueError):
            bind(data, direct)

    def test_native_templates(self):
        root = Path(__file__).resolve().parents[1]/'paper-figure-workflow/templates/anchors'
        self.assertEqual({p.stem for p in root.glob('*.json')}, {'track','compare','branch','compact'})
        for path in root.glob('*.json'):
            key = json.loads(path.read_text())
            copy_data = scaffold(key)
            self.assertNotIn('logic', copy_data)
            copy_data['logic'] = {n: {'facts': {k: {'from': a, 'to': b, 'via': v}
                                    for k, (a,b,v) in routes.items()}}
                                  for n, routes in copy_data['port_guides'].items()}
            bind(copy_data, key)

    def test_area_order_and_text(self):
        for base in ['#DCEAEC', '#CBD1E1', '#F3EFF6', '#E8C9CE', '#FFFFFF', '#F9F3EE']:
            for ink in ['#261A34', '#19244A', '#4B565B']:
                swatches = [face(base, ink, a) for a in [380,1450,5000,17000,41000]]
                self.assertGreaterEqual(min(contrast(ink, c) for c in swatches), 4.5)
                self.assertEqual(sorted(swatches, key=luminance), swatches)
        with self.assertRaises(ValueError):
            face('#FFFFFF', '#EAEAEA', 100)

    def test_audit_detects_reversed_fills(self):
        scopes = {k: {'bounds': [0,0,w,w], 'pigment': '#F8F8F8', 'fill': fill}
                  for k,w,fill in [('small',10,'#EEEEEE'),('big',20,'#A0A0A0')]}
        with self.assertRaises(ValueError):
            audit(scopes, '#111111')
        self.assertEqual(audit({}, '#222222')['frames'], [])
