"""Read and check the look-dev street's asset manifest (#462): the hand-over from the Blender asset pipeline
(tools/art/pipeline) to Unreal. Plain Python, no Unreal: import_street_assets.py imports this, and so do its tests.

The manifest is `manifest.json` in the asset folder (default D:/Contention/work/462-assets). Version 1:

  {"version": 1,
   "assets": [
     {"id": "panel_block_a",                 lower-case letters, digits and _; also the tag of the stand-in it replaces
      "mesh": "panel_block_a/a.fbx",         .fbx or .glb; metres, Z up, +X forward, pivot at the base centre
      "lods": ["panel_block_a/a_lod1.fbx"],  optional: LOD 1, 2, ... in order
      "textures": {"base_color": "...",      sRGB
                   "normal": "...",          OpenGL (+Y up); flipped for Unreal on import
                   "orm": "...",             R ambient occlusion, G roughness, B metallic
                   "masks": "..."},          optional: R wear, G dirt, B wetness
      "collision": "box",                    box | mesh | none
      "place": [{"x": -42.0, "y": 78.0, "yaw_deg": 0.0}],   required, may be empty (import only); sim metres (x east,
                                             y north), yaw anticlockwise from east
      "size_m": [45.4, 12.4, 26.7],          optional: nominal size along x, y, z (size_problem checks the import)
      "base_z_m": -0.13,                     optional, default 0: where the mesh's lowest point is, in metres, when it is
                                             not at z = 0: a barrier stands on the sunken road, 13 cm below the level
                                             that place[] (which has no height) puts it at. The importer warns when the
                                             mesh's base is not there (base_problem)
      "layers_manifest": "panel_block_a/panel_block_a.json",   optional: the asset's surface layers (street_layers.py);
                                             with it the mesh gets the building material, without it the baked one
      "sha256": {"panel_block_a/a.fbx": "<hex>"}}]}          optional: a mismatch is a warning, not an error

Every path is relative to the manifest's folder, must stay inside it, and is written with forward slashes. A backslash
in a path is an error on every OS (#512): Windows would read it as a separator and Linux as part of a file name, so
one manifest would mean two things. Keys this file does not name are ignored (the pipeline writes notes of its own).
load() returns the assets with absolute paths, or raises ManifestError naming the first thing wrong: an unknown
version, a missing or badly typed key, a path with a backslash, a path that leaves the folder, a file that is not
there. Checksum mismatches come back as warnings; so does a sha256 key with a backslash, which is not compared.
"""
import hashlib
import json
import math
import os
import re

VERSION = 1
MESH_TYPES = (".fbx", ".glb")
TEXTURE_TYPES = (".png", ".tga", ".jpg", ".jpeg")
LAYERS_TYPES = (".json",)
TEXTURES = {"base_color": True, "normal": True, "orm": True, "masks": False}  # name -> required
COLLISION = ("box", "mesh", "none")
ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
SIZE_RATIO = (0.8, 3.0)  # an imported mesh's bounds / size_m, per axis (size_problem)
BASE_TOLERANCE_M = 0.1   # how far an imported mesh's lowest point may be from the manifest's base_z_m (base_problem)


class ManifestError(Exception):
    pass


def _inside(root, relative, what, types):
    """The absolute path of a manifest path, which must be relative, written with forward slashes, of an allowed
    type, inside root, and a file."""
    if not isinstance(relative, str) or not relative:
        raise ManifestError(f"{what}: expected a relative file path, got {relative!r}")
    if os.path.isabs(relative) or relative.startswith(("/", "\\")) or ":" in relative:
        raise ManifestError(f"{what}: {relative!r} is not a relative path")
    if "\\" in relative:
        raise ManifestError(f"{what}: {relative!r} has a backslash: use forward slashes")
    if not relative.lower().endswith(types):
        raise ManifestError(f"{what}: {relative!r} is not one of {', '.join(types)}")
    # realpath, so neither ".." nor a link inside the folder can lead out of it.
    root_real = os.path.realpath(root)
    full = os.path.realpath(os.path.join(root_real, relative))
    if os.path.commonpath([root_real, full]) != root_real or full == root_real:
        raise ManifestError(f"{what}: {relative!r} leaves the asset folder")
    if not os.path.isfile(full):
        raise ManifestError(f"{what}: {relative!r} is missing ({full})")
    return full


