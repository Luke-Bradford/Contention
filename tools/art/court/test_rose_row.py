"""Stable plot choices and attachment labels in the three-house comparison."""
import unittest
from test_rose import survey
from rose_roof import assemble
from rose_row import LOTS,plot,indexed


class TestStreet(unittest.TestCase):
    def test_plot_numbers_survive_reorder_and_an_infill(self):
        before={no:plot(no) for no in LOTS}
        after={no:plot(no) for no in (21,*reversed(LOTS),13)}
        for no,recipe in before.items():
            self.assertEqual(after[no],recipe)
            self.assertNotEqual(plot(no,"study/another_lane"),recipe)
        for key in ("paint","tile","wood","room_offset","age","shutters","canopy","planters"):
            self.assertEqual(len({getattr(p,key) for p in before.values()}),3,key)

    def test_spacing_and_sites(self):
        for no in range(101):
            a=plot(no)
            self.assertNotEqual(plot(no+1).name,a.name)
            self.assertTrue(set(a.shutters)<={52,53,54})
            self.assertTrue(set(a.planters)<={50,51,52,54})
            self.assertFalse(a.trained_vine and a.shutters)
            self.assertTrue(0<a.room_offset<1)
            self.assertEqual(a.trained_vine,a.canopy=="Open")

    def test_part_registry_tracks_exact_parent_source_faces(self):
        doc=survey()
        model=indexed(doc)
        master=assemble(doc)
        self.assertEqual(model.points,master.points)
        self.assertEqual(model.faces,master.faces)
        self.assertEqual(len(model.labels),len(model.faces))
        self.assertEqual(set(model.labels),set(master.tags))
        self.assertTrue(all("/glass/" in label for label,(_,_,_,_,opening) in
                            zip(model.labels,master.faces) if opening))
