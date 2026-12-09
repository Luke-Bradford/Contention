"""Read and check a street asset's layers manifest (#462): the Blender pipeline's description of the surfaces of one
building (tools/art/pipeline/assetlib.py `export`), from which street_building.py makes the building's materials.
Plain Python, no Unreal, so the rules have tests (test_street_layers.py).

The file is the `layers_manifest` of the asset's entry in manifest.json (street_manifest.py), e.g.
panel_block_a/panel_block_a.json:

  {"mask": {"file": "masks_aeg.png",     beside this file; on the mesh's UV 0: R ambient occlusion (1 = open),
            "uv": 0},                    G edge wear (1 = on an edge), B grime and rain streaks (1 = dirty)
   "dirt_rgb_linear": [0.035, 0.03, 0.024],
   "layers": [                           one per material slot of the mesh; the slot's name is the layer's name
     {"name": "concrete_panel",          lower-case letters, digits and _
      "texture": "Concrete034",          a CC0 ambientCG set (a folder of CONTENTION_CC0), or "" for a plain colour
      "tint": [0.68, 0.66, 0.61],        multiplies the texture's colour (linear); the colour itself when plain
      "size_m": 2.5,                     metres to one repeat of the texture, box-projected in the mesh's own space
      "roughness": 0.85,                 the roughness when plain; with a texture, the texture's is scaled by
                                         roughness / TEXTURE_ROUGHNESS_REF
      "metallic": 0.0,
      "dirt": 0.8,                       how strongly occlusion and grime take the surface to the dirt colour, 0..1
      "wear": 0.3,                       how strongly edges chip to wear_rgb, 0..1
      "wear_rgb": [0.42, 0.4, 0.37],
      "emit_dark": false}]}              a room seen through a window: near black, no dirt, no wear, no highlight

Every colour component is 0..1: one above 1 is refused, not clamped (the pipeline's layers are albedos and
multipliers of at most 1; a brighter one would be a mistake in the kit worth hearing about).
Keys this file does not name are ignored. load() returns the checked values or raises
street_manifest.ManifestError naming the first thing wrong.
"""
import json
import os
import re

import street_manifest
from street_manifest import ManifestError

NAME_PATTERN = r"[a-z][a-z0-9_]{0,63}"
TEXTURE_PATTERN = r"[A-Za-z0-9_]{1,64}"   # it becomes a folder name and an asset name
MAX_SIZE_M = 1000.0
MASK_TYPES = (".png",)
TEXTURE_ROUGHNESS_REF = 0.85   # the pipeline's preview scales a texture's roughness by roughness / this (assetlib.py)
INTERIOR_RGB = (0.004, 0.004, 0.005)   # the pipeline's unlit black for emit_dark layers
UNIT = ("roughness", "metallic", "dirt", "wear")   # layer keys that are one number in 0..1
# The files of an ambientCG set that a textured layer reads: (key, file suffix). The normal map is the DirectX one
# (green down), which is Unreal's convention.
CC0_MAPS = (("color", "Color"), ("normal", "NormalDX"), ("rough", "Roughness"))


def _unit(value, what):
    number = street_manifest._number(value, what)
    if not 0.0 <= number <= 1.0:
        raise ManifestError(f"{what}: expected a number in 0..1, got {value!r}")
    return number


def _colour(value, what):
    if not isinstance(value, list) or len(value) != 3:
        raise ManifestError(f"{what}: expected [r, g, b]")
    return tuple(_unit(v, f"{what}[{i}]") for i, v in enumerate(value))


def _layer(raw, index, where):
    if not isinstance(raw, dict):
        raise ManifestError(f"{where}: layers[{index}]: expected an object")
    name = raw.get("name")
    if not isinstance(name, str) or not re.fullmatch(NAME_PATTERN, name):
        raise ManifestError(f"{where}: layers[{index}].name: expected lower-case letters, digits and _ (a letter "
                            f"first), got {name!r}")
    what = f"{where}: layer {name}"
    texture = raw.get("texture", "")
    if not isinstance(texture, str) or (texture and not re.fullmatch(TEXTURE_PATTERN, texture)):
        raise ManifestError(f"{what}: texture: expected the name of a CC0 set (ASCII letters, digits and _) or \"\", "
                            f"got {texture!r}")
    size = street_manifest._number(raw.get("size_m"), f"{what}: size_m")
    if not 0.0 < size <= MAX_SIZE_M:
        raise ManifestError(f"{what}: size_m: expected metres above 0 and at most {MAX_SIZE_M:g}, got {size!r}")
    emit_dark = raw.get("emit_dark", False)
    if not isinstance(emit_dark, bool):
        raise ManifestError(f"{what}: emit_dark: expected true or false, got {emit_dark!r}")
    out = {"name": name, "texture": texture, "size_m": size, "emit_dark": emit_dark,
           "tint": _colour(raw.get("tint"), f"{what}: tint"),
           "wear_rgb": _colour(raw.get("wear_rgb"), f"{what}: wear_rgb")}
    for key in UNIT:
        out[key] = _unit(raw.get(key), f"{what}: {key}")
    return out


