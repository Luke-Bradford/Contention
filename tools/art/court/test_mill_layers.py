"""Regression checks for projected, intact map objects on the private study."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import mill_layers as layers


class LayerTests(unittest.TestCase):
    def test_survey(self):
        world = layers.read(layers.SURVEY/'map.json')
        self.assertEqual(layers.check_mood()['wetness'], .7)
        self.assertEqual(layers.shelter(world), (521, 508))
        kinds = Counter(t['asset'] for t in layers.tree_sites(world) if layers.in_patch(*t['at']))
        self.assertEqual(kinds, dict(tree_fruit=45, tree_yard=8, tree_lime_avenue=5, tree_birch=3))
        cells = layers.cells(world)
        self.assertEqual(len({(c[0], c[1]) for c in cells}), 76*76)
        self.assertEqual(Counter(c[3] for c in cells if c[3]),
                         dict(building=379, hedge=202, wall=94, shed=15, vehicle=6))
        self.assertEqual([c[:4] for c in cells if c[4]=='bus_stop'],
                         [[260, 253, 'urban', 'shed'], [260, 254, 'urban', 'shed']])
        self.assertEqual(sum(len(c[5]) for c in cells), 62)  # includes the 1 m rim on each side

    def test_leaf_scatter_handles_no_trees_and_rejects_invalid_heights(self):
        self.assertEqual(layers.leaf_sites({'trees': []}).shape, (0, 3))
        tree = dict(at=(510, 501), id='sample')
        for bad in ({}, {'height_m': 0}, {'height_m': -4}, {'height_m': '5'},
                    {'height_m': True}, {'height_m': float('nan')}, {'height_m': float('inf')}):
            with self.subTest(height=bad), self.assertRaisesRegex(ValueError, 'invalid tree height'):
                layers.leaf_sites({'trees': [{**tree, **bad}]})
        valid = layers.leaf_sites({'trees': [{**tree, 'height_m': 5}]})
        np.testing.assert_allclose(valid, [[510., 501., 1.3]])

    def test_projection(self):
        # An orthographic test camera covering exactly the full patch.
        m = np.array([[1/76, 0, 0, -510/76], [0, 1/76, 0, -510/76], [0, 0, 1, 0], [0, 0, 0, 1]])
        z = np.zeros_like(layers.corners()[0])
        q = layers.projected(m, z)
        self.assertEqual(len(q), 76**2)
        self.assertEqual(q[0][:3], [0, 0, 1080])
        self.assertEqual(q[-1][5:7], [1920, 0])
        with self.assertRaisesRegex(ValueError, 'corner grid'):
            layers.projected(m, z[1:])
        with self.assertRaisesRegex(ValueError, 'misses'):
            layers.projected(-m, z)

    def test_matching_picture_and_rules(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            image = folder/'test.png'
            image.write_bytes(b'render')
            matrix = [[.05, 0, 0, -25.5], [0, .05, 0, -25], [0, 0, 1, 0], [0, 0, 0, 1]]
            layers.save_grid(folder, {'test': dict(matrix=matrix, sha256=sha256(b'render').hexdigest())},
                             np.zeros((600, 600)))
            shots = [('key', '', 'test', '', '')]
            game = layers.inspect_data(folder, shots)
            ids = [game['cells'][q[0]][4] for q in game['views']['key']]
            self.assertEqual(ids.count('bus_stop'), 2)
            self.assertEqual(game['features']['shed']['opacity'], 1)
            self.assertEqual(game['features']['wall']['opacity'], 0)
            self.assertEqual(game['looks']['vehicle'], 'metal')
            self.assertEqual(game['looks']['shed'], 'plaster')
            self.assertEqual(game['looks']['road'], 'asphalt')
            image.write_bytes(b'different')
            with self.assertRaisesRegex(ValueError, 'different frame'):
                layers.inspect_data(folder, shots)
