"""Put the army vehicles of Codex run 13 into the battle (#628): the eight slice vehicles, three states each, replacing the
first-pass hulls and turrets (setup_units.py / vehicle_meshes.py, #379). Run vehicle_split.py (Blender) first.

  set CONTENTION_VEHICLE_FBX=D:/Contention/work/634/army            (vehicle_split.py's output; this is the default)
  set CONTENTION_VEHICLE_HANDOVER=D:/Contention/work/assets-r13-army  (manifest.json and textures/; this is the default)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/setup_vehicles_r13.py"

Creates under /Game/Units/Vehicles (Content/ lives in Perforce, never git); vehicle_states.py has the names and the rule:
  SM_<unit>_Hull, SM_<unit>_Turret                  intact: hull with the running gear, turret + gun on the "Turret" socket
  SM_<unit>_Hull_Damaged, SM_<unit>_Turret_Damaged  immobilised (the manifest's `damaged`): tracks off, one wheel gone ...
  SM_<unit>_Hull_Wreck                              knocked out: burnt hull with the thrown turret in the same mesh
  Run13/T_<set>_<map>, Run13/M_Vehicle_<set>        the three atlases (adc, edp, wreck) and a baked material each
  Run13/M_Vehicle_residue                           the wreck atlas with its alpha as opacity, for the scorch quad under a wreck
  Run13/M_Vehicle_hidden                            nothing drawn: the scorch quad of an `immobilised` hull (see below)
Each mesh has its LODs from the hand-over (3), no collision and no Nanite (a translucent slot cannot be Nanite, and the
battle draws tens of vehicles, not thousands). Wheels turn and the gun pitches (#634): vehicle_split.py puts each wheel's axle and radius, and the
weapon's trunnion, per vertex in UV1/UV2 and the material offsets them by the battle view's Dist and GunPitch parameters (the
first-pass method, #379). The track belts stay still: their shoes are atlas-baked geometry.
The residue quad of the `damaged` state is hidden: the hand-over gives that state the faction atlas, which has no alpha, so
the quad would draw as an opaque patch of paint.
Decision #634: it stays hidden. The hand-over authors no scorch for an immobilised vehicle (its residue quad has no alpha chart),
so there is nothing to restore; the wreck's quad (wreck atlas alpha) is the scorch under a wreck.

Every mesh is imported into Vehicles/_incoming first (an intact hull's size is checked against the hand-over's, and every hull
that has a turret gets its "Turret" socket); only when all of them are in do they replace the old ones, so a run that stops
before that leaves the old models. A run killed during the move itself can leave some replaced: run it again.
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder)
import vehicle_states  # noqa: E402  (this folder: names, the split and the material rule)
import wreck_look  # noqa: E402  (this folder: the wreck material's value, #633)

FBX = os.environ.get("CONTENTION_VEHICLE_FBX", "D:/Contention/work/634/army")
HANDOVER = os.environ.get("CONTENTION_VEHICLE_HANDOVER", "D:/Contention/work/assets-r13-army")
ROOT = "/Game/Units/Vehicles"
LOOK = f"{ROOT}/Run13"
STAGING = f"{ROOT}/_incoming"
LOD_SCREEN_SIZES = (1.0, 0.3, 0.12)   # a 7 m hull is ~0.1 of the screen from the 100 m reference camera (#379)
SIZE_RATIO = (0.5, 1.3)               # an imported hull's extent / the hand-over's whole-model extent, per axis

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)  # get_editor_subsystem gives None in a commandlet


def log(text):
    unreal.log(f"[vehicles r13] {text}")


def import_file(path, folder, name, cls):
    task = unreal.AssetImportTask()
    level_rig.setp(task, filename=path, destination_path=folder, destination_name=name, automated=True,
                   replace_existing=True, save=False)
    assets.import_asset_tasks([task])
    made = [unreal.load_asset(str(p).split(".")[0]) for p in task.get_editor_property("imported_object_paths")]
    found = [a for a in made if isinstance(a, cls)]
    if len(found) != 1:
        raise SystemExit(f"import of {path} made {len(found)} {cls.__name__} assets, expected 1")
    return found[0]


def texture_sets(manifest):
    """{set: {map: absolute file}} from the manifest's per-unit texture_sets; a set whose files differ between units is an error."""
    out = {}
    for unit_id, rec in manifest["assets"].items():
        for name, entries in rec["texture_sets"].items():
            files = {e["map"]: os.path.join(HANDOVER, *e["file"].split("/")) for e in entries}
            if sorted(files) != ["basecolor", "normal", "orm"]:
                raise SystemExit(f"{unit_id}: texture set {name} has maps {sorted(files)}")
            if out.setdefault(name, files) != files:
                raise SystemExit(f"{unit_id}: texture set {name} differs from the one another unit names")
            for path in files.values():
                if not os.path.isfile(path):
                    raise SystemExit(f"{unit_id}: {path} is missing")
    return out