def load(path):
    """The checked layers manifest at `path` (an absolute path, already inside the asset folder):
    {"mask": absolute path, "dirt_rgb": (r, g, b), "layers": [layer, ...]}. Raises ManifestError."""
    where = os.path.basename(path)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        raise ManifestError(f"cannot read {path}: {e}") from e
    except ValueError as e:
        raise ManifestError(f"{path} is not JSON: {e}") from e
    if not isinstance(data, dict):
        raise ManifestError(f"{where}: expected an object")
    mask = data.get("mask")
    if not isinstance(mask, dict):
        raise ManifestError(f"{where}: mask: expected an object")
    if isinstance(mask.get("uv"), bool) or mask.get("uv") != 0:
        raise ManifestError(f"{where}: mask.uv: the masks must be on UV 0, got {mask.get('uv')!r}")
    out = {"mask": street_manifest._inside(os.path.dirname(path), mask.get("file"), f"{where}: mask.file", MASK_TYPES),
           "dirt_rgb": _colour(data.get("dirt_rgb_linear"), f"{where}: dirt_rgb_linear")}
    layers = data.get("layers")
    if not isinstance(layers, list) or not layers:
        raise ManifestError(f"{where}: layers: expected a list of at least one layer")
    out["layers"] = [_layer(raw, i, where) for i, raw in enumerate(layers)]
    seen = set()
    for layer in out["layers"]:
        if layer["name"] in seen:
            raise ManifestError(f"{where}: layer {layer['name']!r} appears twice")
        seen.add(layer["name"])
    return out


def texture_sets(layer_manifests):
    """The CC0 sets the given layers manifests read, sorted, each once."""
    return sorted({layer["texture"] for m in layer_manifests for layer in m["layers"]
                   if layer["texture"] and not layer["emit_dark"]})


def cc0_files(cc0_root, set_name):
    """{key: path} of the maps a textured layer reads from the ambientCG set `set_name` (CC0_MAPS)."""
    return {key: os.path.join(cc0_root, set_name, f"{set_name}_2K-JPG_{suffix}.jpg") for key, suffix in CC0_MAPS}


def missing_cc0(cc0_root, layer_manifests):
    """What stops the textured layers from being built: [] or one line per problem. cc0_root may be None (not set)."""
    sets = texture_sets(layer_manifests)
    if not sets:
        return []
    if not cc0_root or not os.path.isdir(cc0_root):
        return [f"CONTENTION_CC0 is not set to the ambientCG folder (got {cc0_root!r}) and the layers read "
                f"{', '.join(sets)}"]
    return [f"missing CC0 texture {path}: fetch the set with tools/assets/fetch_cc0.py"
            for name in sets for path in cc0_files(cc0_root, name).values() if not os.path.isfile(path)]


def instance_parameters(layer, dirt_rgb):
    """What one layer sets on its instance of the building material (street_building.py): {"textured": bool,
    "vectors": {name: (r, g, b)}, "scalars": {name: number}}. The pipeline's preview shader (assetlib.py
    `layer_material`) is the rule: a texture's roughness is scaled by roughness / TEXTURE_ROUGHNESS_REF, a plain
    layer's roughness is the number itself; an emit_dark layer is the near black of INTERIOR_RGB with no dirt, wear
    or highlight, whatever its other keys say."""
    if layer["emit_dark"]:
        return {"textured": False,
                "vectors": {"Tint": INTERIOR_RGB, "WearColour": INTERIOR_RGB, "DirtColour": INTERIOR_RGB},
                "scalars": {"Roughness": 1.0, "Metallic": 0.0, "Dirt": 0.0, "Wear": 0.0, "Specular": 0.0}}
    textured = bool(layer["texture"])
    scalars = {"Roughness": layer["roughness"] / TEXTURE_ROUGHNESS_REF if textured else layer["roughness"],
               "Metallic": layer["metallic"], "Dirt": layer["dirt"], "Wear": layer["wear"], "Specular": 0.5}
    if textured:
        scalars["TileM"] = layer["size_m"]
    return {"textured": textured, "scalars": scalars,
            "vectors": {"Tint": layer["tint"], "WearColour": layer["wear_rgb"], "DirtColour": tuple(dirt_rgb)}}


def slot_plan(slot_names, layers):
    """Which layer each material slot of the mesh takes: ([layer or None per slot], [warning lines]). A slot is
    matched by its name; one with no layer of that name keeps the baked material (None) and is reported, and so is a
    layer no slot uses."""
    by_name = {layer["name"]: layer for layer in layers}
    plan = [by_name.get(name) for name in slot_names]
    warnings = [f"material slot {name!r} has no layer of that name: it keeps the baked material"
                for name, layer in zip(slot_names, plan) if layer is None]
    unused = sorted(set(by_name) - set(slot_names))
    if unused:
        warnings.append(f"layers with no material slot: {', '.join(unused)}")
    return plan, warnings
