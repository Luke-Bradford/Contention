"""Build the look-dev battle map for the simcore battle view (#3), by script (CLAUDE.md rule 5).

Run headless from the repo root:
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -script="tools/unreal/setup_battle_map.py" -unattended

Creates, under /Game (Content/ lives in Perforce, never git):
  /Game/Environment/Ground/   CC0 ambientCG grass + earth textures and M_FieldGround, a world-aligned
                              material that blends the two with a large-scale mask so tiling never shows
  /Game/Maps/Battle           a 4 km flat field with sun, sky atmosphere, sky light, clouds and fog

Also prints the mannequin material's parameters and skeleton sockets (used by ContentionBattleView).
Textures come from the ambientCG folder that tools/assets/fetch_cc0.py fills (CC0). Set CONTENTION_CC0 to
it first, e.g. on the home server: set CONTENTION_CC0=D:/Tools/cc0/ambientcg
"""
import os

import unreal

CC0 = os.environ.get("CONTENTION_CC0")
if not CC0 or not os.path.isdir(CC0):
    raise SystemExit("set CONTENTION_CC0 to the ambientCG folder from tools/assets/fetch_cc0.py")
GROUND_DIR = "/Game/Environment/Ground"
MAP_PATH = "/Game/Maps/Battle"
SETS = {"Grass004": "grass", "Ground054": "earth"}  # ambientCG id -> role

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary


def report_mannequin():
    mat = unreal.load_asset("/Game/Characters/Mannequins/Materials/M_Mannequin")
    if mat:
        print("CONTENTION M_Mannequin vector params:", [str(n) for n in mel.get_vector_parameter_names(mat)])
        print("CONTENTION M_Mannequin scalar params:", [str(n) for n in mel.get_scalar_parameter_names(mat)])
    mesh = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
    if mesh:
        names = [str(mesh.get_socket_by_index(i).get_editor_property("socket_name")) for i in range(mesh.num_sockets())]
        print("CONTENTION mannequin sockets:", names)


def import_texture(path, dest_name, kind):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = GROUND_DIR
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    assets.import_asset_tasks([task])
    tex = unreal.load_asset(f"{GROUND_DIR}/{dest_name}")
    if kind == "normal":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    elif kind == "mask":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    eal.save_loaded_asset(tex)
    return tex


def textures():
    out = {}
    for aid, role in SETS.items():
        base = f"{CC0}/{aid}/{aid}_2K-JPG_"
        out[role] = {
            "color": import_texture(base + "Color.jpg", f"T_{aid}_Color", "color"),
            "normal": import_texture(base + "NormalDX.jpg", f"T_{aid}_Normal", "normal"),
            "rough": import_texture(base + "Roughness.jpg", f"T_{aid}_Roughness", "mask"),
            "height": import_texture(base + "Displacement.jpg", f"T_{aid}_Height", "mask"),
        }
    return out


