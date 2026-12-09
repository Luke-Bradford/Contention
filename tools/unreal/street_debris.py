"""The look-dev street's debris (#557, kit from #574), Unreal side: heaps of broken concrete and brick, spill and stock
pieces along the kerbs, the feet of walls and the bases of damaged buildings, thicker near damage. Run from
setup_street_map.py (nothing runs on import); street_debris_plan.py (plain Python, tested) decides where, this file makes
what is placed.

The meshes are the rubble kit the art pipeline hands over (D:/build/assets-r4, imported by import_street_assets.py with
CONTENTION_STREET_MANIFEST=manifest_fragment.json), three LODs each, with their own baked material, at
/Game/Environment/Street/Assets/<id>/:
  rubble_heap_small / _medium / _large   the heaps (2, 4 and 6 m across): placed where the plan has a pile, by its size
  rubble_spill                           the flat dust and chip spill at the toes of the medium and large heaps (#583),
                                         in a darker material of its own (SPILL_TINT)
  facade_gutted, facade_collapsed        the damaged bays stood on the panel block (BAYS, #583)
  rubble_slab, _brick, _plaster, _frame_glass, _litter   the stock pieces scattered between the heaps (STOCK)
This replaces the first pass (#557): decal strips of drawn specks and small Blender chunks, which read as confetti and
were gone at 150 m.

Placement is one hierarchical instanced-mesh actor per mesh (one draw per mesh, culled by distance), tagged "StreetDebris"
so a rebuild of the debris removes exactly them. Cosmetic only (golden rule 3): nothing here has collision and no rule
reads it.
"""
import math

import unreal

import level_rig
import street_debris_plan

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
TAG = "StreetDebris"
BAY_TAG = "StreetFacadeBay"
ASSET_ROOT = "/Game/Environment/Street/Assets"
HEAPS = {"small": "rubble_heap_small", "medium": "rubble_heap_medium", "large": "rubble_heap_large"}
SPILL = "rubble_spill"
# The stock: (asset id, share of the single pieces, scale multiplier on the plan's scale). The slab is 1.6 m at scale 1:
# scattered at 0.45 it is a 70 cm fragment.
STOCK = (("rubble_slab", 0.22, 0.45), ("rubble_brick", 0.28, 1.0), ("rubble_plaster", 0.2, 1.0),
         ("rubble_frame_glass", 0.12, 0.8), ("rubble_litter", 0.18, 1.0))
BAY_MESHES = {"gutted": "facade_gutted", "collapsed": "facade_collapsed"}
KIT = sorted({*HEAPS.values(), SPILL, *(s[0] for s in STOCK), *BAY_MESHES.values()})
# The spill's baked colour is pale plates on dark ground (#582): multiplied by this (linear) it sits in the asphalt and soil.
SPILL_TINT = (0.34, 0.33, 0.31)
# The facade bays' baked colour is lighter than the panel block they stand on (its layered building material): the same
# treatment, a lighter one.
BAY_TINT = (0.6, 0.58, 0.55)
BAY_MATERIAL = "/Game/Environment/Street/M_StreetDebris_bay"
SPILL_MATERIAL = "/Game/Environment/Street/M_StreetDebris_spill"
BLOCK, BLOCK_RUBBLE_SLOT = "panel_block_a", "rubble"   # the first panel block and the slot its baked rubble disc is on
HIDDEN_MATERIAL = "/Game/Environment/Street/M_StreetDebris_hidden"
# A bay's wall stands this far out from the face it is set on, per state: the depth of its interior (the mesh's floors and
# partitions run back from the wall), less 5 cm so they do not z-fight with the face. Set flush, the building's own face
# hid the interior and the torn openings showed a flat wall behind them.
BAY_STANDOFF_M = {"gutted": 1.70, "collapsed": 4.35}
# Meshes drawn out to the far cull distance (CULL_M[1]): the ones that read at the RTS camera. The rest are small.
BIG = (*HEAPS.values(), SPILL, "rubble_slab")
CULL_M = (180.0, 320.0)    # instances fade out between this and 1.4 times it, from the camera (small, big)
SPILL_SINK_M = 0.01        # the spill's and pieces' sinking into the ground (they sit a little proud of the strip's z)
PIECE_SINK_M = 0.015


def stock_for(u):
    """(asset id, scale multiplier) of the stock piece a pick u in 0..1 chooses."""
    total = sum(share for _id, share, _s in STOCK)
    at = u * total
    for asset_id, share, mult in STOCK:
        if at < share:
            return asset_id, mult
        at -= share
    return STOCK[-1][0], STOCK[-1][2]


