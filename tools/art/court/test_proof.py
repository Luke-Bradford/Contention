"""Geometry-only checks without Blender or Unreal."""
import unittest

from test_block import Survey
import architecture
import block
import street
import utility


class Geometry(Survey):
    def solid(self, mat, points, thickness, bevel=0):
        super().solid(mat, points, thickness)

    def prism(self, mat, lower, upper, bevel=0):
        assert len(lower) == len(upper) >= 3
        assert len(set(map(tuple, lower+upper))) == len(lower+upper)
        self.record("prism",mat,lower+upper)


def parts(fn):
    m = Geometry()
    fn(m)
    return m.parts


class TestProof(unittest.TestCase):
    def test_damage_is_local(self):
        a,b = [parts(architecture.Court(state)) for state in (False,True)]
        def fixed(p):
            group, side, _, _, _, points = p
            return side != 0 or group in ("Roof","Level_1","Level_2","Footing")
        self.assertEqual(list(filter(fixed,a)),list(filter(fixed,b)))
        self.assertFalse(any(p[0]=="Opened flats" for p in a))
        self.assertTrue({"Sage","Paper","Core","Char"} <= {p[4] for p in b if p[0]=="Opened flats"})
        for group, side, _, kind, mat, points in b:
            if side==0 and group in ("Level_3","Level_4") and mat=="Pane":
                self.assertFalse(any(1.5<x<7.5 for x,y,z in points))

    def test_all_declared(self):
        names = set(block.SURFACES)|set(architecture.SURFACES)|set(utility.SURFACES)|set(street.SURFACES)
        for fn in (architecture.Court(True),architecture.Court(annex=True),street.scene,utility.wagon):
            self.assertFalse({p[4] for p in parts(fn)}-names)
            self.assertEqual(parts(fn),parts(fn))

    def test_wagon_contacts(self):
        wheels = {}
        for group,_,_,kind,mat,points in parts(utility.wagon):
            if mat=="Tyre" and kind=="prism":
                wheels.setdefault(group,[]).extend(points)
        self.assertEqual(len(wheels),4)
        for coords in wheels.values():
            self.assertAlmostEqual(min(p[2] for p in coords),0,delta=.003)
        self.assertEqual({round(sum(p[1] for p in v)/len(v),2) for v in wheels.values()},{-1.56,1.57})

    def test_site_datum_and_entrance(self):
        for group, side, offset, kind, mat, points in parts(street.scene):
            for x,y,z in points:
                # Windblown leaves can curl up by 23 mm.
                self.assertFalse(abs(x)<1.5 and -10.6<y<-6 and z>.03,group)
        self.assertEqual(block.GROUND,.72)
