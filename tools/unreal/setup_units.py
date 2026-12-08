"""Build the unit models (#360) by script (CLAUDE.md rule 5): the slice factions' soldiers and vehicles from the FBX files
tools/unreal/soldier_meshes.py and tools/unreal/vehicle_meshes.py write, their materials, and the soldiers' animations
retargeted from the template mannequin's. AContentionBattleView loads them by the names below at run time
(ContentionUnitArt.h); nothing is placed by hand.

Run headless from the repo root, after the Blender steps (see those scripts):
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="<abs path>/tools/unreal/setup_units.py" -unattended

Creates, under /Game/Units (Content/ lives in Perforce, never git):
  Materials/M_Unit            master: vertex colour (sRGB, baked per part in Blender) where its alpha is 0, the faction
                              camouflage (box-projected UVs in metres x CamoRepeatsPerMetre) where it is 1; per-pixel
                              grime from a low-frequency noise so flat colours do not read as plastic
  Materials/MI_Soldier_<f>, MI_Vehicle_<f>, MI_Rifle   one instance per faction (its camo texture) and one for rifles
  Materials/M_SoldierSideTint  the side-coloured overlay that fades in with distance (#380; CONTENTION_UNITS_ONLY=tint)
  Textures/T_Camo_<f>         the faction camo from tools/art/camo.py (palette colours only, ADR-0008)
  Soldiers/SK_Soldier_<f>_<n> skinned soldier meshes (MPFB body, suit and gear in one mesh, 5 LODs)
  Soldiers/Anims_<f>_<n>/     the mannequin's rifle idle, walk and deaths retargeted to that soldier's skeleton
  Weapons/SM_Rifle_<f>        the faction rifle (static, hung on the hand bone by the game)
  Vehicles/SM_<unit>_Hull, SM_<unit>_Turret   one per slice vehicle type (data/units.csv id), turret pivot at its origin
"""
import json
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("CONTENTION_UNIT_MESHES", os.path.join(HERE, "..", "..", "Saved", "Units"))
ROOT = "/Game/Units"
MAT_DIR = f"{ROOT}/Materials"
TEX_DIR = f"{ROOT}/Textures"
SOLDIER_DIR = f"{ROOT}/Soldiers"
WEAPON_DIR = f"{ROOT}/Weapons"
VEHICLE_DIR = f"{ROOT}/Vehicles"
RETARGET_DIR = f"{ROOT}/Retarget"

# Retarget source: the template mannequin and the animations the battle view plays (ContentionUnitArt.h: IdleAnim, WalkAnim, DeathAnimCount).
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
ANIMS = {
    "Idle": "/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS",
    "Walk": "/Game/Characters/Mannequins/Anims/Rifle/Walk/MF_Rifle_Walk_Fwd",
    "Death0": "/Game/Characters/Mannequins/Anims/Death/MM_Death_Front_01",
    "Death1": "/Game/Characters/Mannequins/Anims/Death/MM_Death_Front_02",
    "Death2": "/Game/Characters/Mannequins/Anims/Death/MM_Death_Back_01",
    "Death3": "/Game/Characters/Mannequins/Anims/Death/MM_Death_Left_01",
    "Death4": "/Game/Characters/Mannequins/Anims/Death/MM_Death_Right_01",
}
SOLDIER_LODS = 5  # LOD n keeps ~0.5^n of the triangles (engine default reduction)

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
SRC_SIDE = unreal.RetargetSourceOrTarget.SOURCE
TGT_SIDE = unreal.RetargetSourceOrTarget.TARGET


def log(msg):
    unreal.log(f"[units] {msg}")


def import_file(path, dest_dir, dest_name):
    task = unreal.AssetImportTask()
    task.filename = os.path.abspath(path)
    task.destination_path = dest_dir
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    asset = unreal.load_asset(f"{dest_dir}/{dest_name}")
    if asset is None:
        raise RuntimeError(f"import failed: {path}")
    return asset


def fresh(name, folder, cls, factory):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return assets.create_asset(name, folder, cls, factory)


