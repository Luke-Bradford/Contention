"""Plain rules for trialling Codex's Alder916Kit (#916 / PR #1242, tools/art/court/ALDER.md) on Brodek Vale (#1251). No engine: the
import script (import_vale_alder.py) and its tests (test_vale_alder.py) share them.

Alder is the Vale plants Codex already delivered (Bough's oaks, shrubs and grass, Wattle's hedges and their sheared pieces, Reed's
verge plants) re-exported with one more thing: a vertex alpha that is 1 on thin foliage (leaves, blades, isolated sprays) and 0 on
wood, stems, soil and the clods at a hedge cut. Codex's materials send 0.63-0.92 x the painted colour times that alpha into the
foliage subsurface term, so a leaf lit from behind glows instead of going black; everything else of each material stays as it was.

The game imports the 20 meshes it draws on Vale into KIT_FOLDER (ContentionValeAlder::Folder) beside the kits they stand in for, and
three materials that are the game's own Bough and Wattle materials plus that one term. The map view draws them in place of the Bough
and Wattle meshes of the same name. Reed's 12 verge pieces are checked with the rest of the delivery but not imported: the game has
no Reed binding (Reed916Kit was never placed on Vale), so nothing would draw them.
"""
import hashlib
import json
from pathlib import Path

KIT_FOLDER = "/Game/Environment/Vale/Alder"     # ContentionValeAlder::Folder
BOUGH_FOLDER = "/Game/Environment/Vale/Bough"   # vale_bough_rules.KIT_FOLDER
WATTLE_FOLDER = "/Game/Environment/Vale/Wattle" # vale_wattle_rules.KIT_FOLDER

# The meshes the game draws, by the kit they stand in for there (same names, same heights and pivots: the release records match).
FROM_BOUGH = (["SM_tree_oak_0", "SM_tree_oak_0_down", "SM_tree_oak_1", "SM_tree_oak_1_down"]
              + [f"SM_shrub_{i}" for i in range(3)] + [f"SM_grass_{i}" for i in range(3)])
FROM_WATTLE = [f"SM_hedge_{i}" for i in range(7)] + [f"SM_hedge_cut_{i}" for i in range(3)]
DRAWN = FROM_BOUGH + FROM_WATTLE
# Checked, not imported (see the module note).
REED_PREFIX = "SM_Reed_"

# Alder material -> (the game's material it copies, Codex's transmission amount). Codex's alder_import.SOURCES gives the amounts per
# source graph (Bough .82, Grass .92, Thorn .63); test_vale_alder.py reads them from that file. Reed's (.87) has no game material.
MATERIALS = {
    "M_AlderBough": ("M_ValeBough", 0.82),
    "M_AlderBoughFade": ("M_ValeBoughFade", 0.92),
    "M_AlderThorn": ("M_ValeThorn", 0.63),
}
# The source graph each Alder material copies, by Codex's SOURCES key.
CODEX_KEY = {"M_AlderBough": "Bough", "M_AlderBoughFade": "Grass", "M_AlderThorn": "Thorn"}


def material_for(name):
    """The Alder material a drawn mesh uses: the copy of the material its Bough or Wattle namesake uses."""
    if name in FROM_WATTLE:
        return "M_AlderThorn"
    if name in FROM_BOUGH:
        return "M_AlderBoughFade" if name.startswith("SM_grass_") else "M_AlderBough"
    raise ValueError(f"{name}: not a mesh the game draws")


def origin_path(name):
    """The asset path of the Bough or Wattle mesh a drawn Alder mesh stands in for (its Nanite settings are kept)."""
    folder = WATTLE_FOLDER if name in FROM_WATTLE else BOUGH_FOLDER if name in FROM_BOUGH else None
    if folder is None:
        raise ValueError(f"{name}: not a mesh the game draws")
    return f"{folder}/{name}"


def expected_slot(name):
    """The slot a release row must name: Thorn for the hedges, Bough for the oaks, shrubs and grass."""
    return "Thorn" if name in FROM_WATTLE else "Bough"


def check_release(folder, pins, install):
    """The drawn meshes' (fbx path, record) pairs, in DRAWN order, after checking the whole delivery under `folder` (the kit root:
    Art/ and Install/) against the committed pins: Art/alder.json's sha256 is alder_release.json's manifest, its rows are the pinned
    32 meshes with the pinned triangle and leaf-triangle counts, each sidecar equals its row, each FBX's sha256 is its row's, and
    every file alder_install.json lists exists with its hash (the game never loads those: their package paths are Codex's
    /Game/Bench). Raises ValueError naming the first mismatch. Nothing is read but the folder's own files (ALDER.md: verify the Art
    manifest against alder_release.json, then the FBX hashes against that manifest)."""
    folder = Path(folder)
    art = folder / "Art"
    table = art / "alder.json"
    if not table.is_file():
        raise ValueError(f"{table}: no Alder delivery there")
    raw = table.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pins["manifest"]:
        raise ValueError(f"{table}: not the committed Alder release (tools/art/court/alder_release.json)")
    rows = json.loads(raw)
    names = [row.get("name") for row in rows]
    if len(names) != len(set(names)) or set(names) != set(pins["meshes"]):
        raise ValueError("Alder release: the mesh names are not the pinned 32")
    by_name = {}
    for row in rows:
        name = row["name"]
        fbx = art / (name + ".fbx")
        sidecar = fbx.with_suffix(".json")
        if not fbx.is_file() or not sidecar.is_file():
            raise ValueError(f"{fbx.name}: FBX or sidecar missing")
        if json.loads(sidecar.read_bytes()) != row:
            raise ValueError(f"{sidecar.name}: sidecar differs from the release")
        if [row.get("triangles"), row.get("leaf_triangles")] != pins["meshes"][name]:
            raise ValueError(f"{name}: triangles {row.get('triangles')}/{row.get('leaf_triangles')}, pinned {pins['meshes'][name]}")
        if hashlib.sha256(fbx.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"{fbx.name}: sha256 differs from the release")
        if name in DRAWN and row.get("slots") != [expected_slot(name)]:
            raise ValueError(f"{name}: slots {row.get('slots')}, expected [{expected_slot(name)!r}]")
        if name not in DRAWN and not name.startswith(REED_PREFIX):
            raise ValueError(f"{name}: neither drawn nor one of Reed's verge pieces")
        by_name[name] = (fbx, row)
    missing = [n for n in DRAWN if n not in by_name]
    if missing:
        raise ValueError(f"Alder release lacks {missing}")
    for rel, digest in install.items():
        path = folder / rel
        if not path.is_file():
            raise ValueError(f"{rel}: listed in alder_install.json, missing from the pack")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{rel}: sha256 differs from alder_install.json")
    return [by_name[n] for n in DRAWN]


def dressing_names():
    """The dressing names (no SM_ prefix) whose Bough or Wattle mesh Alder replaces. ContentionValeAlder.cpp lists the same."""
    return sorted(n[3:] for n in DRAWN)
