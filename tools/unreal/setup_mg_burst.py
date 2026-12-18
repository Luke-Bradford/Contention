"""Import Codex's crew MG burst (#1075, Part of #904; tools/art/court/MG_BURST.md) for the battle view: the flash and tracer
atlas with its material, and the three sound edits per distance layer as one MetaSound per edit.

Run headless from the repo root, after import_353_audio.py (it needs SM_CombatMaster), under the editor lock:
  set CONTENTION_BURST=D:/Repos/Contention/Saved/Court/Burst904   (Codex's private pack; this is the default)
  UnrealEditor-Cmd.exe <worktree>/Contention.uproject -run=pythonscript -unattended -nullrhi -script="<worktree>/tools/unreal/setup_mg_burst.py"

Writes (Content/ lives in Perforce, never git); a re-run deletes and rebuilds exactly these:
  /Game/Fx/Textures/T_FxMgBurst    mg_burst.png: linear (the atlas is linear emissive), never streamed, box mips, trilinear,
                                   masks compression (straight RGBA, no sRGB), as Codex's staged T_mg_burst
  /Game/Fx/M_FxMgBurst             unlit additive, for instanced meshes: five per-instance floats R, G, B gain, strength and
                                   (cell + 0.5) / 64; Codex's tile-clamped sampler (mg_burst.SAMPLE_HLSL). The battle view draws
                                   MG flashes (cells 0-59) and MG tracer streaks (60-63) with it (ContentionVfxComponent)
  /Game/Audio/shot_mg/burst/<layer>/mg_<layer>_<k>   the twelve edits (k = 0..2), routed to SM_CombatMaster
  /Game/Audio/shot_mg/burst/MS_shot_mg_burst_<k>     edit k's four layers mixed by GainClose/Mid/Far/Distant and LowpassHz,
                                   the graph of MS_shot_mg (import_353_audio.build_metasound); ContentionAudioComponent plays one
                                   per MG report voice when they exist, else MS_shot_mg
Every source is checked first: burst.json and cuts.json against tools/art/court/mg_release.json, the atlas and each WAV against
those, and the layout against the one the C++ assumes (mg_burst.check_atlas). Nothing is deleted before that passes. Nothing under
/Game/Bench is touched: Codex's staged M_MG_Burst is not installed; this builds the lane's own copy from the same sources.
"""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mg_burst  # noqa: E402  (this folder: pure rules and tests)

# import_353_audio builds its own sets when given a WAV folder on the command line; import it for its MetaSound builder only.
_argv, sys.argv = sys.argv, sys.argv[:1]
try:
    import import_353_audio as a353  # noqa: E402
finally:
    sys.argv = _argv

SOURCE = os.environ.get("CONTENTION_BURST", "D:/Repos/Contention/Saved/Court/Burst904")
RELEASE = os.path.join(HERE, "..", "art", "court", "mg_release.json")
MASTER = "/Game/Audio/SM_CombatMaster"

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def log(text):
    unreal.log(f"CONTENTION mg burst: {text}")


def read(rel):
    with open(os.path.join(SOURCE, rel), "rb") as f:
        return f.read()


def check():
    with open(RELEASE, encoding="utf-8") as f:
        release = json.load(f)
    burst, cuts = mg_burst.check_release(release, read)
    mg_burst.check_atlas(burst, read(burst["texture"]))
    plan = mg_burst.wav_plan(cuts)
    for rel, sha, *_ in plan:
        got = mg_burst.sha256(read(f"shot_mg/{rel}"))
        if got != sha:
            raise ValueError(f"shot_mg/{rel}: sha256 {got} is not cuts.json's {sha}")
    return burst, plan


def delete(path):
    if eal.does_asset_exist(path):
        if not eal.delete_asset(path) or eal.does_asset_exist(path):
            raise RuntimeError(f"{path} could not be deleted (still referenced?)")


def import_file(src, folder, name, cls):
    task = unreal.AssetImportTask()
    for k, v in dict(filename=os.path.abspath(src), destination_path=folder, destination_name=name, automated=True,
                     replace_existing=True, save=False).items():
        task.set_editor_property(k, v)
    tools.import_asset_tasks([task])
    path = f"{folder}/{name}"
    made = [str(p).split(".")[0] for p in task.get_editor_property("imported_object_paths")]
    if made != [path]:
        raise RuntimeError(f"{src}: the import made {made}, not {path}")
    asset = unreal.load_asset(path)
    if not isinstance(asset, cls):
        raise RuntimeError(f"{path} is {type(asset).__name__}, not {cls.__name__}")
    return asset


