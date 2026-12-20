"""Plant export checks with no editor, Blender or private delivery."""

import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch

import numpy as np

from alder_mesh import Crown, plants, hedge_mask
from bough import Plant


class Alder(TestCase):
    def test_fan_and_twig(self):
        leaf = [(0, 1, 2), (0, 2, 3)]
        tip = [(4, 5, 7), (5, 6, 7), (6, 4, 7)]
        mask = hedge_mask(range(8), np.asarray(leaf + tip))
        self.assertEqual(mask.tolist(), [True]*4 + [False]*4)
        # A clod can start with the same two triangles but has a connected rim.
        self.assertFalse(hedge_mask(range(5), np.asarray(leaf + [(0, 3, 4)])).any())

    def test_stem_rejects_changed_parent_layout(self):
        oak = Crown("oak", 0)
        with patch.object(Plant, "stem"), self.assertRaisesRegex(ValueError, "trunk ring layout"):
            oak.stem([None, None], [], [], sides=10)

    def test_failed_mesh_import_unwinds_only_new_assets(self):
        ue = MagicMock()
        modules = {"unreal": ue, "vale_hauler_import": MagicMock(), "brew": MagicMock()}
        with patch.dict("sys.modules", modules):
            script = runpy.run_path(str(Path(__file__).with_name("alder_import.py")))
        editor = ue.EditorAssetLibrary
        editor.does_directory_exist.return_value = False
        ue.Paths.convert_relative_path_to_full.return_value = str(Path(__file__).parent)
        install = script["install"]
        dest = script["DEST"]
        mats = [dest + "/M_Alder_" + key for key in script["SOURCES"]]
        mesh = dest + "/SM_shrub_0"
        new = [*mats, mesh]
        jobs = [(Path("shrub.fbx"), {"name": "SM_shrub_0"}, "Bough")]
        with patch.dict(install.__globals__, inputs=lambda _: jobs, light=MagicMock()):
            script["private_stage"].side_effect = ValueError("unsafe project")
            with self.assertRaisesRegex(ValueError, "unsafe project"):
                install(None, None)
            self.assertEqual(editor.mock_calls, [])
            script["private_stage"].side_effect = None
            with TemporaryDirectory() as tmp, patch.dict(install.__globals__, DEST=dest + "Test"):
                ue.Paths.convert_relative_path_to_full.return_value = tmp
                (Path(tmp) / "Content/Bench/Court/AlderTest").mkdir(parents=True)
                with self.assertRaises(FileExistsError):
                    install(None, None)
                self.assertEqual(editor.mock_calls, [])
            ue.Paths.convert_relative_path_to_full.return_value = str(Path(__file__).parent)
            editor.does_asset_exist.return_value = True
            with self.assertRaises(FileExistsError):
                install(None, None)
            editor.delete_asset.assert_not_called()
            editor.duplicate_asset.assert_not_called()
            editor.does_asset_exist.side_effect = [False]*len(new) + [True]*(len(mats) + len(new))
            script["import_part"].side_effect = ValueError("partial import")
            with self.assertRaisesRegex(ValueError, "partial import"):
                install(None, None)
            self.assertEqual([call.args[0] for call in editor.delete_asset.call_args_list], new[::-1])

    def test_repeated_mesh_across_components(self):
        ue, course = MagicMock(), MagicMock()
        modules = {"unreal": ue, "course_study": course, "alder_import": MagicMock(),
                   "pannier_study": MagicMock(Passage=object)}
        modules["alder_import"].DEST = "/Game/Bench/Court/Alder"
        with patch.dict("sys.modules", modules):
            script = runpy.run_path(str(Path(__file__).with_name("alder_study.py")))
        actor = MagicMock()
        ue.GameplayStatics.get_all_actors_of_class.return_value = [actor]
        names = ["SM_tree_oak_0", "SM_grass_0", "SM_shrub_0", "SM_Reed_Bent_0", "SM_hedge_0"]
        batches = []
        course.full_detail.side_effect = lambda path: path
        for name in names + names[:1]:
            batch, old = MagicMock(), MagicMock()
            old.get_name.return_value = name
            batch.get_editor_property.side_effect = [old, script["DEST"] + "/" + name]
            batch.get_instance_count.return_value = 2
            batches.append(batch)
        actor.get_components_by_class.return_value = batches
        script["replace_plants"](None)
        self.assertEqual(course.full_detail.call_count, len(names))
        for batch, name in zip(batches, names + names[:1], strict=True):
            batch.set_static_mesh.assert_called_once_with(script["DEST"] + "/" + name)

    def test_release(self):
        release = json.loads(Path(__file__).with_name("alder_release.json").read_bytes())
        counts = {}
        standing = {}
        for name, slot, (xyz, tri, paint), leaf in plants():
            self.assertNotIn(name, counts)
            self.assertEqual((len(leaf), 3), xyz.shape)
            self.assertEqual(xyz.shape, paint.shape)
            self.assertTrue(np.isfinite(xyz).all() and np.isfinite(paint).all())
            tagged = leaf[tri]
            self.assertTrue((tagged == tagged[:, :1]).all(), name)
            self.assertTrue(tagged.any(), name)
            woody = name.startswith(("SM_hedge", "SM_shrub", "SM_tree", "SM_Reed_Thorn", "SM_Reed_Briar"))
            self.assertEqual(not tagged.all(), woody, name)
            if slot == "Bough" and name.startswith("SM_tree"):
                self.assertTrue(np.bincount(tri.ravel(), minlength=len(xyz)).all(), name)
                a, b, c = xyz[tri].transpose(1, 0, 2)
                area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
                self.assertGreater(area.min(), 1.e-8, name)
                if name.endswith("_down"):
                    np.testing.assert_array_equal(leaf, standing[name[:-5]])
                else:
                    standing[name] = leaf
            counts[name] = [len(tri), int(tagged[:, 0].sum())]
        self.assertEqual(32, len(counts))
        self.assertEqual(release["meshes"], counts)