def node(mat, cls, x, y, **props):
    e = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def link(a, out, b, inp):
    if not mel.connect_material_expressions(a, out, b, inp):
        raise RuntimeError(f"cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def sample(mat, tex, uv, x, y, normal=False, mask=False):
    st = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else (
        unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE if mask else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if mask:
        st = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
    s = node(mat, unreal.MaterialExpressionTextureSample, x, y, texture=tex, sampler_type=st)
    link(uv, "", s, "UVs")
    return s


def build_material(t):
    path = f"{GROUND_DIR}/M_FieldGround"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = assets.create_asset("M_FieldGround", GROUND_DIR, unreal.Material, unreal.MaterialFactoryNew())

    wp = node(mat, unreal.MaterialExpressionWorldPosition, -1800, 0)
    xy = node(mat, unreal.MaterialExpressionComponentMask, -1600, 0, r=True, g=True, b=False, a=False)
    link(wp, "", xy, "")
    uv_grass = node(mat, unreal.MaterialExpressionMultiply, -1400, -300, const_b=1.0 / 250.0)   # 2.5 m tiles
    uv_earth = node(mat, unreal.MaterialExpressionMultiply, -1400, 0, const_b=1.0 / 320.0)
    uv_macro = node(mat, unreal.MaterialExpressionMultiply, -1400, 300, const_b=1.0 / 9000.0)  # 90 m patches
    uv_macro2 = node(mat, unreal.MaterialExpressionMultiply, -1400, 500, const_b=1.0 / 2300.0)
    for m in (uv_grass, uv_earth, uv_macro, uv_macro2):
        link(xy, "", m, "A")

    g, e = t["grass"], t["earth"]
    g_col = sample(mat, g["color"], uv_grass, -1100, -600)
    e_col = sample(mat, e["color"], uv_earth, -1100, -350)
    g_nrm = sample(mat, g["normal"], uv_grass, -1100, -100, normal=True)
    e_nrm = sample(mat, e["normal"], uv_earth, -1100, 150, normal=True)
    g_rgh = sample(mat, g["rough"], uv_grass, -1100, 400, mask=True)
    e_rgh = sample(mat, e["rough"], uv_earth, -1100, 600, mask=True)
    macro = sample(mat, e["height"], uv_macro, -1100, 850, mask=True)
    macro2 = sample(mat, g["height"], uv_macro2, -1100, 1050, mask=True)

    # Worn earth only where the large-scale mask peaks: alpha = saturate((m - 0.68) * 6)
    sub = node(mat, unreal.MaterialExpressionAdd, -800, 850, const_b=-0.68)
    link(macro, "R", sub, "A")
    gain = node(mat, unreal.MaterialExpressionMultiply, -650, 850, const_b=6.0)
    link(sub, "", gain, "A")
    alpha = node(mat, unreal.MaterialExpressionSaturate, -500, 850)
    link(gain, "", alpha, "")

    # The ambientCG earth is pale sand at field scale: darken it toward wet loam.
    e_dark = node(mat, unreal.MaterialExpressionMultiply, -700, -350, const_b=0.45)
    link(e_col, "RGB", e_dark, "A")
    # Grass is lush lawn green: pull green down toward a working-farm field.
    g_tint = node(mat, unreal.MaterialExpressionConstant3Vector, -850, -500,
                  constant=unreal.LinearColor(0.95, 0.78, 0.62, 1.0))
    g_dull = node(mat, unreal.MaterialExpressionMultiply, -700, -600)
    link(g_col, "RGB", g_dull, "A")
    link(g_tint, "", g_dull, "B")
    col = node(mat, unreal.MaterialExpressionLinearInterpolate, -400, -500)
    link(g_dull, "", col, "A")
    link(e_dark, "", col, "B")
    link(alpha, "", col, "Alpha")
    # Broad brightness variation (0.6..0.9) so no two patches of grass look alike.
    vary = node(mat, unreal.MaterialExpressionLinearInterpolate, -400, 1050, const_a=0.6, const_b=0.9)
    link(macro2, "R", vary, "Alpha")
    tint = node(mat, unreal.MaterialExpressionMultiply, -200, -500)
    link(col, "", tint, "A")
    link(vary, "", tint, "B")
    mel.connect_material_property(tint, "", unreal.MaterialProperty.MP_BASE_COLOR)

    nrm = node(mat, unreal.MaterialExpressionLinearInterpolate, -400, 0)
    link(g_nrm, "RGB", nrm, "A")
    link(e_nrm, "RGB", nrm, "B")
    link(alpha, "", nrm, "Alpha")
    mel.connect_material_property(nrm, "", unreal.MaterialProperty.MP_NORMAL)

    rgh = node(mat, unreal.MaterialExpressionLinearInterpolate, -400, 450)
    link(g_rgh, "R", rgh, "A")
    link(e_rgh, "R", rgh, "B")
    link(alpha, "", rgh, "Alpha")
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)
    return mat


def spawn(cls, loc=(0, 0, 0), rot=(0, 0, 0)):
    return unreal.EditorLevelLibrary.spawn_actor_from_class(
        cls, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))


def build_map(ground):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if eal.does_asset_exist(MAP_PATH):
        eal.delete_asset(MAP_PATH)
    les.new_level(MAP_PATH)

    plane = spawn(unreal.StaticMeshActor, (0, 25000, 0))
    smc = plane.static_mesh_component
    smc.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    smc.set_material(0, ground)
    plane.set_actor_scale3d(unreal.Vector(4000, 4000, 1))  # 1 m plane -> 4 km field
    plane.set_actor_label("Field")

    sun = spawn(unreal.DirectionalLight, (0, 0, 50000), (0, -24, 135))  # low afternoon sun, long shadows
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_editor_property("intensity", 9.0)
    sc.set_editor_property("atmosphere_sun_light", True)
    sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    spawn(unreal.SkyAtmosphere)
    sky = spawn(unreal.SkyLight, (0, 0, 2000))
    skc = sky.get_component_by_class(unreal.SkyLightComponent)
    skc.set_editor_property("real_time_capture", True)
    skc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0))
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.012)
    fc.set_editor_property("fog_height_falloff", 0.08)
    fc.set_editor_property("enable_volumetric_fog", True)
    spawn(unreal.VolumetricCloud)
    spawn(unreal.PlayerStart, (0, -20000, 200))
    les.save_current_level()


report_mannequin()
tex = textures()
mat = build_material(tex)
build_map(mat)
print("CONTENTION battle map ready:", MAP_PATH)
