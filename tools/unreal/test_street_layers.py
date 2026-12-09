"""Tests for street_layers.py: the rules of an asset's layers manifest and of what a layer sets on its material.

  python -m unittest discover -s tools/unreal -v
"""
import json
import os
import shutil
import tempfile
import unittest

import street_layers
from street_manifest import ManifestError

DIRT = [0.035, 0.03, 0.024]


def layer(name="concrete_panel", **changes):
    out = {"name": name, "texture": "Concrete034", "tint": [0.68, 0.66, 0.61], "size_m": 2.5, "roughness": 0.85,
           "metallic": 0.0, "dirt": 0.8, "wear": 0.3, "wear_rgb": [0.42, 0.4, 0.37], "emit_dark": False}
    out.update(changes)
    return out


class LayersTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.path = os.path.join(self.root, "block.json")
        with open(os.path.join(self.root, "masks_aeg.png"), "wb") as f:
            f.write(b"png")
        self.data = {"asset": "block", "mask": {"file": "masks_aeg.png", "uv": 0}, "dirt_rgb_linear": DIRT,
                     "layers": [layer(), layer("glass", texture="", roughness=0.07),
                                layer("interior", texture="", emit_dark=True)],
                     "projection": "a key this reader does not name"}

    def load(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f)
        return street_layers.load(self.path)

    def rejects(self, text):
        with self.assertRaises(ManifestError) as caught:
            self.load()
        self.assertIn(text, str(caught.exception))

    def test_reads_a_manifest(self):
        out = self.load()
        self.assertTrue(os.path.isabs(out["mask"]) and out["mask"].endswith("masks_aeg.png"))
        self.assertEqual(out["dirt_rgb"], tuple(DIRT))
        self.assertEqual([entry["name"] for entry in out["layers"]], ["concrete_panel", "glass", "interior"])
        self.assertEqual(out["layers"][0]["tint"], (0.68, 0.66, 0.61))
        self.assertEqual(out["layers"][0]["size_m"], 2.5)

    def test_rejects_unreadable_files(self):
        with self.assertRaises(ManifestError):
            street_layers.load(os.path.join(self.root, "none.json"))
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("{not json")
        with self.assertRaises(ManifestError) as caught:
            street_layers.load(self.path)
        self.assertIn("is not JSON", str(caught.exception))
        self.data = ["a list"]
        self.rejects("expected an object")

    def test_mask_must_be_a_png_beside_the_manifest_on_uv_0(self):
        self.data["mask"]["file"] = "../masks_aeg.png"
        self.rejects("leaves the asset folder")
        self.data["mask"]["file"] = "missing.png"
        self.rejects("is missing")
        self.data["mask"]["file"] = "block.json"
        self.rejects("is not one of .png")
        self.data["mask"] = {"file": "masks_aeg.png", "uv": 1}
        self.rejects("must be on UV 0")
        self.data["mask"] = {"file": "masks_aeg.png", "uv": False}
        self.rejects("must be on UV 0")
        self.data["mask"] = "masks_aeg.png"
        self.rejects("mask: expected an object")

    def test_layers_must_be_a_list_with_unique_plain_names(self):
        self.data["layers"] = []
        self.rejects("at least one layer")
        self.data["layers"] = [layer(), layer()]
        self.rejects("appears twice")
        for bad in ("Concrete", "1st", "a b", "../x", "", "caf\u00e9", None):
            self.data["layers"] = [layer(bad)]
            self.rejects("layers[0].name")
        self.data["layers"] = ["concrete"]
        self.rejects("layers[0]: expected an object")

    def test_texture_is_a_plain_set_name_or_empty(self):
        for bad in ("../Concrete034", "Concrete 034", "C:/x", "B\u00e9ton", 7):
            self.data["layers"] = [layer(texture=bad)]
            self.rejects("texture")
        self.data["layers"] = [layer(texture="")]
        self.assertEqual(self.load()["layers"][0]["texture"], "")

    def test_numbers_are_finite_and_in_range(self):
        for key in street_layers.UNIT:
            for bad in (-0.1, 1.5, "0.5", True, None, float("nan")):
                self.data["layers"] = [layer(**{key: bad})]
                with self.assertRaises(ManifestError, msg=f"{key}={bad!r}"):
                    self.load_allowing_nan()
        for bad in (0.0, -1.0, 1000.5, float("inf"), "2"):
            self.data["layers"] = [layer(size_m=bad)]
            with self.assertRaises(ManifestError, msg=f"size_m={bad!r}"):
                self.load_allowing_nan()
        for key in ("tint", "wear_rgb"):
            for bad in ([0.5, 0.5], [0.5, 0.5, 1.2], "grey", [0.5, 0.5, None]):
                self.data["layers"] = [layer(**{key: bad})]
                self.rejects(key)
        self.data["layers"] = [layer()]
        self.data["dirt_rgb_linear"] = [0.1, 0.1]
        self.rejects("dirt_rgb_linear")
        self.data["dirt_rgb_linear"] = DIRT
        self.data["layers"] = [layer(emit_dark="yes")]
        self.rejects("emit_dark")

    def load_allowing_nan(self):
        return self.load()   # json.dump writes NaN and Infinity as Python reads them back: the range checks see them

    def test_texture_sets_are_those_of_textured_lit_layers(self):
        a = {"layers": [layer(), layer("b", texture="Wood098"), layer("glass", texture=""),
                        layer("interior", texture="Plaster002", emit_dark=True)]}
        b = {"layers": [layer("c", texture="Bricks105"), layer()]}
        self.assertEqual(street_layers.texture_sets([a, b]), ["Bricks105", "Concrete034", "Wood098"])

    def test_missing_cc0_names_each_missing_file_and_an_unset_folder(self):
        manifests = [{"layers": [layer(), layer("glass", texture="")]}]
        self.assertEqual(street_layers.missing_cc0(None, [{"layers": [layer("glass", texture="")]}]), [])
        self.assertIn("CONTENTION_CC0 is not set", street_layers.missing_cc0(None, manifests)[0])
        self.assertIn("CONTENTION_CC0 is not set",
                      street_layers.missing_cc0(os.path.join(self.root, "nowhere"), manifests)[0])
        missing = street_layers.missing_cc0(self.root, manifests)
        self.assertEqual(len(missing), len(street_layers.CC0_MAPS))
        self.assertIn("Concrete034_2K-JPG_Color.jpg", missing[0])
        os.makedirs(os.path.join(self.root, "Concrete034"))
        for path in street_layers.cc0_files(self.root, "Concrete034").values():
            with open(path, "wb") as f:
                f.write(b"jpg")
        self.assertEqual(street_layers.missing_cc0(self.root, manifests), [])

    def test_a_textured_layer_scales_the_textures_roughness(self):
        p = street_layers.instance_parameters(self.load()["layers"][0], DIRT)
        self.assertTrue(p["textured"])
        self.assertAlmostEqual(p["scalars"]["Roughness"], 1.0)   # 0.85 / TEXTURE_ROUGHNESS_REF
        self.assertEqual(p["scalars"]["TileM"], 2.5)
        self.assertEqual(p["vectors"]["Tint"], (0.68, 0.66, 0.61))
        self.assertEqual(p["vectors"]["DirtColour"], tuple(DIRT))
        self.assertEqual((p["scalars"]["Dirt"], p["scalars"]["Wear"]), (0.8, 0.3))

    def test_a_plain_layers_roughness_is_its_own_number(self):
        p = street_layers.instance_parameters(self.load()["layers"][1], DIRT)
        self.assertFalse(p["textured"])
        self.assertEqual(p["scalars"]["Roughness"], 0.07)
        self.assertNotIn("TileM", p["scalars"])

    def test_an_emit_dark_layer_is_near_black_with_no_dirt_wear_or_highlight(self):
        p = street_layers.instance_parameters(layer("interior", emit_dark=True), DIRT)
        self.assertFalse(p["textured"])   # whatever texture it names
        self.assertEqual(p["vectors"]["Tint"], street_layers.INTERIOR_RGB)
        self.assertEqual((p["scalars"]["Dirt"], p["scalars"]["Wear"], p["scalars"]["Specular"]), (0.0, 0.0, 0.0))

    def test_slots_take_the_layer_of_their_name_and_the_rest_is_reported(self):
        layers = self.load()["layers"]
        plan, warnings = street_layers.slot_plan(["glass", "concrete_panel", "interior"], layers)
        self.assertEqual([entry["name"] for entry in plan], ["glass", "concrete_panel", "interior"])
        self.assertEqual(warnings, [])
        plan, warnings = street_layers.slot_plan(["glass", "WorldGridMaterial"], layers)
        self.assertEqual(plan[0]["name"], "glass")
        self.assertIsNone(plan[1])
        self.assertEqual(len(warnings), 2)
        self.assertIn("'WorldGridMaterial' has no layer", warnings[0])
        self.assertIn("concrete_panel, interior", warnings[1])


if __name__ == "__main__":
    unittest.main()
