"""The autumn tree set in the engine (#733): import, materials, and the actors that stand the trees in TownEdge.

Imported by setup_town_edge.py (editor Python). The meshes are the FBX files tools/art/vegetation/autumn_set.py makes (Blender, our own
generators, rule 6): `Saved/TownEdge/trees/` by default, or the folder in CONTENTION_TREES. The leaf atlas is tools/art/vegetation/leaf_atlas.py's.

Creates under /Game/TownEdge/Trees: the meshes (StaticMesh, no collision: nothing reads a tree), T_LeafAtlas, M_TownLeaf (masked, Two Sided Foliage,
the atlas times the vertex-colour shading times a per-state tint, a per-instance brightness jitter) and M_TownBark with their instances.
Trees are not Nanite (masked leaf cards cost nearly as much as drawn ones under Nanite, vegetation.md section 4) and have no wind (static, #733).

A register tree is one StaticMeshActor tagged reg:<id>; a canopy group is one actor with an instanced component per mesh and leaf state, tagged reg:<id>
(the id capture paints every mesh component of a tagged actor in the object's flat colour); the id frame of #733 shows
ragged leaf-clump silhouettes with branches (read from the picture, not from the capture code).
"""
import json
import os

import unreal

import level_rig
import town_edge_surfaces as SF

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = "/Game/TownEdge/Trees"
TREES_OUT = os.environ.get("CONTENTION_TREES") or os.path.normpath(os.path.join(HERE, "..", "..", "Saved", "TownEdge", "trees"))
# Lit leaf colours of the target (sRGB, read from its crowns) per leaf state; the material multiplies the grey atlas (mean about 0.75) by the vertex
# shading (mean about 0.8), so the tint is the target colour as albedo over that product.
LEAF_SRGB = {"green": (104, 108, 52), "gold": (196, 150, 48), "rust": (166, 88, 44), "bare": (112, 94, 72), "conifer": (50, 64, 42), "dry": (140, 112, 58)}
LEAF_GAIN = 1.0 / 0.46
ALBEDO_GAIN = 1.06

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def load_set():
    path = os.path.join(TREES_OUT, "set.json")
    if not os.path.exists(path):
        raise RuntimeError(f"{path} is missing: run blender -b --factory-startup -P tools/art/vegetation/autumn_set.py -- --out {TREES_OUT} --atlas <leaf_atlas.png> "
                           "(python tools/art/vegetation/leaf_atlas.py makes the atlas)")
    return {m["name"]: m for m in json.load(open(path, encoding="utf-8"))["meshes"]}


def linear(srgb, gain=1.0, cap=0.9):
    """The sRGB colour as linear albedo times `gain`. A tint may be above 1 (it makes up for the atlas and the shading it multiplies): `cap` limits the largest channel
    and scales the others with it, so a bright gold stays gold and does not clip towards yellow."""
    v = [SF.srgb_to_linear(c) * ALBEDO_GAIN * gain for c in srgb]
    k = max(v) / cap if max(v) > cap else 1.0
    return [c / k for c in v]


def import_meshes(entries):
    """Import every FBX of the set into DIR; returns {name: StaticMesh}."""
    tasks = []
    for name in entries:
        ui = unreal.FbxImportUI()
        ui.set_editor_property("import_mesh", True)
        ui.set_editor_property("import_materials", False)
        ui.set_editor_property("import_textures", False)
        ui.set_editor_property("import_as_skeletal", False)
        ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
        data = ui.get_editor_property("static_mesh_import_data")
        data.set_editor_property("combine_meshes", True)
        data.set_editor_property("auto_generate_collision", False)
        data.set_editor_property("generate_lightmap_u_vs", False)
        data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        data.set_editor_property("build_nanite", False)
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(TREES_OUT, "fbx", name + ".fbx"))
        t.set_editor_property("destination_path", DIR)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", False)
        t.set_editor_property("options", ui)
        tasks.append(t)
    assets.import_asset_tasks(tasks)
    out = {}
    for name in entries:
        sm = unreal.load_asset(f"{DIR}/{name}")
        if sm is None:
            raise RuntimeError(f"import of {name}.fbx produced no static mesh")
        slots = [str(s.get_editor_property("material_slot_name")) for s in sm.get_editor_property("static_materials")]
        if not slots or not set(slots) <= {"bark", "leaf"}:       # a low mesh of a shrub has no branches left: its bark slot is gone
            raise RuntimeError(f"{name}: material slots are {slots}, expected bark and/or leaf")
        eal.save_loaded_asset(sm)
        out[name] = sm
    return out


