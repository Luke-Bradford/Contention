"""UE-free checks of the strike readback format and material input names."""
import struct
import unittest

from steel_shader import CODE, SLOTS
from steel_table import pack
from steel_trace import bore_rows, rows


class SteelTrace(unittest.TestCase):
    @staticmethod
    def sample(i):
        meta = [i//8, i//2%4, i%2, 1, 0]
        meta += [0,200,100, 0,0,100, 0,100,100, 0,1,0, 0,0,0]
        pose = [0,100,100, 1,1,1, 1,0,0, 0,1,0, 0,0,1, 4,2,1,0]
        return meta+[1]+pose+[0,0,0]

    def test_readback(self):
        raw = [self.sample(i) for i in range(32)]

        def read():
            return rows('\n'.join(' '.join(map(str,r)) for r in raw))

        self.assertEqual(len(read()),32)
        for index, value in ((0,5), (4,1), (6,float('inf')), (15,0), (20,12), (21,5),
                             (25,-1), (27,-1), (37,34), (39,1.1), (42,1)):
            raw[0][index] = value
            with self.assertRaises(ValueError):
                read()
            raw[0] = self.sample(0)
        raw.pop()
        with self.assertRaises(ValueError):
            read()

    def test_tank_section(self):
        points = [(0,1,2),(1,2,3),(4,5,6)]
        raw = pack(points,[0,2,1])
        self.assertEqual(struct.unpack('<II9f3I',raw),(3,3,0,1,2,1,2,3,4,5,6,0,2,1))
        for ids in ([0,1], [0,1,3], [0,1,-1]):
            with self.assertRaises(ValueError):
                pack(points,ids)
        for v in ((0,0), (float('nan'),0,0), (2100,0,0)):
            with self.assertRaises(ValueError):
                pack([v]+points[1:],[0,1,2])

    def test_barrel_stations(self):
        text = '\n'.join(f'{i} {angle} {h} 482 12 207' for i in range(4)
                         for angle in (-5,0,12) for h in (40,150))
        self.assertEqual(bore_rows(text)[-1], (3,12.,150,[482.,12.,207.]))
        for bad in (text.replace('482','nan'), text.replace('150','140'), text.split('\n',1)[0]):
            with self.assertRaises(ValueError):
                bore_rows(bad)

    def test_emission(self):
        self.assertEqual(len(set(SLOTS)),4)
        for slot in SLOTS:
            self.assertIn(slot,CODE)
