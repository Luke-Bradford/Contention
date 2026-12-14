"""Local course simplification must keep the map, profiles, breaks and texture precision."""
import unittest
import numpy as np
import tilebed_courses as kit
from tilebed_motion import project_grid,delta,bounds,samples
from pantile_kit import pieces
from pantile_uv import collapsed


class TestTilebed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items={(p.side,p.row,p.i):p for p in pieces()}

    def test_address_partition(self):
        for lod in range(3):
            for state in ("Laid","Slip","Tear","Both"):
                found=set()
                for side,a,b,top,end in kit.bands(self.items,lod,state):
                    for i in range(a,b):
                        for row in range(top,end):
                            key=(side,row,i)
                            self.assertNotIn(key,found)
                            self.assertEqual(self.items[key].condition(state),"set")
                            found.add(key)
                full={k for k,p in self.items.items() if kit.detailed(p,lod,state)}
                self.assertFalse(found&full)
                self.assertEqual(found|full,set(self.items))
                marked={k for k in full if self.items[k].condition(state)!="set"}
                intact={k for k,p in self.items.items() if kit.detailed(p,lod,"Laid")}
                self.assertEqual(full-marked,intact)
                if state=="Laid":
                    # No ring around the future sites.
                    self.assertFalse(any(self.items[k].distance<2 for k in full))

    def test_same_tone_per_cell(self):
        for side in (-1,1):
            x=(np.arange(kit.COLS)[None,:]+.5)*kit.WIDTH-kit.HALF
            s=(np.arange(kit.ROWS)[:,None]+.5)*kit.GAUGE
            rgb=kit.pigment(side,x,s)
            for row in (0,11,27):
                for i in (0,5,37,85,109):
                    base=self.items[side,row,i].colour
                    ratio=rgb[row,i]/base
                    np.testing.assert_allclose(ratio,ratio[0],atol=1.e-6)
                    self.assertTrue(.70<ratio[0]<.88)
        normals=kit.profile()
        np.testing.assert_allclose(np.linalg.norm(normals,axis=2),1)
        self.assertTrue(np.all(normals[:,:,2]>.8))

    def test_geometry_and_half_precision(self):
        for lod in range(3):
            triangles=[]
            for state in ("Laid","Slip","Tear","Both"):
                arrays,fixed=kit.roof(self.items,lod,state)
                faces=arrays["indices"].reshape(-1,3)
                triangles.append(len(faces))
                for name in ("TEXCOORD_0","TEXCOORD_1"):
                    coords=arrays[name][faces]
                    for probe in (coords,coords.astype(np.float16).astype(np.float32)):
                        self.assertEqual(collapsed(probe),0)
                if lod==0:
                    self.assertGreater(fixed,0)
            self.assertEqual(triangles[0]+triangles[3],triangles[1]+triangles[2])
            self.assertLess(max(triangles),(19000,7400,1280)[lod])

    def test_batten_breaks_inside_each_board(self):
        for row in range(kit.ROWS):
            a,b=kit.ends(-.77,row)
            self.assertTrue(-.77-kit.WIDTH*2.5+.09<a<b<-.77+kit.WIDTH*2.5-.09)
            self.assertGreater(b-a,.26)

    def test_projection_samples_at_pixel_centres(self):
        cam=dict(fov_h_deg=50,fov_axis="horizontal",yaw_deg=36,pitch_deg=-52.78174,
                 output_size=[1920,1080],roll_deg=0,eye_world_cm=[12882.74,-43996.73,15010])
        grid=project_grid(cam)
        np.testing.assert_allclose(grid[[0,0,-1,-1],[0,-1,-1,0]]+.5,bounds(cam))
        self.assertGreater(len(samples(cam)[0]),15000)
        np.testing.assert_equal(delta(np.full((2,5,3),2,np.uint8),np.full((2,5,3),100,np.uint8))["over22"],10)


if __name__=="__main__":
    unittest.main()
