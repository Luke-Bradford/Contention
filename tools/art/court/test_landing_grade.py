"""Packing, surface alignment and release checks for both classes of debris."""
import json
from pathlib import Path
import unittest

import numpy as np

from landing_grade import encode, stress
from landing_pattern import landing
from landing_shader import REST, SLOTS
from rim_grade import falloff
from rim_shader import SLOTS as RIM_SLOTS


class LandingGrade(unittest.TestCase):
    def test_elevations_and_rim_texels(self):
        a = np.arange(-34,35)*.25
        x,y = a[None,:],a[:,None]
        for big in (False,True):
            z = 333.+4.*x-3.*y-(100. if big else 30.)*falloff(x)*falloff(y)
            centre,span,rz,extent,tile,raw = encode(z,big)
            self.assertEqual(raw.shape,(80,80))
            self.assertEqual(raw[-1,-1],255)
            self.assertFalse(raw[:69,69:].any())
            self.assertFalse(raw[69:].ravel()[841:-1].any())
            np.testing.assert_array_equal(raw[69:].ravel()[:841],tile.ravel())
            decoded = centre+(raw[:69,:69]/255.-.5)*span
            self.assertLessEqual(np.abs(z-decoded).max(),span/510.+1.e-10)
            decoded = rz+(tile/255.-.5)*extent
            pitch = 1 if big else 2
            half = 14//pitch
            truth = z[34-half:35+half,34-half:35+half]
            self.assertLessEqual(np.abs(truth-decoded[::pitch,::pitch]).max(),extent/510.+1.e-10)
            updated = encode(z-100.*falloff(x-2.)*falloff(y),big)[-1]
            self.assertLess(updated[34,42],raw[34,42])
            self.assertFalse(np.array_equal(updated[69:],raw[69:]))
            self.assertFalse(encode(z,big,False)[-1][69:].ravel()[:-1].any())

    def test_persistent_scatter(self):
        np.testing.assert_allclose(landing(.25,.5,.5),(-398.66473,59.38921),atol=.0001)
        self.assertEqual(landing(.25,.5,1.-2.**-35),landing(.25,.5,1.-2.**-24))
        self.assertNotEqual(landing(.25,.5,1.-2.**-35),landing(.25,.5,1.-2.**-16-2.**-24))
        for bad in (np.inf,np.nan,-1.,1.):
            with self.assertRaises(ValueError):
                landing(.25,.5,bad)
        for xy in ((.5,.5),(.1,.1),(1.5,.6)):
            with self.assertRaises(ValueError):
                landing(*xy,.25)
        for u,v in ((.25,.5),(.75,.5),(.3,.25),(.001,.5)):
            r = np.hypot(u-.5,v-.5)*1600.
            varied = [landing(u,v,i/256.) for i in range(256)]
            self.assertEqual(len(set(varied)),256)
            lengths = np.hypot(*zip(*varied))
            self.assertTrue((lengths<=min(800.,1.17*r)+1.e-6).all())
            self.assertTrue((lengths>=.83*r-1.e-6).all())
            self.assertEqual(landing(u,v,.25),varied[64])

    def test_thirty_simultaneous_hits(self):
        patches = np.zeros((5120,2560),'u1')
        rims = np.zeros((1024,2048),'u1')
        case = stress(patches,rims)
        self.assertEqual(len(case['hits']),30)
        heights = np.array(case['terrain']).reshape(241,241)
        seen = set()
        for i,hit in enumerate(case['hits']):
            data = hit['data']
            slot = data[7]
            self.assertNotIn(slot,seen)
            seen.add(slot)
            self.assertEqual(len(data),len(SLOTS))
            self.assertEqual(data[13]>=2,i%2==0)
            self.assertEqual(heights[int(hit['y']*4+120),int(hit['x']*4+120)],-100. if data[8]==400 else -30.)
            y,x = divmod(slot,32)
            tile = patches[y*80:y*80+80,x*80:x*80+80]
            self.assertEqual(tile[-1,-1],255)
            y,x = divmod(slot,64)
            np.testing.assert_array_equal(tile[69:].ravel()[:841],rims[y*32:y*32+29,x*32:x*32+29].ravel())

    def test_limits(self):
        a = np.zeros((69,69))
        self.assertEqual(encode(a,True)[1],0.)
        for value in (np.nan,np.inf,-np.inf,400.1,-400.1):
            a[-1,-1] = value
            with self.assertRaises(ValueError):
                encode(a,False)
        a[-1,-1] = 400.
        self.assertEqual(encode(a,True)[1],400.)
        with self.assertRaises(ValueError):
            encode(a[:68],True)

    def test_binding_and_release(self):
        self.assertEqual(SLOTS[:7],('AgeS','Seed','YawX','YawY','SpanCm','LaunchZ','RimZ'))
        self.assertEqual(SLOTS[7:],RIM_SLOTS)
        self.assertEqual(len(SLOTS),17)
        self.assertGreater(REST,.105+2.75+.58)
        record = json.loads(Path(__file__).with_name('landing_release.json').read_bytes())
        self.assertEqual(record['path'],'Saved/Court/Landing904')
        self.assertEqual(set(record['sha256']),{'Install/Content/Bench/Court/Landing/'+a+'_'+b+'.uasset'
                                                  for a in ('M_Chip','SM') for b in ('road','verge')})
        for value in record['sha256'].values():
            self.assertRegex(value,r'^[a-f0-9]{64}\Z')
