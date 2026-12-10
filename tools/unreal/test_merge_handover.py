"""Tests for merge_handover.py (#628).

  python -m unittest discover -s tools/unreal -v
"""
import json
import os
import tempfile
import unittest

import merge_handover


def asset(asset_id, **textures):
    return {"id": asset_id, "mesh": f"assets/{asset_id}/{asset_id}.glb", "lods": [f"assets/{asset_id}/{asset_id}_lod1.glb"],
            "textures": textures or {"base_color": f"textures/{asset_id}/b.png"}, "collision": "none", "place": []}


class Tree:
    """A scratch folder with hand-over folders in it."""

    def __init__(self, root):
        self.root = root

    def make(self, name, assets, content="x"):
        folder = os.path.join(self.root, name)
        for a in assets:
            for rel in merge_handover._paths(a):
                path = os.path.join(folder, *rel.split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(f"{content}:{name}:{rel}")
        return folder, {"version": 1, "assets": assets}


class PlanTest(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.tree = Tree(self._dir.name)

    def test_a_later_manifest_replaces_by_id_and_keeps_the_place_in_the_list(self):
        base = self.tree.make("a", [asset("one"), asset("two"), asset("three")])
        fix = self.tree.make("b", [asset("two", base_color="textures/fixed/b.png")])
        assets, files = merge_handover.plan([base, fix])
        self.assertEqual([a["id"] for a in assets], ["one", "two", "three"])
        self.assertEqual(assets[1]["textures"], {"base_color": "textures/fixed/b.png"})
        self.assertTrue(files["textures/fixed/b.png"].startswith(fix[0]))
        self.assertNotIn("textures/two/b.png", files)  # the replaced asset's own texture is not carried

    def test_a_file_two_kept_assets_share_at_one_path_is_one_file(self):
        shared = {"base_color": "textures/atlas/b.png"}
        base = self.tree.make("a", [asset("one", **shared), asset("two", **shared)])
        _assets, files = merge_handover.plan([base])
        self.assertEqual(list(files).count("textures/atlas/b.png"), 1)

    def test_one_path_with_two_different_files_is_refused(self):
        base = self.tree.make("a", [asset("one", base_color="textures/atlas/b.png")])
        clash = self.tree.make("b", [asset("two", base_color="textures/atlas/b.png")])
        with self.assertRaises(merge_handover.MergeError):
            merge_handover.plan([base, clash])

    def test_a_missing_file_a_repeated_id_and_a_bad_path_are_refused(self):
        folder, data = self.tree.make("a", [asset("one")])
        os.remove(os.path.join(folder, "assets", "one", "one.glb"))
        with self.assertRaises(merge_handover.MergeError):
            merge_handover.plan([(folder, data)])
        twice = self.tree.make("b", [asset("one"), asset("one")])
        with self.assertRaises(merge_handover.MergeError):
            merge_handover.plan([twice])
        bad = asset("two")
        bad["mesh"] = "../outside.glb"
        with self.assertRaises(merge_handover.MergeError):
            merge_handover.plan([(folder, {"version": 1, "assets": [bad]})])
        with self.assertRaises(merge_handover.MergeError):
            merge_handover.plan([(folder, {"version": 2, "assets": []})])


class WriteTest(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.tree = Tree(self._dir.name)

    def test_the_merged_folder_holds_the_files_and_a_manifest_the_importer_reads(self):
        base = self.tree.make("a", [asset("one"), asset("two")])
        fix = self.tree.make("b", [asset("two", base_color="textures/fixed/b.png")])
        out = os.path.join(self._dir.name, "out")
        assets, files = merge_handover.plan([base, fix])
        merge_handover.write(out, assets, files)
        with open(os.path.join(out, "manifest.json"), encoding="utf-8") as f:
            written = json.load(f)
        self.assertEqual([a["id"] for a in written["assets"]], ["one", "two"])
        for a in written["assets"]:
            for rel in merge_handover._paths(a):
                self.assertTrue(os.path.isfile(os.path.join(out, *rel.split("/"))), rel)
        with open(os.path.join(out, "textures", "fixed", "b.png"), encoding="utf-8") as f:
            self.assertIn(":b:", f.read())  # the replacement's own file, not the base's

    def test_a_folder_this_tool_did_not_make_is_never_replaced(self):
        out = os.path.join(self._dir.name, "precious")
        os.makedirs(out)
        with open(os.path.join(out, "keep.txt"), "w", encoding="utf-8") as f:
            f.write("keep")
        with self.assertRaises(merge_handover.MergeError):
            merge_handover.write(out, [], {})
        self.assertTrue(os.path.isfile(os.path.join(out, "keep.txt")))

    def test_running_again_replaces_its_own_folder(self):
        base = self.tree.make("a", [asset("one")])
        out = os.path.join(self._dir.name, "out")
        assets, files = merge_handover.plan([base])
        merge_handover.write(out, assets, files)
        merge_handover.write(out, assets, files)
        self.assertTrue(os.path.isfile(os.path.join(out, merge_handover.MARKER)))
        self.assertFalse(os.path.exists(out + ".new"))


if __name__ == "__main__":
    unittest.main()