def build_materials():
    """(bark instance, {state: leaf instance}) and the masters; the atlas is imported here."""
    atlas = SF.import_texture(os.path.join(TREES_OUT, "leaf_atlas.png"), "T_LeafAtlas", "colour")
    level_rig.setp(atlas, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP, never_stream=True)
    eal.save_loaded_asset(atlas)
    leaf = _new(f"{DIR}/M_TownLeaf")
    level_rig.setp(leaf, blend_mode=unreal.BlendMode.BLEND_MASKED, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True,
                   used_with_instanced_static_meshes=True, opacity_mask_clip_value=0.5)
    g = SF.G(leaf)
    uv = (g.n(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0), "")
    s = g.tex("Atlas", SF.SAMPLER.SAMPLERTYPE_COLOR, atlas, uv)
    vcol = (g.n(unreal.MaterialExpressionVertexColor), "")
    rnd = (g.n(unreal.MaterialExpressionPerInstanceRandom), "")
    jitter = g.add(g.mul(rnd, 0.28), 0.86)                       # 0.86 .. 1.14 brightness per tree
    tint = g.vec("Tint", (0.2, 0.2, 0.2, 1.0))
    base = g.mul(g.mul(g.mul((s, "RGB"), vcol), tint), jitter)
    mel.connect_material_property(s, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    sub = g.mul(g.mul(base, base), 1.6)                          # the colour a leaf shows when light passes through it: darker, more saturated
    mel.connect_material_property(sub[0], sub[1], unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.connect_material_property(g.const(0.72)[0], "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(base[0], base[1], unreal.MaterialProperty.MP_BASE_COLOR)
    SF.finish(leaf)
    bark = _new(f"{DIR}/M_TownBark")
    level_rig.setp(bark, used_with_instanced_static_meshes=True)
    gb = SF.G(bark)
    col = gb.vec("Color", (0.06, 0.05, 0.04, 1.0))
    mel.connect_material_property(col[0], "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(gb.const(0.85)[0], "", unreal.MaterialProperty.MP_ROUGHNESS)
    SF.finish(bark)
    inst = {state: _instance(leaf, f"MI_Leaf_{state}", Tint=linear(srgb, LEAF_GAIN, cap=2.2)) for state, srgb in LEAF_SRGB.items()}
    return _instance(bark, "MI_Bark", Color=linear((62, 50, 40))), inst


def _new(path):
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    folder, name = path.rsplit("/", 1)
    return assets.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def _instance(parent, name, **vectors):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mic = assets.create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mic.set_editor_property("parent", parent)
    for k, v in vectors.items():
        mel.set_material_instance_vector_parameter_value(mic, k, unreal.LinearColor(*v, 1.0))
    mel.update_material_instance(mic)
    eal.save_loaded_asset(mic)
    return mic


def _transform(inst):
    """inst: x, y (sim metres), z, yaw (degrees, sim), scale (sx, sy, sz). The sim-to-world map is (x, -y)."""
    return unreal.Transform(unreal.Vector(inst["x"] * 100.0, -inst["y"] * 100.0, inst.get("z", 0.0) * 100.0), unreal.Rotator(0.0, 0.0, -inst["yaw"]),
                            unreal.Vector(*inst["scale"]))


def _slot_order(sm):
    return [str(s.get_editor_property("material_slot_name")) for s in sm.get_editor_property("static_materials")]


def _set_materials(comp, sm, bark, leaf):
    for i, slot in enumerate(_slot_order(sm)):
        comp.set_material(i, bark if slot == "bark" else leaf)


def spawn_single(obj_id, inst, meshes, bark, leaves, shadow=True, tag=True):
    """One tree as a StaticMeshActor (a register tree)."""
    sm = meshes[inst["mesh"]]
    actor = level_rig.spawn(unreal.StaticMeshActor, (0, 0, 0))
    actor.set_actor_label(obj_id)
    comp = actor.static_mesh_component
    comp.set_static_mesh(sm)
    _set_materials(comp, sm, bark, leaves[inst["state"]])
    comp.set_collision_profile_name("NoCollision")
    level_rig.setp(comp, cast_shadow=shadow)
    comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    actor.set_actor_transform(_transform(inst), False, False)
    actor.set_editor_property("tags", [unreal.Name(f"reg:{obj_id}")] if tag else [])
    return actor


def spawn_group(obj_id, instances, meshes, bark, leaves, shadow=True, tag=True, cull_m=0.0):
    """A group: one actor per (mesh, leaf state), each with one instanced component (a second component made from Python does not survive on the actor: only the
    root does), all tagged reg:<id>, so the id capture paints the whole group in its colour. `instances` as spawn_single's, plus the mesh and the state."""
    by = {}
    for inst in instances:
        by.setdefault((inst["mesh"], inst["state"]), []).append(inst)
    actors = []
    for k, ((mesh, state), items) in enumerate(sorted(by.items())):
        actor = level_rig.spawn(unreal.Actor, (0, 0, 0))
        actor.set_actor_label(f"{obj_id}__{mesh}__{state}")
        comp = unreal.new_object(unreal.HierarchicalInstancedStaticMeshComponent, outer=actor, name="Crowns")
        actor.set_editor_property("root_component", comp)
        sm = meshes[mesh]
        comp.set_static_mesh(sm)
        _set_materials(comp, sm, bark, leaves[state])
        comp.set_collision_profile_name("NoCollision")
        level_rig.setp(comp, cast_shadow=shadow)
        if cull_m > 0:
            comp.set_editor_property("instance_end_cull_distance", int(cull_m * 100))
        comp.add_instances([_transform(i) for i in items], False, False)
        actor.set_editor_property("tags", [unreal.Name(f"reg:{obj_id}")] if tag else [])
        actors.append(actor)
    return actors