def node(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def build_master():
    """M_Unit: lerp(vertex colour, camo, vertex alpha), times a little grime; roughness by parameter."""
    m = fresh("M_Unit", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    vc = node(m, unreal.MaterialExpressionVertexColor, -1400, 0)
    # Vertex colours arrive as sRGB bytes: back to linear (close enough with a 2.2 power).
    lin = node(m, unreal.MaterialExpressionPower, -1200, 0, const_exponent=2.2)
    link(vc, "", lin, "Base")
    uv = node(m, unreal.MaterialExpressionTextureCoordinate, -1400, 300)
    rep = node(m, unreal.MaterialExpressionScalarParameter, -1400, 420, parameter_name="CamoRepeatsPerMetre",
               default_value=1.6)
    uvs = node(m, unreal.MaterialExpressionMultiply, -1200, 300)
    link(uv, "", uvs, "A")
    link(rep, "", uvs, "B")
    default_tex = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    camo = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -1000, 300, parameter_name="Camo",
                texture=default_tex)
    link(uvs, "", camo, "UVs")
    tint = node(m, unreal.MaterialExpressionVectorParameter, -1000, 520, parameter_name="CamoTint",
                default_value=unreal.LinearColor(1, 1, 1, 1))
    camo_t = node(m, unreal.MaterialExpressionMultiply, -800, 300)
    link(camo, "RGB", camo_t, "A")
    link(tint, "", camo_t, "B")
    mix = node(m, unreal.MaterialExpressionLinearInterpolate, -600, 100)
    link(lin, "", mix, "A")
    link(camo_t, "", mix, "B")
    link(vc, "A", mix, "Alpha")
    # Grime: world-space noise, 0.86..1.04 over metres, so large flat panels and fabric are not one flat colour.
    noise = node(m, unreal.MaterialExpressionNoise, -800, 700, scale=0.004, levels=3, output_min=0.86, output_max=1.04)
    grime = node(m, unreal.MaterialExpressionMultiply, -400, 200)
    link(mix, "", grime, "A")
    link(noise, "", grime, "B")
    bright = node(m, unreal.MaterialExpressionScalarParameter, -400, 400, parameter_name="Brightness",
                  default_value=1.0)
    out = node(m, unreal.MaterialExpressionMultiply, -200, 200)
    link(grime, "", out, "A")
    link(bright, "", out, "B")
    mel.connect_material_property(out, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(m, unreal.MaterialExpressionScalarParameter, -400, 600, parameter_name="Roughness",
                 default_value=0.85)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = node(m, unreal.MaterialExpressionScalarParameter, -400, 700, parameter_name="Metallic", default_value=0.0)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def build_side_tint():
    """M_SoldierSideTint (#380): the overlay the battle view draws over every model soldier so he reads at RTS distance.
    Unlit translucent side colour, faded in with distance (none closer than NearMetres, full from FarMetres), a little
    stronger at the silhouette's edge (fresnel). Exposure-invariant (x 1 / eye adaptation): Glow 1 ~ the colour at
    full screen brightness, whatever the map's lighting. The battle view makes one instance per side and sets
    SideColour (data/factions.json) and the other parameters from UContentionHudSettings."""
    m = fresh("M_SoldierSideTint", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("used_with_skeletal_mesh", True)

    def scalar(name, default, x, y):
        return node(m, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=default)

    def op(cls, a, b, x, y, a_out="", b_out=""):
        e = node(m, cls, x, y)
        link(a, a_out, e, "A")
        link(b, b_out, e, "B")
        return e

    # Fade: saturate((pixel depth in metres - Near) / (Far - Near)).
    depth = node(m, unreal.MaterialExpressionPixelDepth, -1400, 0)
    cm = node(m, unreal.MaterialExpressionConstant, -1400, 100, r=100.0)
    metres = op(unreal.MaterialExpressionDivide, depth, cm, -1200, 0)
    near = scalar("NearMetres", 40.0, -1400, 200)
    far = scalar("FarMetres", 110.0, -1400, 300)
    past = op(unreal.MaterialExpressionSubtract, metres, near, -1000, 0)
    span = op(unreal.MaterialExpressionSubtract, far, near, -1000, 200)
    ratio = op(unreal.MaterialExpressionDivide, past, span, -800, 0)
    fade = node(m, unreal.MaterialExpressionSaturate, -600, 0)
    link(ratio, "", fade, "")
    # Opacity: fade x saturate(Opacity + RimOpacity x fresnel).
    rim = node(m, unreal.MaterialExpressionFresnel, -1000, 400, exponent=2.0, base_reflect_fraction=0.0)
    rim_op = scalar("RimOpacity", 0.35, -1000, 550)
    body_op = scalar("Opacity", 0.5, -1000, 650)
    rim_w = op(unreal.MaterialExpressionMultiply, rim, rim_op, -800, 400)
    both = op(unreal.MaterialExpressionAdd, rim_w, body_op, -600, 400)
    capped = node(m, unreal.MaterialExpressionSaturate, -400, 400)
    link(both, "", capped, "")
    opacity = op(unreal.MaterialExpressionMultiply, fade, capped, -200, 200)
    mel.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY)
    # Colour: SideColour x Glow / eye adaptation.
    colour = node(m, unreal.MaterialExpressionVectorParameter, -800, -300, parameter_name="SideColour",
                  default_value=unreal.LinearColor(1, 1, 1, 1))
    glow = scalar("Glow", 1.0, -800, -150)
    lit = op(unreal.MaterialExpressionMultiply, colour, glow, -600, -300)
    inverse = node(m, unreal.MaterialExpressionEyeAdaptationInverse, -600, -150)
    emissive = op(unreal.MaterialExpressionMultiply, lit, inverse, -400, -250)
    mel.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    log("built M_SoldierSideTint")
    return m


def instance(name, master, camo=None, scalars=None, tint=None):
    mi = fresh(name, MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, master)
    if camo is not None:
        mel.set_material_instance_texture_parameter_value(mi, "Camo", camo)
    for k, v in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, k, v)
    if tint is not None:
        mel.set_material_instance_vector_parameter_value(mi, "CamoTint", unreal.LinearColor(*tint, 1.0))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


def camo_texture(fid):
    tex = import_file(os.path.join(SRC, "camo", f"{fid}_camo.png"), TEX_DIR, f"T_Camo_{fid}")
    tex.set_editor_property("never_stream", True)
    eal.save_loaded_asset(tex)
    return tex


def ik_rig(name, mesh):
    rig = fresh(name, RETARGET_DIR, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    ctrl = unreal.IKRigController.get_controller(rig)
    ctrl.set_skeletal_mesh(mesh)
    if not ctrl.apply_auto_generated_retarget_definition():
        log(f"WARNING: auto retarget definition failed for {name}")
    ctrl.apply_auto_fbik()
    eal.save_loaded_asset(rig)
    return rig


def retargeter(name, src_rig, tgt_rig, src_mesh, tgt_mesh):
    rtg = fresh(name, RETARGET_DIR, unreal.IKRetargeter, unreal.IKRetargetFactory())
    rc = unreal.IKRetargeterController.get_controller(rtg)
    rc.set_ik_rig(SRC_SIDE, src_rig)
    rc.set_ik_rig(TGT_SIDE, tgt_rig)
    rc.set_preview_mesh(SRC_SIDE, src_mesh)
    rc.set_preview_mesh(TGT_SIDE, tgt_mesh)
    rc.add_default_ops()
    rc.assign_ik_rig_to_all_ops(SRC_SIDE, src_rig)
    rc.assign_ik_rig_to_all_ops(TGT_SIDE, tgt_rig)
    rc.auto_map_chains(unreal.AutoMapChainType.FUZZY, True)
    # MPFB's rest pose and the mannequin's A-pose differ: align the target's limbs to the source's retarget pose.
    rc.create_retarget_pose("aligned", TGT_SIDE)
    rc.auto_align_all_bones(TGT_SIDE)
    eal.save_loaded_asset(rtg)
    return rtg


def retarget_anims(rtg, src_mesh, tgt_mesh, folder, tag):
    datas = []
    for key, path in ANIMS.items():
        a = eal.find_asset_data(path)
        if not a.is_valid():
            raise RuntimeError(f"missing animation {path}")
        datas.append(a)
    if eal.does_directory_exist(folder):
        eal.delete_directory(folder)
    inputs = unreal.IKRetargetBatchOperationInputs()
    inputs.set_editor_property("assets_to_retarget", datas)
    inputs.set_editor_property("source_mesh", src_mesh)
    inputs.set_editor_property("target_mesh", tgt_mesh)
    inputs.set_editor_property("ik_retarget_asset", rtg)
    inputs.set_editor_property("target_path", folder)
    inputs.set_editor_property("include_referenced_assets", False)
    inputs.set_editor_property("overwrite_existing_files", True)
    made = unreal.IKRetargetBatchOperation.run_batch_retarget(inputs)
    log(f"retargeted {len(made)} assets for {tag}: {[str(d.asset_name) for d in made]}")
    out = {}
    for key, path in ANIMS.items():
        src_name = path.rsplit("/", 1)[1]
        new = next((d for d in made if str(d.asset_name) == src_name), None)
        if new is None:
            raise RuntimeError(f"retarget made no {src_name} for {tag}")
        dest = f"{folder}/A_{key}"
        if not eal.rename_asset(str(new.package_name), dest):
            raise RuntimeError(f"cannot rename {new.package_name} to {dest}")
        out[key] = dest
    return out


def soldiers(master):
    manifest = json.load(open(os.path.join(SRC, "soldiers_game.json"), encoding="utf-8"))
    manny = unreal.load_asset(MANNY)
    if manny is None:
        raise RuntimeError(f"missing {MANNY} (template mannequin in Content/Characters, STATUS.md)")
    src_rig = ik_rig("IK_Manny", manny)
    sub = unreal.SkeletalMeshEditorSubsystem
    mats = {}
    for rec in manifest:
        fid, n = rec["faction"], rec["variant"]
        if fid not in mats:
            camo = camo_texture(fid)
            mats[fid] = instance(f"MI_Soldier_{fid}", master, camo, {"CamoRepeatsPerMetre": 1.6})
            rifle = import_file(os.path.join(SRC, f"rifle_{fid}.fbx"), WEAPON_DIR, f"SM_Rifle_{fid}")
            rifle.set_material(0, instance(f"MI_Rifle_{fid}", master, None, {"Roughness": 0.55}))
            eal.save_loaded_asset(rifle)
        tag = f"{fid}_{n}"
        mesh = import_file(os.path.join(SRC, rec["fbx"]), SOLDIER_DIR, f"SK_Soldier_{tag}")
        if not sub.regenerate_lod(mesh, SOLDIER_LODS, True, False):
            log(f"WARNING: LOD generation failed for {tag}")
        # Fresh structs: the ones get_editor_property returns are copies (the battle view also sets it at run time).
        slots = [unreal.SkeletalMaterial(material_interface=mats[fid],
                                         material_slot_name=sm.get_editor_property("material_slot_name"))
                 for sm in mesh.get_editor_property("materials")]
        mesh.set_editor_property("materials", slots)
        log(f"soldier {tag} material: {mesh.get_editor_property('materials')[0].get_editor_property('material_interface')}")
        eal.save_loaded_asset(mesh)
        tgt_rig = ik_rig(f"IK_Soldier_{tag}", mesh)
        rtg = retargeter(f"RTG_Manny_to_{tag}", src_rig, tgt_rig, manny, mesh)
        retarget_anims(rtg, manny, mesh, f"{SOLDIER_DIR}/Anims_{tag}", tag)
        log(f"soldier {tag}: {rec['tris']} tris")


def vehicles(master):
    path = os.path.join(SRC, "vehicles.json")
    if not os.path.exists(path):
        log("no vehicles.json: skipping vehicles (run tools/unreal/vehicle_meshes.py)")
        return
    manifest = json.load(open(path, encoding="utf-8"))
    mats = {}
    for uid, rec in sorted(manifest.items()):
        fid = rec["faction"]
        if fid not in mats:
            tex_path = os.path.join(SRC, "camo", f"{fid}_vehicle_camo.png")
            camo = None
            if os.path.exists(tex_path):
                camo = import_file(tex_path, TEX_DIR, f"T_VehicleCamo_{fid}")
                camo.set_editor_property("never_stream", True)
                eal.save_loaded_asset(camo)
            # Vehicle camo patches are metres across: ~4 m per tile.
            mats[fid] = instance(f"MI_Vehicle_{fid}", master, camo, {"CamoRepeatsPerMetre": 0.25, "Roughness": 0.7})
        hull = import_file(os.path.join(SRC, f"{uid}_hull.fbx"), VEHICLE_DIR, f"SM_{uid}_Hull")
        turret = import_file(os.path.join(SRC, f"{uid}_turret.fbx"), VEHICLE_DIR, f"SM_{uid}_Turret")
        for mesh in (hull, turret):
            for i in range(len(mesh.static_materials)):
                mesh.set_material(i, mats[fid])
        # The turret ring, Blender (x forward, y left, z up, metres) -> Unreal (x forward, y right, z up, cm).
        x, y, z = rec["ring_m"]
        old = hull.find_socket("Turret")
        if old is not None:
            hull.remove_socket(old)
        sock = unreal.StaticMeshSocket(hull)
        sock.set_editor_property("socket_name", "Turret")
        sock.set_editor_property("relative_location", unreal.Vector(x * 100.0, -y * 100.0, z * 100.0))
        hull.add_socket(sock)
        eal.save_loaded_asset(hull)
        eal.save_loaded_asset(turret)
        log(f"vehicle {uid}: hull {rec['hull_tris']} + turret {rec['turret_tris']} tris, ring {rec['ring_m']}")


def main():
    # CONTENTION_UNITS_ONLY=vehicles (or soldiers) rebuilds just that half on the existing M_Unit, for look-dev turns;
    # =tint rebuilds only the soldiers' side-tint overlay (needs no FBX files).
    only = os.environ.get("CONTENTION_UNITS_ONLY", "")
    if only in ("", "tint"):
        build_side_tint()
    if only == "tint":
        eal.save_directory(ROOT, only_if_is_dirty=True, recursive=True)
        log("done")
        return
    master = unreal.load_asset(f"{MAT_DIR}/M_Unit") if only else None
    if master is None:
        master = build_master()
        only = ""
    if only in ("", "soldiers"):
        soldiers(master)
    if only in ("", "vehicles"):
        vehicles(master)
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    log("done")


main()
