"""Public synthetic checks, no Unreal or recording cache required."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

import numpy as np

from clatter_audio import BASE, GRIT, HITS, METAL, RATE, cut, mix
from clatter_bake import DIMS, density, encode
from clatter_shader import CODE, SLOTS
from clatter_trace import rows


class Clatter(unittest.TestCase):
    def test_motion_and_edges(self):
        noise = np.random.default_rng(907).standard_normal((32,)*3, dtype='f')
        mass = []
        centre = []
        for i in (0, 1, 6, 15, 28, 40, 52, 63):
            a = (encode(density(i, noise))[...,3]/255.)**2
            self.assertEqual(a.shape, DIMS)
            for axis in range(3):
                self.assertFalse(a.take((0,-1), axis=axis).any())
            mass.append(a.sum())
            centre.append([(a*v).sum()/max(1.,mass[-1]) for v in np.ogrid[:48,:32,:16]])
        self.assertEqual(mass[0]+mass[-1], 0.)
        self.assertGreater(mass[1], 1.)
        self.assertEqual(np.argmax(mass), 4)
        self.assertLess(mass[6], mass[4]*.15)
        self.assertLess(np.linalg.norm(np.array(centre[1])-[15.5,15.5,.5]), 2.)
        self.assertGreater(centre[4][0]-centre[1][0], 4.)
        self.assertGreater(centre[4][2]-centre[1][2], 1.5)
        self.assertEqual(len(set(SLOTS)), 14)
        for key in SLOTS:
            self.assertIn(key,CODE)

    def test_trace(self):
        pose = [0,0,0,1,0,0,0,1,0,0,0,1]
        lines = []
        for i in range(64):
            item = [i//8,i//4%2,(0,8,18,34)[i%4]]+pose*3+[3,2,1]+[0]*11+[3,2,1]
            lines.append(' '.join(map(str,item)))
        self.assertEqual(len(rows('\n'.join(lines))), 64)
        with self.assertRaises(ValueError):
            rows('\n'.join(lines[:-1]))
        for k, bad in ((0,9), (5,float('nan')), (6,-1), (19,4), (39,0), (43,2), (55,.5)):
            values = lines[0].split()
            values[k] = str(bad)
            with self.assertRaises(ValueError):
                rows('\n'.join([' '.join(values)]+lines[1:]))

    def test_edits(self):
        rng = np.random.default_rng(916)
        inputs = {key: rng.standard_normal(RATE*seconds) for key, seconds in
                  ((METAL,17), (GRIT,4), ('719405',4), ('319222',2), ('319229',1))}
        digests = set()
        for bed in BASE:
            for second in (False,True):
                for take in range(3):
                    v = mix(inputs,bed,second,take)
                    self.assertEqual(v.dtype, np.dtype('<i2'))
                    self.assertEqual((v[0],v[-1]), (0,0))
                    self.assertLessEqual(abs(v).max(),23000)
                    self.assertGreater(abs(v[:480]).max(),100)
                    self.assertEqual(len(v)<RATE*.3,second)
                    digests.add(sha256(v.tobytes()).hexdigest())
        self.assertEqual(len(digests),12)
        with self.assertRaises(ValueError):
            cut(np.zeros(RATE), .1, .9, .25, 1)
        with self.assertRaises(ValueError):
            cut(inputs[METAL][:RATE], .97, .75, .4, 1)

    def test_source_register(self):
        records = json.loads(Path(__file__).with_name('clatter_sources.json').read_bytes())
        register = json.loads((Path(__file__).resolve().parents[3]/'data/audio_sources.json').read_bytes())
        self.assertEqual(set(records), {METAL, GRIT} | {key for bed in HITS for key, _ in BASE[bed]})
        for key, record in records.items():
            self.assertEqual(record['licence'], 'CC0-1.0')
            self.assertRegex(record['mp3_sha256'], r'^[0-9a-f]{64}$')
            self.assertTrue(record['url'].endswith('/'+key+'/'))
            self.assertTrue(any(all(row.get(f)==record[f] for f in ('licence','source','author','title','url'))
                                for row in register['files']))
