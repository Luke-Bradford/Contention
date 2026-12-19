"""No editor, assets or graphics device required."""
import math
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from eject import AGES, CUES, DIMS, SECONDS, data
from eject_bake import CHUNKS, SHAPE, layout, light, paths, read_atlas
from eject_mesh import mesh
from grit_field import pack
from grit_ground import EDGE, deposit
from grit_layout import SPAN, TILE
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
            # A damp clod can be up to 1.9 times as wide in flight.
            # Even a full roll must fit inside the mesh bounds extension.
            extent = radius.max()*(1.9 if cue == 'verge' else 1.)
            self.assertLess(extent, .2)
            self.assertLess(9.81/8*(1.04*rows[:, 4].max())**2+extent, 6.5)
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

    def test_settled_earth_can_skip_empty_corners(self):
        # The sampled fallout and an extra block plus one texel for filtering
        # must both be empty before the fragment shader stops at 6.8 m.
        fallout = deposit('verge', spray('verge'))
        y, x = np.nonzero(fallout.max(axis=-1))
        occupied = np.hypot(y+.5-EDGE/2, x+.5-EDGE/2).max()
        self.assertLess((occupied+5*math.sqrt(2))*SPAN/EDGE, 6.8)
        # Outside 4.4 m, neither lip nor spatter can need the second fetch.
        self.assertGreater(4.4-.70*(1.-.45)-.29*.5, 3.75)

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

    def test_block_coverage(self):
        dims = DIMS['road']
        visits = np.zeros((4, 4, 3), dtype=int)
        for i, region in enumerate(layout(AGES, dims)):
            cell = (i % 4, i//4 % 4, i//16)
            for s, j, n in zip(region, cell, SHAPE):
                self.assertEqual(s, slice(j*n, (j+1)*n))
            visits[cell] += 1
        self.assertTrue((visits == 1).all())
        for ages, size in ((AGES[:-1], dims), (AGES[:-1]+(64,), dims), (AGES, (512, 256, 96))):
            with self.assertRaises(ValueError):
                layout(ages, size)

    def test_bad_atlas(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'field.png'
            for mode, size in (('RGBA', (8*TILE, 7*TILE)), ('RGB', (8*TILE, 8*TILE))):
                with Image.new(mode, size) as image:
                    image.save(path)
                with self.assertRaises(ValueError):
                    read_atlas(path)
                path.unlink()

    def test_effect_inputs(self):
        for flag in (0, 1, False, True):
            self.assertEqual(data(.2, .3, busy=flag)[-1], float(flag))
        self.assertEqual(data(0., .5)[:2], (0., .5))
        for bad in (dict(seed=1.), dict(seed=-.1), dict(sun=(.7, .9)), dict(drift=(0., 2.1)),
                    dict(busy=.5), dict(bed=1.1), dict(amount=-.1), dict(light=-1.), dict(age=math.inf)):
            with self.assertRaises(ValueError):
                data(**(dict(age=.5, seed=.3) | bad))
