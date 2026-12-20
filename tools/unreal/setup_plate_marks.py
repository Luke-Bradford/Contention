"""Build the loose-plate ground mark material (#1229; tools/art/court/SKID.md, skid_import.py) for the battle's plate marks.

Codex's Skid916Kit ships one asset, /Game/Bench/Court/Skid/M_PlateScuff, made by skid_import.run in his private project. The battle
loads its own copy, /Game/Units/Vehicles/Combat/Plates/M_PlateScuff (ContentionPlates::MarkMaterialPath): nothing under /Game/Bench
is touched and his run() (which wants a blank private project) is not called. This script makes the same graph skid_import.run
makes (test_plate_marks.py pins that text against GRAPH below):
  VertexColor RGB -> Base Color, VertexColor A -> Roughness, Constant 0.19 -> Specular; opaque, default lit, the factory's defaults.
The pinned file (tools/art/court/skid_release.json) is checked first, in the main checkout's Saved/Court/Skid916Kit (found through
git's common dir; CONTENTION_SKID overrides the pack folder); a missing or changed pack stops the run before anything is written.

Run headless from the repo root under the editor lock:
  set CONTENTION_PLATE_MARKS_CHECK=1   (change nothing: load what an earlier run wrote and check it)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi
      -script="<worktree>/tools/unreal/setup_plate_marks.py"

Updated in place (review lesson 138): an existing material keeps its object and has its expressions replaced, so nothing that
holds it is nulled. Nothing references it on disk anyway: the battle view loads it by path at run time and sets it on its own
procedural meshes.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COURT = os.path.join(REPO, "tools", "art", "court")

FOLDER = "/Game/Units/Vehicles/Combat/Plates"  # ContentionPlates::MarkMaterialPath's folder
NAME = "M_PlateScuff"
PACK = "Saved/Court/Skid916Kit"
RELEASE = "skid_release.json"
PINNED = "Install/Content/Bench/Court/Skid/M_PlateScuff.uasset"
# skid_import.run's graph: (expression, output, material property). The constant's value is SPECULAR.
GRAPH = (("VertexColor", "", "MP_BASE_COLOR"), ("VertexColor", "A", "MP_ROUGHNESS"), ("Constant", "", "MP_SPECULAR"))
SPECULAR = 0.19

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def log(text):
    unreal.log(f"CONTENTION plate marks: {text}")


def main_checkout():
    """The main checkout's root (a lane worktree's own Saved/ has no Court packs); this repo without git."""
    try:
        common = subprocess.run(["git", "-C", HERE, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return Path(REPO)
    common = Path(common)
    return common.parent if common.name == ".git" else Path(REPO)


def check_pack():
    """The release pins exactly the one material, and the staged file is that one. Raises before anything is written."""
    with open(os.path.join(COURT, RELEASE), encoding="utf-8") as f:
        release = json.load(f)
    if not isinstance(release, dict) or list(release) != [PINNED]:
        raise SystemExit(f"{RELEASE}: expected one pin, {PINNED}; got {list(release) if isinstance(release, dict) else release!r}")
    pin = release[PINNED]
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin):
        raise SystemExit(f"{RELEASE}: {pin!r} is not a sha256")
    pack = Path(os.environ.get("CONTENTION_SKID") or main_checkout() / PACK)
    path = pack / PINNED
    if not path.is_file():
        raise SystemExit(f"{path} not found: Codex's Skid916Kit is not at {pack}")
    with open(path, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != pin:
        raise SystemExit(f"{path}: sha256 {got} is not {RELEASE}'s {pin}")
    log(f"{PINNED} matches {RELEASE} ({pin[:12]})")


def build():
    path = f"{FOLDER}/{NAME}"
    mat = unreal.load_asset(path) if eal.does_asset_exist(path) else None
    if mat is not None and not isinstance(mat, unreal.Material):
        raise SystemExit(f"{path} is a {type(mat).__name__}, not a material")
    if mat is None:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        if not mat:
            raise SystemExit(f"cannot create {path}")
        log(f"created {path}")
    else:
        mel.delete_all_material_expressions(mat)  # in place: the object stays (lesson 138)
        log(f"rebuilding {path} in place")
    # The factory's defaults (skid_import.run sets none of these): set again so an older copy cannot keep another choice.
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    tint = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -520, 0)
    glint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -286, 200)
    glint.set_editor_property("r", SPECULAR)
    nodes = {"VertexColor": tint, "Constant": glint}
    for node, port, prop in GRAPH:
        if not mel.connect_material_property(nodes[node], port, getattr(unreal.MaterialProperty, prop)):
            raise SystemExit(f"cannot bind {prop}")
    mel.recompile_material(mat)
    if not eal.save_loaded_asset(mat, False):
        raise SystemExit(f"cannot save {path}")


def check():
    path = f"{FOLDER}/{NAME}"
    mat = unreal.load_asset(path)
    if not isinstance(mat, unreal.Material):
        raise SystemExit(f"{path} is missing: run this script without CONTENTION_PLATE_MARKS_CHECK")
    if mat.get_editor_property("blend_mode") != unreal.BlendMode.BLEND_OPAQUE:
        raise SystemExit(f"{NAME} is not opaque")
    if mat.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_DEFAULT_LIT:
        raise SystemExit(f"{NAME} is not default lit")
    if mat.get_editor_property("two_sided"):
        raise SystemExit(f"{NAME} is two-sided")
    expressions = mel.get_num_material_expressions(mat)
    if expressions != 2:
        raise SystemExit(f"{NAME} has {expressions} expressions, expected 2")
    for node, port, prop in GRAPH:
        source = mel.get_material_property_input_node(mat, getattr(unreal.MaterialProperty, prop))
        kind = {"VertexColor": unreal.MaterialExpressionVertexColor, "Constant": unreal.MaterialExpressionConstant}[node]
        if not isinstance(source, kind):
            raise SystemExit(f"{NAME} {prop} is fed by {source}, expected {node}")
        output = mel.get_material_property_input_node_output_name(mat, getattr(unreal.MaterialProperty, prop))
        if output != port:
            raise SystemExit(f"{NAME} {prop} reads output {output!r}, expected {port!r}")
        if node == "Constant" and abs(source.get_editor_property("r") - SPECULAR) > 1e-6:
            raise SystemExit(f"{NAME} specular is {source.get_editor_property('r')}, expected {SPECULAR}")
    log(f"{path}: opaque, default lit, one-sided; vertex colour RGB to base colour, A to roughness, specular {SPECULAR}")


def main():
    check_pack()
    if os.environ.get("CONTENTION_PLATE_MARKS_CHECK") != "1":
        build()
    check()
    log("done")


main()