def build_texture(burst):
    sheet = import_file(os.path.join(SOURCE, burst["texture"]), f"{mg_burst.FX_ROOT}/Textures", mg_burst.TEXTURE, unreal.Texture2D)
    sheet.set_editor_property("srgb", False)
    sheet.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    sheet.set_editor_property("never_stream", True)
    sheet.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    sheet.set_editor_property("filter", unreal.TextureFilter.TF_TRILINEAR)
    sheet.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
    if not eal.save_loaded_asset(sheet, False):
        raise RuntimeError(mg_burst.texture_path())
    return sheet


def build_material(sheet):
    mat = tools.create_asset(mg_burst.MATERIAL, mg_burst.FX_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    def node(cls, x, y, **props):
        n = mel.create_material_expression(mat, cls, x, y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def link(src, dst, key):
        if not mel.connect_material_expressions(src, "", dst, key):
            raise RuntimeError(f"{mg_burst.MATERIAL}: link to {key}")

    sources = [("Sheet", node(unreal.MaterialExpressionTextureObject, -920, -330, texture=sheet,
                              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)),
               ("LocalUV", node(unreal.MaterialExpressionTextureCoordinate, -920, -120))]
    for i, name in enumerate(mg_burst.CUSTOM_DATA):
        sources.append((name, node(unreal.MaterialExpressionPerInstanceCustomData, -920, i * 120, data_index=i,
                                   const_default_value=1.0 if i < 4 else 0.0)))
    expr = node(unreal.MaterialExpressionCustom, -550, -110, code=mg_burst.SAMPLE_HLSL, description="MG flash and tracer",
                output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for name, _ in sources:
        p = unreal.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    expr.set_editor_property("inputs", pins)
    for name, src in sources:
        link(src, expr, name)
    for rgb, prop in ((True, unreal.MaterialProperty.MP_EMISSIVE_COLOR), (False, unreal.MaterialProperty.MP_OPACITY)):
        mask = node(unreal.MaterialExpressionComponentMask, -260, 0 if rgb else 230, r=rgb, g=rgb, b=rgb, a=not rgb)
        link(expr, mask, "")
        if not mel.connect_material_property(mask, "", prop):
            raise RuntimeError(f"{mg_burst.MATERIAL}: {prop}")
    mel.recompile_material(mat)
    if not eal.save_loaded_asset(mat, False):
        raise RuntimeError(mg_burst.material_path())
    return mat


def build_audio(plan):
    master = unreal.load_asset(MASTER)
    if not isinstance(master, unreal.SoundSubmix):
        raise RuntimeError(f"{MASTER} missing: run import_353_audio.py first")
    for rel, _, _, _, folder, name in plan:
        wave = import_file(os.path.join(SOURCE, "shot_mg", rel), folder, name, unreal.SoundWave)
        wave.set_editor_property("sound_submix_object", master)
        if not eal.save_loaded_asset(wave, False):
            raise RuntimeError(f"{folder}/{name}")
    built = []
    for take, layers in mg_burst.metasound_layers(plan).items():
        name = mg_burst.metasound_name(take)
        a353.build_metasound(mg_burst.SET, layers, name=name, folder=mg_burst.burst_dir())
        # The builder hands back its document interface, which has no submix property: route the saved asset, as
        # import_353_audio.route_to_submix does MS_shot_mg, and read it back.
        ms = unreal.load_asset(f"{mg_burst.burst_dir()}/{name}")
        if not isinstance(ms, unreal.MetaSoundSource):
            raise RuntimeError(f"{name} was not built")
        ms.set_editor_property("sound_submix_object", master)
        if not eal.save_loaded_asset(ms, False) or ms.get_editor_property("sound_submix_object") != master:
            raise RuntimeError(f"{name}: not saved with SM_CombatMaster")
        built.append(name)
    return built


def main():
    burst, plan = check()
    log(f"{SOURCE}: atlas and {len(plan)} edits match mg_release.json")
    # Users before what they use: the editor will not delete a texture a material still references.
    delete(mg_burst.material_path())
    delete(mg_burst.texture_path())
    for take in range(mg_burst.TAKES):
        delete(f"{mg_burst.burst_dir()}/{mg_burst.metasound_name(take)}")
    for _, _, _, _, folder, name in plan:
        delete(f"{folder}/{name}")
    sheet = build_texture(burst)
    unreal.SystemLibrary.execute_console_command(None, "Editor.AsyncTextureCompilationFinishAll")
    log(f"{mg_burst.texture_path()}: {sheet.blueprint_get_size_x()} x {sheet.blueprint_get_size_y()}, linear, never streamed")
    build_material(sheet)
    log(f"{mg_burst.material_path()}: additive unlit, {len(mg_burst.CUSTOM_DATA)} custom floats")
    built = build_audio(plan)
    log(f"{len(plan)} edits under {mg_burst.burst_dir()}, MetaSounds {built}")
    if a353.FAILURES:
        raise RuntimeError(f"MetaSound build failed: {a353.FAILURES}")
    log("done")


if __name__ == "__main__":
    main()
