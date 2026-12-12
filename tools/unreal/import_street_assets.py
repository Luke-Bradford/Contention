"""Import the look-dev street's assets from the Blender pipeline's manifest and stand them on the street (#462).

Run headless from the repo root, after setup_street_map.py has built the level:
  set CONTENTION_STREET_ASSETS=D:/Contention/work/462-assets        (the folder with manifest.json; this is the default)
  set CONTENTION_STREET_MANIFEST=manifest_fragment.json   (optional: the manifest's file name in that folder, default
                                                           manifest.json; a hand-over such as D:/Contention/work/assets-r4 is read
                                                           in place, only the assets it lists are touched)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended
      -script="<repo>/tools/unreal/import_street_assets.py"

The manifest's format and its checks are street_manifest.py (version 1). A manifest that fails them stops the run
before anything is imported; a checksum mismatch is logged as a warning and the file is imported all the same.
For a test without the pipeline: tools/unreal/make_street_test_assets.py writes a folder of grey boxes.

Per asset, under /Game/Environment/Street/Assets/<id>/ (Content/ lives in Perforce, never git). Every asset of the
manifest is first imported and checked in Assets/_incoming/<id>; only when all of them have passed do they replace the
folders of their earlier imports, and then they are placed. So a run that stops on any asset leaves every earlier
import, and the level, as they were, and nothing of an older import stays behind a new one:
  SM_<id>             the mesh, with its lods[] as LOD 1, 2, ... (a glTF mesh keeps its node's name instead of SM_<id>).
                      Nanite is turned on above NANITE_TRIANGLES source triangles. Collision as the manifest says:
                      box (one box around the mesh), mesh (the render mesh is the collision), none.
  T_<id>_<texture>    base_color (sRGB), normal (the manifest's is OpenGL, +Y up: green is flipped for Unreal), orm and
                      masks (linear).
  M_StreetAsset_<id>  the baked material (the materials the importer makes per slot are deleted): base colour,
                      normal, ORM (R ambient occlusion, G roughness, B metallic); where the masks' B (wetness) is
                      set, the surface is darker and smoother. Masks R (wear) and G (dirt) are imported and not
                      read. It is on every slot of an asset that has no layers_manifest.
  MI_<id>_<layer>     for an asset with a layers_manifest: one instance of the building material per surface layer
                      (street_building.py: the layer's CC0 texture set projected in the mesh's space, dirtied and
                      worn by the asset's masks_aeg image), on the material slot of the layer's name. A slot with no
                      layer keeps the baked material. The layers manifests and the CC0 files they name
                      (CONTENTION_CC0, the ambientCG folder) are checked before anything is imported.

Two switches, for look work on the materials (both checked before anything is done):
  CONTENTION_STREET_MATERIALS   "layers" (the default) or "baked": baked puts M_StreetAsset_<id> on every slot of
                                every asset, the look before the building material, for a before and after.
  CONTENTION_STREET_REMATERIAL  "1": import no meshes and place nothing; rebuild the materials of the assets already
                                imported and set them on their meshes (minutes, not the quarter hour of an import).
                                If an asset of the manifest has not been imported it stops before changing
                                anything. A failure after that (a material that cannot be built) is not undone:
                                the assets before it have their new materials, the rest their old ones; run again.

Then, in /Game/Maps/Street: for each asset whose place[] is not empty (the key is required; an empty list means
"import only"), the stand-in actors tagged with its id (tags "StandIn" +
id, setup_street_map.py) and any earlier import of it (tags "StreetAsset" + id) are removed, and the mesh is placed
at each place: sim metres to world through the same rule as ContentionCoords (north is -Y), yaw anticlockwise in the
sim = clockwise in Unreal. Running setup_street_map.py again rebuilds the level with the stand-ins; run this after it.

Checks on the imported mesh, against the manifest:
  size_m     each axis of the imported bounds must be within street_manifest.SIZE_RATIO times the manifest's, or
             the run stops: a mesh that came in a hundred times too small, or turned a quarter, must not be stood
             on the street (street_manifest.size_problem has the rule, what it catches and what it cannot).
  pivot      a mesh whose bounds are not centred on its origin (a pivot off centre, or a mesh that spreads to one
             side, as rubble does), or do not start at z = 0 (or at the manifest's base_z_m, which a prop on the
             sunken road names: place[] has no height), is logged as a warning.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder)
import street_building  # noqa: E402  (this folder: the building material and its per-layer instances)
import street_layers  # noqa: E402  (this folder: an asset's layers manifest, its format and checks)
import street_manifest  # noqa: E402  (this folder: the manifest's format and checks)

SOURCE = os.environ.get("CONTENTION_STREET_ASSETS", "D:/Contention/work/462-assets")
MANIFEST_FILE = os.environ.get("CONTENTION_STREET_MANIFEST", "manifest.json")
ASSET_ROOT = "/Game/Environment/Street/Assets"
MAP_PATH = "/Game/Maps/Street"
NANITE_TRIANGLES = 20000   # above this a mesh is a Nanite mesh (the first panel block is 398 thousand)
STAGING = "_incoming"      # folder under ASSET_ROOT where an asset is imported and checked before it replaces the last
WET_DARKEN, WET_ROUGHNESS = 0.6, 0.3   # base colour and roughness multipliers where masks.B is 1
MATERIAL_MODES = ("layers", "baked")
MATERIALS = os.environ.get("CONTENTION_STREET_MATERIALS", MATERIAL_MODES[0])
REMATERIAL = os.environ.get("CONTENTION_STREET_REMATERIAL", "0")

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
    # Instanced-mesh usage too: the rubble kit (#574) is placed as instanced meshes (street_debris.py); without the flag
    # the game draws the default material on them.
    level_rig.setp(mat, used_with_nanite=True, used_with_instanced_static_meshes=True)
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
    problem = street_manifest.size_problem(asset["size_m"], size)
    if problem is not None:
        raise SystemExit(f"asset {asset['id']}: {problem}. Nothing was replaced or placed.")
    problem = street_manifest.base_problem(asset["base_z_m"], box.min.z / 100.0)
    if problem is not None:
        warn(f"asset {asset['id']}: {problem}")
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
    baked_everywhere(mesh, material)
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


def baked_everywhere(mesh, material):
    for slot in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(slot, material)  # (the static_materials array hands back copies: set_material)


def rematerial(manifest, layers, library):
    """CONTENTION_STREET_REMATERIAL: new materials on the meshes of the last import, nothing else touched."""
    found = []
    for asset in manifest:
        folder = f"{ASSET_ROOT}/{asset['id']}"
        meshes = []
        if eal.does_directory_exist(folder):
            loaded = [unreal.load_asset(p.split(".")[0]) for p in eal.list_assets(folder, recursive=False)]
            meshes = [a for a in loaded if isinstance(a, unreal.StaticMesh)]
        baked = unreal.load_asset(f"{folder}/M_StreetAsset_{asset['id']}") if meshes else None
        if len(meshes) != 1 or baked is None:
            raise SystemExit(f"asset {asset['id']}: {folder} holds {len(meshes)} meshes and "
                             f"{'a' if baked else 'no'} baked material: import it first (run without "
                             "CONTENTION_STREET_REMATERIAL). Nothing was changed.")
        found.append((asset, folder, meshes[0], baked))
    for asset, folder, mesh, baked in found:
        baked_everywhere(mesh, baked)
        if asset["id"] in layers:
            street_building.apply_layers(library, asset, layers[asset["id"]], folder, mesh, warn)
        else:
            eal.save_loaded_asset(mesh)
        eal.save_directory(folder, only_if_is_dirty=True, recursive=True)
    print(f"CONTENTION street assets rematerialed: {len(found)} ({MATERIALS}), {len(_warnings)} warnings")


def main():
    if MATERIALS not in MATERIAL_MODES:
        raise SystemExit(f"CONTENTION_STREET_MATERIALS={MATERIALS!r}: expected one of {', '.join(MATERIAL_MODES)}")
    if REMATERIAL not in ("0", "1"):
        raise SystemExit(f"CONTENTION_STREET_REMATERIAL={REMATERIAL!r}: expected 0 or 1")
    try:
        manifest, warnings = street_manifest.load(SOURCE, MANIFEST_FILE)
        # Every layers manifest, and every CC0 file it names, is checked here: before the first long import.
        layers = {a["id"]: street_layers.load(a["layers_manifest"]) for a in manifest
                  if a["layers_manifest"] is not None and MATERIALS == "layers"}
    except street_manifest.ManifestError as e:
        raise SystemExit(f"CONTENTION street assets: manifest rejected: {e}") from e
    cc0 = os.environ.get("CONTENTION_CC0")
    missing = street_layers.missing_cc0(cc0, list(layers.values()))
    if missing:
        raise SystemExit("CONTENTION street assets: " + "; ".join(missing))
    for w in warnings:
        warn(w)
    sets = street_layers.texture_sets(list(layers.values()))   # all checked above: the first is the masters' default
    library = street_building.Library(assets, cc0, sets[0] if sets else None)
    if sets:
        library.street_masks()   # stops here, not after the imports, when the street's noise texture is not built
    if REMATERIAL == "1":
        rematerial(manifest, layers, library)
        return
    # Stage every asset first (import and check it in a staging folder), then swap them all in, then place them: a
    # run that stops on any asset (a mesh of the wrong size, a failed import) has replaced nothing and placed
    # nothing. No asset id can be "_incoming": ids start with a letter.
    staging_root = f"{ASSET_ROOT}/{STAGING}"
    if eal.does_directory_exist(staging_root) and not eal.delete_directory(staging_root):
        raise SystemExit(f"cannot clear {staging_root} before importing")
    placed = []
    try:
        for asset in manifest:
            staging = f"{staging_root}/{asset['id']}"
            textures = import_textures(asset, staging)
            mesh = import_mesh(asset, staging, build_material(asset, staging, textures))
            if asset["id"] in layers:
                street_building.apply_layers(library, asset, layers[asset["id"]], staging, mesh, warn)
            placed.append((asset, mesh))
            # The importer makes material and texture assets of its own for the file's slots, unsaved: save the
            # folder, or the mesh points at packages that are not on disk.
            eal.save_directory(staging, only_if_is_dirty=False, recursive=True)
    except BaseException:  # SystemExit too: whatever stopped the run, leave nothing half imported behind
        eal.delete_directory(staging_root)
        raise
    for asset, _mesh in placed:
        folder, staging = f"{ASSET_ROOT}/{asset['id']}", f"{staging_root}/{asset['id']}"
        if eal.does_directory_exist(folder) and not eal.delete_directory(folder):
            raise SystemExit(f"cannot clear {folder} to take the new import of {asset['id']} (it is in {staging})")
        if not eal.rename_directory(staging, folder):
            raise SystemExit(f"cannot move {staging} to {folder}")
        eal.save_directory(folder, only_if_is_dirty=False, recursive=True)
    place(placed)
    print(f"CONTENTION street assets ready: {len(placed)} from {SOURCE}, {len(_warnings)} warnings")


main()
