"""Numerical checks for the parish study and the day / night camera pairing."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from mill_earth import terrain
from mill_layers import SURVEY, read, check_night
from mill_parish import wall_line, runs, meadow, resurface
from mill_review import SHOTS


class ParishTests(unittest.TestCase):
    def test_wall_tracks_bays_and_keeps_gate(self):
        line = wall_line(read(SURVEY/'map.json'))
        np.testing.assert_array_equal(line[[0,-1]], [[503,530],[503,536]])
        bays = list(runs(line))
        self.assertEqual(len(bays), 5)
        for points, p, q in zip(bays, line, line[1:]):
            np.testing.assert_allclose(points[0], p)
            np.testing.assert_allclose(points[-1], q)
            dx,dy = q-p
            dist = abs((points[:,0]-p[0])*dy-(points[:,1]-p[1])*dx)/np.linalg.norm(q-p)
            self.assertGreater(dist.max(), .02)
            self.assertLessEqual(dist.max(), .125)
        with self.assertRaisesRegex(ValueError,'boundary'):
            wall_line({'features':[dict(id='wall_churchyard',type='wall',line=[[0,1],[2,3]])]})

    def test_lawn_ditch_beds_and_road(self):
        x = np.array([493.,493.,490.5,513.,493.,493.], 'f')
        y = np.array([547.,504.,490.1,501.,501.,497.], 'f')
        _, _, m = terrain(x,y,True)
        _, surface, height, beds = meadow(x,y,m)
        lawn, ditch, garden, road, track, hedge = range(6)
        self.assertLess(height[lawn], .17)
        self.assertGreater(height[ditch], .42)
        self.assertGreater(height[hedge], .4)
        self.assertGreater(surface[ditch,2], surface[lawn,2]+.25)
        self.assertGreater(surface[garden,0], .8)
        self.assertGreater(beds[garden], .9)
        self.assertEqual(beds[track], 0.)
        self.assertEqual(surface[road,3], 0.)
        self.assertEqual(surface[track,3], 0.)

    def test_grass_height_blends_at_lawn_edge(self):
        # Exactly representable float32 spacing, 32 ULPs either side of 508.
        x = np.full(3, 490., dtype='f')
        y = np.array([508.-1/1024, 508., 508.+1/1024], dtype='f')
        self.assertLess(y[0], 508.)
        self.assertGreater(y[2], 508.)
        _, _, m = terrain(x,y,True)
        _, surface, height, _ = meadow(x,y,m)
        self.assertLess(np.ptp(height), .001)
        self.assertLess(np.ptp(surface[:,3]), .001)

    def test_masks_stay_in_range_at_band_join(self):
        n = 151
        axis = 435+(np.arange(n,dtype='f')+.5)*150/n
        x,y = np.meshgrid(axis,axis)
        _, _, masks = terrain(x,y,True)
        rgb, material, tall, planting = meadow(x,y,masks)
        colours = np.zeros_like(masks)
        heights, beds = resurface(colours,masks)
        for check, expected in [(heights,tall),(beds,planting),(colours[...,:3],rgb),(masks,material)]:
            self.assertTrue(((check>=0)&(check<=1)).all())
            np.testing.assert_allclose(check, expected, atol=1.e-6)

    def test_night_pair_is_matched_to_camera(self):
        with TemporaryDirectory() as d:
            base = Path(d)
            views = {}
            for key, _, stem, _, _ in SHOTS:
                if key=='mill_house':
                    continue
                for suffix in ('','-dark','-lit'):
                    name = stem+suffix
                    value = name.encode('utf8')
                    (base/(name+'.png')).write_bytes(value)
                    views[name] = dict(matrix=np.eye(4).tolist(),sha256=sha256(value).hexdigest())
            metadata = base/'camera_grid.json'
            metadata.write_text(json.dumps(dict(views=views)),encoding='utf8')
            check_night(base,SHOTS)
            views[SHOTS[0][2]+'-lit']['matrix'][0][0] = .5
            metadata.write_text(json.dumps(dict(views=views)),encoding='utf8')
            with self.assertRaisesRegex(ValueError,'camera'):
                check_night(base,SHOTS)
            views[SHOTS[0][2]+'-lit']['matrix'] = np.eye(4).tolist()
            metadata.write_text(json.dumps(dict(views=views)),encoding='utf8')
            (base/(SHOTS[0][2]+'-dark.png')).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'dark'):
                check_night(base,SHOTS)
