from collections import Counter
import json
import math
import unittest

from vale_copse import HERE, PPM, SPECIES, SURVEY, allowed, scatter
from vale_vegetation import scatter as understory


class Copse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = json.loads((SURVEY/'map.json').read_bytes())
        cls.assets = json.loads((SURVEY/'dressing.json').read_bytes())['assets']
        cls.plants = understory(cls.world)
        cls.rows = scatter(cls.world, cls.assets, cls.plants)

    def test_repeatable_local_placement(self):
        # libm can round differently between platforms. Verify the exact
        # handoff separately with --verify on the original files.
        self.assertEqual(self.rows, scatter(self.world, self.assets, self.plants))
        release = json.loads((HERE/'vale_copse_release.json').read_bytes())
        counts = Counter(r['asset'] for r in self.rows)
        self.assertEqual(set(counts), set(release['counts']))
        for key, n in counts.items():
            target = release['counts'][key]
            self.assertLess(abs(n-target), .2*target)
        xy = {(r['x'], r['y']) for r in self.rows}
        self.assertEqual(len(xy), len(self.rows))

    def test_gaps_depth_and_clearance(self):
        masks = allowed(self.world)
        for mask in masks.values():
            self.assertEqual(mask.dtype, bool)
        stems = [r['at'] for r in self.world['trees']]
        stems += [(r['x'], r['y']) for r in self.plants if r['kind'] in ('alder', 'fruit')]
        groups = set()
        for row in self.rows:
            x, y, asset = row['x'], row['y'], row['asset']
            self.assertTrue(masks[asset][int(y*PPM), int(x*PPM)])
            low, high = self.assets[asset]['height_m']
            self.assertTrue(low <= row['height'] <= high)
            if asset in SPECIES:
                groups.add(row['group'])
                self.assertGreaterEqual(min(math.hypot(x-u, y-v) for u,v in stems), 5.5)
                stems.append((x, y))
        self.assertEqual({f'wood_{i}' for i in range(5)}, {g for g in groups if g.startswith('wood')})
        self.assertLess(len(groups)-5, sum(t['asset']=='tree_oak' for t in self.world['trees']))
        east = [r for r in self.rows if r['group'] in {f'tree_{i}' for i in range(27, 32)}
                and r['asset'] in SPECIES]
        self.assertGreaterEqual(len({r['asset'] for r in east}), 3)
        across = [r['y']-.11*r['x'] for r in east]
        self.assertGreater(max(across)-min(across), 8)
