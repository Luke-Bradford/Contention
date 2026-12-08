"""Build the look-dev level (#461) by script (CLAUDE.md rule 5): a flat pad under the battle map's lighting, and
nothing else. Model, pose and material checks run here instead of loading a battle (tools/unreal/ContentionCapture.ps1,
-LookDev), so a check starts in seconds and costs a fraction of the memory.

Run headless from the repo root (no CC0 textures needed):
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/setup_lookdev_map.py" -unattended

Creates, under /Game (Content/ lives in Perforce, never git):
  /Game/Environment/LookDev/M_LookDevPad   neutral mid-grey ground with a 1 m grid and heavier 10 m lines (world
                                           aligned), so a model's size can be read off the ground it stands on.
  /Game/Maps/LookDev                       the pad (2 km square, top at z = 0, centred on the sim origin) and the
                                           overcast rig of level_rig.OVERCAST, the same as the battle map's.
The level belongs to this script: every run removes all its actors and respawns them.

In the game, start it with the map id `lookdev` (an empty sim world: no map file, no forces):
  UnrealEditor.exe Contention.uproject /Game/Maps/LookDev -game -ContentionBattle -ContentionMap=lookdev
then `Contention.LookDev 0 0` stands every unit model on the pad (soldiers along +x from the origin, vehicle rows to
the north), and `Contention.Order spawn <unit> <player> <x> <y>` stages live squads.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder: the lighting rig shared with setup_battle_map.py)

PAD_DIR = "/Game/Environment/LookDev"
MAP_PATH = "/Game/Maps/LookDev"
PAD = {
    "size_m": 2000.0,       # square; the RTS camera at 150 m sees ~400 m of it
    # About as dark as the battle map's ground: the exposure is automatic, so the ground sets how bright a model on it
    # is shown. A paler pad (0.18 was tried) darkens every model against a near-white floor.
    "albedo": 0.10,
    "line_albedo": 0.055,
    "roughness": 0.85,
    "line_m": 0.03,         # 1 m grid line width
    "major_line_m": 0.10,   # 10 m grid line width
    "grid_fade_m": (40.0, 90.0),  # the 1 m lines fade out over this camera distance (no shimmer from 150 m)
}

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def build_pad_material():
    path = f"{PAD_DIR}/M_LookDevPad"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset("M_LookDevPad", PAD_DIR, unreal.Material, unreal.MaterialFactoryNew())
    # One custom node: the grid in world metres, with line widths widened to the pixel footprint so thin lines fade
    # instead of aliasing.
    wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -900, 0)
    depth = mel.create_material_expression(mat, unreal.MaterialExpressionPixelDepth, -900, 200)
    grid = mel.create_material_expression(mat, unreal.MaterialExpressionCustom, -600, 0)
    fade0, fade1 = PAD["grid_fade_m"]
    code = (
        "float2 m = WorldPos.xy * 0.01;\n"
        "float2 w = max(fwidth(m), 1e-4);\n"
        "float2 d1 = abs(frac(m + 0.5) - 0.5);\n"
        "float2 d10 = abs(frac(m * 0.1 + 0.5) - 0.5) * 10.0;\n"
        f"float2 l1 = 1.0 - smoothstep({PAD['line_m'] * 0.5}, {PAD['line_m'] * 0.5} + w, d1);\n"
        f"float2 l10 = 1.0 - smoothstep({PAD['major_line_m'] * 0.5}, {PAD['major_line_m'] * 0.5} + w, d10);\n"
        f"float near = 1.0 - saturate((Depth * 0.01 - {fade0}) / {fade1 - fade0});\n"
        "return max(max(l1.x, l1.y) * near, max(l10.x, l10.y));\n"
    )
    inputs = []
    for name in ("WorldPos", "Depth"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        inputs.append(ci)
    level_rig.setp(grid, code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1, inputs=inputs,
                   description="LookDevGrid")
    for src, pin in ((wp, "WorldPos"), (depth, "Depth")):
        if not mel.connect_material_expressions(src, "", grid, pin):
            raise RuntimeError(f"cannot connect {pin}")
    lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -300, 0)
    level_rig.setp(lerp, const_a=PAD["albedo"], const_b=PAD["line_albedo"])
    if not mel.connect_material_expressions(grid, "", lerp, "Alpha"):
        raise RuntimeError("cannot connect the grid")
    mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 200)
    level_rig.setp(rough, r=PAD["roughness"])
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def build_map(pad_material):
    level_rig.open_empty_level(MAP_PATH)
    level_rig.spawn_lighting(level_rig.OVERCAST)
    # The pad: the engine cube (1 m, with collision: the camera and the look-dev lineup find the ground by a trace),
    # scaled flat, top face at z = 0.
    pad = level_rig.spawn(unreal.StaticMeshActor, (0, 0, -50))
    pad.set_actor_label("LookDevPad")
    smc = pad.static_mesh_component
    smc.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    smc.set_material(0, pad_material)
    pad.set_actor_scale3d(unreal.Vector(PAD["size_m"], PAD["size_m"], 1.0))
    level_rig.spawn(unreal.PlayerStart, (0, 0, 200))
    level_rig.save_level(MAP_PATH)


build_map(build_pad_material())
print("CONTENTION look-dev map ready:", MAP_PATH)
