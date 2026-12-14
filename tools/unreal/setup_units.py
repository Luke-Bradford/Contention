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
  Materials/M_SoldierKit, M_SoldierFace, MI_SoldierKit_<f>, MI_SoldierFace_<face>   (Codex run 15-b, #650: when the manifest
                              has `lods`) the Kit slot (sRGB base colour, normal, linear ORM) and the Face slot (sRGB atlas)
  Textures/T_Camo_<f>         the faction camo from tools/art/camo.py (palette colours only, ADR-0008)
  Soldiers/SK_Soldier_<f>_<n> skinned soldier meshes (MPFB body, suit and gear in one mesh, 5 LODs)
  Soldiers/Anims_<f>_<n>/     the mannequin's rifle idle and the combat clips tools/unreal/soldier_anims.py authors (run
                              it first: walk, run, fire, hit, kneel, prone, crawl, #378; deaths ending lying, #443), retargeted to that
                              soldier's skeleton (CONTENTION_UNITS_ONLY=anims redoes only these); the kneeling clips then
                              get a contact pass on that skeleton (kneel_contact, #861: the knee down on the ground)
  Weapons/SM_Rifle_<f>        the faction rifle (static, hung on the hand bone by the game)
  Vehicles/SM_<unit>_Hull, SM_<unit>_Turret   one per slice vehicle type (data/units.csv id), turret pivot at its origin,
                              4 LODs (#379). Since #628 the slice's eight come from Codex run 13 instead
                              (setup_vehicles_r13.py, which also adds the immobilised and wreck meshes); a full run of this
                              script leaves them alone once they are there
  Materials/M_Vehicle, MI_Vehicle_<f>   the vehicle master (#379): paint or camo, grime, chipped edges, dust and the
                              burnt-out wreck state from CC0 ambientCG textures (CONTENTION_CC0), wheels and gun moved
                              by world position offset (see build_vehicle_master)
"""
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pose_edit import AL, Pose, set_keys  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("CONTENTION_UNIT_MESHES", os.path.join(HERE, "..", "..", "Saved", "Units"))
ROOT = "/Game/Units"
MAT_DIR = f"{ROOT}/Materials"
TEX_DIR = f"{ROOT}/Textures"
SOLDIER_DIR = f"{ROOT}/Soldiers"
WEAPON_DIR = f"{ROOT}/Weapons"
VEHICLE_DIR = f"{ROOT}/Vehicles"
RETARGET_DIR = f"{ROOT}/Retarget"

# Retarget source: the template mannequin and the animations the battle view plays (ContentionUnitArt.h: the anim names,
# DeathAnimCount). SRC_* are the combat poses tools/unreal/soldier_anims.py authors on the mannequin (#378).
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
SRC_ANIMS = "/Game/Units/SourceAnims"
ANIMS = {
    "Idle": "/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS",
    "Walk": f"{SRC_ANIMS}/SRC_Walk",
    "Run": f"{SRC_ANIMS}/SRC_Run",
    "Fire": f"{SRC_ANIMS}/SRC_Fire",
    "Hit": f"{SRC_ANIMS}/SRC_Hit",
    "Kneel": f"{SRC_ANIMS}/SRC_Kneel",
    "KneelFire": f"{SRC_ANIMS}/SRC_KneelFire",
    "KneelHit": f"{SRC_ANIMS}/SRC_KneelHit",
    "Prone": f"{SRC_ANIMS}/SRC_Prone",
    "ProneFire": f"{SRC_ANIMS}/SRC_ProneFire",
    "ProneHit": f"{SRC_ANIMS}/SRC_ProneHit",
    "Crawl": f"{SRC_ANIMS}/SRC_Crawl",
    # #818: bent low, the drop to the ground, steps round on the spot.
    "CrouchWalk": f"{SRC_ANIMS}/SRC_CrouchWalk",
    "Dive": f"{SRC_ANIMS}/SRC_Dive",
    "TurnLeft": f"{SRC_ANIMS}/SRC_TurnLeft",
    "TurnRight": f"{SRC_ANIMS}/SRC_TurnRight",
    # The template deaths (MM_Death_*) with a collapse to lying on the ground added (#443).
    **{f"Death{d}": f"{SRC_ANIMS}/SRC_Death{d}" for d in range(5)},
}
SOLDIER_LODS = 5  # LOD n keeps ~0.5^n of the triangles (engine default reduction)
# Vehicle LODs (#379): (share of LOD0 triangles, screen size it starts at). A 7 m hull is ~0.1 of the screen from the
# 100 m reference camera and ~0.06 from the 150 m RTS camera.
VEHICLE_LODS = [(1.0, 1.0), (0.45, 0.3), (0.2, 0.12), (0.08, 0.045)]
CC0 = os.environ.get("CONTENTION_CC0", r"D:\Contention\tools\cc0\ambientcg")  # ambientCG set (tools/assets/fetch_cc0.py)

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
# get_editor_subsystem gives None in a commandlet (as in setup_vehicles_r13.py)
STATIC_MESH_TOOLS = unreal.new_object(unreal.StaticMeshEditorSubsystem)
SKELETAL_MESH_TOOLS = unreal.new_object(unreal.SkeletalMeshEditorSubsystem)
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
        if not eal.delete_asset(path):
            raise RuntimeError(f"cannot delete {path} to rebuild it")
    return assets.create_asset(name, folder, cls, factory)


def node(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def unit_usage(m):
    """M_Unit's usage flags: soldiers are skeletal meshes, the rifles (MI_Rifle_<f>) Nanite static meshes (#444; without
    the flag the engine draws the default material on them). True if a flag changed."""
    changed = False
    for flag in ("used_with_skeletal_mesh", "used_with_nanite"):
        if not m.get_editor_property(flag):
            m.set_editor_property(flag, True)
            changed = True
    return changed


def build_master():
    """M_Unit: lerp(vertex colour, camo, vertex alpha), times a little grime; roughness by parameter."""
    m = fresh("M_Unit", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    unit_usage(m)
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
    # #659: a cap on the up-facing surfaces (world normal Z): what an overhead camera sees of a man is his helmet, shoulders
    # and pack, so the side colour sits there and the camouflage stays visible on the rest of him.
    up = node(m, unreal.MaterialExpressionPixelNormalWS, -1000, 800)
    up_z = node(m, unreal.MaterialExpressionComponentMask, -800, 800, r=False, g=False, b=True, a=False)
    link(up, "", up_z, "")
    up_s = node(m, unreal.MaterialExpressionSaturate, -600, 800)
    link(up_z, "", up_s, "")
    top_op = scalar("TopOpacity", 0.5, -800, 950)
    top_w = op(unreal.MaterialExpressionMultiply, up_s, top_op, -400, 800)
    with_top = op(unreal.MaterialExpressionAdd, both, top_w, -500, 500)
    capped = node(m, unreal.MaterialExpressionSaturate, -300, 400)
    link(with_top, "", capped, "")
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
    kneel_contact(out, tag)
    return out


# Kneeling contact (#861). The retargeter carries the feet over (its IK goals) but not the knee: on legs of other
# proportions the knee on the ground came out 6-17 cm up (EDP 16-17 cm, the pad 8 cm over the ground). Per frame of each
# kneeling clip, the hips go down (or up) until that knee's joint is KNEEL_KNEE_Z over the ground, and both legs are solved
# back onto the feet where the retarget put them (the whole actor is not lowered: that would push the planted boots under).
KNEEL_CLIPS = ("Kneel", "KneelFire", "KneelHit")
KNEEL_KNEE_Z = 8.0  # cm: the right knee joint (calf_r) over the ground; ADC 0's 8.3 put its knee pad at 0.65 cm (Codex)
KNEEL_POLES = {"l": (0.1, 1.0, 0.6), "r": (0.0, 0.4, -1.0)}  # soldier_anims.kneel: front knee up and ahead, back knee down


def kneel_contact(paths, tag):
    for key in KNEEL_CLIPS:
        seq = unreal.load_asset(paths[key])
        keys = AL.get_num_frames(seq) + 1  # get_num_frames counts frame intervals: soldier_anims.write keys N, sets N - 1
        moved = []

        def make(i, seq=seq, moved=moved):
            p = Pose(seq, i)
            feet = {s: (p.pos(f"foot_{s}"), p.rot(f"foot_{s}")) for s in ("l", "r")}
            start = p.pos("pelvis")[2]
            for _ in range(4):
                drop = p.pos("calf_r")[2] - KNEEL_KNEE_Z
                if abs(drop) < 0.2:
                    break
                p.move("pelvis", (0.0, 0.0, -drop))
                for s in ("l", "r"):
                    p.ik(f"thigh_{s}", f"calf_{s}", f"foot_{s}", feet[s][0], KNEEL_POLES[s], feet[s][1])
            moved.append(p.pos("pelvis")[2] - start)
            return p
        set_keys(seq, keys, make, f"kneel contact {tag}")
        eal.save_loaded_asset(seq)
        log(f"{tag} {key}: kneeling knee to {KNEEL_KNEE_Z} cm, hips moved {min(moved):.1f} to {max(moved):.1f} cm")


def soldiers(master):
    manifest = json.load(open(os.path.join(SRC, "soldiers_game.json"), encoding="utf-8"))
    if manifest and all("lods" in rec for rec in manifest):  # Codex run 15-b (#650): authored LODs, Kit and Face materials
        soldiers_r15(manifest)
        return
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


# --- Codex run 15-b soldiers (#650) ------------------------------------------------------------------------------------
# Eight skinned soldiers (two factions x rifleman, gunner, leader, anti-armour) with their three authored LODs, a Kit slot
# (sRGB base colour, OpenGL normal, linear ORM) and a Face slot (sRGB atlas), and the faction rifle and LMG with theirs.
# (The LOD switch distances are the battle view's: python cannot reach a skeletal mesh's LOD screen sizes, see
# ContentionUnitArt::SoldierLodScreenSizes.)
SOLDIER_FACE_ROUGHNESS = 0.55                  # skin: the run's report asks for a skin response on the Face slot
# #659: the kit's albedo is dark on purpose (sRGB median 54, as the photos' uniforms), and Blender's display transform
# lifts darks that the engine's does not: in the engine's look-dev lineup the lit kit read luma ~40 (and ~27 with the sun
# behind the men) against the Blender sheet's 51-57. The kit's base colour is scaled by this before lighting.
def _kit_brightness():
    raw = os.environ.get("CONTENTION_KIT_BRIGHTNESS", "2.0")
    try:
        value = float(raw)
    except ValueError:
        raise SystemExit(f"CONTENTION_KIT_BRIGHTNESS must be a number in [0.1, 8], got {raw!r}")
    if not (0.1 <= value <= 8.0):  # also false for nan
        raise SystemExit(f"CONTENTION_KIT_BRIGHTNESS must be in [0.1, 8], got {raw!r}")
    return value


KIT_BRIGHTNESS = _kit_brightness()


def soldier_master(name, orm_default=None, kit=False, in_place=False):
    """M_SoldierKit / M_SoldierFace: textures by parameter. The kit takes its normal (green flipped on import) and its
    linear ORM (R ambient occlusion, G roughness, B metallic); the face has the atlas and a constant skin roughness."""
    if in_place:  # the kit's look turn (CONTENTION_UNITS_ONLY=kit): its instances and the weapons keep their parent
        m = unreal.load_asset(f"{MAT_DIR}/{name}")
        if m is None:
            raise RuntimeError(f"{MAT_DIR}/{name} is missing: run tools/unreal/setup_units.py in full first")
        mel.delete_all_material_expressions(m)
    else:
        m = fresh(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    default_tex = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    base = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -800, 0, parameter_name="BaseColor",
                texture=default_tex, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if kit:
        gain = node(m, unreal.MaterialExpressionScalarParameter, -800, -120, parameter_name="Brightness",
                    default_value=KIT_BRIGHTNESS)
        lit = node(m, unreal.MaterialExpressionMultiply, -500, 0)
        link(base, "RGB", lit, "A")
        link(gain, "", lit, "B")
        mel.connect_material_property(lit, "", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        mel.connect_material_property(base, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    if kit:  # orm_default: a masks texture to default to, the engine checks the sampler type against it
        flat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
        normal = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -800, 260, parameter_name="Normal",
                      texture=flat, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        orm = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -800, 520, parameter_name="ORM",
                   texture=orm_default, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
        mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
    else:
        rough = node(m, unreal.MaterialExpressionScalarParameter, -400, 300, parameter_name="Roughness",
                     default_value=SOLDIER_FACE_ROUGHNESS)
        mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def soldier_texture(path, name, kind):
    tex = import_file(path, TEX_DIR, name)
    if kind == "color":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", True)  # the run's normals are OpenGL (+Y up)
    else:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    tex.set_editor_property("never_stream", True)
    eal.save_loaded_asset(tex)
    return tex


def texture_instance(name, master, textures):
    mi = fresh(name, MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, master)
    for param, tex in textures.items():
        mel.set_material_instance_texture_parameter_value(mi, param, tex)
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi)
    return mi


def check_lod_records(rec):
    """The manifest's authored LODs: levels 0, 1, 2 in order, for the soldier and for his weapon."""
    for key in ("lods", "weapon_lods"):
        if [e["level"] for e in rec[key]] != [0, 1, 2]:
            raise RuntimeError(f"{rec['faction']}_{rec['variant']}: {key} levels are not 0, 1, 2")


def import_weapon(fbx, lods, name, slot_materials):
    mesh = import_file(os.path.join(SRC, fbx), WEAPON_DIR, name)
    for lod in lods[1:]:
        if STATIC_MESH_TOOLS.import_lod(mesh, lod["level"], os.path.join(SRC, lod["fbx"])) != lod["level"]:
            raise RuntimeError(f"{name}: LOD {lod['level']} was not imported")
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)  # the authored LODs stand; auto-Nanite broke a damage mesh before (#557)
    mesh.set_editor_property("nanite_settings", nanite)
    STATIC_MESH_TOOLS.remove_collisions(mesh)
    for i, slot in enumerate(mesh.static_materials):
        mesh.set_material(i, slot_materials["Face" if str(slot.material_slot_name) == "Face" else "Kit"])
    eal.save_loaded_asset(mesh)
    return mesh


def clear_retarget_assets():
    """The retargeters first, then the IK rigs they point at: the engine will not delete a rig something still references
    (the commandlet cannot ask), and `fresh` would then fail with "already exists"."""
    paths = [str(p).split(".")[0] for p in eal.list_assets(RETARGET_DIR, recursive=False, include_folder=False)]
    content = unreal.Paths.project_content_dir()
    for path in sorted(paths, key=lambda p: not p.rsplit("/", 1)[1].startswith("RTG_")):
        if not path.startswith(RETARGET_DIR + "/"):
            raise RuntimeError(f"{path} is not under {RETARGET_DIR}")
        ok = eal.delete_asset(path)
        # The commandlet's delete leaves the file, and the registry then still lists the asset: remove the file too.
        on_disk = os.path.join(content, path[len("/Game/"):] + ".uasset")
        if os.path.exists(on_disk):
            os.remove(on_disk)
        log(f"cleared {path}: {ok}")
    unreal.SystemLibrary.collect_garbage()
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([RETARGET_DIR], True)


def soldiers_r15(manifest):
    manny = unreal.load_asset(MANNY)
    if manny is None:
        raise RuntimeError(f"missing {MANNY} (template mannequin in Content/Characters, STATUS.md)")
    clear_retarget_assets()
    src_rig = ik_rig("IK_Manny", manny)
    face_master = soldier_master("M_SoldierFace")
    kit_master = None
    kits, faces, weapons = {}, {}, set()
    for rec in manifest:
        check_lod_records(rec)
        fid, n = rec["faction"], rec["variant"]
        mats = rec["materials"]
        if fid not in kits:
            k = mats["Kit"]
            tex = {"BaseColor": soldier_texture(os.path.join(SRC, k["BaseColor"]), f"T_SoldierKit_{fid}_BaseColor", "color"),
                   "Normal": soldier_texture(os.path.join(SRC, k["Normal"]), f"T_SoldierKit_{fid}_Normal", "normal"),
                   "ORM": soldier_texture(os.path.join(SRC, k["ORM"]), f"T_SoldierKit_{fid}_ORM", "masks")}
            if kit_master is None:
                kit_master = soldier_master("M_SoldierKit", tex["ORM"], kit=True)
            kits[fid] = texture_instance(f"MI_SoldierKit_{fid}", kit_master, tex)
        face_file = mats["Face"]["BaseColor"]
        face_name = os.path.splitext(os.path.basename(face_file))[0].replace("_BaseColor", "")
        if face_name not in faces:
            faces[face_name] = texture_instance(f"MI_SoldierFace_{face_name}", face_master, {
                "BaseColor": soldier_texture(os.path.join(SRC, face_file), f"T_SoldierFace_{face_name}", "color")})
        slot_mats = {"Kit": kits[fid], "Face": faces[face_name]}
        # The weapon he holds, once per faction (the rifle for three variants, the LMG for the gunner).
        wname = ("SM_Lmg_" if rec["role"] == "gunner" else "SM_Rifle_") + fid
        if wname not in weapons:
            import_weapon(rec["weapon"], rec["weapon_lods"], wname, slot_mats)
            weapons.add(wname)
        tag = f"{fid}_{n}"
        mesh = import_file(os.path.join(SRC, rec["fbx"]), SOLDIER_DIR, f"SK_Soldier_{tag}")
        for lod in rec["lods"][1:]:
            if SKELETAL_MESH_TOOLS.import_lod(mesh, lod["level"], os.path.join(SRC, lod["fbx"])) != lod["level"]:
                raise RuntimeError(f"SK_Soldier_{tag}: LOD {lod['level']} was not imported")
        extra = list(range(len(rec["lods"]), SKELETAL_MESH_TOOLS.get_lod_count(mesh)))
        if extra:  # a re-import keeps the LODs an earlier import made (the generated 3 and 4 of the first-pass soldiers)
            SKELETAL_MESH_TOOLS.remove_lods(mesh, extra)
        if SKELETAL_MESH_TOOLS.get_lod_count(mesh) != len(rec["lods"]):
            raise RuntimeError(f"SK_Soldier_{tag}: {SKELETAL_MESH_TOOLS.get_lod_count(mesh)} LODs, expected {len(rec['lods'])}")
        # Fresh structs: the ones get_editor_property returns are copies. One material per slot name: Kit and Face.
        slots = []
        for sm in mesh.get_editor_property("materials"):
            slot_name = str(sm.get_editor_property("material_slot_name"))
            if slot_name not in slot_mats:
                raise RuntimeError(f"SK_Soldier_{tag}: unexpected material slot {slot_name!r} (expected Kit and Face)")
            slots.append(unreal.SkeletalMaterial(material_interface=slot_mats[slot_name],
                                                 material_slot_name=sm.get_editor_property("material_slot_name")))
        mesh.set_editor_property("materials", slots)
        eal.save_loaded_asset(mesh)
        log(f"soldier {tag} ({rec['role']}): {SKELETAL_MESH_TOOLS.get_lod_count(mesh)} LODs, slots "
            f"{[str(s.get_editor_property('material_slot_name')) for s in mesh.get_editor_property('materials')]}")
        tgt_rig = ik_rig(f"IK_Soldier_{tag}", mesh)
        rtg = retargeter(f"RTG_Manny_to_{tag}", src_rig, tgt_rig, manny, mesh)
        retarget_anims(rtg, manny, mesh, f"{SOLDIER_DIR}/Anims_{tag}", tag)
        log(f"soldier {tag}: {rec['tris']} tris at LOD0")


def soldier_anims_only():
    """Retarget ANIMS again onto the soldier meshes already built, with their retargeters (CONTENTION_UNITS_ONLY=anims:
    after tools/unreal/soldier_anims.py changes a pose; needs no FBX files)."""
    manny = unreal.load_asset(MANNY)
    done = 0
    for path in sorted(eal.list_assets(SOLDIER_DIR, recursive=False, include_folder=False)):
        name = path.rsplit("/", 1)[1].split(".")[0]
        if not name.startswith("SK_Soldier_") or name.endswith(("_Skeleton", "_PhysicsAsset")):
            continue
        tag = name[len("SK_Soldier_"):]
        mesh = unreal.load_asset(f"{SOLDIER_DIR}/{name}")
        rtg = unreal.load_asset(f"{RETARGET_DIR}/RTG_Manny_to_{tag}")
        if mesh is None or rtg is None:
            raise RuntimeError(f"soldier {tag}: missing mesh or retargeter (run setup_units.py in full first)")
        retarget_anims(rtg, manny, mesh, f"{SOLDIER_DIR}/Anims_{tag}", tag)
        done += 1
    if done == 0:
        raise RuntimeError(f"no soldier meshes under {SOLDIER_DIR}")


def cc0_texture(aid, suffix, kind):
    """One map of an ambientCG CC0 set (tools/assets/fetch_cc0.py) as /Game/Units/Textures/T_<id>_<suffix>."""
    path = os.path.join(CC0, aid, f"{aid}_2K-JPG_{suffix}.jpg")
    if not os.path.exists(path):
        raise RuntimeError(f"missing CC0 texture {path} (set CONTENTION_CC0 or run tools/assets/fetch_cc0.py)")
    tex = import_file(path, TEX_DIR, f"T_{aid}_{suffix}")
    if kind == "normal":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    tex.set_editor_property("never_stream", True)
    eal.save_loaded_asset(tex)
    return tex


# M_Vehicle's surface (#379), in one Custom node so the layering reads as code. Inputs: VC/VA vertex colour and alpha
# (sRGB bytes; alpha 1 = camo), Camo (the faction camo), AOE (UV1: AO, edge), Anim (UV3: spin, surface class), Piv
# (UV2: pivot x, z in metres), UV0 (metres), LP (local position, cm), NZ (world normal z), five CC0 samples (Mottle:
# Concrete034, Streak: MetalPlates013, Chip: Metal064 at a finer scale, Dust: Ground054, Rust: Metal064) and the
# parameters. Returns base colour and roughness; METAL_HLSL gives metallic from the same classes and wear.
SURFACE_HLSL = r"""
float3 w = float3(0.3, 0.59, 0.11);
float3 vc = pow(saturate(VC.rgb), 2.2);
float3 col = lerp(vc, Camo.rgb * CamoTint.rgb, saturate(VA.x));
float cls = round(Anim.y);
float ao = saturate(AOE.x);
float edge = saturate(AOE.y);
float lz = LP.z / 100.0;
// The CC0 maps are low in contrast: centre and scale each to about -1..1 (5th..95th percentile).
float nM = clamp((Mottle.r - 0.485) * 20.0, -1.5, 1.5);
float nS = saturate((0.095 - dot(Streak.rgb, w)) * 22.0);
float nC = clamp((dot(Chip.rgb, w) - 0.121) * 28.0, -1.5, 1.5);
float nD = clamp((Dust.g - 0.258) * 30.0, -1.5, 1.5);
float rough = 0.55 + 0.06 * nM;
float wearable = 1.0;
float dustTake = 1.0;
if (cls == 1) { rough = 0.9; wearable = 0.0; dustTake = 1.1; }
else if (cls == 2) {
    float dir = lz > Piv.y ? 1.0 : -1.0;
    float p = frac((UV0.x + dir * Dist) / 0.16);
    float link = smoothstep(0.0, 0.1, p) * (1.0 - smoothstep(0.6, 0.72, p));
    col = col * lerp(0.35, 1.3, link);
    rough = lerp(0.85, 0.45, link); wearable = 0.0; dustTake = 1.5;
}
else if (cls == 3) { rough = 0.05; wearable = 0.0; dustTake = 0.3; }
else if (cls == 4) { rough = 0.4; wearable = 0.0; dustTake = 0.5; }
else if (cls == 5) { rough = 0.95; wearable = 0.0; col *= 1.0 + 0.14 * nC; }
else { col *= 1.0 + 0.1 * nM; }
float vertical = 1.0 - abs(NZ.z);
col = lerp(col, col * float3(0.5, 0.45, 0.37), nS * vertical * Grime);
col *= lerp(1.0, lerp(0.3, 1.0, ao), Grime);
float chip = saturate((edge * 1.4 + nC * 0.35 - 0.95) * 5.0) * wearable * Wear;
col = lerp(col, float3(0.04, 0.038, 0.034), chip);
rough = lerp(rough, 0.35, chip);
float low = saturate(1.0 - lz / DustHeight);
float dustMask = (low * low * dustTake + saturate(NZ.z) * 0.18) * DustAmount;
float d = saturate((dustMask + nD * 0.18 + nM * 0.1 - 0.35) * 2.5);
col = lerp(col, Dust.rgb * 0.45, d * 0.85);
rough = lerp(rough, 0.95, d);
// Burnt out: soot black, grey ash in patches, rust where the paint burnt off (edges and streaks).
float3 soot = lerp(float3(0.014, 0.013, 0.012), float3(0.06, 0.058, 0.055), saturate(0.3 + nM * 0.5));
float rustMix = saturate(nC * 0.45 + nS * 0.5 + edge * 0.5 - 0.35);
float3 burnt = lerp(soot, Rust.rgb * 0.4, rustMix) * lerp(0.5, 1.0, ao);
col = lerp(col, burnt, saturate(Burnt));
rough = lerp(rough, 0.92, saturate(Burnt));
return float4(col * Brightness, rough);
"""
METAL_HLSL = r"""
float cls = round(Anim.y);
float m = cls == 2 ? 0.35 : (cls == 4 ? 0.6 : 0.0);
float nC = clamp((dot(Chip.rgb, float3(0.3, 0.59, 0.11)) - 0.121) * 28.0, -1.5, 1.5);
float wearable = cls == 0 ? 1.0 : 0.0;
float chip = saturate((saturate(AOE.y) * 1.4 + nC * 0.35 - 0.95) * 5.0) * wearable * Wear;
return lerp(max(m, chip * 0.7), 0.0, saturate(Burnt));
"""
# World position offset (local cm): wheels (UV3.x = radius > 0) turn about their axle (UV2) by the distance travelled,
# top forward; the gun (UV3.x < 0) pitches about its trunnion by GunPitch degrees (up positive).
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


def custom_node(m, code, inputs, out_type, x, y, desc):
    e = node(m, unreal.MaterialExpressionCustom, x, y, code=code, output_type=out_type, description=desc)
    ins = []
    for name in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        ins.append(ci)
    e.set_editor_property("inputs", ins)
    return e


def build_vehicle_master():
    """M_Vehicle (#379): vertex-colour paint or camo, then paint mottling, streaked grime down vertical faces, cavity
    grime from the baked AO, chipped paint on edges, dust on the lower hull and upward faces (CC0 ambientCG textures),
    and a burnt-out state (Burnt 0..1) for wrecks; a CC0 metal normal map for surface relief; wheels turned and the gun
    pitched by world position offset (Dist metres, GunPitch degrees, set per vehicle by the battle view)."""
    m = fresh("M_Vehicle", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    tex = {
        "Mottle": cc0_texture("Concrete034", "Color", "color"),
        "Streak": cc0_texture("MetalPlates013", "Color", "color"),
        "Rust": cc0_texture("Metal064", "Color", "color"),
        "Dust": cc0_texture("Ground054", "Color", "color"),
        "Normal": cc0_texture("Metal027", "NormalDX", "normal"),
    }

    def scalar(name, default, x, y):
        return node(m, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=default)

    def uv(index, x, y):
        return node(m, unreal.MaterialExpressionTextureCoordinate, x, y, coordinate_index=index)

    def sample(t, uvs, x, y, sampler=None):
        props = {"texture": t}
        if sampler is not None:
            props["sampler_type"] = sampler
        e = node(m, unreal.MaterialExpressionTextureSample, x, y, **props)
        link(uvs, "", e, "UVs")
        return e

    def scaled(base, k, x, y):
        c = node(m, unreal.MaterialExpressionConstant, x - 150, y + 60, r=k)
        e = node(m, unreal.MaterialExpressionMultiply, x, y)
        link(base, "", e, "A")
        link(c, "", e, "B")
        return e

    uv0 = uv(0, -2600, 0)
    rep = scalar("CamoRepeatsPerMetre", 0.25, -2600, 120)
    camo_uv = node(m, unreal.MaterialExpressionMultiply, -2400, 60)
    link(uv0, "", camo_uv, "A")
    link(rep, "", camo_uv, "B")
    camo = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -2200, 60, parameter_name="Camo",
                texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    link(camo_uv, "", camo, "UVs")
    mottle = sample(tex["Mottle"], scaled(uv0, 0.22, -2400, 260), -2200, 260)
    streak = sample(tex["Streak"], scaled(uv0, 0.35, -2400, 460), -2200, 460)
    chip = sample(tex["Rust"], scaled(uv0, 0.9, -2400, 660), -2200, 660)
    dust = sample(tex["Dust"], scaled(uv0, 0.45, -2400, 860), -2200, 860)
    rust = sample(tex["Rust"], scaled(uv0, 0.4, -2400, 1060), -2200, 1060)
    vc = node(m, unreal.MaterialExpressionVertexColor, -2200, -300)
    lp = node(m, unreal.MaterialExpressionLocalPosition, -2200, -150)
    nz = node(m, unreal.MaterialExpressionVertexNormalWS, -2200, -80)
    uv1, uv2, uv3 = uv(1, -2200, 1260), uv(2, -2200, 1360), uv(3, -2200, 1460)
    params = {
        "CamoTint": node(m, unreal.MaterialExpressionVectorParameter, -1900, 1300, parameter_name="CamoTint",
                         default_value=unreal.LinearColor(1, 1, 1, 1)),
        "Grime": scalar("Grime", 0.75, -1900, 1450), "Wear": scalar("Wear", 1.0, -1900, 1550),
        "DustAmount": scalar("DustAmount", 1.0, -1900, 1650), "DustHeight": scalar("DustHeight", 1.3, -1900, 1750),
        "Burnt": scalar("Burnt", 0.0, -1900, 1850), "Brightness": scalar("Brightness", 1.0, -1900, 1950),
        "Dist": scalar("Dist", 0.0, -1900, 2050), "GunPitch": scalar("GunPitch", 0.0, -1900, 2150),
    }
    feeds = {"VC": (vc, ""), "VA": (vc, "A"), "Camo": (camo, "RGB"), "AOE": (uv1, ""), "Anim": (uv3, ""),
             "Piv": (uv2, ""), "UV0": (uv0, ""), "LP": (lp, ""), "NZ": (nz, ""), "Mottle": (mottle, "RGB"),
             "Streak": (streak, "RGB"), "Chip": (chip, "RGB"), "Dust": (dust, "RGB"), "Rust": (rust, "RGB")}
    feeds.update({k: (v, "") for k, v in params.items()})

    def wire(code, names, out_type, x, y, desc):
        e = custom_node(m, code, names, out_type, x, y, desc)
        for n in names:
            src, out = feeds[n]
            link(src, out, e, n)
        return e

    surface_in = ["VC", "VA", "Camo", "AOE", "Anim", "Piv", "UV0", "LP", "NZ", "Mottle", "Streak", "Chip", "Dust",
                  "Rust", "CamoTint", "Grime", "Wear", "DustAmount", "DustHeight", "Burnt", "Brightness", "Dist"]
    surface = wire(SURFACE_HLSL, surface_in, unreal.CustomMaterialOutputType.CMOT_FLOAT4, -1400, 0, "Vehicle surface")
    metal = wire(METAL_HLSL, ["Anim", "AOE", "Chip", "Wear", "Burnt"], unreal.CustomMaterialOutputType.CMOT_FLOAT1,
                 -1400, 500, "Vehicle metallic")
    spin = wire(SPIN_HLSL, ["Anim", "Piv", "LP", "Dist", "GunPitch"], unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                -1400, 900, "Wheel spin and gun pitch (local cm)")
    rgb = node(m, unreal.MaterialExpressionComponentMask, -1100, 0, r=True, g=True, b=True, a=False)
    link(surface, "", rgb, "")
    alpha = node(m, unreal.MaterialExpressionComponentMask, -1100, 150, r=False, g=False, b=False, a=True)
    link(surface, "", alpha, "")
    mel.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(alpha, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    to_world = node(m, unreal.MaterialExpressionTransform, -1100, 900,
                    transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                    transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    link(spin, "", to_world, "")
    mel.connect_material_property(to_world, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    # Normal: the CC0 metal relief, flattened to NormalStrength.
    nrm = sample(tex["Normal"], scaled(uv0, 0.8, -1600, 1250), -1400, 1250,
                 unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    flat = node(m, unreal.MaterialExpressionConstant3Vector, -1400, 1450, constant=unreal.LinearColor(0, 0, 1, 1))
    strength = scalar("NormalStrength", 0.45, -1400, 1550)
    blend = node(m, unreal.MaterialExpressionLinearInterpolate, -1100, 1300)
    link(flat, "", blend, "A")
    link(nrm, "RGB", blend, "B")
    link(strength, "", blend, "Alpha")
    mel.connect_material_property(blend, "", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    log("built M_Vehicle")
    return m


def vehicle_mesh_settings(mesh):
    """Keep the baked UV1..3 (no lightmap UVs written over them, full precision for the pivots), keep the exported
    normals, no Nanite (the wheels turn by world position offset), and three LODs below the full mesh."""
    # get_editor_subsystem returns None in the pythonscript commandlet; a fresh instance works (no state needed).
    sub = unreal.new_object(unreal.StaticMeshEditorSubsystem)
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    opts = unreal.StaticMeshReductionOptions()
    opts.set_editor_property("auto_compute_lod_screen_size", False)
    lods = []
    for share, screen in VEHICLE_LODS:
        s = unreal.StaticMeshReductionSettings()
        s.set_editor_property("percent_triangles", share)
        s.set_editor_property("screen_size", screen)
        lods.append(s)
    opts.set_editor_property("reduction_settings", lods)
    sub.set_lods(mesh, opts)
    for lod in range(sub.get_lod_count(mesh)):
        b = sub.get_lod_build_settings(mesh, lod)
        b.set_editor_property("generate_lightmap_u_vs", False)
        b.set_editor_property("use_full_precision_u_vs", True)
        b.set_editor_property("recompute_normals", False)
        b.set_editor_property("recompute_tangents", True)
        sub.set_lod_build_settings(mesh, lod, b)
    log(f"{mesh.get_name()}: {sub.get_lod_count(mesh)} LODs, LOD0 {sub.get_number_verts(mesh, 0)} verts, "
        f"UV channels {sub.get_num_uv_channels(mesh, 0)}")


def vehicles():
    path = os.path.join(SRC, "vehicles.json")
    if not os.path.exists(path):
        log("no vehicles.json: skipping vehicles (run tools/unreal/vehicle_meshes.py)")
        return
    manifest = json.load(open(path, encoding="utf-8"))
    master = build_vehicle_master()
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
            mats[fid] = instance(f"MI_Vehicle_{fid}", master, camo, {"CamoRepeatsPerMetre": 0.25})
        hull = import_file(os.path.join(SRC, f"{uid}_hull.fbx"), VEHICLE_DIR, f"SM_{uid}_Hull")
        turret = import_file(os.path.join(SRC, f"{uid}_turret.fbx"), VEHICLE_DIR, f"SM_{uid}_Turret")
        for mesh in (hull, turret):
            vehicle_mesh_settings(mesh)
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
    # =tint rebuilds only the soldiers' side-tint overlay, =anims only the soldiers' animations, =usage only sets M_Unit's
    # usage flags (none of these needs FBX files).
    only = os.environ.get("CONTENTION_UNITS_ONLY", "")
    if only == "kit":  # #659: only the kit master's brightness; the textures, instances and meshes stay
        orm = unreal.load_asset(f"{TEX_DIR}/T_SoldierKit_adc_ORM")
        if orm is None:
            raise RuntimeError(f"{TEX_DIR}/T_SoldierKit_adc_ORM is missing: run tools/unreal/setup_units.py in full first")
        soldier_master("M_SoldierKit", orm, kit=True, in_place=True)
        eal.save_directory(MAT_DIR, only_if_is_dirty=True, recursive=False)
        log(f"M_SoldierKit rebuilt, Brightness {KIT_BRIGHTNESS}")
        return
    if only == "anims":
        soldier_anims_only()
        eal.save_directory(SOLDIER_DIR, only_if_is_dirty=False, recursive=True)
        log("done")
        return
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
    elif unit_usage(master):  # an M_Unit made before a usage flag was added (#444)
        mel.recompile_material(master)
        eal.save_loaded_asset(master)
        log("M_Unit usage flags updated")
    if only == "usage":
        log("done")
        return
    if only in ("", "soldiers"):
        soldiers(master)
    if only in ("", "vehicles"):
        # Codex run 13's models (setup_vehicles_r13.py, #628) replaced these first-pass hulls and turrets: a full run must not
        # put the old ones back over them. CONTENTION_UNITS_ONLY=vehicles still does, on purpose.
        if only == "" and eal.does_asset_exist(f"{VEHICLE_DIR}/SM_adc_mbt_Hull_Wreck"):
            log("vehicles: run 13 models are in place (setup_vehicles_r13.py): not importing the first-pass FBX")
        else:
            vehicles()
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    log("done")


main()
