"""Import the Codex ruin kit (#633, runs 14 and 14-b) for ContentionRuinKit to draw building damage with.

Run headless from the repo root, in the background (an import of 837 files takes well over two minutes: a tool timeout
would kill the editor, review-lessons 21):
  set CONTENTION_RUIN_KIT=D:/Contention/work/assets-r14-ruins-b          (the folder with manifest.json; this is the default)
  set CONTENTION_RUIN_ONLY=brick_wall_4m                       (optional: only ids containing this text; look-dev)
  set CONTENTION_RUIN_FORCE=1                                  (optional: import meshes that already exist again)
  UnrealEditor-Cmd.exe Contention.uproject -run=pythonscript -unattended -script="<repo>/tools/unreal/setup_ruins.py"

Writes under /Game/Environment/Ruins/ (Content/ lives in Perforce, never git):
  Pieces/<id>/<id>/StaticMeshes/SM_<id>   the piece with LOD 1 and 2 from its adjacent GLBs; the material slot named *residue* (the
                           feathered dust skirt, vertex alpha) gets M_Ruin_<family>_Dust, every other slot M_Ruin_<family>.
  Textures/T_Ruin_<family>_<map>   the family's atlas (base colour sRGB; ORM linear; normal with green flipped).
  Materials/M_Ruin_<family>        base colour x vertex colour (the kit's baked shade), normal, ORM (R occlusion, G
                           roughness, B metallic). Used with instanced static meshes.
  Materials/M_Ruin_<family>_Dust   translucent, opacity from vertex alpha, same atlas.
  Decals/M_RuinDecal_<id>  deferred decal materials for the five decal sets (RGB base colour, mask as opacity, the
                           pock stamps with their normal map); scalar parameter Opacity.
The GLBs are first rewritten without their embedded images (ruin_kit.strip_glb) into D:/Contention/work/633/glb, so the importer makes
no textures of its own. A mesh whose imported size differs from the manifest's by more than 5% (axes compared sorted:
the importer may turn the file's axes) stops the run.
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_rig  # noqa: E402  (this folder)
import ruin_kit  # noqa: E402  (this folder: pure rules and tests)

SOURCE = os.environ.get("CONTENTION_RUIN_KIT", "D:/Contention/work/assets-r14-ruins-b")
ONLY = os.environ.get("CONTENTION_RUIN_ONLY", "")
FORCE = os.environ.get("CONTENTION_RUIN_FORCE", "0") == "1"
STAGE = "D:/Contention/work/633/glb"
ROOT = "/Game/Environment/Ruins"
SIZE_TOLERANCE = 0.05
DUST_OPACITY = 0.5   # multiplier on the dust skirt's vertex alpha
DECAL_GAIN = 2.2     # multiplier on a decal mask before it is clamped to opacity

assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
mesh_tools = unreal.new_object(unreal.StaticMeshEditorSubsystem)
SAMPLERS = unreal.MaterialSamplerType


def log(text):
    unreal.log(f"CONTENTION ruins: {text}")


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


def stripped(rel):
    """Path of the image-free copy of kit file `rel`."""
    out = os.path.join(STAGE, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(os.path.join(SOURCE, rel), "rb") as f:
        data = ruin_kit.strip_glb(f.read())
    with open(out, "wb") as f:
        f.write(data)
    return out


def texture(rel, folder, name, kind):
    tex = import_file(os.path.join(SOURCE, rel), folder, name, unreal.Texture2D)
    if kind == "colour":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT, srgb=True)
    elif kind == "normal":
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False,
                       flip_green_channel=True)
    else:
        level_rig.setp(tex, compression_settings=unreal.TextureCompressionSettings.TC_MASKS, srgb=False)
    tex.modify(True)
    eal.save_loaded_asset(tex, False)
    return tex


class Graph:
    def __init__(self, mat):
        self.mat, self.y = mat, 0

    def node(self, cls, x=-600, **props):
        e = mel.create_material_expression(self.mat, cls, x, self.y)
        self.y += 240
        level_rig.setp(e, **props)
        return e

    def link(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            raise RuntimeError(f"{self.mat.get_name()}: cannot connect {a.get_name()}.{out!r} -> {b.get_name()}.{inp!r}")


def new_material(folder, name):
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return assets.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


def build_family_materials(family, tex):
    out = {}
    for dust in (False, True):
        name = f"M_Ruin_{family}" + ("_Dust" if dust else "")
        mat = new_material(f"{ROOT}/Materials", name)
        level_rig.setp(mat, used_with_instanced_static_meshes=True, used_with_nanite=not dust)
        g = Graph(mat)
        colour = g.node(unreal.MaterialExpressionTextureSample, texture=tex["colour"], sampler_type=SAMPLERS.SAMPLERTYPE_COLOR)
        normal = g.node(unreal.MaterialExpressionTextureSample, texture=tex["normal"], sampler_type=SAMPLERS.SAMPLERTYPE_NORMAL)
        orm = g.node(unreal.MaterialExpressionTextureSample, texture=tex["orm"], sampler_type=SAMPLERS.SAMPLERTYPE_MASKS)
        vertex = g.node(unreal.MaterialExpressionVertexColor)
        shaded = g.node(unreal.MaterialExpressionMultiply, x=-300)
        g.link(colour, "", shaded, "A")
        g.link(vertex, "", shaded, "B")
        mel.connect_material_property(shaded, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
        mel.connect_material_property(orm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(orm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
        if dust:
            level_rig.setp(mat, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT)
            # The feathered skirt of a mound read as a dark ring at 150 m (#644 review by the lead): vertex alpha times a
            # scalar, so the ring's edge is softer.
            strength = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="DustOpacity", default_value=DUST_OPACITY)
            faded = g.node(unreal.MaterialExpressionMultiply, x=-300)
            g.link(vertex, "A", faded, "A")
            g.link(strength, "", faded, "B")
            mel.connect_material_property(faded, "", unreal.MaterialProperty.MP_OPACITY)
        mel.recompile_material(mat)
        mat.modify(True)
        eal.save_loaded_asset(mat, False)
        out["dust" if dust else "solid"] = mat
    return out


def build_decal_material(decal, folder):
    name = f"M_RuinDecal_{decal['id']}"
    mat = new_material(folder, name)
    level_rig.setp(mat, material_domain=unreal.MaterialDomain.MD_DEFERRED_DECAL, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT)
    g = Graph(mat)
    tex = decal["textures"]
    rgba = texture(tex["rgba"], f"{ROOT}/Textures", f"T_RuinDecal_{decal['id']}_rgba", "colour")
    mask = texture(tex["mask"], f"{ROOT}/Textures", f"T_RuinDecal_{decal['id']}_mask", "mask")
    colour = g.node(unreal.MaterialExpressionTextureSample, texture=rgba, sampler_type=SAMPLERS.SAMPLERTYPE_COLOR)
    alpha = g.node(unreal.MaterialExpressionTextureSample, texture=mask, sampler_type=SAMPLERS.SAMPLERTYPE_MASKS)
    param = g.node(unreal.MaterialExpressionScalarParameter, parameter_name="Opacity", default_value=1.0)
    # The stamps' masks are sparse (mean 0.03 to 0.16, max 0.7 to 0.84): at the game camera the soot and pocks were
    # hardly there. Gain, then clamp, with the Opacity parameter after it.
    gain = g.node(unreal.MaterialExpressionMultiply, x=-450)
    gain_value = g.node(unreal.MaterialExpressionConstant, r=DECAL_GAIN)
    g.link(alpha, "R", gain, "A")
    g.link(gain_value, "", gain, "B")
    clamp = g.node(unreal.MaterialExpressionSaturate, x=-380)
    g.link(gain, "", clamp, "")
    opacity = g.node(unreal.MaterialExpressionMultiply, x=-300)
    g.link(clamp, "", opacity, "A")
    g.link(param, "", opacity, "B")
    rough = g.node(unreal.MaterialExpressionConstant, r=float(decal.get("roughness", 0.9)))
    mel.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if "pock" in decal["id"]:
        nrm = texture(tex["normal"], f"{ROOT}/Textures", f"T_RuinDecal_{decal['id']}_normal", "normal")
        normal = g.node(unreal.MaterialExpressionTextureSample, texture=nrm, sampler_type=SAMPLERS.SAMPLERTYPE_NORMAL)
        mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.recompile_material(mat)
    mat.modify(True)
    eal.save_loaded_asset(mat, False)


def check_size(asset, mesh):
    box = mesh.get_bounding_box()
    got = sorted([(box.max.x - box.min.x) / 100.0, (box.max.y - box.min.y) / 100.0, (box.max.z - box.min.z) / 100.0])
    want = sorted(asset["LODs"][0]["dimensions_m"])
    for g, w in zip(got, want):
        if abs(g - w) > SIZE_TOLERANCE * max(w, 0.2):
            raise SystemExit(f"{asset['id']}: imported size {got} differs from the manifest's {want}")
    log(f"{asset['id']}: bounds min ({box.min.x:.0f}, {box.min.y:.0f}, {box.min.z:.0f}) "
        f"max ({box.max.x:.0f}, {box.max.y:.0f}, {box.max.z:.0f}) cm")


def mesh_path(aid):
    """Where the glTF importer puts the mesh (ContentionMapView::RuinMesh loads the same path)."""
    return f"{ROOT}/Pieces/{aid}/{aid}/StaticMeshes/SM_{aid}"


def set_slots(mesh, fam):
    for slot, sm in enumerate(mesh.get_editor_property("static_materials")):
        name = str(sm.get_editor_property("material_slot_name"))
        mesh.set_material(slot, fam[ruin_kit.slot_kind(name)])


def import_piece(asset, materials):
    aid = asset["id"]
    folder = f"{ROOT}/Pieces/{aid}"
    fam = materials[asset["family"]]
    if eal.does_asset_exist(mesh_path(aid)) and not FORCE:
        # The materials are rebuilt every run: the kept mesh is pointed at the new ones.
        kept = unreal.load_asset(mesh_path(aid))
        set_slots(kept, fam)
        kept.modify(True)
        eal.save_loaded_asset(kept, False)
        return False
    files = ruin_kit.lod_files(asset)
    mesh = import_file(stripped(files[0][1]), folder, f"SM_{aid}", unreal.StaticMesh)
    check_size(asset, mesh)
    for lod, rel in files[1:]:
        if mesh_tools.import_lod(mesh, lod, stripped(rel)) != lod:
            raise SystemExit(f"{aid}: LOD {lod} was not imported")
    set_slots(mesh, fam)
    mesh_tools.remove_collisions(mesh)
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", nanite)
    mesh.modify(True)
    eal.save_loaded_asset(mesh, False)
    for path in eal.list_assets(folder, recursive=True):
        other = unreal.load_asset(path.split(".")[0])
        if isinstance(other, unreal.MaterialInterface) and other not in (fam["solid"], fam["dust"]):
            eal.delete_asset(path.split(".")[0])
    return True


def main():
    import json
    with open(os.path.join(SOURCE, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    problems = ruin_kit.check_manifest(manifest)
    if problems:
        raise SystemExit("ruin kit manifest rejected: " + "; ".join(problems))
    materials = {}
    for family in ruin_kit.FAMILIES:
        tex = {}
        for kind, key, file in (("colour", "colour", "basecolor"), ("normal", "normal", "normal"), ("mask", "orm", "orm")):
            tex[key] = texture(f"textures/{family}/{file}.png", f"{ROOT}/Textures", f"T_Ruin_{family}_{file}", kind)
        materials[family] = build_family_materials(family, tex)
    for decal in manifest["decals"]:
        build_decal_material(decal, f"{ROOT}/Decals")
    done = skipped = 0
    for asset in manifest["assets"]:
        if ONLY not in asset["id"]:
            continue
        if import_piece(asset, materials):
            done += 1
        else:
            skipped += 1
        if (done + skipped) % 25 == 0:
            log(f"{done} imported, {skipped} kept")
    eal.save_directory(ROOT, only_if_is_dirty=False, recursive=True)
    log(f"done: {done} pieces imported, {skipped} already there, {len(manifest['decals'])} decal materials")


main()
