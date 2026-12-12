"""The look-dev street's fought-over ground (#590, kit of round 8), Unreal side: shell craters in soil and asphalt, the yard
clutter and its assembled clusters, and tyre-rut strips, so the yards stop reading as clean blotchy grass. Run from
setup_street_map.py (nothing runs on import); street_fought_plan.py (plain Python, tested) decides where, this file makes
what is placed.

The meshes are the round-eight kit (D:/Contention/work/assets-r8, imported by import_street_assets.py with
CONTENTION_STREET_MANIFEST=manifest_fragment.json), three LODs each, with their own baked material, at
/Game/Environment/Street/Assets/<id>/. Every mesh lies on the ground (pivot at its centre, base at z = 0), so a placement is
a position and a yaw. Soil craters, clutter and ruts stand on the yards' ground (z = 0); the asphalt craters on the sunken
road (ROAD_TOP).

Placement is one hierarchical instanced-mesh actor per mesh (one draw per mesh, culled by distance), tagged "StreetFought"
so a rebuild removes exactly them. Cosmetic only (golden rule 3): nothing here has collision and no rule reads it.
"""
import unreal

import level_rig
import street_clutter_plan
import street_debris
import street_fought_plan
import street_overrides

eal = unreal.EditorAssetLibrary
TAG = "StreetFought"
KIT = sorted({*street_fought_plan.SOIL_CRATERS, "crater_asphalt_180", "crater_asphalt_360", *street_fought_plan.PROPS,
              *street_fought_plan.CLUSTERS, *street_fought_plan.RUTS, *street_clutter_plan.IDS})
# Drawn out to the far cull distance: the ones that read at the RTS camera (craters, ruts, the clusters). The singles are small.
BIG = (*street_fought_plan.SOIL_CRATERS, "crater_asphalt_180", "crater_asphalt_360", *street_fought_plan.CLUSTERS,
       *street_fought_plan.RUTS)
CULL_M = (150.0, 320.0)   # instances fade out between this and 1.4 times it, from the camera (small, big)
RUT_SINK_M = 0.01   # the ruts' sinking into the ground: they sit a little proud of it (z-fight)
PROP_SINK_M = 0.02
CLUTTER_CULL_M = 90.0   # the round-eleven clutter is 0.2-2 m: it fades out between this and 1.4 times it (frame time at the RTS camera)
CLUTTER_SINK_M = 0.01   # the round-eleven clutter (#606): flat pieces sit a little into the ground
CLUSTER_CLEAR_M = 1.5   # the clutter keeps this far from a cluster's centre (street_fought_plan.plan's own)


def load_kit():
    """{asset id: StaticMesh} for the whole kit, or None when any asset is not imported (street_debris.load_kit)."""
    return street_debris.load_kit(KIT)


def remove_old():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if unreal.Name(TAG) in a.tags]
    for a in old:
        actors.destroy_actor(a)
    return len(old)


def spawn_all(meshes, yards, keep_out, damage, road_craters, road_top, clutter_zones=()):
    """Plan and place the fought-over ground, and the round-eleven clutter on clutter_zones (street_clutter_plan.py: (kind,
    rectangle, z)). Returns the number of pieces."""
    # The plan first: bad inputs stop here, before the level has been touched.
    fought = street_fought_plan.plan(yards, keep_out, damage, road_craters)
    # The clutter keeps clear of every crater and cluster; the keep-outs are the buildings'.
    taken = [(c["x"], c["y"], street_fought_plan.CRATER_RADIUS_M[c["id"]] * c["scale"]) for c in fought["craters"]]
    taken += [(c["x"], c["y"], CLUSTER_CLEAR_M) for c in fought["clusters"]]
    scattered = street_clutter_plan.plan(clutter_zones, keep_out, damage, taken)
    by_mesh = {}
    for c in fought["craters"]:
        z = road_top if c["surface"] == "asphalt" else 0.0
        # A sim yaw turns the other way in Unreal; the crater mesh is rotationally irregular, so any yaw is as good.
        by_mesh.setdefault(c["id"], []).append(street_debris._transform(
            c["x"], c["y"], z, 0.0, 0.0, -c["yaw_deg"], (c["scale"],) * 3))
    for r in fought["ruts"]:
        by_mesh.setdefault(r["id"], []).append(street_debris._transform(
            r["x"], r["y"], -RUT_SINK_M, 0.0, 0.0, -r["yaw_deg"], (r["scale"],) * 3))
    for c in fought["clusters"]:
        by_mesh.setdefault(c["id"], []).append(street_debris._transform(
            c["x"], c["y"], -PROP_SINK_M, 0.0, 0.0, -c["yaw_deg"], (c["scale"],) * 3))
    for p in fought["props"]:
        by_mesh.setdefault(p["id"], []).append(street_debris._transform(
            p["x"], p["y"], -PROP_SINK_M, p["tilt_deg"], 0.0, -p["yaw_deg"], (p["scale"],) * 3))
    for c in scattered:
        by_mesh.setdefault(c["id"], []).append(street_debris._transform(
            c["x"], c["y"], c["z"] - CLUTTER_SINK_M, c["tilt_deg"], c["pitch_deg"], -c["yaw_deg"], (c["scale"],) * 3))
    missing = sorted(name for name in by_mesh if name not in meshes)
    if missing:
        raise SystemExit(f"meshes not loaded for: {', '.join(missing)}. Nothing was changed.")
    for name, transforms in sorted(by_mesh.items()):
        actor = level_rig.spawn(unreal.Actor, (0, 0, 0))
        actor.set_actor_label(f"Fought_{name}")
        actor.tags = [unreal.Name(TAG)]
        comp = unreal.new_object(unreal.HierarchicalInstancedStaticMeshComponent, outer=actor, name="Pieces")
        actor.set_editor_property("root_component", comp)
        comp.set_static_mesh(meshes[name])
        crater_look = street_overrides.load(name) if name in street_fought_plan.SOIL_CRATERS else None
        if crater_look is not None:
            comp.set_material(0, crater_look)   # #596: no pale apron
        comp.set_collision_profile_name("NoCollision")
        level_rig.setp(comp, cast_shadow=False)
        cull = (CLUTTER_CULL_M if name in street_clutter_plan.IDS else CULL_M[1 if name in BIG else 0]) * 100.0
        comp.set_editor_property("instance_start_cull_distance", int(cull))
        comp.set_editor_property("instance_end_cull_distance", int(cull * 1.4))
        comp.add_instances(transforms, False, False)
        unreal.log(f"CONTENTION street fought: {name}: {len(transforms)} instances")
    total = sum(len(v) for v in by_mesh.values())
    unreal.log(f"CONTENTION street fought: {len(fought['craters'])} craters, {len(fought['clusters'])} clusters, "
               f"{len(fought['props'])} props, {len(fought['ruts'])} ruts, {len(scattered)} clutter pieces in {len(by_mesh)} "
               "instanced-mesh actors")
    return total
