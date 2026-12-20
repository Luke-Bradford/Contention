"""Plain rules for trialling Codex's Wattle916Kit (#916 / PR #1222, tools/art/court/WATTLE.md) on Brodek Vale only (#1230). No
engine: the import script (import_vale_wattle.py) and its tests (test_vale_wattle.py) share them.

The kit is seven standing hedge sections (SM_hedge_0..6, the dressing's hedge_mass choices) and three sheared sections
(SM_hedge_cut_0..2, what the breach loader draws on a blown hedge cell), all in the one-sided Thorn material. Their names are the
shared dressing set's, which every map draws: the trial keeps that set where it is (/Game/Environment/Dressing/Meshes) and imports
the kit beside the other Vale assets, in KIT_FOLDER; ContentionValeWattle.h names them there, and the map view draws them on Vale
only. Promotion to other maps is a later decision (the brief: "keep this a Vale trial until the other maps are checked").
"""
import hashlib
import json
from pathlib import Path

KIT_FOLDER = "/Game/Environment/Vale/Wattle"   # ContentionValeWattle::Folder
MATERIAL = "M_ValeThorn"                       # Codex's unchanged Thorn material (vale_thorn_import.py: material(.., two_sided=False))
SLOT = "Thorn"
ROUGHNESS = 0.72                               # vale_hauler_import.material(..., BRUSH): roughness .72, metallic 0
METALLIC = 0.0
STANDING = [f"SM_hedge_{i}" for i in range(7)]
CUT = [f"SM_hedge_cut_{i}" for i in range(3)]
# Codex's own import (wattle_import.install -> vale_hauler_import.import_part) leaves the FBX importer's build_nanite at its default,
# off (FbxStaticMeshImportData.cpp: bBuildNanite = false). Measured on Vale (#1230, 2080 Ti, three rounds each): drawn that way the
# kit cost +3.9 ms GPU at the 40 m camera beside the dressing set, which is Nanite. The trial imports it as Nanite, as the set it
# replaces; the geometry, slot and material graph are Codex's.
NANITE = True
# Nanite simplification ate the thin stems and leaf sprays at 150 m (the rows read as thin, broken lines beside the non-Nanite draw):
# keep their area in the distance (FMeshNaniteSettings::ShapePreservation, "Try to maintain the same surface area at all distances
# (Legacy foliage technique)"). The unreal.NaniteShapePreservation member's name.
SHAPE_PRESERVATION = "PRESERVE_AREA"


def _rows(table, expected_rows, names, what):
    if not table.is_file() or json.loads(table.read_bytes()) != expected_rows:
        raise ValueError(f"{table}: not the committed {what}")
    if [row.get("name") for row in expected_rows] != names:
        raise ValueError(f"{what}: names are not {names[0]}..{names[-1]}")
    return expected_rows


def check_release(folder, standing_rows, cut_rows, install=None):
    """The kit's (fbx path, record) pairs, standing first, after checking the delivery against the committed release: hedges.json
    equal to wattle_release.json, Cut/hedges.json equal to wattle_cut.json, each sidecar equal to its row, each FBX's sha256 the
    row's, each one slot named Thorn. With `install` (wattle_install.json: Install/... path -> sha256) every listed file must exist
    with that hash too (the issue: check the manifest against the pack), though the game never loads them (their package paths are
    the shared dressing set's). Raises ValueError naming the first mismatch. Nothing is read but the folder's own files."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError(f"{folder}: no Wattle delivery there")
    jobs = []
    for sub, rows, names, what in ((folder, standing_rows, STANDING, "Wattle release (tools/art/court/wattle_release.json)"),
                                   (folder / "Cut", cut_rows, CUT, "Wattle cut release (tools/art/court/wattle_cut.json)")):
        for row in _rows(sub / "hedges.json", rows, names, what):
            fbx = sub / (row["name"] + ".fbx")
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
    for rel, digest in (install or {}).items():
        path = folder / rel
        if not path.is_file():
            raise ValueError(f"{rel}: listed in wattle_install.json, missing from the pack")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{rel}: sha256 differs from wattle_install.json")
    return jobs


def dressing_names(rows):
    """The dressing names (no SM_ prefix) the kit draws on Vale: hedge_0..6 and hedge_cut_0..2. ContentionValeWattle.cpp lists the
    same."""
    return sorted(row["name"][3:] for row in rows)
