"""Stand the sheet-method houses (#743, #744, #746) in the town-edge level at their register entries, in place of the pass-6 buildings.

Run headless from the repo root, after setup_town_edge.py has built the level:
  set CONTENTION_HOUSES=house_yellow,house_green,house_sw,house_brick_r                      (default: all four)
  UnrealEditor-Cmd.exe <repo>\\Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/place_sheet_house.py" -unattended

Each house is made in Blender (tools/art/sheet_house/build_house.py: image-model orthographic sheets on real geometry, built at the
register's true footprint, eave and ridge) and arrives as one glTF mesh with a material slot per surface: it is imported, never rebuilt
here. Its own frame: x along the ridge, the long wall at -y, ground at z = 0, centred on the footprint, scale 1. This script only places
it: the register's footprint centre and the yaw that turns the model's front (the long wall, or the end wall when the spec says
`"front": "end"`) to the register's facing_deg; the tag `reg:<id>` so Contention.IdCapture still finds it. Materials are ours (the sheet,
as generated (gain 1.0, saturation 1.0: #748), the normal map from the height sheet, rough plaster); the importer's stay unused. The level's other
actors are not touched; running the script again replaces its own actors and imports.
Prints per house the triangle count and material sections, and the estimated texture memory (BC7 colour + BC5 normal with mips).
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402
import sheet_house_rules as rules  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(HERE, "town_edge_plan.json")
SPECS = os.path.join(HERE, "..", "art", "sheet_house", "specs")
WORK = os.environ.get("CONTENTION_HOUSE_WORK", "D:/Contention/work/746")      # <WORK>/glb/<id>.glb from build_house.py, <WORK>/maps/<id>/<sheet>_n.png from sheet_house_maps.py
MAP_PATH = "/Game/Maps/TownEdge"
HOUSES = rules.parse_houses(os.environ.get("CONTENTION_HOUSES", "house_yellow,house_green,house_sw,house_brick_r"))
TEXTURED = ("long", "end", "roof", "chimney")
FLAT_ROUGH = {"gutter": 0.5, "pipe": 0.5}       # roughness of the Blender model's flat materials; the rest 0.85 (their colour comes from the spec's "trim")
FLAT_EXTRA = {"sill": (0.30, 0.29, 0.27)}       # flat materials the builder makes that are not in the spec's trim
eal = unreal.EditorAssetLibrary


def import_glb(house, directory):
    glb = f"{WORK}/glb/{house}.glb"
    if not os.path.isfile(glb):
        raise RuntimeError(f"no model at {glb}")
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", glb)
    t.set_editor_property("destination_path", directory)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", True)
    t.set_editor_property("replace_existing", True)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    paths = [str(p) for p in t.get_editor_property("imported_object_paths")]
    print(f"CONTENTION house import: {len(paths)} objects: {paths}")
    meshes = [a for a in (unreal.load_asset(p) for p in paths) if isinstance(a, unreal.StaticMesh)]      # this import's own objects, not the folder
    if len(meshes) != 1:
        raise RuntimeError(f"expected one static mesh from {glb}, got {len(meshes)}")
    return meshes[0]


def prepare(sm, house, spec, directory):
    """Nanite on, and our materials in place of the importer's: the sheet as generated, the height-derived normal, rough plaster;
    flat colours for the trim. The roof sheet is mirrored where a plane is larger than it. The importer's own materials stay unused."""
    nanite = sm.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", True)
    sm.set_editor_property("nanite_settings", nanite)
    mirror = {"roof": True}
    normals = {name: import_normal(house, name, directory, mirror.get(name, False)) for name in TEXTURED}
    colours = {name: unreal.load_asset(f"{directory}/{house}/Textures/{name}") for name in TEXTURED}
    missing = [n for n, t in colours.items() if t is None]
    if missing:
        raise RuntimeError(f"the glTF import made no colour texture for {missing} under {directory}/{house}/Textures: the importer's layout changed")
    for name in mirror:
        level_rig.setp(colours[name], address_x=unreal.TextureAddress.TA_MIRROR, address_y=unreal.TextureAddress.TA_MIRROR)
    master, flat_master = build_masters(colours["long"], normals["long"], directory)
    mel = unreal.MaterialEditingLibrary
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    flat = {k: tuple(v) for k, v in spec["trim"].items()}
    flat.update(FLAT_EXTRA)
    names = [str(m.get_editor_property("material_slot_name")) for m in sm.get_editor_property("static_materials")]
    for i, name in enumerate(names):
        if eal.does_asset_exist(f"{directory}/MI/MI_Sheet_{name}"):
            eal.delete_asset(f"{directory}/MI/MI_Sheet_{name}")
        mi = tools.create_asset("MI_Sheet_" + name, directory + "/MI", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        if name in TEXTURED:
            mi.set_editor_property("parent", master)
            mel.set_material_instance_texture_parameter_value(mi, "BC", colours[name])
            mel.set_material_instance_texture_parameter_value(mi, "N", normals[name])
            # The sheet as generated (#748): gain 1.0, saturation 1.0. The spec's per-sheet gain and saturation (#746) were an albedo multiplier tuned until shaded
            # pixels matched the target, which compensates for the light and is forbidden (photoreal-art "Forbidden"); they stay in the spec file, unused.
            mel.set_material_instance_vector_parameter_value(mi, "Gain", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
            mel.set_material_instance_scalar_parameter_value(mi, "Sat", 1.0)
            mel.set_material_instance_scalar_parameter_value(mi, "Rough", 0.92 if name == "roof" else 0.9)
        elif name in flat:
            mi.set_editor_property("parent", flat_master)
            col = flat[name]
            mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(col[0], col[1], col[2], 1.0))
            mel.set_material_instance_scalar_parameter_value(mi, "Rough", FLAT_ROUGH.get(name, 0.85))
        else:
            raise RuntimeError(f"material slot {name!r} of {house} has no rule here")
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
        sm.set_material(i, mi)
    eal.save_loaded_asset(sm)
    print(f"CONTENTION house materials: {house} slots {names}, gain 1.0 and saturation 1.0 on every sheet (the spec's gain and sat are not applied)")
    return normals, colours


def import_normal(house, name, directory, mirror):
    path = f"{WORK}/maps/{house}/{name}_n.png"
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", path)
    t.set_editor_property("destination_path", directory + "/Tex")
    t.set_editor_property("destination_name", f"T_Sheet_{name}_N")
    t.set_editor_property("automated", True)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = unreal.load_asset(f"{directory}/Tex/T_Sheet_{name}_N")
    if tex is None:
        raise RuntimeError(f"no normal map {path} (run tools/unreal/sheet_house_maps.py --spec)")
    level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False)
    if mirror:
        level_rig.setp(tex, address_x=unreal.TextureAddress.TA_MIRROR, address_y=unreal.TextureAddress.TA_MIRROR)
    eal.save_loaded_asset(tex)
    return tex


