"""The look-dev street's cars, utility poles and cables (#543, #542; art round 9), Unreal side: the car family from new to burnt
out and husk, a line of poles with sagging cable between their tops, one pole leaning each way and one snapped with its
span down on the ground. Run from setup_street_map.py after the trees, the debris and the fought-over ground are in the level
(nothing runs on import); street_roadside_plan.py (plain Python, tested) decides what stands where, this file makes it and
checks it against what the level already holds.

The meshes are the round-nine pack (D:/Contention/work/assets-r9, imported by import_street_assets.py with
CONTENTION_STREET_MANIFEST=manifest_fragment.json) and the spans generated for the pairs of poles that are not both upright
(manifest_543.json in the copy of the pack at D:/Contention/work/543/pack, with the kit's make_span.py), three LODs each, with their own
baked material, at /Game/Environment/Street/Assets/<id>/. Cars face +X, every base is on the grade, so a placement is a position
and a yaw; the ground's height (road, pavement, yard) is the caller's ground_z(x, y).

Placement is one hierarchical instanced-mesh actor per mesh, tagged "StreetRoadside" so a rebuild removes exactly them. Cosmetic
only (golden rule 3): nothing here has collision and no rule reads it.

What it checks, in sim metres, against the open level (all of it is read from the level, not recomputed):
  hard   the big debris (rubble heaps, the dark kerb heaps, craters, the clusters), the trees, the buildings and walls, the
         barriers and the debris fields (boxes of the actors' bounds), and the cars and poles themselves. A car or pole that
         is within the margin of one of these stops the run before it places anything, naming both: move the slot.
  soft   the small debris (stock pieces, spill, yard clutter): any piece of it under a car or a pole is taken out of the
         level's instanced meshes, so nothing lies in a car or in a pole's foot. A rebuild of the debris (every full or
         CONTENTION_STREET_DEBRIS=1 run) puts it back first, then this takes it out again.
  ruts   the tyre ruts are flat marks on the ground: a car may stand on them.
"""
import unreal

import level_rig
import street_debris
import street_fought
import street_fought_plan
import street_roadside_plan as plan
import street_trees

eal = unreal.EditorAssetLibrary
TAG = "StreetRoadside"
TREE_R = 0.5   # a trunk's clear radius: the crown is overhead
BOX_TAGS = ("StreetAsset", "StandIn", "StreetBlockState")   # the actors whose bounds are buildings, walls, barriers, fields
HARD_DEBRIS = (*street_debris.HEAPS.values(), *street_fought_plan.SOIL_CRATERS, "crater_asphalt_180", "crater_asphalt_360",
               *street_fought_plan.CLUSTERS)
IGNORED_DEBRIS = tuple(street_fought_plan.RUTS)
BIG_CULL_M = 400.0   # instances fade out between this and 1.4 times it (a car reads at the RTS camera; so does a cable)
CAR_SINK_M = 0.02    # a car sits a little into the ground: its tyres' flat spots would otherwise float it on a kerb's lip
SCORCH = "car_scorch_footprint"   # round ten (#599): the dark stain under a burnt or husk car, a flat mesh with alpha feathering
SCORCH_LIFT_M = 0.004   # the manifest's offset: the stain's pivot a little over the ground it lies on
SCORCH_MATERIAL = "/Game/Environment/Street/M_Street_CarScorch"


def kit_ids(planned_cars, line):
    """The asset ids a plan needs: its cars' variants, its poles, its spans, the scorch stain when a car is burnt or husk."""
    ids = {c["id"] for c in planned_cars} | {p["id"] for p in line["poles"]} | {s["id"] for s in line["spans"]}
    if plan.scorch_slots(planned_cars):
        ids.add(SCORCH)
    return sorted(ids)


