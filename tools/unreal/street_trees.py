"""The look-dev street's trees (#573), Unreal side: the art pipeline's winter trees as instanced meshes, in place of the
dressing set's clay trunks (tools/art/vegetation/bare_tree.py, whose Blender bark does not survive the GLB export). Run
from setup_street_map.py (nothing runs on import); street_tree_plan.py (plain Python, tested) picks the variants.

The meshes are the six variants of D:/Contention/work/assets-r5 (imported by import_street_assets.py with
CONTENTION_STREET_MANIFEST=manifest_fragment.json), three LODs each and a baked bark material of their own, at
/Game/Environment/Street/Assets/<id>/ (street_tree_plan.py lists them). The far tree belts stay the dressing set's: they
stand in the haze, beyond where this bark would read.

One hierarchical instanced-mesh actor per variant, tagged "StreetTree". Only a full run of setup_street_map.py places
them, and it opens an empty level first, so a rerun cannot duplicate them.
Cosmetic only (golden rule 3): no collision, and no rule reads a tree.
"""
import unreal

import level_rig
import street_overrides
import street_tree_plan

eal = unreal.EditorAssetLibrary
TAG = "StreetTree"
ASSET_ROOT = "/Game/Environment/Street/Assets"
# Instances fade out between this and 1.4 times it from the camera: the street's last row is about 235 m from the RTS camera.
CULL_M = 420.0


def load_kit():
    """{variant: StaticMesh} for every variant of the plan, or None when any one's folder is missing or holds no mesh
    (the caller says what to run); SystemExit when one holds more than one (the folder is not what an import made)."""
    meshes = {}
    for variant in street_tree_plan.VARIANTS:
        folder = f"{ASSET_ROOT}/{variant}"
        found = []
        if eal.does_directory_exist(folder):
            # (a glTF import puts the mesh in a folder of its own name inside the asset's: look under all of it)
            found = [a for a in (unreal.load_asset(p.split(".")[0]) for p in eal.list_assets(folder, recursive=True))
                     if isinstance(a, unreal.StaticMesh)]
        if len(found) > 1:
            raise SystemExit(f"{folder} holds {len(found)} static meshes, expected 1: delete the extra one or import "
                             "the trees again")
        if not found:
            return None
        meshes[variant] = found[0]
    return meshes


def read_positions():
    """[(x, y)] in sim metres of every street tree standing in the open level (the instances of the actors tagged TAG), in
    actor then instance order. The ground's litter under them (#592, street_marks.py) is drawn from these."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    for actor in actors.get_all_level_actors():
        if unreal.Name(TAG) not in actor.tags:
            continue
        comp = actor.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        if comp is None:
            continue   # a tagged actor with no instanced component holds no trees
        for i in range(comp.get_instance_count()):
            at = comp.get_instance_transform(i, True).translation
            out.append((at.x * 0.01, -at.y * 0.01))   # world centimetres to sim metres: north is -Y
    return out


def spawn_all(meshes, trees):
    """trees: [(variant, x, y, scale, yaw_deg)] from street_tree_plan.plan, x and y in sim metres. Returns the count."""
    by_variant = {}
    for variant, x, y, scale, yaw in trees:
        # Sim metres to world centimetres: north is -Y (ContentionCoords), so a sim yaw turns the other way.
        by_variant.setdefault(variant, []).append(unreal.Transform(
            unreal.Vector(x * 100.0, -y * 100.0, 0.0), unreal.Rotator(roll=0.0, pitch=0.0, yaw=-yaw),
            unreal.Vector(scale, scale, scale)))
    for variant, transforms in sorted(by_variant.items()):
        actor = level_rig.spawn(unreal.Actor, (0, 0, 0))
        actor.set_actor_label(f"Trees_{variant}")
        actor.tags = [unreal.Name(TAG)]
        comp = unreal.new_object(unreal.HierarchicalInstancedStaticMeshComponent, outer=actor, name="Trees")
        actor.set_editor_property("root_component", comp)
        comp.set_static_mesh(meshes[variant])
        street_overrides.dress_tree(comp, variant)   # #596: out of the distance fields, dim trunk feet
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("instance_start_cull_distance", int(CULL_M * 100.0))
        comp.set_editor_property("instance_end_cull_distance", int(CULL_M * 140.0))
        comp.add_instances(transforms, False, False)
        unreal.log(f"CONTENTION street trees: {variant}: {len(transforms)} instances")
    unreal.log(f"CONTENTION street trees: {len(trees)} trees in {len(by_variant)} instanced-mesh actors")
    return len(trees)
