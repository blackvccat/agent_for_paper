"""Exercises on anonymous native marks. No manuscript, fonts or network required."""
import unittest
from xml.etree import ElementTree as ET

from harness.plates import Score
from harness.relief import audit
from harness.svg_validator import validate_svg_bytes


def sample(raised=True):
    score = Score(dict(label='texgyreheros', title='texgyretermes'),
                  {'ink': '#243641'}, 124, 100)
    spec = dict(directed=['F'], structure_version=1, relief_version=1,
                academic={'F': dict(layered_cards=1, groups=['stage'],
                                    secondary_groups=['context'])})
    if raised:
        spec['card_depth_version'] = 1
    score.studio(spec, 'F')
    score.enclosure('stage', 1, 1, 122, 98, {})
    score.enclosure('context', 7, 22, 40, 31, {})
    score.enclosure('active', 71, 22, 40, 31, {})
    return score


class RaisedCard(unittest.TestCase):
    def test_named_layers_and_actual_proofs(self):
        score = sample()
        for root in score.p.layers:  # editable, outlined, and unlettered
            check = validate_svg_bytes(ET.tostring(root))
            self.assertEqual(check['status'], 'pass', check)
            self.assertEqual(check['counts']['raster_images'], 0)
            self.assertEqual([g.get('data-level') for g in root], ['L1','L3','L2'])
            self.assertEqual([len(g) for g in root], [1,1,4])
            self.assertEqual([n.get('id') for n in root[-1]],
                             ['relief-active--'+k for k in ('contact','edge','face','light')])
            contact, edge, front, light = root[-1]
            self.assertGreater(float(contact.get('y')), float(edge.get('y')))
            self.assertGreater(float(edge.get('y')), float(front.get('y')))
            self.assertEqual(light.get('stroke'), '#FFFFFF')
            self.assertTrue(all(n.get('fill-opacity') is None for n in root.iter()))

    def test_replay_preserves_pigment_and_ports(self):
        flat, raised = sample(False), sample()
        self.assertIsNotNone(flat.p.layers[0].find('.//*[@fill-opacity="0.23"]'))
        self.assertNotIn('card_surface', flat.frames['active'])
        for key in flat.frames:
            self.assertEqual(flat.frames[key]['fill'], raised.frames[key]['fill'])
            for port in ('N', 'E', 'S', 'W'):
                code = key+'.'+port+'.0.3'
                self.assertEqual(flat.port(code), raised.port(code))
        self.assertFalse(getattr(raised.p, 'rules', []))

    def test_tight_slots_and_directional_faces(self):
        score = sample()
        score.enclosure('flush', 70, 66, 40, 33, {})
        score.enclosure('slanted', 6, 62, 32, 26, {'taper': ['E', .1]})
        for k in ('flush', 'slanted'):
            self.assertEqual(score.frames[k]['card_surface']['layers'], ['face'])
        self.assertEqual(score.p.layers[0][-1][0].tag, 'path')

    def test_audit_catches_flattened_edge_or_wrong_role(self):
        score = sample()
        scopes = {k: dict(v, bounds=list(vars(score.refs[k]).values()))
                  for k,v in score.frames.items()}
        self.assertEqual(audit(scopes, score.ink)['card_depth']['raised'], ['active'])
        scopes['active']['level'] = 'L3'
        with self.assertRaises(ValueError):
            audit(scopes, score.ink)
        scopes['active']['level'] = 'L2'
        scopes['active']['card_surface']['edge'] = scopes['active']['fill']
        with self.assertRaises(ValueError):
            audit(scopes, score.ink)