def load_kit():
    """{asset id: StaticMesh} for every KIT mesh. None when any asset's folder is missing or holds no mesh (the caller says
    what to run); SystemExit when one holds more than one (a duplicate: the folder is not what an import made)."""
    meshes = {}
    for asset_id in KIT:
        folder = f"{ASSET_ROOT}/{asset_id}"
        found = []
        if eal.does_directory_exist(folder):
            # (a glTF import puts the mesh in a folder of its own name inside the asset's: look under all of it)
            found = [a for a in (unreal.load_asset(p.split(".")[0]) for p in eal.list_assets(folder, recursive=True))
                     if isinstance(a, unreal.StaticMesh)]
        if len(found) > 1:
            raise SystemExit(f"{folder} holds {len(found)} static meshes, expected 1: delete the extra one or import "
                             "the kit again")
        if not found:
            return None
        meshes[asset_id] = found[0]
    return meshes


def remove_old():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if unreal.Name(TAG) in a.tags or unreal.Name(BAY_TAG) in a.tags]
    for a in old:
        actors.destroy_actor(a)
    return len(old)


def _transform(x, y, z, roll, pitch, yaw, scale):
    # Sim metres to world centimetres: north is -Y (ContentionCoords).
    return unreal.Transform(unreal.Vector(x * 100.0, -y * 100.0, z * 100.0),
                            unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(*scale))


