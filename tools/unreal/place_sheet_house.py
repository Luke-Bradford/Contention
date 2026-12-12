"""Stand the sheet-method house (#743, #744) in the town-edge level at house_yellow, in place of the pass-6 building.

Run headless from the repo root, after setup_town_edge.py has built the level:
  set CONTENTION_HOUSE_GLB=D:/Contention/work/744/asset/house_yellow.glb          (default)
  UnrealEditor-Cmd.exe <repo>\\Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/place_sheet_house.py" -unattended

The model is made in Blender (D:/Contention/work/744/build_house.py: image-model orthographic sheets on real geometry) and arrives as one glTF
mesh with a material slot per surface: it is imported, never rebuilt here. Its own frame: x along the long side, the front wall at -y, ground at
z = 0, centred on the footprint. This script only places it: the register's footprint centre, the long side along the footprint's first edge (the
register's facing_deg says which way the front looks), a scale that fits the footprint's width and depth (uniform in z), the tag `reg:house_yellow`
so Contention.IdCapture still finds it. The level's other actors are not touched; running the script again replaces its own actor and import.
Prints the triangle count and the material sections of the house (numbers the PR reports; the texture memory is estimated from the sheets' sizes).
"""
import json
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "town_edge_plan.json")
GLB = os.environ.get("CONTENTION_HOUSE_GLB", "D:/Contention/work/744/asset/house_yellow.glb")
DIR = "/Game/TownEdge/House744"
MAP_PATH = "/Game/Maps/TownEdge"
ID = "house_yellow"
MODEL_SIZE = (11.6, 8.4)        # the model's long side and depth in metres (build_house.py: L, W; the eave overhang is on top of these; sheet_house_maps.SHEETS has the same widths: keep them equal)
YAW_BASE = float(os.environ.get("CONTENTION_HOUSE_YAW_BASE", "0"))   # extra yaw if the importer turns the model (measured: the glTF import keeps x as the long axis, so 0)
GAIN = float(os.environ.get("CONTENTION_HOUSE_GAIN", "0.6"))         # albedo multiplier on the sheets (they are photographs of lit walls: the scene lights them again)
MAPS = os.environ.get("CONTENTION_HOUSE_MAPS", "D:/Contention/work/744/maps")      # normal maps from tools/unreal/sheet_house_maps.py
TEXTURED = ("front", "gable", "roof", "chimney")
FLAT = {"gutter": ((0.16, 0.16, 0.155), 0.45), "fascia": ((0.09, 0.07, 0.06), 0.8), "cap": ((0.07, 0.065, 0.06), 0.8),
        "ridge": ((0.16, 0.13, 0.115), 0.9), "pipe": ((0.13, 0.115, 0.10), 0.5)}    # the Blender model's flat materials (linear colour, roughness)
eal = unreal.EditorAssetLibrary


def import_glb():
    if not os.path.isfile(GLB):
        raise RuntimeError(f"no model at {GLB}")
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", GLB)
    t.set_editor_property("destination_path", DIR)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", True)
    t.set_editor_property("replace_existing", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    paths = [str(p) for p in t.get_editor_property("imported_object_paths")]
    print(f"CONTENTION house import: {len(paths)} objects: {paths}")
    meshes = [a for a in (unreal.load_asset(p) for p in paths) if isinstance(a, unreal.StaticMesh)]      # this import's own objects, not the folder
    if len(meshes) != 1:
        raise RuntimeError(f"expected one static mesh from {GLB}, got {len(meshes)}")
    return meshes[0]


def prepare(sm):
    """Nanite on (the roof is a dense displaced grid), and our materials in place of the importer's: the sheet as base colour times a gain, the
    height-derived normal, rough plaster; flat colours for the trim. The importer's own materials stay in the folder, unused."""
    nanite = sm.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", True)
    sm.set_editor_property("nanite_settings", nanite)
    normals = {name: import_normal(name) for name in TEXTURED}
    colours = {name: unreal.load_asset(f"{DIR}/house_yellow/Textures/{name}") for name in TEXTURED}
    missing = [n for n, t in colours.items() if t is None]
    if missing:
        raise RuntimeError(f"the glTF import made no colour texture for {missing} under {DIR}/house_yellow/Textures: the importer's layout changed")
    master, flat_master = build_masters(colours["front"], normals["front"])
    mel = unreal.MaterialEditingLibrary
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    names = [str(m.get_editor_property("material_slot_name")) for m in sm.get_editor_property("static_materials")]
    for i, name in enumerate(names):
        if eal.does_asset_exist(f"{DIR}/MI/MI_Sheet_{name}"):
            eal.delete_asset(f"{DIR}/MI/MI_Sheet_{name}")
        mi = tools.create_asset("MI_Sheet_" + name, DIR + "/MI", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        if name in TEXTURED:
            mi.set_editor_property("parent", master)
            mel.set_material_instance_texture_parameter_value(mi, "BC", colours[name])
            mel.set_material_instance_texture_parameter_value(mi, "N", normals[name])
            mel.set_material_instance_scalar_parameter_value(mi, "Gain", GAIN)
            mel.set_material_instance_scalar_parameter_value(mi, "Rough", 0.92 if name == "roof" else 0.9)
        elif name in FLAT:
            mi.set_editor_property("parent", flat_master)
            col, rough = FLAT[name]
            mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(col[0], col[1], col[2], 1.0))
            mel.set_material_instance_scalar_parameter_value(mi, "Rough", rough)
        else:
            raise RuntimeError(f"material slot {name!r} of the house has no rule here")
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
        sm.set_material(i, mi)
    eal.save_loaded_asset(sm)
    print(f"CONTENTION house materials: slots {names}, gain {GAIN}")


def import_normal(name):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", f"{MAPS}/{name}_n.png")
    t.set_editor_property("destination_path", DIR + "/Tex")
    t.set_editor_property("destination_name", f"T_Sheet_{name}_N")
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = unreal.load_asset(f"{DIR}/Tex/T_Sheet_{name}_N")
    if tex is None:
        raise RuntimeError(f"no normal map for {name} in {MAPS} (run tools/unreal/sheet_house_maps.py)")
    level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False)
    eal.save_loaded_asset(tex)
    return tex


