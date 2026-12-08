"""Import the look-dev street's assets from the Blender pipeline's manifest and stand them on the street (#462).

Run headless from the repo root, after setup_street_map.py has built the level:
  set CONTENTION_STREET_ASSETS=D:/build/462-assets        (the folder with manifest.json; this is the default)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended
      -script="<repo>/tools/unreal/import_street_assets.py"

The manifest's format and its checks are street_manifest.py (version 1). A manifest that fails them stops the run
before anything is imported; a checksum mismatch is logged as a warning and the file is imported all the same.
For a test without the pipeline: tools/unreal/make_street_test_assets.py writes a folder of grey boxes.

Per asset, under /Game/Environment/Street/Assets/<id>/ (Content/ lives in Perforce, never git). An asset is imported
and checked in Assets/_incoming/<id> and replaces the folder of its earlier import only when every check has passed,
so a run that stops leaves the earlier import as it was and nothing of an older import stays behind a new one:
  SM_<id>             the mesh, with its lods[] as LOD 1, 2, ... (a glTF mesh keeps its node's name instead of SM_<id>).
                      Nanite is turned on above NANITE_TRIANGLES source triangles. Collision as the manifest says:
                      box (one box around the mesh), mesh (the render mesh is the collision), none.
  T_<id>_<texture>    base_color (sRGB), normal (the manifest's is OpenGL, +Y up: green is flipped for Unreal), orm and
                      masks (linear).
  M_StreetAsset_<id>  one material on every slot of the mesh (the materials the importer makes per slot are
                      deleted): base colour, normal, ORM (R ambient occlusion, G roughness, B metallic); where the
                      masks' B (wetness) is set, the surface is darker and smoother. Masks R (wear) and G (dirt) are
                      imported and not read yet.

Then, in /Game/Maps/Street: for each asset whose place[] is not empty (the key is required; an empty list means
"import only"), the stand-in actors tagged with its id (tags "StandIn" +
id, setup_street_map.py) and any earlier import of it (tags "StreetAsset" + id) are removed, and the mesh is placed
at each place: sim metres to world through the same rule as ContentionCoords (north is -Y), yaw anticlockwise in the
sim = clockwise in Unreal. Running setup_street_map.py again rebuilds the level with the stand-ins; run this after it.

Checks on the imported mesh, against the manifest:
  size_m     each axis of the imported bounds must be SIZE_RATIO[0]..SIZE_RATIO[1] times the manifest's, or the run
             stops: a mesh that came in a hundred times too small, or turned a quarter, must not be stood on the
             street. The range is wide, upward most of all, because size_m is the pipeline's nominal size: the
             first panel block's is its 45.4 x 12.4 x 26.7 m body; whole, with balconies and roof plant, its bounds
             are 45.5 x 14.2 x 32.3 m, and with a fallen corner and its rubble heap 51.5 x 26.2 x 32.6 m. The lower
             bound is the one that catches a quarter turn (a long building's short side lands on its long axis)
             and both bounds catch a factor of 100.
  pivot      a mesh whose bounds are not centred on its origin (a pivot off centre, or a mesh that spreads to one
             side, as rubble does), or do not start at z = 0, is logged as a warning.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder)
import street_manifest  # noqa: E402  (this folder: the manifest's format and checks)

SOURCE = os.environ.get("CONTENTION_STREET_ASSETS", "D:/build/462-assets")
ASSET_ROOT = "/Game/Environment/Street/Assets"
MAP_PATH = "/Game/Maps/Street"
NANITE_TRIANGLES = 20000   # above this a mesh is a Nanite mesh (the first panel block is 398 thousand)
SIZE_RATIO = (0.8, 3.0)    # imported bounds / size_m, per axis
STAGING = "_incoming"      # folder under ASSET_ROOT where an asset is imported and checked before it replaces the last
WET_DARKEN, WET_ROUGHNESS = 0.6, 0.3   # base colour and roughness multipliers where masks.B is 1

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet
_warnings = []


def warn(text):
    _warnings.append(text)
    unreal.log_warning(f"CONTENTION street asset WARNING: {text}")


def import_file(path, folder, name, cls):
    """Import one file and return the one asset of class cls it made. The importer names some assets itself (a glTF
    mesh takes its node's name, whatever name is asked for), so the result is found by what the task reports."""
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=path, destination_path=folder, destination_name=name, automated=True,
                   replace_existing=True, save=False)
    assets.import_asset_tasks([task])
    made = [unreal.load_asset(str(p).split(".")[0]) for p in task.get_editor_property("imported_object_paths")]
    found = [a for a in made if isinstance(a, cls)]
    if len(found) != 1:
        raise SystemExit(f"import of {path} made {len(found)} {cls.__name__} assets, expected 1 "
                         f"(it made: {[a.get_name() for a in made if a is not None]}). A mesh file must hold one "
                         "joined mesh.")
    return found[0]