def make_textures(name, files):
    out = {}
    for kind, path in files.items():
        tex = import_file(path, LOOK, f"T_{name}_{kind}", unreal.Texture2D)
        if kind == "basecolor":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT, srgb=True)
        elif kind == "normal":
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False,
                           flip_green_channel=True)   # the hand-over's maps are OpenGL (+Y up)
        else:
            level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
        eal.save_loaded_asset(tex)
        out[kind] = tex
    return out


def new_material(name):
    if eal.does_asset_exist(f"{LOOK}/{name}"):
        eal.delete_asset(f"{LOOK}/{name}")
    return assets.create_asset(name, LOOK, unreal.Material, unreal.MaterialFactoryNew())


# World position offset in local cm (the first-pass M_Vehicle's, #379): a wheel (Anim.x = radius in metres > 0) turns about its
# axle (Piv, metres in the mesh's x and z) by the distance driven, top forward; the weapon (Anim.x = SPIN_GUN) pitches about its
# trunnion by GunPitch degrees, up positive. vehicle_split.py writes Piv to UV1 and Anim to UV2 (#634).
SPIN_HLSL = r"""
float r = Anim.x;
float a = 0.0;
if (r > 0.01) a = Dist / r;
else if (r < -0.5) a = -GunPitch * 0.01745329;
float2 d = float2(LP.x / 100.0 - Piv.x, LP.z / 100.0 - Piv.y);
float s = sin(a), c = cos(a);
float2 n = float2(d.x * c + d.y * s, -d.x * s + d.y * c);
return float3((n.x - d.x) * 100.0, 0.0, (n.y - d.y) * 100.0);
"""


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise SystemExit(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def add_motion(mat, x, y):
    """The WPO of SPIN_HLSL: Dist (metres driven) and GunPitch (degrees) are parameters the battle view sets per vehicle."""
    def make(cls, dy, **props):
        e = mel.create_material_expression(mat, cls, x, y + dy)
        level_rig.setp(e, **props)
        return e

    inputs = {
        "Anim": make(unreal.MaterialExpressionTextureCoordinate, 0, coordinate_index=2),
        "Piv": make(unreal.MaterialExpressionTextureCoordinate, 100, coordinate_index=1),
        "LP": make(unreal.MaterialExpressionLocalPosition, 200),
        "Dist": make(unreal.MaterialExpressionScalarParameter, 300, parameter_name="Dist", default_value=0.0),
        "GunPitch": make(unreal.MaterialExpressionScalarParameter, 400, parameter_name="GunPitch", default_value=0.0),
    }
    spin = make(unreal.MaterialExpressionCustom, 0, code=SPIN_HLSL, description="Wheel spin and gun pitch",
                output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins = []
    for input_name in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", input_name)
        ins.append(ci)
    spin.set_editor_property("inputs", ins)
    for input_name, src in inputs.items():
        link(src, "", spin, input_name)
    to_world = make(unreal.MaterialExpressionTransform, 0,
                    transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                    transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    link(spin, "", to_world, "")
    mel.connect_material_property(to_world, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)


def pbr_material(name, textures, translucent=False, value=None):
    """Base colour is the atlas times the mesh's vertex colour (COLOR_0 of the hand-over, linear: the FBX holds it sRGB-encoded,
    hence the power 2.2): the soot, rust and wear of a burnt-out wreck are mostly in it, and the atlas alone draws the raw
    orange and blue charts (#634). Opaque ones also get the wheel and gun motion."""
    mat = new_material(name)
    if translucent:
        level_rig.setp(mat, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True)
    rows = {"y": 0}

    def sample(key, sampler):
        e = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -800, rows["y"])
        rows["y"] += 260
        level_rig.setp(e, texture=textures[key], sampler_type=sampler)
        return e

    colour = sample("basecolor", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    normal = sample("normal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = sample("orm", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    vcol = mel.create_material_expression(mat, unreal.MaterialExpressionVertexColor, -800, -300)
    linear = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -600, -250)
    level_rig.setp(linear, const_exponent=2.2)
    link(vcol, "", linear, "")
    tinted = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -400, -100)
    link(colour, "RGB", tinted, "A")
    link(linear, "", tinted, "B")
    if value is not None:   # the wreck set (#633): darker, toward the Blender sheet
        scale = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -600, -450)
        level_rig.setp(scale, parameter_name=wreck_look.PARAMETER, default_value=value)
        darker = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, -200)
        link(tinted, "", darker, "A")
        link(scale, "", darker, "B")
        tinted = darker
    mel.connect_material_property(tinted, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mel.connect_material_property(orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    if translucent:
        mel.connect_material_property(colour, "A", unreal.MaterialProperty.MP_OPACITY)
    else:
        add_motion(mat, -1200, 1300)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def hidden_material(name):
    mat = new_material(name)
    level_rig.setp(mat, blend_mode=unreal.BlendMode.BLEND_MASKED)
    zero = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 0)
    level_rig.setp(zero, r=0.0)
    mel.connect_material_property(zero, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def slot_names(mesh):
    return [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")]


def set_slots(mesh, job, materials):
    """Each slot of the mesh gets the material of its kind (vehicle_states.material_kind) for the state."""
    atlas = vehicle_states.texture_set(job["state"], job["faction"])
    for i, name in enumerate(slot_names(mesh)):
        kind = vehicle_states.material_kind(job["family"], name)
        if kind == "vehicle":
            mesh.set_material(i, materials[atlas])
        elif kind == "residue":
            mesh.set_material(i, materials["residue"] if job["state"] == "knocked_out" else materials["hidden"])
        else:
            raise SystemExit(f"{mesh.get_name()}: material slot {name!r} is neither {job['family']}_vehicle nor "
                             f"{job['family']}_ground_residue")


def check_size(mesh, job, rec_dims):
    box = mesh.get_bounding_box()
    size = [(box.max.x - box.min.x) / 100.0, (box.max.y - box.min.y) / 100.0, (box.max.z - box.min.z) / 100.0]
    if job["state"] == "intact" and job["turret"]:
        for axis, got, whole in zip("xyz", size, rec_dims):
            if not SIZE_RATIO[0] * whole <= got <= SIZE_RATIO[1] * whole:
                raise SystemExit(f"{mesh.get_name()}: {axis} extent {got:.2f} m against the hand-over's {whole:.2f} m "
                                 "(wrong units, or a turned mesh)")
    return size


def import_part(job, part, name, rec_dims):
    """One hull or turret: LOD0 and the two LODs, checked, with its materials; in the staging folder."""
    mesh = import_file(os.path.join(FBX, vehicle_states.file_name(job["unit"], job["state"], part, "0")), STAGING, name,
                       unreal.StaticMesh)
    size = check_size(mesh, job, rec_dims) if part == "hull" else None
    for lod in (1, 2):
        path = os.path.join(FBX, vehicle_states.file_name(job["unit"], job["state"], part, str(lod)))
        if mesh_tools.import_lod(mesh, lod, path) != lod:
            raise SystemExit(f"{name}: LOD {lod} was not imported")
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    try:
        mesh_tools.set_lod_screen_sizes(mesh, list(LOD_SCREEN_SIZES))
    except Exception as e:  # noqa: BLE001 (the engine's own error type): the default sizes still work
        unreal.log_warning(f"[vehicles r13] {name}: LOD screen sizes not set ({e})")
    mesh_tools.remove_collisions(mesh)
    for lod in range(mesh_tools.get_lod_count(mesh)):
        b = mesh_tools.get_lod_build_settings(mesh, lod)
        b.set_editor_property("generate_lightmap_u_vs", False)
        b.set_editor_property("use_full_precision_u_vs", True)   # the axle and radius per vertex (UV1, UV2): half floats drift
        mesh_tools.set_lod_build_settings(mesh, lod, b)
    set_slots(mesh, job, MATERIALS)
    tris = mesh.get_static_mesh_description(0).get_triangle_count()
    log(f"{name}: {tris} triangles, {mesh.get_num_lods()} LODs" + (f", {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} m" if size else ""))
    return mesh


def main():
    with open(os.path.join(HANDOVER, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    jobs = [j for j in vehicle_states.jobs(manifest) if j["lod"] == "0"]
    for j in jobs:   # every FBX is there before anything is imported
        for lod in vehicle_states.LODS:
            for part in ("hull", "turret") if j["turret"] else ("hull",):
                path = os.path.join(FBX, vehicle_states.file_name(j["unit"], j["state"], part, lod))
                if not os.path.isfile(path):
                    raise SystemExit(f"{path} is missing: run tools/unreal/vehicle_split.py")
    sets = texture_sets(manifest)
    if eal.does_directory_exist(STAGING) and not eal.delete_directory(STAGING):
        raise SystemExit(f"cannot clear {STAGING}")
    global MATERIALS
    MATERIALS = {}
    made = {name: make_textures(name, files) for name, files in sets.items()}
    for name, textures in made.items():
        MATERIALS[name] = pbr_material(f"M_Vehicle_{name}", textures, value=wreck_look.WRECK_VALUE if name == "wreck" else None)
    MATERIALS["residue"] = pbr_material("M_Vehicle_residue", made["wreck"], translucent=True)
    MATERIALS["hidden"] = hidden_material("M_Vehicle_hidden")
    staged = []   # (staged mesh, final asset name, ring offset or None)
    try:
        for job in jobs:
            dims = manifest["assets"][job["unit"]]["states"]["intact"]["lods"]["0"]["dimensions_m"]
            ring = vehicle_states.ring_unreal_cm(job["ring_m"])
            for part in ("hull", "turret"):
                name = vehicle_states.asset_name(job["unit"], part, job["state"])
                if name is None:
                    continue
                mesh = import_part(job, part, name, dims)
                if part == "hull" and job["turret"]:
                    sock = unreal.StaticMeshSocket(mesh)
                    sock.set_editor_property("socket_name", "Turret")
                    sock.set_editor_property("relative_location", unreal.Vector(*ring))
                    mesh.add_socket(sock)
                eal.save_loaded_asset(mesh)
                staged.append((name, job["unit"]))
    except BaseException:  # SystemExit too: leave the old models and nothing half-imported behind
        eal.delete_directory(STAGING)
        raise
    # The importer made a material per slot of each file: ours are on every slot now, so those go before the move.
    for path in eal.list_assets(STAGING, recursive=True):
        other = unreal.load_asset(path.split(".")[0])
        if isinstance(other, unreal.MaterialInterface):
            eal.delete_asset(path.split(".")[0])
    for name, _unit in staged:
        final = f"{ROOT}/{name}"
        if eal.does_asset_exist(final) and not eal.delete_asset(final):
            raise SystemExit(f"cannot replace {final}; the new import is in {STAGING}")
        if not eal.rename_asset(f"{STAGING}/{name}", final):
            raise SystemExit(f"cannot move {STAGING}/{name} to {final}")
    if not eal.delete_directory(STAGING):
        unreal.log_warning(f"[vehicles r13] cannot delete {STAGING} (empty after the move): remove it by hand")
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    print(f"CONTENTION vehicles r13 ready: {len(staged)} meshes from {FBX}")


MATERIALS = {}
main()
