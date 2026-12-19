"""Plain rules for binding Codex's Bough916Kit (#1169, tools/art/court/BOUGH.md) to Brodek Vale (#1176). No engine: the import
script (import_vale_bough.py) and its tests (test_vale_bough.py) share them.

The kit is 24 meshes named like the dressing set they replace on Vale (SM_tree_oak_0, SM_grass_1, ...): nine standing trees, their
nine `_down` pieces (the same tree folded to lie on its crown, for a fallen tree only), three shrubs and three grass clumps. The game
keeps the dressing set where it is (/Game/Environment/Dressing/Meshes, every other map still draws it) and imports the kit beside the
other Vale assets, in KIT_FOLDER; ContentionValeBough.h names them there.
"""
import hashlib
import json
from pathlib import Path

KIT_FOLDER = "/Game/Environment/Vale/Bough"   # ContentionValeBough::Folder
MATERIAL = "M_ValeBough"                        # trees and shrubs: Codex's opaque vertex-colour slot (bough_import.py)
FADE_MATERIAL = "M_ValeBoughFade"               # the grass clumps: the same, dithered out by the HISM cull distances
SLOT = "Bough"
ROUGHNESS = 0.72                                # vale_hauler_import.material(..., BRUSH): roughness .72, metallic 0
METALLIC = 0.0


def is_grass(name):
    return name.startswith("SM_grass_")


def is_down(name):
    return name.endswith("_down")


def material_for(name):
    """The grass clumps are drawn only by hierarchical instances with cull distances (ground cover, Vale planting): they fade, as
    the dressing's own grass does (setup_dressing.py build_cover); everything else is Codex's opaque material."""
    return FADE_MATERIAL if is_grass(name) else MATERIAL


def nanite_for(name):
    """Nanite for the trees and shrubs (as the dressing's), not for the grass: a HISM distance fade needs the classic path."""
    return not is_grass(name)


def check_release(folder, release_rows):
    """The kit's (fbx path, record) pairs, after checking the delivery against the committed release (bough_release.json): bough.json
    equal to it, each sidecar equal to its row, each FBX's sha256 the row's. Raises ValueError naming the first mismatch. Nothing is
    read but the folder's own files (BOUGH.md: verify before import)."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError(f"{folder}: no Bough delivery there")
    table = folder / "bough.json"
    if not table.is_file() or json.loads(table.read_bytes()) != release_rows:
        raise ValueError(f"{table}: not the committed Bough release (tools/art/court/bough_release.json)")
    names = [row.get("name") for row in release_rows]
    if len(names) != len(set(names)) or not all(isinstance(n, str) and n.startswith("SM_") for n in names):
        raise ValueError("Bough release names are not unique SM_ names")
    jobs = []
    for row in release_rows:
        fbx = folder / (row["name"] + ".fbx")
        sidecar = fbx.with_suffix(".json")
        if not fbx.is_file() or not sidecar.is_file():
            raise ValueError(f"{fbx.name}: FBX or sidecar missing")
        if json.loads(sidecar.read_bytes()) != row:
            raise ValueError(f"{sidecar.name}: sidecar differs from the release")
        if hashlib.sha256(fbx.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"{fbx.name}: sha256 differs from the release")
        if row.get("slots") != [SLOT]:
            raise ValueError(f"{row['name']}: slots {row.get('slots')}, expected [{SLOT!r}]")
        jobs.append((fbx, row))
    for row in release_rows:
        # every folded piece pairs with a standing tree of the same height (BOUGH.md "Field and fall")
        if is_down(row["name"]):
            standing = next((r for r in release_rows if r["name"] == row["name"][:-len("_down")]), None)
            if standing is None or abs(standing["size"][2] - row["size"][2]) > 1e-6:
                raise ValueError(f"{row['name']}: no standing tree of the same height")
    return jobs


def dressing_names(release_rows):
    """The dressing names (no SM_ prefix) the kit draws on Vale: every standing piece. ContentionValeBough.cpp lists the same."""
    return sorted(row["name"][3:] for row in release_rows if not is_down(row["name"]))


def down_names(release_rows):
    """The dressing names that have a folded piece (`<name>_down`)."""
    return sorted(row["name"][3:-len("_down")] for row in release_rows if is_down(row["name"]))
