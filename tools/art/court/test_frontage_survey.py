"""Gate and step fitting checks in metres, independent of the Blender runtime."""
import unittest
import numpy as np
from frontage_survey import west,plan,step


class FrontApproach(unittest.TestCase):
    def setUp(self):
        self.wall=dict(origin=[0.,2.],normal=[-1.,0.],axis=[0.,-1.],
                       windows=[dict(kind="door",x=2.,sill=.17)])
        self.doc=dict(address="site/village_house_4",centroid=[10.,1.],walls=[self.wall])
        self.paths={"path_house_4":{"line":[[0,1],[8,1]]}}
        self.fence={"fence_gate_front_s":{"line":[[6,-2],[6,-3]]},
                    "fence_gate_front_n":{"line":[[6,5],[6,4]]}}
        self.points=np.array([[9.,y,z] for y in (.35,1.65) for z in (.17,.27)])

    def survey(self):
        return plan(self.doc,"gate",self.paths,self.fence,self.points)

    def test_reversed_fence_segments(self):
        rec=self.survey()
        self.assertEqual(rec["gate"],[6.,1.])
        self.assertEqual(rec["clearance_to_fence_lines"],[3.,3.])
        self.assertAlmostEqual(rec["track_end_to_stair"],1.)
        self.assertAlmostEqual(rec["step_width"],1.3)

    def test_rotated_approach(self):
        self.wall.update(normal=[-.8,.6],axis=[-.6,-.8])
        door=west(self.doc)
        p,n,a=door
        corners=np.array([[*(p+1.1*n+x*a),z] for x in (-.7,.7) for z in (.16,.29)])
        toe,width,depth=step(corners,door)
        np.testing.assert_allclose(toe,p+1.1*n)
        self.assertAlmostEqual(width,1.4)
        self.assertAlmostEqual(depth,1.1)

    def test_clash_or_missing_stair(self):
        self.fence["fence_gate_front_n"]["line"][0][1]=1.2
        with self.assertRaises(ValueError):
            self.survey()
        with self.assertRaises(ValueError):
            step(self.points[:1],west(self.doc))