def _number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ManifestError(f"{what}: expected a number, got {value!r}")
    return float(value)


def _asset(root, raw, index):
    if not isinstance(raw, dict):
        raise ManifestError(f"assets[{index}]: expected an object")
    asset_id = raw.get("id")
    if not isinstance(asset_id, str) or not ID_PATTERN.match(asset_id):
        raise ManifestError(f"assets[{index}].id: expected lower-case letters, digits and _ (a letter first), "
                            f"got {asset_id!r}")
    where = f"asset {asset_id}"
    out = {"id": asset_id, "mesh": _inside(root, raw.get("mesh"), f"{where}: mesh", MESH_TYPES)}

    lods = raw.get("lods", [])
    if not isinstance(lods, list):
        raise ManifestError(f"{where}: lods: expected a list")
    out["lods"] = [_inside(root, p, f"{where}: lods[{i}]", MESH_TYPES) for i, p in enumerate(lods)]

    textures = raw.get("textures")
    if not isinstance(textures, dict):
        raise ManifestError(f"{where}: textures: expected an object")
    out["textures"] = {}
    for name, required in TEXTURES.items():
        if name in textures:
            out["textures"][name] = _inside(root, textures[name], f"{where}: textures.{name}", TEXTURE_TYPES)
        elif required:
            raise ManifestError(f"{where}: textures.{name} is missing")

    out["collision"] = raw.get("collision")
    if out["collision"] not in COLLISION:
        raise ManifestError(f"{where}: collision: expected one of {', '.join(COLLISION)}, got {out['collision']!r}")

    place = raw.get("place")
    if not isinstance(place, list):
        raise ManifestError(f"{where}: place: expected a list")
    out["place"] = []
    for i, p in enumerate(place):
        if not isinstance(p, dict):
            raise ManifestError(f"{where}: place[{i}]: expected an object")
        out["place"].append({key: _number(p.get(key), f"{where}: place[{i}].{key}") for key in ("x", "y", "yaw_deg")})

    out["size_m"] = None
    if "size_m" in raw:
        size = raw["size_m"]
        if not isinstance(size, list) or len(size) != 3:
            raise ManifestError(f"{where}: size_m: expected [x, y, z]")
        out["size_m"] = [_number(v, f"{where}: size_m[{i}]") for i, v in enumerate(size)]
        if min(out["size_m"]) <= 0:
            raise ManifestError(f"{where}: size_m: sizes must be above 0")

    out["base_z_m"] = _number(raw["base_z_m"], f"{where}: base_z_m") if "base_z_m" in raw else 0.0

    out["layers_manifest"] = None
    if "layers_manifest" in raw:
        out["layers_manifest"] = _inside(root, raw["layers_manifest"], f"{where}: layers_manifest", LAYERS_TYPES)

    sums = raw.get("sha256", {})
    if not isinstance(sums, dict):
        raise ManifestError(f"{where}: sha256: expected an object of path -> hex digest")
    out["sha256"] = sums
    return out


