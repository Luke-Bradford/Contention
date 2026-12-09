"""The look-dev street's debris (#557, kit from #574), Unreal side: heaps of broken concrete and brick, spill and stock
pieces along the kerbs, the feet of walls and the bases of damaged buildings, thicker near damage. Run from
setup_street_map.py (nothing runs on import); street_debris_plan.py (plain Python, tested) decides where, this file makes
what is placed.

The meshes are the rubble kit the art pipeline hands over (D:/build/assets-r4, imported by import_street_assets.py with
CONTENTION_STREET_MANIFEST=manifest_fragment.json), three LODs each, with their own baked material, at
/Game/Environment/Street/Assets/<id>/:
  rubble_heap_small / _medium / _large   the heaps (2, 4 and 6 m across): placed where the plan has a pile, by its size
  rubble_spill                           the flat dust and chip spill laid under each strip, along the line
  rubble_slab, _brick, _plaster, _frame_glass, _litter   the stock pieces scattered between the heaps (STOCK)
This replaces the first pass (#557): decal strips of drawn specks and small Blender chunks, which read as confetti and
were gone at 150 m.

Placement is one hierarchical instanced-mesh actor per mesh (one draw per mesh, culled by distance), tagged "StreetDebris"
so a rebuild of the debris removes exactly them. Cosmetic only (golden rule 3): nothing here has collision and no rule
reads it.
"""
import unreal

import level_rig
import street_debris_plan

eal = unreal.EditorAssetLibrary
TAG = "StreetDebris"
ASSET_ROOT = "/Game/Environment/Street/Assets"
HEAPS = {"small": "rubble_heap_small", "medium": "rubble_heap_medium", "large": "rubble_heap_large"}
SPILL = "rubble_spill"
# The stock: (asset id, share of the single pieces, scale multiplier on the plan's scale). The slab is 1.6 m at scale 1:
# scattered at 0.45 it is a 70 cm fragment.
STOCK = (("rubble_slab", 0.22, 0.45), ("rubble_brick", 0.28, 1.0), ("rubble_plaster", 0.2, 1.0),
         ("rubble_frame_glass", 0.12, 0.8), ("rubble_litter", 0.18, 1.0))
KIT = sorted({*HEAPS.values(), SPILL, *(s[0] for s in STOCK)})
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
    old = [a for a in actors.get_all_level_actors() if unreal.Name(TAG) in a.tags]
    for a in old:
        actors.destroy_actor(a)
    return len(old)


def _transform(x, y, z, roll, pitch, yaw, scale):
    # Sim metres to world centimetres: north is -Y (ContentionCoords).
    return unreal.Transform(unreal.Vector(x * 100.0, -y * 100.0, z * 100.0),
                            unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(*scale))


def spawn_all(meshes, lines, damage):
    """Place the plan: spill under each strip, heaps and stock pieces. Returns (strips, pieces)."""
    strips = street_debris_plan.strips(lines, damage)
    pieces = street_debris_plan.pieces(lines, damage)
    by_mesh = {}
    for s in strips:
        along, across = street_debris_plan.spill_scale(s)
        # The mesh's long axis is X; a sim yaw turns the other way in Unreal.
        by_mesh.setdefault(SPILL, []).append(_transform(s["x"], s["y"], s["z"] - SPILL_SINK_M, 0.0, 0.0, -s["yaw_deg"],
                                                        (along, across, 1.0)))
    for p in pieces:
        if p["heap"] is not None:
            name, mult = HEAPS[p["heap"]], 1.0
        else:
            name, mult = stock_for(p["u"])
        k = p["scale"] * mult
        by_mesh.setdefault(name, []).append(_transform(
            p["x"], p["y"], p["z"] - PIECE_SINK_M, p["roll_deg"], p["pitch_deg"], p["yaw_deg"], (k, k, k)))
    for name, transforms in sorted(by_mesh.items()):
        actor = level_rig.spawn(unreal.Actor, (0, 0, 0))
        actor.set_actor_label(f"Debris_{name}")
        actor.tags = [unreal.Name(TAG)]
        comp = unreal.new_object(unreal.HierarchicalInstancedStaticMeshComponent, outer=actor, name="Pieces")
        actor.set_editor_property("root_component", comp)
        comp.set_static_mesh(meshes[name])
        comp.set_collision_profile_name("NoCollision")
        level_rig.setp(comp, cast_shadow=False)
        cull = CULL_M[1 if name in BIG else 0] * 100.0
        comp.set_editor_property("instance_start_cull_distance", int(cull))
        comp.set_editor_property("instance_end_cull_distance", int(cull * 1.4))
        comp.add_instances(transforms, False, False)
        unreal.log(f"CONTENTION street debris: {name}: {len(transforms)} instances")
    unreal.log(f"CONTENTION street debris: {len(strips)} spill strips, {len(pieces)} pieces in {len(by_mesh)} "
               "instanced-mesh actors")
    return len(strips), len(pieces)