def scorch_material():
    """The stain's material (M_Street_CarScorch): the baked material the importer made is opaque, and the stain feathers out in
    its base colour's alpha, so this one is translucent with that alpha as its opacity, lit, with the stain's normal and
    roughness. It is for an instanced mesh (the usage flag). Built from the textures the import made (T_<id>_<map>)."""
    folder = f"{street_debris.ASSET_ROOT}/{SCORCH}"
    textures = {k: unreal.load_asset(f"{folder}/T_{SCORCH}_{k}") for k in ("base_color", "normal", "orm")}
    missing = [k for k, t in textures.items() if t is None]
    if missing:
        raise SystemExit(f"{folder} has no texture for {', '.join(missing)}: import D:/Contention/work/assets-r10 first")
    mel = unreal.MaterialEditingLibrary
    name = SCORCH_MATERIAL.rsplit("/", 1)[1]
    if eal.does_asset_exist(SCORCH_MATERIAL):
        mat = unreal.load_asset(SCORCH_MATERIAL)   # rebuilt in place: instances that still hold it are not left on a deleted asset
        mel.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, SCORCH_MATERIAL.rsplit("/", 1)[0], unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, used_with_instanced_static_meshes=True)
    y = [0]

    def sample(key, sampler):
        e = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -600, y[0])
        y[0] += 260
        level_rig.setp(e, texture=textures[key], sampler_type=sampler)
        return e

    colour = sample("base_color", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    normal = sample("normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = sample("orm", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    for node, out, prop in ((colour, "RGB", unreal.MaterialProperty.MP_BASE_COLOR),
                            (colour, "A", unreal.MaterialProperty.MP_OPACITY),
                            (normal, "", unreal.MaterialProperty.MP_NORMAL),
                            (orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)):
        if not mel.connect_material_property(node, out, prop):
            raise SystemExit(f"{name}: cannot connect {out or 'normal'} to {prop}")
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def load_kit(ids):
    """{asset id: StaticMesh} for ids, or None when any is not imported (street_debris.load_kit)."""
    return street_debris.load_kit(ids)


def remove_old(keep=()):
    """Destroy the level's roadside actors except those in keep. Returns the count."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors.get_all_level_actors() if unreal.Name(TAG) in a.tags and a not in keep]
    for a in old:
        actors.destroy_actor(a)
    return len(old)


def _sim(location):
    """World centimetres to sim metres: north is -Y (ContentionCoords)."""
    return location.x * 0.01, -location.y * 0.01


def read_boxes():
    """[(name, box)] the bounds, in sim metres, of the level's buildings, walls, barriers, fences and debris fields."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    for actor in actors.get_all_level_actors():
        tags = list(actor.tags)
        if not any(unreal.Name(t) in tags for t in BOX_TAGS):
            continue
        origin, extent = actor.get_actor_bounds(False)
        x, y = _sim(origin)
        out.append((actor.get_actor_label(), plan.box(x - extent.x * 0.01, y - extent.y * 0.01,
                                                      x + extent.x * 0.01, y + extent.y * 0.01)))
    return out


def read_debris():
    """([(name, circle)] hard, [(component, index, circle)] soft): the instances of every debris and fought-over actor of the
    level, as circles of the mesh's horizontal half size times the instance's scale. Hard ones must not be overlapped; soft ones
    are taken out when they are."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    hard, soft = [], []
    for actor in actors.get_all_level_actors():
        tags = list(actor.tags)
        if unreal.Name(street_debris.TAG) not in tags and unreal.Name(street_fought.TAG) not in tags:
            continue
        comp = actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        if comp is None:
            continue
        label = actor.get_actor_label()
        prefix, _, name = label.partition("_")   # Debris_<id> or Fought_<id>
        if prefix not in ("Debris", "Fought") or not name:
            unreal.log_warning(f"CONTENTION street roadside: {label!r} is tagged as debris but not named Debris_<id> or "
                               "Fought_<id>: left out of the checks")
            continue
        if name in IGNORED_DEBRIS:
            continue
        mesh = comp.get_editor_property("static_mesh")
        bounds = mesh.get_bounding_box()
        half = max(bounds.max.x - bounds.min.x, bounds.max.y - bounds.min.y) * 0.005   # metres
        for i in range(comp.get_instance_count()):
            t = comp.get_instance_transform(i, True)
            x, y = _sim(t.translation)
            shape = plan.circle(x, y, half * max(t.scale3d.x, t.scale3d.y))
            if name in HARD_DEBRIS:
                hard.append((f"{name} at ({x:.1f}, {y:.1f})", shape))
            else:
                soft.append((comp, i, shape))
    return hard, soft


def read_trees():
    return [(f"tree at ({x:.1f}, {y:.1f})", plan.circle(x, y, TREE_R)) for x, y in street_trees.read_positions()]


def clear_soft(soft, shapes):
    """Remove from their components the soft debris instances within a margin of any of shapes, [(shape, margin)]. Returns the
    count removed. An instanced mesh's remove_instance may move its last instance into the freed slot, so indices go from the
    top: every index still to remove is below the ones already gone and keeps its place."""
    doomed = {}
    for comp, index, circle in soft:
        if any(plan.overlaps(circle, s, margin) for s, margin in shapes):
            doomed.setdefault(comp, []).append(index)
    total = 0
    for comp, indices in doomed.items():
        for index in sorted(indices, reverse=True):
            comp.remove_instance(index)
        total += len(indices)
    return total


def check(planned_cars, line, hard_debris):
    """Stop (SystemExit, naming every conflict) when anything of the plan overlaps something hard in the level (hard_debris
    from read_debris). Returns the shapes the plan occupies, for taking the soft debris out. Nothing in the level has been
    changed when this raises."""
    scenery = [*read_boxes(), *read_trees(), *hard_debris]
    problems = list(plan.check_cars(planned_cars))
    car_shapes = [(f"{c['id']} at ({c['x']:g}, {c['y']:g})", plan.car_capsule(c["x"], c["y"], c["yaw_deg"], c["body"], c["state"]))
                  for c in planned_cars]
    pole_shapes = plan.pole_shapes(line["poles"])
    for name, shape in car_shapes:
        problems += [f"{name} overlaps {other}" for other in plan.conflicts(shape, scenery, plan.CAR_MARGIN_M)]
    for name, shape in pole_shapes:
        problems += [f"{name} overlaps {other}" for other in plan.conflicts(shape, scenery, plan.POLE_MARGIN_M)]
    for name, shape in pole_shapes:
        problems += [f"{name} overlaps {other}" for other in plan.conflicts(shape, car_shapes, plan.CAR_MARGIN_M)]
    if problems:
        raise SystemExit("the cars and poles do not fit the street as built:\n  " + "\n  ".join(problems))
    return car_shapes, pole_shapes


def _hism(name, mesh, transforms, cull_m, material=None):
    actor = level_rig.spawn(unreal.Actor, (0, 0, 0))
    actor.set_actor_label(f"Roadside_{name}")
    actor.tags = [unreal.Name(TAG)]
    comp = unreal.new_object(unreal.HierarchicalInstancedStaticMeshComponent, outer=actor, name="Pieces")
    actor.set_editor_property("root_component", comp)
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name("NoCollision")
    if material is not None:
        comp.set_material(0, material)
    comp.set_editor_property("instance_start_cull_distance", int(cull_m * 100.0))
    comp.set_editor_property("instance_end_cull_distance", int(cull_m * 140.0))
    comp.add_instances(transforms, False, False)
    return actor


def spawn_all(meshes, planned_cars, line, ground_z):
    """Check the plan against the level, take the small debris out from under it, and place it. ground_z(x, y) is the height in
    metres of the ground at a place (road, pavement or yard). Returns the counts (cars, poles, spans)."""
    pieces = [(c["id"], c["x"], c["y"], ground_z(c["x"], c["y"]) - CAR_SINK_M, c["yaw_deg"]) for c in planned_cars]
    pieces += [(p["id"], p["x"], p["y"], ground_z(p["x"], p["y"]), p["yaw_deg"]) for p in [*line["poles"], *line["spans"]]]
    missing = sorted({name for name, *_rest in pieces if name not in meshes})
    if missing:
        raise SystemExit(f"meshes not loaded for: {', '.join(missing)}. Nothing was changed.")
    by_mesh = {}
    for name, x, y, z, yaw in pieces:
        by_mesh.setdefault(name, []).append(street_debris._transform(x, y, z, 0.0, 0.0, -yaw, (1.0, 1.0, 1.0)))
    scorch = [(x, y, ground_z(x, y) + SCORCH_LIFT_M, yaw) for x, y, yaw in plan.scorch_slots(planned_cars)]
    if scorch and SCORCH not in meshes:
        raise SystemExit(f"{SCORCH} is not loaded and {len(scorch)} cars are burnt or husk. Nothing was changed.")
    stain_material = scorch_material() if scorch else None   # built here with the rest of what can fail, before the level changes
    hard, soft = read_debris()   # one scan of the level's debris
    car_shapes, pole_shapes = check(planned_cars, line, hard)   # stops here, before the level is touched
    # The new actors first: a failure while making them destroys them and leaves the old roadside and the debris as they were.
    made = []
    try:
        for name, transforms in sorted(by_mesh.items()):
            made.append(_hism(name, meshes[name], transforms, BIG_CULL_M))
            unreal.log(f"CONTENTION street roadside: {name}: {len(transforms)} instances")
        if scorch:
            stains = [street_debris._transform(x, y, z, 0.0, 0.0, -yaw, (1.0, 1.0, 1.0)) for x, y, z, yaw in scorch]
            made.append(_hism(SCORCH, meshes[SCORCH], stains, BIG_CULL_M, stain_material))
            unreal.log(f"CONTENTION street roadside: {SCORCH}: {len(stains)} instances")
    except Exception:
        actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        for actor in made:
            actors.destroy_actor(actor)
        raise
    # Only now the removals: the earlier build's actors, then the small debris under the new ones.
    print(f"CONTENTION street roadside: removed {remove_old(keep=made)} earlier actors")
    removed = clear_soft(soft, [*((s, plan.CAR_MARGIN_M) for _n, s in car_shapes),
                                *((s, plan.POLE_MARGIN_M) for _n, s in pole_shapes)])
    unreal.log(f"CONTENTION street roadside: {len(planned_cars)} cars, {len(line['poles'])} poles, {len(line['spans'])} spans in "
               f"{len(by_mesh)} instanced-mesh actors; {removed} small debris pieces taken out from under them")
    return len(planned_cars), len(line["poles"]), len(line["spans"])
