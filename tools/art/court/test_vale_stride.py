"""Pure tests for cyclic motion sampling and the private asset boundary."""
from hashlib import sha256
import math
from pathlib import Path
import tempfile
import unittest

import vale_stride as gait


class StrideStudy(unittest.TestCase):
    def test_seam_and_contact_cues(self):
        count = gait.INTERVALS + 1
        for move in gait.MOVES:
            starts = set()
            for role in gait.ROLES:
                # All keys advance through the untrimmed circle, including the former end.
                rows = [gait.sample(role, move, i) for i in range(count)]
                self.assertEqual(rows[0], rows[-1])
                starts.add(rows[0])
                for i, (a, b, t) in enumerate(rows):
                    self.assertEqual((a+1) % count, b)
                    self.assertTrue(0 <= a < count and 0 <= t < 1)
                    if i:
                        old, _, part = rows[i-1]
                        self.assertAlmostEqual((a+t-old-part) % count, count/gait.INTERVALS)
                    if a+t <= gait.INTERVALS:
                        seconds = gait.cue_time(role, move, (a+t)/gait.FPS)
                        diff = abs(seconds - i/gait.FPS)
                        self.assertAlmostEqual(min(diff, gait.SECONDS-diff), 0)
            self.assertEqual(len(starts), 4)
        for value in (-1, gait.SECONDS+1, math.nan, math.inf):
            with self.assertRaises(ValueError):
                gait.cue_time('leader', 'Walk', value)
        with self.assertRaises(ValueError):
            gait.sample('leader', 'Fire', 2)
        with self.assertRaises(ValueError):
            gait.sample('leader', 'Walk', 2.5)

    def test_joints(self):
        keys = [(0, 0, 0)]*46
        arc = [(0, i if i < 45 else 0, 0) for i in range(46)]
        good = {j: arc if j in gait.FEET else keys for j in gait.JOINTS}
        gait.check_joints(good, good)
        for joint, data in [('root', arc), ('ball_r', keys), ('head', keys[1:]),
                            ('hand_r', keys[:-1]+[(0, 0, 9)]), ('foot_l', [(math.nan, 0, 0)]+arc[1:])]:
            with self.assertRaises(ValueError):
                gait.check_joints({**good, joint: data})
        with self.assertRaisesRegex(ValueError, 'after load'):
            gait.check_joints(good, {**good, 'pelvis': arc})

    def test_private_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()/'Saved/Court/Trial'
            script = root/'tools/art/court/bake.py'
            script.parent.mkdir(parents=True)
            script.touch()
            (root/'Saved').mkdir()
            content = root/'Content'
            pins = {}
            for name, _, _ in gait.clips():
                asset = content/(name+'.uasset')
                asset.parent.mkdir(exist_ok=True, parents=True)
                asset.write_bytes(name.encode())
                pins[name] = sha256(name.encode()).hexdigest()
            self.assertEqual(len(pins), 24)
            self.assertEqual(set(pins), set(gait.originals()))
            self.assertEqual(gait.stage(root, script), root)
            gait.check_files(content, pins)
            with self.assertRaises(ValueError):
                gait.stage(root.parent, script)
            with self.assertRaises(ValueError):
                gait.check_files(content, {**pins, '../Fire': 'hash'})
            with self.assertRaisesRegex(ValueError, 'Changed'):
                gait.check_files(content, {**pins, name: 'changed'})
            (root/'copy.uasset').hardlink_to(asset)
            with self.assertRaisesRegex(ValueError, 'Linked'):
                gait.check_files(content, pins)


if __name__ == '__main__':
    unittest.main()
