"""Offline guards for disconnected panels, skin limits and the two faction studies."""
import unittest
import numpy as np
from sleeve_skin import smooth,tailored
from sleeve_check import STAGE,FIELD,EARLY,POSES,markings
from sleeve_project import TEAMS,HERE,read


class SleeveTests(unittest.TestCase):
    def test_smooth_fade(self):
        np.testing.assert_allclose(smooth(np.array([-1,0,.5,1,2])),[0,0,.5,1,1])

    def test_blend_stays_on_connected_sleeve(self):
        names=["upperarm_l","lowerarm_l","upperarm_r","lowerarm_r","spine_03","head"]
        x=np.linspace(.108,.255,34)
        panel=np.c_[x,0*x,0*x+1.3]
        verts=np.r_[panel,panel]
        count=len(x)
        e=np.c_[np.arange(count-1),np.arange(1,count)]
        edges=np.r_[e,e+count]
        weights=np.zeros((len(verts),len(names)))
        weights[:17,4]=1
        weights[17:count,0]=1
        weights[count:,5]=1
        out=tailored(verts,edges,weights,names,1.40)
        np.testing.assert_allclose(out[count:],weights[count:])
        np.testing.assert_allclose(out.sum(1),1)
        self.assertLess(abs(np.diff(out[:count,0])).max(),.45)
        self.assertTrue(((out>0).sum(1)<=4).all())
        self.assertFalse(out[:count,5].any())

    def test_shot_sets(self):
        self.assertEqual(len(STAGE),10)
        self.assertTrue(set(STAGE.values())<=set(POSES))
        self.assertTrue(set(FIELD.values())<=set(EARLY))
        for team in TEAMS:
            for h in ("40","90"):
                key=team+h
                self.assertEqual(EARLY[key],EARLY[key+"Tint"])
                self.assertIn(key,FIELD.values())
                self.assertIn(key+"Tint",FIELD.values())
        self.assertEqual(set(TEAMS),set(read(HERE/"sleeve_roles.json")))

    def test_tape_lost_under_new_print(self):
        image=np.zeros((820,1520,3),np.int16)
        image[340:380,495:545,2]=190
        self.assertEqual(markings(image),[2000,0,0])
        image[345:369,1260:1285,0]=160
        image[600:625,1260:1285,0]=160
        self.assertEqual(markings(image),[2000,600,625])


if __name__=="__main__":
    unittest.main()