def build_masters(default_bc, default_n):
    """M_SheetHouse (BC, N, Gain, Rough) and M_SheetFlat (Color, Rough): two-sided, Nanite-compatible, no specular tricks."""
    import town_edge_surfaces as SF
    mel = unreal.MaterialEditingLibrary
    saved_dir, SF.DIR = SF.DIR, DIR            # the surface helpers write to SF.DIR; keep this house's assets in its own folder, restored below
    eal.make_directory(DIR + "/MI")
    out = []
    try:
        for name in ("M_SheetHouse", "M_SheetFlat"):
            mat = SF.new_material(name)
            level_rig.setp(mat, two_sided=True, used_with_nanite=True)
            g = SF.G(mat)
            if name == "M_SheetHouse":
                uv = (g.n(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0), "")
                bc = g.tex("BC", SF.SAMPLER.SAMPLERTYPE_COLOR, default_bc, uv)
                n = g.tex("N", SF.SAMPLER.SAMPLERTYPE_NORMAL, default_n, uv)
                col = g.mul((bc, "RGB"), g.scalar("Gain", 0.6))
                mel.connect_material_property(n, "", unreal.MaterialProperty.MP_NORMAL)
            else:
                col = g.vec("Color", (0.2, 0.2, 0.2, 1.0))
            rough = g.scalar("Rough", 0.9)
            mel.connect_material_property(col[0], col[1], unreal.MaterialProperty.MP_BASE_COLOR)
            mel.connect_material_property(rough[0], rough[1], unreal.MaterialProperty.MP_ROUGHNESS)
            SF.finish(mat)
            out.append(mat)
    finally:
        SF.DIR = saved_dir
    return out


def main():
    with open(PLAN, encoding="utf-8") as f:
        plan = json.load(f)
    o = next(x for x in plan["objects"] if x["id"] == ID)
    a, b, c, _d = [tuple(p) for p in o["quad_world"]]
    centre = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
    ab = (b[0] - a[0], b[1] - a[1])
    bc = (c[0] - b[0], c[1] - b[1])
    lu, lw = math.hypot(*ab), math.hypot(*bc)
    theta = math.degrees(math.atan2(ab[1], ab[0]))          # sim angle (counter-clockwise from east) of the long axis
    sx, sy = lu / MODEL_SIZE[0], lw / MODEL_SIZE[1]
    print(f"CONTENTION house placement: centre {centre}, long axis {theta:.1f} deg (sim), scale x {sx:.3f} y {sy:.3f}")

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(MAP_PATH):
        raise RuntimeError(f"cannot load {MAP_PATH}")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    tag = f"reg:{ID}"
    for act in actors.get_all_level_actors():
        if tag in [str(t) for t in act.get_editor_property("tags")] or act.get_actor_label() == ID + "_sheet":
            print(f"CONTENTION house: removing {act.get_actor_label()}")
            actors.destroy_actor(act)
    sm = import_glb()            # after the old actor is gone: nothing in the level references the mesh being replaced
    prepare(sm)
    tris = sm.get_static_mesh_description(0).get_triangle_count()
    mats = sm.get_editor_property("static_materials")
    box = sm.get_bounds()
    print(f"CONTENTION house mesh: {tris} triangles, {len(mats)} material sections, bounds origin {box.origin} extent {box.box_extent}")
    # sim (x east, y north, metres) to world: x * 100, -y * 100; the yaw of an anticlockwise sim angle is clockwise in the engine
    actor = level_rig.spawn(unreal.StaticMeshActor, (centre[0] * 100.0, -centre[1] * 100.0, 0.0), (0, 0, -theta + YAW_BASE))
    actor.set_actor_label(ID + "_sheet")
    comp = actor.static_mesh_component
    comp.set_static_mesh(sm)
    actor.set_actor_scale3d(unreal.Vector(sx, sy, 1.0))
    comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    actor.set_editor_property("tags", [unreal.Name(tag)])
    if not les.save_current_level():
        raise RuntimeError("cannot save the level")
    print("CONTENTION house placed and the level saved")


main()