def size_problem(size_m, imported):
    """None when an imported mesh's bounds (x, y, z in metres) fit the manifest's size_m, else what is wrong.

    size_m is the pipeline's nominal size, not the bounds: the first panel block's is its 45.4 x 12.4 x 26.7 m body;
    whole, with balconies and roof plant, its bounds are 45.5 x 14.2 x 32.3 m, and with a fallen corner and its
    rubble heap 51.5 x 26.2 x 32.6 m. So each axis may be SIZE_RATIO[0] to SIZE_RATIO[1] times size_m: a mesh may
    spread well beyond its nominal body, but not shrink much below it. What that catches:
      a factor of 100 in units, either way;
      a quarter turn of anything whose footprint is longer than 1.25 times its width (its short side lands on the
      long axis, under the lower bound). A squarer footprint turned a quarter cannot be told by size at all.
    No size_m, nothing to check."""
    if size_m is None:
        return None
    for axis, got, expected in zip("xyz", imported, size_m):
        if not SIZE_RATIO[0] * expected <= got <= SIZE_RATIO[1] * expected:
            return (f"imported size is {imported[0]:.2f} x {imported[1]:.2f} x {imported[2]:.2f} m but the manifest's "
                    f"size_m is {size_m[0]:.2f} x {size_m[1]:.2f} x {size_m[2]:.2f} ({axis} is outside "
                    f"{SIZE_RATIO[0]}-{SIZE_RATIO[1]} times it): wrong units (a factor of 100) or a turned mesh")
    return None


def base_problem(base_z_m, min_z_m):
    """None when an imported mesh's lowest point (metres) is where the manifest's base_z_m says (0 unless the asset
    names another level), else what is wrong."""
    if abs(min_z_m - base_z_m) <= BASE_TOLERANCE_M:
        return None
    return (f"the mesh's base is at z = {min_z_m:.2f} m, not {base_z_m:.2f} (pivot not at the base, or the manifest's "
            f"base_z_m is wrong)")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _files(asset):
    return [asset["mesh"], *asset["lods"], *asset["textures"].values()]


def checksum_warnings(root, asset):
    """One line per file of the asset whose sha256 differs from the manifest's, or whose entry cannot be read."""
    warnings = []
    root_real = os.path.realpath(root)
    listed = {}
    for relative, digest in asset["sha256"].items():
        if not isinstance(relative, str) or not isinstance(digest, str):
            warnings.append(f"asset {asset['id']}: sha256 entry {relative!r} is not path -> hex digest")
            continue
        if "\\" in relative:
            warnings.append(f"asset {asset['id']}: sha256 entry {relative!r} has a backslash: use forward slashes "
                            f"(not compared)")
            continue
        listed[os.path.normcase(os.path.realpath(os.path.join(root_real, relative)))] = (relative, digest.lower())
    for path in _files(asset):
        entry = listed.get(os.path.normcase(path))
        if entry is None:
            continue  # no checksum given for this file: nothing to compare
        actual = _sha256(path)
        if actual != entry[1]:
            warnings.append(f"asset {asset['id']}: sha256 of {entry[0]} is {actual}, the manifest says {entry[1]}")
    return warnings


FILE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.json")   # used with fullmatch: no trailing newline


def load(root, file_name="manifest.json"):
    """(assets, warnings) for the manifest `file_name` (a plain file name, default manifest.json) in folder `root`.
    Raises ManifestError. A folder handed over as a fragment (assets-r4's manifest_fragment.json) is read in place
    through the name, without a copy of it called manifest.json."""
    if not isinstance(file_name, str) or not FILE_NAME.fullmatch(file_name):
        raise ManifestError(f"manifest file name {file_name!r}: expected a plain name ending in .json")
    path = os.path.join(root, file_name)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        raise ManifestError(f"cannot read {path}: {e}") from e
    except ValueError as e:
        raise ManifestError(f"{path} is not JSON: {e}") from e
    if not isinstance(data, dict):
        raise ManifestError(f"{path}: expected an object")
    version = data.get("version")
    if isinstance(version, bool) or version != VERSION:
        raise ManifestError(f"{path}: version {version!r} is not supported (this importer reads version {VERSION})")
    raw_assets = data.get("assets")
    if not isinstance(raw_assets, list):
        raise ManifestError(f"{path}: assets: expected a list")
    assets = [_asset(root, raw, i) for i, raw in enumerate(raw_assets)]
    seen = set()
    for asset in assets:
        if asset["id"] in seen:
            raise ManifestError(f"{path}: asset id {asset['id']!r} appears twice")
        seen.add(asset["id"])
    warnings = [w for asset in assets for w in checksum_warnings(root, asset)]
    return assets, warnings
