"""The barn comparison must isolate the timber and retain the same location."""
from unittest import TestCase
from unittest.mock import patch
from boards_check import VIEWS,EARLIER,POSES,cards
from boards_project import SLOT,BARN,DEST,WORK,APRON
from barn_boards import timber


class Boards(TestCase):
    def test_reference_has_matching_cameras(self):
        self.assertEqual(len(POSES),12)
        for k,v in VIEWS.items():
            self.assertEqual(v,EARLIER[k])
        self.assertEqual(VIEWS["barn"],VIEWS["returning"])
        for k in POSES:
            if k.endswith("Sun"):
                self.assertEqual(VIEWS[k],VIEWS[k[:-3]])

    def test_only_one_instance_selected(self):
        self.assertEqual(SLOT,"Content/Environment/Buildings/Materials/MI_B_farm_barn_TimberBoard.uasset")
        self.assertNotEqual(SLOT,BARN)
        self.assertTrue(DEST.startswith("Content/Bench/"))
        self.assertNotEqual(WORK,APRON)

    def test_each_tile_has_a_matching_unaltered_reference(self):
        pairs={k:("new_"+k,"old_"+k) for k in POSES}
        with patch("boards_check.check",return_value=pairs):
            tile,=cards(None,lambda p:p)
        self.assertEqual(tile["name"],"Barn timber")
        self.assertEqual(tile["views"]["Doors"],"new_barn")
        self.assertEqual(tile["installed"]["Doors"],"old_barn")
        self.assertEqual(len(tile["views"]),9)
        self.assertCountEqual(tile["views"].values(),["new_"+k for k in POSES if k not in ("returning","shop","game150")])
        for k,v in tile["views"].items():
            self.assertEqual(tile["installed"][k],"old_"+v[4:])

    def test_reject_an_unknown_model_format(self):
        from unittest.mock import Mock
        f=Mock()
        f.read_bytes.return_value=bytes(128)
        with self.assertRaises(ValueError):
            timber(f)
