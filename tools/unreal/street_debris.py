"""The look-dev street's debris (#557, kit from #574), Unreal side: heaps of broken concrete and brick, spill and stock
pieces along the kerbs, the feet of walls and the bases of damaged buildings, thicker near damage. Run from
setup_street_map.py (nothing runs on import); street_debris_plan.py (plain Python, tested) decides where, this file makes
what is placed.

The meshes are the rubble kit the art pipeline hands over (D:/Contention/work/assets-r4, imported by import_street_assets.py with
CONTENTION_STREET_MANIFEST=manifest_fragment.json), three LODs each, with their own baked material, at
/Game/Environment/Street/Assets/<id>/:
  rubble_heap_small_dark, rubble_heap_medium_dark, rubble_heap_large_dark   the heaps (2, 4 and 6 m across): placed where the plan has a pile, by its size.
                                         Round eight (#590) re-materialled the round-four heaps to the debris's value (median
                                         luma about 82, round seven's debris 81.5; the pale originals were the brightest thing at 150 m)
  rubble_spill_dark                      the flat dust and chip spill at the toes of the medium and large heaps (#583), dark
                                         the same way: same geometry and pivots, so nothing else moved
  torn_corner, gutted_stack, shelled     the panel block's whole-block damage states (#585; torn_corner v2 in round
                                         seven, #588): they stand where the intact blocks were (BLOCK_STATES, set in
                                         setup_street_map.py)
  corner_house                           the brick house with its damaged roof (#588): it stands where the house was
  debris_bank, debris_gutted, debris_shelled   the debris fields of round seven (#588), each a separate mesh under its
                                         host state (FIELDS): dark, mixed and wide, replacing the pale bank round six
                                         baked into the torn corner. debris_shelled has no host in the street yet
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
TAG = "StreetDebris"
STATE_TAG = "StreetBlockState"
OLD_BAY_TAG = "StreetFacadeBay"   # the facade bays of #583, which the block states replaced: a level built then still has them
ASSET_ROOT = "/Game/Environment/Street/Assets"
HEAPS = {"small": "rubble_heap_small_dark", "medium": "rubble_heap_medium_dark", "large": "rubble_heap_large_dark"}
SPILL = "rubble_spill_dark"
# The stock: (asset id, share of the single pieces, scale multiplier on the plan's scale). The slab is 1.6 m at scale 1:
# scattered at 0.45 it is a 70 cm fragment.
STOCK = (("rubble_slab", 0.22, 0.45), ("rubble_brick", 0.28, 1.0), ("rubble_plaster", 0.2, 1.0),
         ("rubble_frame_glass", 0.12, 0.8), ("rubble_litter", 0.18, 1.0))
STATES = ("shelled", "gutted_stack", "torn_corner", "corner_house")   # what stands where an intact building was (#585, #588)
# The debris fields (#588, #599): (asset id, host state, dx, dy, yaw relative to the host in degrees, z in metres) with the
# offset in metres from the host's base centre, in the host's axes (the manifest's offset_blender_m: -y is the street side).
# A field is placed only when its host is. Round ten (#599): the wide field continues the round-seven bank across the yard
# to the west kerb, and two slabs lie on the road (z is the road's surface, -0.13 m: the manifest's offset z).
FIELDS = (("debris_bank", "torn_corner", 18.4, -9.5, 0.0, 0.0), ("debris_gutted", "gutted_stack", -3.2, -8.78, 0.0, 0.0),
          ("debris_shelled", "shelled", -1.85, -8.76, 0.0, 0.0),
          ("debris_field_wide", "torn_corner", 20.4, -17.9, 0.0, 0.0),
          ("road_slab_deck", "torn_corner", 38.5, -18.4, 24.0, -0.13),
          ("road_slab_wall", "torn_corner", 39.9, -20.8, -26.0, -0.13))
USED_FIELDS = ("debris_bank", "debris_gutted", "debris_field_wide", "road_slab_deck", "road_slab_wall")   # loaded with the kit
# A state's mesh must have about the source triangle count of the kit's (the manifest of its round): the round-seven corner_house
# (211,492 at LOD 0) shares its id with the first street's brick house (267,334, the same bounds within a metre or two, so size
# cannot tell them apart), so an import of D:/Contention/work/462-assets replaces it with the old mesh at the same path, and the swap then
# stands the old house (#599). Only this state has an older namesake. (state: (triangles, fraction either way))
STATE_TRIANGLES = {"corner_house": (211492, 0.1)}
KIT = sorted({*HEAPS.values(), SPILL, *(s[0] for s in STOCK), *STATES, *USED_FIELDS})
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


def load_kit(ids=None):
    """{asset id: StaticMesh} for every mesh of ids (default: KIT). None when any asset's folder is missing or holds no mesh (the caller says
    what to run); SystemExit when one holds more than one (a duplicate: the folder is not what an import made)."""
    meshes = {}
    for asset_id in (KIT if ids is None else ids):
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


def state_problem(state, mesh):
    """None when the mesh standing in for a block state has the triangle count the kit's has (STATE_TRIANGLES), else what is
    wrong."""
    if state not in STATE_TRIANGLES:
        return None
    want, spread = STATE_TRIANGLES[state]
    got = mesh.get_static_mesh_description(0).get_triangle_count()   # the source's count (get_num_triangles is a Nanite fallback)
    if abs(got - want) <= spread * want:
        return None
    return (f"{state}'s mesh has {got} triangles, not about {want}: it is an older import under the same id (the first "
            "street's). Import D:/Contention/work/assets-r7 (CONTENTION_STREET_MANIFEST=manifest_fragment.json) after "
            "D:/Contention/work/462-assets, then run this again. Nothing was changed.")


def remove_old():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if any(unreal.Name(t) in a.tags for t in (TAG, STATE_TAG, OLD_BAY_TAG))]
    for a in old:
        actors.destroy_actor(a)
    return len(old)


def _transform(x, y, z, roll, pitch, yaw, scale):
    # Sim metres to world centimetres: north is -Y (ContentionCoords).
    return unreal.Transform(unreal.Vector(x * 100.0, -y * 100.0, z * 100.0),
                            unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(*scale))


def spawn_block_states(meshes, states):
    """Stand each whole-block damage state where its intact block is: states is (asset id, x, y, yaw_deg, replaces), the
    mesh's base centre in sim metres, the yaw anticlockwise from east, and the asset id of the intact block it takes the
    place of. The intact block's actors (tags StreetAsset or StandIn, and replaces) go. Returns the count."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for state, x, y, yaw, replaces in states:
        gone = 0
        for actor in actors.get_all_level_actors():
            tags = list(actor.tags)
            if unreal.Name(replaces) in tags and (unreal.Name("StreetAsset") in tags or unreal.Name("StandIn") in tags):
                actors.destroy_actor(actor)
                gone += 1
        # (a sim yaw turns the other way in Unreal)
        actor = level_rig.spawn(unreal.StaticMeshActor, (x * 100.0, -y * 100.0, 0.0), (0, 0, -yaw))
        actor.set_actor_label(f"Block_{state}")
        actor.tags = [unreal.Name(STATE_TAG), unreal.Name(state)]
        comp = actor.static_mesh_component
        comp.set_static_mesh(meshes[state])
        comp.set_collision_profile_name("NoCollision")
        unreal.log(f"CONTENTION street block state: {state} at ({x:g}, {y:g}) yaw {yaw:g}, replacing {gone} {replaces} actors")
        for field, host, dx, dy, rel_yaw, z in FIELDS:
            if host != state or field not in meshes:
                continue
            fx, fy = street_debris_plan.field_position(x, y, yaw, dx, dy)
            debris = level_rig.spawn(unreal.StaticMeshActor, (fx * 100.0, -fy * 100.0, z * 100.0), (0, 0, -(yaw + rel_yaw)))
            debris.set_actor_label(f"Field_{field}")
            debris.tags = [unreal.Name(STATE_TAG), unreal.Name(field)]
            debris.static_mesh_component.set_static_mesh(meshes[field])
            debris.static_mesh_component.set_collision_profile_name("NoCollision")
            unreal.log(f"CONTENTION street debris field: {field} under {host} at ({fx:.2f}, {fy:.2f})")
    return len(states)


def spawn_all(meshes, lines, damage, states=()):
    """Place the block states, then the plan: heaps and stock pieces, spill at the heaps' toes. Returns (spills,
    pieces)."""
    # The plan first: too many pieces stops here, before the level has been touched.
    pieces = street_debris_plan.pieces(lines, damage)
    for state, x, y, yaw, replaces in states:
        if state not in STATES or state not in meshes:
            raise SystemExit(f"block state {state!r} is not one of {', '.join(STATES)}, or its mesh is not imported")
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (x, y, yaw)) or not replaces:
            raise SystemExit(f"block state {state!r}: x, y and yaw must be finite numbers and replaces an asset id")
    for state, *_rest in states:
        problem = state_problem(state, meshes[state])
        if problem:
            raise SystemExit(problem)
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
    spawn_block_states(meshes, states)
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
    unreal.log(f"CONTENTION street debris: {len(states)} block states, {len(spills)} spills, {len(pieces)} pieces in "
               f"{len(by_mesh)} instanced-mesh actors")
    return len(spills), len(pieces)
