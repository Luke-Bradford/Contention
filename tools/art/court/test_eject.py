"""No editor, assets or graphics device required."""
import math
import unittest
from collections import Counter

import numpy as np

from eject import AGES, CUES, DIMS, SECONDS, data
from eject_bake import CHUNKS, SHAPE, light, paths
from eject_mesh import mesh
from grit_field import pack
from grit_spray import spray


class SurfaceBursts(unittest.TestCase):
    def test_contact_and_closed_fragments(self):
        for cue in CUES:
            source = spray(cue)
            rows = paths(source)
            pts, faces, pins, times = mesh(rows, cue == 'verge')
            self.assertEqual(len(faces), 18*CHUNKS)
            edges = Counter((a, b) for tri in faces for a, b in zip(tri, tri[1:]+tri[:1]))
            self.assertTrue(all(n == 1 and edges[b, a] == 1 for (a, b), n in edges.items()))
            xyz = np.array(pts).reshape(CHUNKS, 11, 3)
            self.assertTrue((xyz[:, :5, 2] == 0).all())
            self.assertTrue((xyz[:, 5:, 2] > 0).all())
            np.testing.assert_allclose(np.array(pins)*16-8, rows[:, :2].repeat(11, axis=0))
            np.testing.assert_allclose(np.array(times)[:, 0], rows[:, 3].repeat(11))
            np.testing.assert_allclose((1-np.array(times)[:, 1])*2.5, rows[:, 4].repeat(11))
            # Encoded pivot, spin extremes and extra hop stay within the enlarged UE bounds.
            radius = np.linalg.norm(xyz-np.column_stack((rows[:, :2], np.zeros(CHUNKS)))[:, None], axis=2)
            self.assertLess(radius.max(), .2)
            self.assertLess(9.81/8*(1.04*rows[:, 4].max())**2+radius.max(), 6.5)
            self.assertLess((rows[:, 3]+rows[:, 4]*1.04+.175).max(), SECONDS)

    def test_source_heights_and_deposits(self):
        peaks = {}
        for cue in CUES:
            rows = spray(cue)
            motion = paths(rows)
            ids = np.argsort(-rows[0, :, 0], kind='stable')[:CHUNKS]
            z = rows[1:, ids, 2]
            t = np.arange(1, len(rows))[:, None]/24.-motion[:, 3]
            ballistic = np.maximum(0., 9.81/2*t*(motion[:, 4]-t))
            np.testing.assert_allclose(z, ballistic, atol=.0001)
            last = np.max(np.where(z > 0, np.arange(1, len(rows))[:, None], 0), axis=0)
            np.testing.assert_allclose(motion[:, :2], rows[last, ids, :2])
            peaks[cue] = z.max()
        self.assertGreater(peaks['verge'], 1.6*peaks['road'])

    def test_data_axes_and_illumination(self):
        field = np.zeros(SHAPE[::-1], dtype='f')
        field[2, 12, 6] = 4.
        full = light(pack(field))
        self.assertEqual(full[6, -13, 2, 3], 255)
        self.assertEqual(full[..., 3].sum(), 255)
        self.assertLess(full[6, -13, 1, 0], full[6, -13, 3, 0])
        self.assertGreater(full[7, -13, 2, 1], full[5, -13, 2, 1])

    def test_clock_and_texture_extent(self):
        for frame in range(64):
            # The first 32 ages are exact. From then on, even frames blend two neighbours.
            at = min(frame, 31)+.5*max(frame-31, 0)
            self.assertEqual((AGES[math.floor(at)]+AGES[math.ceil(at)])*.5, frame)
        for cue in CUES:
            self.assertEqual(math.prod(DIMS[cue]), len(AGES)*math.prod(SHAPE))

    def test_effect_inputs(self):
        self.assertEqual(data(0., .5)[:2], (0., .5))
        for bad in (dict(seed=1.), dict(seed=-.1), dict(sun=(.7, .9)), dict(drift=(0., 2.1)),
                    dict(busy=.5), dict(bed=1.1), dict(amount=-.1), dict(light=-1.), dict(age=math.inf)):
            with self.assertRaises(ValueError):
                data(**(dict(age=.5, seed=.3) | bad))
