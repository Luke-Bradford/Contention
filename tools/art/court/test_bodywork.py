"""Portable checks of geometry partitioning, timing and the public kit index."""
import json
from pathlib import Path
import unittest

from bodywork_rules import END, HIT, check, partition, split_pane


class Bodywork(unittest.TestCase):
    def test_no_faces_lost_or_shared(self):
        rows = [((0, 3, 8), 0)]*17 + [((17, 18, 19), 0), ((530, 531, 532), 1),
                                      ((4350, 4351, 4352), 2), ((18, 20, 24), 4)]
        parts = partition(rows)
        self.assertEqual(sorted(i for values in parts.values() for i in values), list(range(len(rows))))
        self.assertEqual(parts['glass'], {20})
        rows[1] = ((3, 17, 18), 0)
        with self.assertRaisesRegex(ValueError, 'bridges'):
            partition(rows)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            partition([])

    def test_glass_coverage_and_seed(self):
        pane = [(-.40, 0, -.26), (.40, 0, -.26), (.4, 0, .26), (-.4, 0, .26)]
        chips = list(split_pane(pane))
        self.assertEqual(chips, list(split_pane(pane)))
        self.assertEqual(len(chips), 20)
        def area(cell):
            return abs(sum(a[0]*b[2]-a[2]*b[0] for a, b in zip(cell, cell[1:]+cell[:1])))/2
        self.assertTrue(all(area(p) > 0 for p in chips))
        self.assertAlmostEqual(sum(map(area, chips)), area(pane))

    def test_pose_validation(self):
        start, rest = [0, 0, 2, 0, 0, 0, 1], [-2, 1, .1, 0, 0, 0, 1]
        tracks = {k: [start]*HIT[k]+[rest]*(END-HIT[k]) for k in ('arch', 'door', 'mirror')}
        check(tracks)
        for frame, pose in [(0, rest), (51, [*rest[:6], 2]), (79, [float('nan')]*7), (-1, start),
                            (-5, [-3, *rest[1:]])]:
            bad = tracks['door'].copy()
            bad[frame] = pose
            with self.assertRaises(ValueError):
                check(dict(tracks, door=bad))
        for bad in ({}, dict(tracks, door=tracks['door'][:-1])):
            with self.assertRaises(ValueError):
                check(bad)

    def test_manifest(self):
        doc = json.loads(Path(__file__).with_name('bodywork.json').read_bytes())
        self.assertTrue(doc['presentation_only'])
        self.assertEqual(doc['study_frames'], HIT)
        self.assertEqual(set(doc['parts']), {'frame', 'crushed', 'door', 'arch', 'mirror', 'glass'})
        self.assertRegex(doc['motion_sha256'], '^[0-9a-f]{64}$')
        seen = set()
        for k, part in doc['parts'].items():
            self.assertEqual(part['mesh'], 'SM_adc_logistics_cab_'+k)
            self.assertGreater(part['triangles'], 0)
            self.assertTrue(part['slots'])
            self.assertRegex(part['sha256'], '^[0-9a-f]{64}$')
            self.assertNotIn(part['sha256'], seen)
            seen.add(part['sha256'])
            self.assertEqual(part['bind'][3:], [0., 0., 0., 1.])
        self.assertLessEqual(sum(doc['parts'][k]['triangles'] for k in HIT), 1000)
