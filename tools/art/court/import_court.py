"""Unreal commandlet. Build only the Court comparison maps and /Game/Bench/Court assets."""
import hashlib
import json
import os
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "unreal")]
import block  # noqa: E402
import level_rig as rig  # noqa: E402
import scene_light  # noqa: E402
from town_edge_surfaces import G, finish  # noqa: E402

ROOT = "/Game/Bench/Court"
OUT = HERE.parents[2] / "Saved" / "Court"
CC0 = Path(os.getenv("CONTENTION_CC0", r"D:\Contention\tools\cc0\ambientcg"))
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LIB = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
ST = unreal.MaterialSamplerType
MP = unreal.MaterialProperty


def ingest(path, name, options=None):
    if not path.is_file():
        raise FileNotFoundError(path)
    task = unreal.AssetImportTask()
    rig.setp(task, filename=str(path), destination_path=ROOT, destination_name=name,
             automated=True, replace_existing=True, save=False)
    if options:
        task.set_editor_property("options", options)
    TOOLS.import_asset_tasks([task])
    assets = task.get_objects()
    if len(assets) != 1 or assets[0].get_name() != name:
        raise RuntimeError(f"unexpected result importing {path}: {assets}")
    return assets[0]


def texture(source, kind):
    name = f"T_{source}_{kind}"
    asset = f"{ROOT}/{name}"
    if LIB.does_asset_exist(asset):
        return unreal.load_asset(asset)
    tex = ingest(CC0 / source / f"{source}_2K-JPG_{kind}.jpg", name)
    if kind == "Color":
        rig.setp(tex, srgb=True)
    else:
        mode = unreal.TextureCompressionSettings
        rig.setp(tex, srgb=False, compression_settings=mode.TC_NORMALMAP if kind == "NormalDX" else mode.TC_MASKS)
    LIB.save_loaded_asset(tex)
    return tex


def material(name, maps, treatment=None):
    source, _, tint, roughness, metal = block.SURFACES[name]
    label = f"M_Court_{name}"
    asset = f"{ROOT}/{label}"
    if LIB.does_asset_exist(asset):
        mat = unreal.load_asset(asset)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(label, ROOT, unreal.Material, unreal.MaterialFactoryNew())
    g = G(mat)

    def connect(pin, prop):
        if not MEL.connect_material_property(*pin, prop):
            raise RuntimeError(f"{name}: failed to connect {prop}")

    colour = g.vec("Tint", (*tint, 1.0))
    rough = g.scalar("Roughness", roughness)
    if source:
        uv = g.n(unreal.MaterialExpressionTextureCoordinate), ""

        def sample(key, sampler, channel):
            return g.tex(key, sampler, maps[source, key], uv), channel

        albedo = sample("Color", ST.SAMPLERTYPE_COLOR, "RGB")
        colour = g.mul(colour, albedo)
        if name in ("Grass", "Brick", "Paving", "Road", "Zinc"):
            # Shift scale in metric UVs. Break the repeating paving/soil pattern
            # without changing brick courses, road markings or sheet centres.
            def macro(period, label):
                coords = g.mul(uv, block.SURFACES[name][1] / period)
                tex = g.tex(label, ST.SAMPLERTYPE_COLOR, maps["Concrete042A", "Color"], coords)
                return g.sat(g.mul(g.add((tex, "R"), -.085), 13))

            patch = macro(11.7, "Wear")
            scale = g.lerp(g.const(.73), g.const(1.17), patch)
            colour = g.mul(colour, scale)
            if name == "Grass":
                edge = macro(24.6, "Dry")
                dirt = g.tex("Soil", ST.SAMPLERTYPE_COLOR, maps["Ground108", "Color"], g.mul(uv, 1.72))
                colour = g.lerp(colour, g.mul((dirt, "RGB"), .51), g.sat(g.add(g.mul(edge, .94), .07)))
            if name == "Brick":
                # Use the scan's relief to keep lime mortar pale in the lower joints.
                relief = sample("Displacement", ST.SAMPLERTYPE_MASKS, "R")
                mortar = g.sat(g.mul(g.add(g.mul(relief, -1), .39), 5))
                colour = g.lerp(colour, g.mul((albedo[0], "G"), .52), g.mul(mortar, .72))
        rough = g.mul(rough, sample("Roughness", ST.SAMPLERTYPE_MASKS, "R"))
        connect(sample("NormalDX", ST.SAMPLERTYPE_NORMAL, "RGB"), MP.MP_NORMAL)
        if (source, "AmbientOcclusion") in maps:
            connect(sample("AmbientOcclusion", ST.SAMPLERTYPE_MASKS, "R"), MP.MP_AMBIENT_OCCLUSION)
    if treatment:
        colour, rough = treatment(name, maps, g, colour, rough)
        rig.setp(mat, used_with_nanite=True)
    connect(colour, MP.MP_BASE_COLOR)
    if name == "Grass":
        # The scan includes wet patches. This winter verge has no standing water.
        rough = g.lerp(rough, g.const(.94), .9)
        connect(g.const(.17), MP.MP_SPECULAR)
    connect(rough, MP.MP_ROUGHNESS)
    connect(g.scalar("Metallic", metal), MP.MP_METALLIC)
    finish(mat)
    return mat