def build_masters(default_bc, default_n, directory):
    """M_SheetHouse (BC, N, Gain as a colour, Rough) and M_SheetFlat (Color, Rough): two-sided, Nanite-compatible, no specular tricks."""
    import town_edge_surfaces as SF
    mel = unreal.MaterialEditingLibrary
    saved_dir, SF.DIR = SF.DIR, directory       # the surface helpers write to SF.DIR; keep this house's assets in its own folder, restored below
    eal.make_directory(directory + "/MI")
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
                luma = (g.n(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.2126, 0.7152, 0.0722, 1.0)), "")
                grey = g.op(unreal.MaterialExpressionDotProduct, A=(bc, "RGB"), B=luma)          # the sheet's brightness as a grey
                coloured = g.lerp(grey, (bc, "RGB"), g.scalar("Sat", 1.0))                    # Sat 1 keeps the sheet's colour, 0 is grey
                col = g.mul(coloured, g.vec("Gain", (0.6, 0.6, 0.6, 1.0)))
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


def texture_memory_mb(textures):
    """Estimated GPU memory of the house's textures: colour BC7 and normal BC5 are 1 byte a pixel, a full mip chain adds a third."""
    px = sum(t.blueprint_get_size_x() * t.blueprint_get_size_y() for t in textures)
    return px * 1.0 * 4.0 / 3.0 / (1024 * 1024)


