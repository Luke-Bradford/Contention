"""No engine or private assets needed for the impact height contract."""

import json
import math
from pathlib import Path
from struct import pack
import unittest

import eject
import strata
from strata_fixture import graded, samples
from strata_shader import debris, plume
from vale_surface import ground


def ridge(x, y):
    return 20. + .01*((29*x + 385*y + x*y) % 167)


class GroundBurst(unittest.TestCase):
    def test_diagonal(self):
        # One raised NW corner. The lower triangle remains level.
        self.assertEqual(strata.triangle(0, 0, 12, 0, .8, .6), 0.)
        self.assertEqual(strata.triangle(0, 0, 12, 0, .75, .75), 0.)
        self.assertAlmostEqual(strata.triangle(0, 0, 12, 0, .25, .75), 6.)
        self.assertAlmostEqual(strata.triangle(2, 4, 9, 8, .5, .25), 4.)

    def test_vertex_error_after_yaw(self):
        # Check barycentric height in sim space independently of the atlas address calculation.
        for yaw in (0., -1.1, math.pi/2, math.pi, 3.9):
            c, s = math.cos(yaw), math.sin(yaw)
            at = strata.profile(ridge, 306.13, 821.98, yaw, 11)
            for i in range(-8, 9):
                for j in range(-8, 9):
                    x = at.x + i*c - j*s
                    y = at.y - i*s - j*c
                    a, b = math.floor(x), math.floor(y)
                    u, v = x-a, y-b
                    expected = ridge(a, b)
                    if u >= v:
                        expected += u*(ridge(a+1, b)-ridge(a, b)) + v*(ridge(a+1, b+1)-ridge(a+1, b))
                    else:
                        expected += v*(ridge(a, b+1)-ridge(a, b)) + u*(ridge(a+1, b+1)-ridge(a, b+1))
                    self.assertLessEqual(abs(at.z+at.sample(i, j)-expected), at.span/510.+1e-9)

    def test_addressing(self):
        sites = samples(ridge)
        atlas = strata.atlas(sites)
        self.assertEqual(len(atlas), 4*256*256)
        self.assertEqual({s.slot for s in sites}, {0, 19, 26, 63})
        for site in sites:
            x, y = (site.slot % 8)*32, (site.slot // 8)*32
            for j in range(25):
                for i in range(25):
                    p = 4*((j+y)*256+i+x)
                    a = math.floor(site.x) + i-12
                    b = math.floor(site.y) + j-12
                    for value, (dx, dy) in zip(atlas[p:p+4], ((0, 0), (1, 0), (0, 1), (1, 1)), strict=True):
                        self.assertIn(value, range(1, 255))
                        z = site.z + site.low + value*site.span/255.
                        self.assertLessEqual(abs(z-ridge(a+dx, b+dy)), site.span/510. + 1e-9)
        with self.assertRaises(ValueError):
            strata.atlas((sites[0], sites[0]))

    def test_bounds_and_slots(self):
        for x, y, angle, slot in ((11.99, 30, 0, 0), (30, 11.99, 0, 0), (30, 1012, 0, 0),
                                  (1012, 30, 0, 0), (30, 30, math.nan, 0), (30, 30, 0, -1),
                                  (30, 30, 0, 64), (30, 30, 0, True)):
            with self.assertRaises(ValueError):
                strata.profile(ridge, x, y, angle, slot)
        for surface in (lambda x, y: float("inf"), lambda x, y: x*.17):
            with self.assertRaises(ValueError):
                strata.profile(surface, 20, 30, 0., 0)
        for surface in (lambda x, y: 0., lambda x, y: x*.16):
            site = strata.profile(surface, 12., 1011.99, -.4, 63)
            for cue in eject.CUES:
                centre, (w, d, h) = site.cube(cue)
                self.assertEqual((w, d), (16., 16.))
                self.assertAlmostEqual(centre-h*.5, site.low-.2)
                self.assertAlmostEqual(centre+h*.5, site.low+site.span+strata.RISE[cue]+.2)
            self.assertEqual(len(site.header()), len(strata.GROUND))
            with self.assertRaises(ValueError):
                site.sample(100., 100.)

    def test_material_inputs(self):
        self.assertEqual(strata.CHIPS, eject.PARAMS[:2]+strata.GROUND)
        self.assertEqual(strata.VOLUME, eject.PARAMS+strata.GROUND)
        for cue, code in plume().items():
            self.assertIn(cue, eject.CUES)
            for shader in (code, debris(cue)):
                for label in strata.GROUND:
                    self.assertIn(label, shader)
                self.assertIn("T.Load(", shader)

    def test_grade_blend_and_street_lift(self):
        plan = (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
        world = json.loads(plan)
        street = ground(world)
        # Only allocate enough rows to cover the two sample vertices.
        data = pack("<ff", 21., .25) * (2049*601)
        survey = graded(plan, data)
        for x, y in ((515, 300), (529, 297)):
            self.assertAlmostEqual(survey(x, y), 21.*.25+(street(x, y)-.1)*.75)