def empty_material(path):
    """The material at path with no nodes: made, or, when the saved level already uses it, emptied in place (deleting
    an asset a level references fails)."""
    folder, name = path.rsplit("/", 1)
    if eal.does_asset_exist(path):
        mat = unreal.load_asset(path)
        mel.delete_all_material_expressions(mat)
        return mat
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def tinted_material(path, asset_id, tint):
    """The material at path: asset_id's baked textures with the colour multiplied by tint (linear rgb). Rebuilt on every run."""
    base = f"{ASSET_ROOT}/{asset_id}"
    tex = {k: unreal.load_asset(f"{base}/T_{asset_id}_{k}") for k in ("base_color", "normal", "orm")}
    for key, texture in tex.items():
        if texture is None:
            raise SystemExit(f"{base}/T_{asset_id}_{key} is missing: import the kit again")
    mat = empty_material(path)
    level_rig.setp(mat, used_with_nanite=True, used_with_instanced_static_meshes=True)
    rows = {"y": 0}

    def node(cls, x, **props):
        e = mel.create_material_expression(mat, cls, x, rows["y"])
        rows["y"] += 260
        level_rig.setp(e, **props)
        return e

    def sample(key, sampler):
        return node(unreal.MaterialExpressionTextureSample, -800, texture=tex[key], sampler_type=sampler)

    colour = sample("base_color", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    normal = sample("normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = sample("orm", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    tint = node(unreal.MaterialExpressionConstant3Vector, -800, constant=unreal.LinearColor(*tint, 1.0))
    dark = node(unreal.MaterialExpressionMultiply, -500)
    if not (mel.connect_material_expressions(colour, "", dark, "A") and mel.connect_material_expressions(tint, "", dark, "B")):
        raise SystemExit(f"{path}: cannot connect the tint")
    mel.connect_material_property(dark, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def hide_block_rubble():
    """Hide the rubble disc baked into the first panel block's mesh (its "rubble" material slot, #583): the kit's heaps
    replace it. A material override on the placed actor, so the imported mesh is untouched. Returns how many actors."""
    mat = empty_material(HIDDEN_MATERIAL)
    level_rig.setp(mat, blend_mode=unreal.BlendMode.BLEND_MASKED, used_with_nanite=True)
    zero = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 0)
    level_rig.setp(zero, r=0.0)
    mel.connect_material_property(zero, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    done = 0
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        tags = list(actor.tags)
        if unreal.Name("StreetAsset") in tags and unreal.Name(BLOCK) in tags:
            comp = actor.static_mesh_component
            slot = comp.get_material_index(unreal.Name(BLOCK_RUBBLE_SLOT))
            if slot < 0:
                raise SystemExit(f"{BLOCK} has no material slot {BLOCK_RUBBLE_SLOT!r}: the mesh is not the one this was made for")
            comp.set_material(slot, mat)
            done += 1
    unreal.log(f"CONTENTION street debris: hid the rubble of {done} {BLOCK} actors")
    return done


def bay_materials(bays):
    """{state: material} for the states of bays: one tinted material of the state's baked textures each."""
    return {state: tinted_material(f"{BAY_MATERIAL}_{state}", BAY_MESHES[state], BAY_TINT)
            for state in sorted({bay[0] for bay in bays})}


def spawn_bays(meshes, bays, mats):
    """Stand each facade bay on its face: (state, x, y, nx, ny) is the foot of the wall in sim metres and the unit normal
    of the way it faces. The mesh's front is its -Y (its heap and its torn floors are +Y, behind the wall), so it turns
    to put the front along the normal: the interior runs back into the building it is set on. Returns the count."""
    for i, (state, x, y, nx, ny) in enumerate(bays):
        off = BAY_STANDOFF_M[state]
        yaw = math.degrees(math.atan2(nx, ny))   # (sin yaw, -cos yaw) is where the front looks, in world (x, -y)
        actor = level_rig.spawn(unreal.StaticMeshActor, ((x + nx * off) * 100.0, -(y + ny * off) * 100.0, 0.0),
                                (0, 0, yaw))
        actor.set_actor_label(f"Bay_{state}_{i}")
        actor.tags = [unreal.Name(BAY_TAG)]
        comp = actor.static_mesh_component
        comp.set_static_mesh(meshes[BAY_MESHES[state]])
        for slot in range(comp.get_num_materials()):
            comp.set_material(slot, mats[state])
        comp.set_collision_profile_name("NoCollision")
        unreal.log(f"CONTENTION street facade bay: {state} at ({x:g}, {y:g}) facing ({nx:g}, {ny:g}), yaw {yaw:g}")
    return len(bays)


def spawn_all(meshes, lines, damage, bays=()):
    """Place the plan: facade bays, the rubble under them, heaps and stock pieces, spill at the heaps' toes. Returns
    (spills, pieces)."""
    # The plan first: a bad bay or too many pieces stops here, before the level has been touched.
    bays = street_debris_plan.check_bays(bays)
    stood = [(state, x + nx * BAY_STANDOFF_M[state], y + ny * BAY_STANDOFF_M[state], nx, ny)
             for state, x, y, nx, ny in bays]   # where each wall stands: the rubble lies in front of that
    pieces = street_debris_plan.pieces(lines, [*damage, *street_debris_plan.bay_damage(stood)],
                                       fixed=street_debris_plan.bay_pieces(stood))
    spills = street_debris_plan.spills(pieces)
    by_mesh = {}
    for s in spills:
        # The mesh's long axis is X; a sim yaw turns the other way in Unreal.
        by_mesh.setdefault(SPILL, []).append(_transform(s["x"], s["y"], s["z"] - SPILL_SINK_M, 0.0, 0.0, -s["yaw_deg"],
                                                        (s["along"], s["across"], 1.0)))
    for p in pieces:
        if p["heap"] is not None:
            name, mult = HEAPS[p["heap"]], 1.0
        else:
            name, mult = stock_for(p["u"])
        k = p["scale"] * mult
        by_mesh.setdefault(name, []).append(_transform(
            p["x"], p["y"], p["z"] - PIECE_SINK_M, p["roll_deg"], p["pitch_deg"], p["yaw_deg"], (k, k, k)))
    # Everything that can fail (the plan, the materials' textures) has run: now the level changes.
    bay_mats = bay_materials(bays)
    spill_mat = tinted_material(SPILL_MATERIAL, SPILL, SPILL_TINT) if SPILL in by_mesh else None
    hide_block_rubble()
    spawn_bays(meshes, bays, bay_mats)
    for name, transforms in sorted(by_mesh.items()):
        actor = level_rig.spawn(unreal.Actor, (0, 0, 0))
        actor.set_actor_label(f"Debris_{name}")
        actor.tags = [unreal.Name(TAG)]
        comp = unreal.new_object(unreal.HierarchicalInstancedStaticMeshComponent, outer=actor, name="Pieces")
        actor.set_editor_property("root_component", comp)
        comp.set_static_mesh(meshes[name])
        if name == SPILL:
            comp.set_material(0, spill_mat)
        comp.set_collision_profile_name("NoCollision")
        level_rig.setp(comp, cast_shadow=False)
        cull = CULL_M[1 if name in BIG else 0] * 100.0
        comp.set_editor_property("instance_start_cull_distance", int(cull))
        comp.set_editor_property("instance_end_cull_distance", int(cull * 1.4))
        comp.add_instances(transforms, False, False)
        unreal.log(f"CONTENTION street debris: {name}: {len(transforms)} instances")
    unreal.log(f"CONTENTION street debris: {len(bays)} facade bays, {len(spills)} spills, {len(pieces)} pieces in "
               f"{len(by_mesh)} instanced-mesh actors")
    return len(spills), len(pieces)