def place(house, plan, les, actors):
    spec = rules.load_spec(SPECS, house)
    o = next(x for x in plan["objects"] if x["id"] == house)
    a, _b, c, _d = [tuple(p) for p in o["quad_world"]]
    centre = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
    # the model's front normal is -y (the long wall) or -x (the end wall); the register's facing_deg is the direction the front looks, in
    # sim degrees counter-clockwise from east: the model is turned by facing + 90 (long wall) or facing + 180 (end wall)
    turn = rules.model_turn(o["facing_deg"], spec["front"])
    print(f"CONTENTION house placement: {house} centre {centre}, facing {o['facing_deg']:.1f}, model turned {turn:.1f} deg (sim), footprint {spec['L']} x {spec['W']}")
    directory = f"/Game/TownEdge/House746/{house}"
    tag = f"reg:{house}"
    for act in actors.get_all_level_actors():
        if tag in [str(t) for t in act.get_editor_property("tags")] or act.get_actor_label() == house + "_sheet":
            print(f"CONTENTION house: removing {act.get_actor_label()}")
            actors.destroy_actor(act)
    sm = import_glb(house, directory)            # after the old actor is gone: nothing in the level references the mesh being replaced
    normals, colours = prepare(sm, house, spec, directory)
    tris = sm.get_static_mesh_description(0).get_triangle_count()
    mats = sm.get_editor_property("static_materials")
    box = sm.get_bounds()
    print(f"CONTENTION house mesh: {house} {tris} triangles, {len(mats)} material sections, bounds origin {box.origin} extent {box.box_extent}")
    sizes = {n: (t.blueprint_get_size_x(), t.blueprint_get_size_y()) for n, t in colours.items()}
    print(f"CONTENTION house textures: {house} {sizes}, about {texture_memory_mb(list(colours.values()) + list(normals.values())):.1f} MB (BC7 colour + BC5 normal, mips)")
    # sim (x east, y north, metres) to world: x * 100, -y * 100; the yaw of an anticlockwise sim angle is clockwise in the engine
    actor = level_rig.spawn(unreal.StaticMeshActor, (centre[0] * 100.0, -centre[1] * 100.0, 0.0), (0, 0, -turn))
    actor.set_actor_label(house + "_sheet")
    comp = actor.static_mesh_component
    comp.set_static_mesh(sm)
    comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    actor.set_editor_property("tags", [unreal.Name(tag)])


def check_inputs(plan):
    """Every house's spec, register entry, model and normal maps, before the level is touched: a missing file stops the run with the level as it was."""
    for house in HOUSES:
        rules.load_spec(SPECS, house)
        if not any(x["id"] == house for x in plan["objects"]):
            raise RuntimeError(f"{house} is not in the register {PLAN}")
        files = [f"{WORK}/glb/{house}.glb"] + [f"{WORK}/maps/{house}/{name}_n.png" for name in TEXTURED]
        missing = [f for f in files if not os.path.isfile(f)]
        if missing:
            raise RuntimeError(f"{house}: missing {missing} (build_house.py, sheet_house_maps.py)")


def main():
    with open(PLAN, encoding="utf-8") as f:
        plan = json.load(f)
    check_inputs(plan)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(MAP_PATH):
        raise RuntimeError(f"cannot load {MAP_PATH}")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for house in HOUSES:
        place(house, plan, les, actors)
    if not les.save_current_level():
        raise RuntimeError("cannot save the level")
    print("CONTENTION house placed and the level saved: " + ", ".join(HOUSES))


main()
