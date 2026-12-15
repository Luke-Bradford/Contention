"""Numerical checks of the CPU volume renderer without starting the solver."""
from io import BytesIO
from unittest.mock import Mock
import unittest
import numpy as np
from PIL import Image
from combat_atlas import CUES, CAMERA, project, loop_sample, png, spray, soil_fan, X


class SpriteTests(unittest.TestCase):
    def test_requested_set(self):
        self.assertEqual({n:d[0] for n,d in CUES.items()}, {
            'fireball':.5,'dirt_column':1.5,'smoke_heavy':8,'smoke_light':6,'dust_burst':2,'fire_loop':2})
        self.assertEqual(set(CAMERA),set(CUES))

    def test_uniform_slab(self):
        light = project(np.ones((5,7,9),'f'),None,.24)
        self.assertEqual(light.shape,(9,5,7))
        np.testing.assert_allclose(light[:,:,0],1-np.exp(-.24*7),rtol=1e-5)
        np.testing.assert_allclose(light[:,:,1],light[:,::-1,2],rtol=1e-5)
        np.testing.assert_allclose(light[:,:,3],light[::-1,:,4],rtol=1e-5)
        self.assertGreater(light[4,2,6],light[4,2,5])
        self.assertGreater(light[8,2,3],light[0,2,3])
        self.assertGreater(light[4,4,1],light[4,0,1])

    def test_clear_and_emissive(self):
        a = np.zeros((7,8,6),'f')
        self.assertFalse(project(a,a,.8).any())
        a[4,3,2] = 1
        self.assertGreater(project(a,a,.8)[2,4,-1],.5)

    def test_loop_has_no_repeated_end_or_wrap_jump(self):
        for i in range(64):
            self.assertAlmostEqual(sum(w for k,w in loop_sample(i)),1)
            for k,w in loop_sample(i):
                self.assertTrue(1<=k<=112 and 0<=w<=1)
        end,weight = loop_sample(63)[1]
        self.assertGreater(weight,.99)
        self.assertEqual(loop_sample(0),[(end+1,1)])

    def test_spray_is_transient(self):
        a = np.zeros_like(X)
        spray(.5,np.zeros((*X.shape,3)),a)
        self.assertGreater(a.sum(),50)
        self.assertGreater(soil_fan(.5,a,a,a).sum(),50)
        self.assertFalse(soil_fan(1,a,a,a).any())

    def test_packing_preserves_alpha_and_linear_bytes(self):
        rgba = np.arange(1024,dtype='i').reshape(16,16,4).astype('uint8')
        p = Mock()
        png(p,rgba)
        with Image.open(BytesIO(p.write_bytes.call_args.args[0])) as im:
            np.testing.assert_array_equal(np.array(im),rgba)