def import_textures(asset, folder):
    out = {}
    for name, path in asset["textures"].items():
        tex = import_file(path, folder, f"T_{asset['id']}_{name}", unreal.Texture2D)
        if name == "base_color":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT, srgb=True)
        elif name == "normal":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False,
                           flip_green_channel=True)
        else:
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
        eal.save_loaded_asset(tex)
        out[name] = tex
    return out


def build_material(asset, folder, textures):
    name = f"M_StreetAsset_{asset['id']}"
    if eal.does_asset_exist(f"{folder}/{name}"):
        eal.delete_asset(f"{folder}/{name}")
    mat = assets.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    level_rig.setp(mat, used_with_nanite=True)
    rows = {"y": 0}

    def node(cls, x, **props):
        e = mel.create_material_expression(mat, cls, x, rows["y"])
        rows["y"] += 260
        level_rig.setp(e, **props)
        return e

    def link(a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{name}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")

    def sample(key, sampler):
        return node(unreal.MaterialExpressionTextureSample, -800, texture=textures[key], sampler_type=sampler)

    colour = sample("base_color", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    normal = sample("normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = sample("orm", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    if "masks" in textures:
        masks = sample("masks", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        darken = node(unreal.MaterialExpressionLinearInterpolate, -500, const_a=1.0, const_b=WET_DARKEN)
        link(masks, "B", darken, "Alpha")
        base = node(unreal.MaterialExpressionMultiply, -300)
        link(colour, "", base, "A")
        link(darken, "", base, "B")
        smooth = node(unreal.MaterialExpressionLinearInterpolate, -500, const_a=1.0, const_b=WET_ROUGHNESS)
        link(masks, "B", smooth, "Alpha")
        rough = node(unreal.MaterialExpressionMultiply, -300)
        link(orm, "G", rough, "A")
        link(smooth, "", rough, "B")
        mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def check_bounds(asset, mesh):
    box = mesh.get_bounding_box()
    size = [(box.max.x - box.min.x) / 100.0, (box.max.y - box.min.y) / 100.0, (box.max.z - box.min.z) / 100.0]
    centre = [(box.max.x + box.min.x) / 200.0, (box.max.y + box.min.y) / 200.0]
    unreal.log(f"CONTENTION street asset {asset['id']}: imported size {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} m, "
               f"bounds centre ({centre[0]:.2f}, {centre[1]:.2f}), base z {box.min.z / 100.0:.2f} m")
    want = asset["size_m"]
    if want is not None:
        for axis, got, expected in zip("xyz", size, want):
            if not SIZE_RATIO[0] * expected <= got <= SIZE_RATIO[1] * expected:
                raise SystemExit(
                    f"asset {asset['id']}: imported size is {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} m but the "
                    f"manifest's size_m is {want[0]:.2f} x {want[1]:.2f} x {want[2]:.2f} ({axis} is off): wrong units "
                    "(a factor of 100) or a turned mesh. Nothing was placed.")
    if abs(box.min.z) > 10.0:
        warn(f"asset {asset['id']}: the mesh's base is at z = {box.min.z / 100.0:.2f} m, not 0 (pivot not at the base)")
    for axis, c, s in zip("xy", centre, size):
        if abs(c) > max(0.05 * s, 0.6):
            warn(f"asset {asset['id']}: the mesh's bounds are centred {c:.2f} m off its origin along {axis} "
                 "(pivot off centre, or the mesh spreads to one side)")


def import_mesh(asset, folder, material):
    mesh = import_file(asset["mesh"], folder, f"SM_{asset['id']}", unreal.StaticMesh)
    check_bounds(asset, mesh)
    for i, path in enumerate(asset["lods"], start=1):
        if mesh_tools.import_lod(mesh, i, path) != i:
            warn(f"asset {asset['id']}: LOD {i} ({os.path.basename(path)}) was not imported")
    # The source mesh's count: get_num_triangles() counts the render data, which for a Nanite mesh is its fallback.
    triangles = mesh.get_static_mesh_description(0).get_triangle_count()
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", triangles > NANITE_TRIANGLES)
    mesh.set_editor_property("nanite_settings", nanite)
    slots = len(mesh.get_editor_property("static_materials"))
    for slot in range(slots):
        mesh.set_material(slot, material)  # (the static_materials array hands back copies: set_material)
    mesh_tools.remove_collisions(mesh)
    body = mesh.get_editor_property("body_setup")
    if asset["collision"] == "box":
        if mesh_tools.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX) < 0:
            raise SystemExit(f"asset {asset['id']}: could not add a box collision")
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    elif asset["collision"] == "mesh":
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    eal.save_loaded_asset(mesh)
    # The importer made a material per slot of the file; every slot now has ours, so those go.
    for path in eal.list_assets(folder, recursive=True):
        other = unreal.load_asset(path.split(".")[0])
        if isinstance(other, unreal.MaterialInterface) and other != material:
            if not eal.delete_asset(path.split(".")[0]):
                warn(f"asset {asset['id']}: could not delete the importer's unused material {other.get_name()}")
    unreal.log(f"CONTENTION street asset {asset['id']}: {triangles} triangles, {slots} material slots, "
               f"{mesh.get_num_lods()} LODs, nanite {'on' if triangles > NANITE_TRIANGLES else 'off'}, "
               f"collision {asset['collision']}")
    return mesh


def place(placed):
    """placed: [(asset, mesh)]. Swap each asset's stand-ins for the mesh at its places, and save the level."""
    if not eal.does_asset_exist(MAP_PATH):
        raise SystemExit(f"{MAP_PATH} is not built: run tools/unreal/setup_street_map.py first")
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP_PATH):
        raise SystemExit(f"cannot load {MAP_PATH}")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for asset, mesh in placed:
        if not asset["place"]:
            unreal.log(f"CONTENTION street asset {asset['id']}: no place[], imported only")
            continue
        tag = unreal.Name(asset["id"])
        removed = {"StandIn": 0, "StreetAsset": 0}
        for actor in actors.get_all_level_actors():
            tags = list(actor.tags)
            for kind in removed:
                if tag in tags and unreal.Name(kind) in tags:
                    removed[kind] += 1
                    actors.destroy_actor(actor)
                    break
        for i, p in enumerate(asset["place"]):
            # Sim metres to world centimetres (ContentionCoords: north is -Y), so a sim yaw turns the other way.
            actor = level_rig.spawn(unreal.StaticMeshActor, (p["x"] * 100.0, -p["y"] * 100.0, 0.0),
                                    (0, 0, -p["yaw_deg"]))
            actor.set_actor_label(f"Asset_{asset['id']}_{i}")
            actor.tags = [unreal.Name("StreetAsset"), tag]
            actor.static_mesh_component.set_static_mesh(mesh)
            if asset["collision"] == "none":
                actor.static_mesh_component.set_collision_profile_name("NoCollision")
        unreal.log(f"CONTENTION street asset {asset['id']}: placed {len(asset['place'])}, replacing "
                   f"{removed['StandIn']} stand-in and {removed['StreetAsset']} earlier actors")
    level_rig.save_level(MAP_PATH)


def main():
    try:
        manifest, warnings = street_manifest.load(SOURCE)
    except street_manifest.ManifestError as e:
        raise SystemExit(f"CONTENTION street assets: manifest rejected: {e}") from e
    for w in warnings:
        warn(w)
    placed = []
    for asset in manifest:
        folder = f"{ASSET_ROOT}/{asset['id']}"
        # Import into a staging folder and swap it in only when every check has passed: a run that stops (a mesh of
        # the wrong size, a failed import) leaves the earlier import of the asset as it was. No asset id can be
        # "_incoming": ids start with a letter.
        staging = f"{ASSET_ROOT}/{STAGING}/{asset['id']}"
        if eal.does_directory_exist(staging) and not eal.delete_directory(staging):
            raise SystemExit(f"cannot clear {staging} before importing {asset['id']}")
        try:
            textures = import_textures(asset, staging)
            mesh = import_mesh(asset, staging, build_material(asset, staging, textures))
            # The importer makes material and texture assets of its own for the file's slots, unsaved: save the
            # folder, or the mesh points at packages that are not on disk.
            eal.save_directory(staging, only_if_is_dirty=False, recursive=True)
        except BaseException:  # SystemExit too: whatever stopped the import, do not leave half of it behind
            eal.delete_directory(staging)
            raise
        if eal.does_directory_exist(folder) and not eal.delete_directory(folder):
            raise SystemExit(f"cannot clear {folder} to take the new import of {asset['id']} (it is in {staging})")
        if not eal.rename_directory(staging, folder):
            raise SystemExit(f"cannot move {staging} to {folder}")
        eal.save_directory(folder, only_if_is_dirty=False, recursive=True)
        placed.append((asset, mesh))
    place(placed)
    print(f"CONTENTION street assets ready: {len(placed)} from {SOURCE}, {len(_warnings)} warnings")


main()