def mesh(name, spec, materials, nanite=False, bind=None):
    ui = unreal.FbxImportUI()
    rig.setp(ui, import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False,
             import_animations=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH)
    rig.setp(ui.static_mesh_import_data, combine_meshes=True, generate_lightmap_u_vs=False, auto_generate_collision=False,
             normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    sm = ingest(OUT / f"{name}.fbx", name, ui)
    if bind:
        bind(sm, spec, materials)
    else:
        slots = [str(s.material_slot_name) for s in sm.static_materials]
        if sorted(slots) != sorted(spec["slots"]):
            raise RuntimeError(f"slot mismatch on {name}: {slots}")
        for i, slot in enumerate(slots):
            sm.set_material(i, materials[slot])
    bounds = sm.get_bounding_box()
    size = bounds.max - bounds.min
    dims = [size.x, size.y, size.z]
    tris = sm.get_num_triangles(0)
    unreal.log(f"Court: {name} {dims} cm, {tris} triangles. Min {bounds.min} max {bounds.max}")
    # Unreal reports the fallback mesh on a Nanite reimport. Full source
    # triangle counts are verified on the FBX by verify_proof.py.
    fallback = sm.get_editor_property("nanite_settings").enabled
    if (any(abs(a - b*100) > 1 for a, b in zip(dims, spec["size"])) or
            tris <= 0 or (not fallback and tris < .99 * spec["triangles"])):
        raise RuntimeError(f"{name} lost scale or geometry on import")
    if nanite:
        settings = sm.get_editor_property("nanite_settings")
        settings.enabled = True
        sm.set_editor_property("nanite_settings",settings)
    LIB.save_loaded_asset(sm)
    return sm


def place(sm, x=0, y=0, z=0, yaw=0, scale=1):
    if not sm:
        raise RuntimeError("missing static mesh")
    actor = rig.spawn(unreal.StaticMeshActor, (x*100, -y*100, z*100), (0, 0, yaw))
    actor.static_mesh_component.set_static_mesh(sm)
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    return actor


def control(reference):
    """Freeze A's mesh and instance overrides. Only the copies opt into Nanite usage."""
    original = unreal.load_asset(reference)
    slots = [s.material_interface for s in original.static_materials]
    parents = [mi.get_editor_property("parent") for mi in slots]
    # Reuse a capture copy only while all source packages are identical.
    digest = hashlib.sha256()
    for asset in [original, *slots, *parents]:
        relative = asset.get_path_name().split(".")[0].removeprefix("/Game/")
        digest.update((HERE.parents[2] / "Content" / (relative+".uasset")).read_bytes())
    dest = ROOT + "/Control_" + digest.hexdigest()[:12]

    def copy(asset):
        path = dest + "/" + asset.get_name()
        if LIB.does_asset_exist(path):
            return unreal.load_asset(path)
        duplicate = LIB.duplicate_asset(asset.get_path_name(), path)
        if not duplicate:
            raise RuntimeError(f"could not copy {asset.get_name()}")
        return duplicate

    sm = copy(original)
    masters = {}
    for i, (mi, parent) in enumerate(zip(slots, parents)):
        key = parent.get_path_name()
        if key not in masters:
            mat = copy(parent)
            rig.setp(mat, used_with_nanite=True)
            finish(mat)
            masters[key] = mat
        instance = copy(mi)
        MEL.set_material_instance_parent(instance, masters[key])
        MEL.update_material_instance(instance)
        LIB.save_loaded_asset(instance)
        sm.set_material(i, instance)
    LIB.save_loaded_asset(sm)
    unreal.log(f"Court: Building A control {dest}, {len(slots)} slots, {len(masters)} parents")
    return sm


def level(name, street, house, baseline=False, dress=None):
    path = f"/Game/Maps/{name}"
    rig.open_empty_level(path)
    rig.spawn_lighting(dict(rig.OVERCAST, clouds=False, film_toe=.42))
    scene_light.apply_preset("lowsun", sun=100000, sky=2.35 if dress else 1.6, pitch=-37, yaw=-52,
                             angle=2.5 if dress else .53, ev=12.1 if dress else 12.2,
                             mie=.58, mieabs=.06, mieaniso=.55, fog=.018, fogr=0, fogg=0, fogb=0)
    place(street)
    bounds = house.get_bounding_box()
    centre = (bounds.min + bounds.max)*.5
    place(house, -centre.x/100, centre.y/100, -bounds.min.z/100 if baseline else 0)
    # Existing winter street trees provide the same scale cues for both shots.
    trees = [("maple", -14, -5, 13, 67), ("maple_young", 14, -4, 9, 49),
             ("poplar", 15, 10, 18, 115), ("poplar", 15.4, 15, 16, -7),
             ("maple", -7, 15, 14, 174), ("maple", 5, 22, 15, 240),
             ("poplar", -15, 6, 17, 50), ("maple", -24, -25, 12, 26)]
    for i in range(28):
        trees.append((("maple", "poplar", "maple_young")[i%3], i*4-54, 40+(i*11)%13, 12+(i*3)%10, i*137))
    for i in range(15):
        y = i*5-27
        if -24 < y < -6 or 30 < y < 38:
            continue
        for s in (-1, 1):
            trees.append((("poplar", "maple")[i%2], s*(28+(i*3)%8), y, 12+(i*7)%11, i*97))
    if dress:
        trees = dress(trees[:8])
    for kind, x, y, h, yaw in trees:
        tree = f"winter_{kind}"
        model = f"/Game/Environment/Street/Assets/{tree}/{tree}/StaticMeshes/SM_{tree}"
        if LIB.does_asset_exist(model):
            sm = unreal.load_asset(model)
            b = sm.get_bounding_box()
            scale = h*100/(b.max.z-b.min.z)
            actor = place(sm, x, y, -.09-b.min.z*scale/100, yaw, scale)
            actor.static_mesh_component.set_material(0, unreal.load_asset(f"/Game/Environment/Street/M_StreetOverride_{tree}"))
    for car, x, y, yaw, height in (("estate_parked_silver", -8.3, -12, 1, -.146),
                                    ("saloon_parked", 9.65, -12.12, -2, -.146),
                                    ("saloon_parked_oxblood", -17, -12, 2, -.146),
                                    ("panel_van_parked", -21.2, 4, 89, -.026),
                                    ("hatch_parked_ivory", 21.2, 8, -91, -.026)):
        folder = f"/Game/Environment/Street/Assets/{car}"
        vehicle = f"{folder}/{car}/StaticMeshes/SM_{car}"
        if LIB.does_asset_exist(vehicle):
            sm = unreal.load_asset(vehicle)
            bounds = sm.get_bounding_box()
            actor = place(sm, x, y, height-bounds.min.z/100, yaw)
            mat = unreal.load_asset(f"{folder}/M_StreetAsset_{car}")
            for slot in range(len(sm.static_materials)):
                actor.static_mesh_component.set_material(slot, mat)
    rig.save_level(path)


def scans():
    maps = {}
    for source, *_ in block.SURFACES.values():
        if source and (source, "Color") not in maps:
            for key in ("Color", "NormalDX", "Roughness", "AmbientOcclusion"):
                if key != "AmbientOcclusion" or (CC0 / source / f"{source}_2K-JPG_{key}.jpg").exists():
                    maps[source, key] = texture(source, key)
    maps["Bricks105", "Displacement"] = texture("Bricks105", "Displacement")
    return maps


def main():
    specs = json.loads((OUT / "meshes.json").read_text(encoding="utf-8"))
    maps = scans()
    materials = {key: material(key, maps) for key in block.SURFACES}
    meshes = {key: mesh(key, spec, materials) for key, spec in specs.items()}
    street = meshes["SM_CourtStreet"]
    level("BenchmarkCourt", street, meshes["SM_Court12"])
    reference = "/Game/Bench/BuildingA/SM_BenchBuildingA"
    if LIB.does_asset_exist(reference):
        level("BenchmarkCourtA", street, control(reference), True)


if __name__ == "__main__":
    main()
