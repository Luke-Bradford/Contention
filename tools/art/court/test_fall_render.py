"""Regressions for recessed wall layers and fittings on the surviving floor."""
import unittest
from collections import Counter
from random import Random
from home_mesh import Mesh
from fall_render import fracture,fields,loss_at,relief
from fall_rooms import partition,radiator


class Panel(Mesh):
    def __init__(self,stage):
        super().__init__(None)
        self.stage=stage
        self.exposed=Counter()
        self.begin(3,"render")

    def p(self,x,y,d):
        return (x,y,d)

    def begin(self,i,k):
        self.section(k,None)

    def stream(self,key):
        return Random("sample house/"+key)


class RenderTests(unittest.TestCase):
    def test_closed_panel(self):
        for a,b,lo,hi in ((.261,2.622,3.55,5.895),(1.761,1.855,0.,6.)):
            with self.subTest(a=a):
                m=Panel(1)
                self.assertTrue(fracture(m,3,a,b,lo,hi,hi,.38,(.4,.4,.4)))
                self.assertEqual(set(m.exposed),{"Mineral","Lime","Brick"})
                self.assertAlmostEqual(sum(m.exposed.values()),(b-a)*(hi-lo),places=6)
                directed=Counter()
                for face,k,*_ in m.faces:
                    loop=list(face)
                    for p,q in zip(loop,loop[1:]+loop[:1]):
                        directed[p,q]+=1
                    xyz=[m.points[j] for j in loop]
                    zs={v[2] for v in xyz}
                    self.assertLessEqual(max(zs),0.)
                    self.assertGreaterEqual(min(zs),-.38)
                    if m.slots[k]=="Brick":
                        self.assertEqual(zs,{-.032})
                    if -.38 not in zs:
                        winding=sum(x[0]*y[1]-y[0]*x[1] for x,y in zip(xyz,xyz[1:]+xyz[:1]))
                        self.assertGreater(winding,0.)
                self.assertTrue(all(n==1 and directed[b,a]==1 for (a,b),n in directed.items()))

    def test_untouched_wall_keeps_original_mesh(self):
        for stage,wall in ((0,3),(1,0),(2,6)):
            m=Panel(stage)
            self.assertFalse(fracture(m,wall,0,2,0,5,5,.38,(.3,.3,.3)))
            self.assertEqual(m.faces,[])

    def test_chip_field_only_removes_render(self):
        for wall in range(7):
            zones=[fields(stage,wall) for stage in range(1,5)]
            for j in range(991):
                x,y=(.638*j)%8,(.763*j)%6
                surface=[relief(loss_at(f,wall,x,y)) if f else 0 for f in zones]
                self.assertEqual(surface,sorted(surface,reverse=True))

    def test_radiators_follow_floor(self):
        installed=[]
        for stage in range(5):
            m=Panel(stage)
            radiator(m)
            if stage==4:
                self.assertFalse(m.faces)
            else:
                self.assertTrue(m.points)
                self.assertLess(min(z for x,y,z in m.points),3.014)
                self.assertGreater(max(x for x,y,z in m.points),8.73-.0945)
                installed.append(m.points)
        self.assertTrue(all(ps==installed[0] for ps in installed))

    def test_doorway_keeps_clear_reveal(self):
        for stage in (1,2,3):
            m=Panel(stage)
            partition(m,.3135,3.9805,8.73,5.86,True)
            # Check the inside face of the room wall below the lintel.
            for face,k,*_ in m.faces:
                if m.slots[k]!="Mineral":
                    continue
                points=[m.points[j] for j in face]
                low,high=[f(z for x,y,z in points) for f in (min,max)]
                if low<5.1 and high>3.1:
                    self.assertFalse(any(1.258<y<2.165 for x,y,z in points))
