"""Drive the game flipbook graph builder locally in a disposable Reload project."""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import unreal as ue

import brew
import build_vfx
import import_vale_ground

BASE = "/Game/Bench/Court/Bank"
mel = ue.MaterialEditingLibrary
tools = ue.AssetToolsHelpers.get_asset_tools()
assets = ue.EditorAssetLibrary


class Material(build_vfx.Mat):
    """Use the same flip_material and six_way_shade graphs without an MCP editor."""

    def __init__(self, name, **props):
        if props != dict(
            BlendMode="BLEND_Translucent",
            bUsedWithInstancedStaticMeshes=True,
            ShadingModel="MSM_DefaultLit",
            TranslucencyLightingMode="TLM_VolumetricPerVertexNonDirectional",
        ):
            raise ValueError("Screen material contract changed")
        self.obj = tools.create_asset(name, BASE, ue.Material, ue.MaterialFactoryNew())
        self.obj.set_editor_property("blend_mode", ue.BlendMode.BLEND_TRANSLUCENT)
        self.obj.set_editor_property("used_with_instanced_static_meshes", True)
        self.obj.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
        self.obj.set_editor_property(
            "translucency_lighting_mode",
            ue.TranslucencyLightingMode.TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL,
        )
        self.n = 0

    def node(self, cls, **props):
        kind = getattr(ue, "MaterialExpression" + cls)
        expr = mel.create_material_expression(self.obj, kind, -450 - 250 * (self.n % 4), 200 * (self.n // 4))
        self.n += 1
        attrs = {
            "DataIndex": "data_index",
            "ConstDefaultValue": "const_default_value",
            "ParameterName": "parameter_name",
            "DefaultValue": "default_value",
            "TransformSourceType": "transform_source_type",
            "TransformType": "transform_type",
            "SamplerType": "sampler_type",
            "FadeDistanceDefault": "fade_distance_default",
        }
        enums = {
            "TRANSFORMSOURCE_World": ue.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
            "TRANSFORM_Tangent": ue.MaterialVectorCoordTransform.TRANSFORM_TANGENT,
            "SAMPLERTYPE_LinearColor": ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
        }
        for key, value in props.items():
            if isinstance(value, dict):
                value = ue.LinearColor(*(value[k] for k in "RGBA"))
            elif isinstance(value, str):
                value = enums.get(value, value)
            expr.set_editor_property(attrs.get(key, key.lower()), value)
        return expr

    def link(self, src, out, dst, pin):
        if not mel.connect_material_expressions(src, out, dst, pin):
            raise ValueError((src, out, dst, pin))

    def out(self, src, out, prop):
        if not mel.connect_material_property(
            src, out, getattr(ue.MaterialProperty, prop.replace("BaseColor", "Base_Color").upper())
        ):
            raise ValueError(prop)

    def finish(self):
        mel.layout_material_expressions(self.obj)
        mel.recompile_material(self.obj)
        if not assets.save_loaded_asset(self.obj, False):
            raise RuntimeError(self.obj)
        return self.obj


def inputs(folder, name):
    record = "followup.json" if name == "building_smoke" else "screen.json"
    meta = json.loads((folder / record).read_bytes())
    if name == "screen_smoke" and meta != json.loads(
        Path(__file__).with_name("bank_release.json").read_bytes()
    ):
        raise ValueError("Unexpected screening release")
    (row,) = [item for item in meta["effects"] if item["name"] == name]
    files = [name + s + ".png" for s in ("", "_rlt", "_bbf")]
    if [row["texture"], *row["data_linear"]] != files:
        raise ValueError("Sheet order")
    paths = []
    for file in files:
        path = folder / "Textures" / file
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"][file]:
            raise ValueError(path)
        paths.append(path)
    return paths


def load(path, linear):
    task = ue.AssetImportTask()
    name = "T_" + path.stem
    task.filename = str(path)
    task.destination_path = BASE
    task.destination_name = name
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = ue.load_asset(BASE + "/" + name)
    tex.set_editor_property("srgb", not linear)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("lod_group", ue.TextureGroup.TEXTUREGROUP_EFFECTS)
    tex.modify(True)
    if not assets.save_loaded_asset(tex, False):
        raise RuntimeError(name)
    return tex


def install(root, folder):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if assets.does_directory_exist(BASE) and assets.list_assets(BASE):
        raise FileExistsError(BASE)
    groups = [inputs(root.parent / "Combat" / "Followup", "building_smoke"), inputs(folder, "screen_smoke")]
    if not assets.does_asset_exist(import_vale_ground.FOLDER + "/M_ValeGround"):
        import_vale_ground.run()
    # Only the eight known, fresh study paths belong to this import.
    # Avoid recursive deletion of unrelated project content on a failed build.
    created = []
    try:
        for group in groups:
            created.extend(BASE + "/T_" + p.stem for p in group)
            created.append(BASE + "/M_FxFlip_" + group[0].stem)
            colour, right, below = [load(p, i != 0) for i, p in enumerate(group)]
            with patch.object(build_vfx, "Mat", Material):
                build_vfx.flip_material(group[0].stem, colour, False, False, six_way=(right, below))
    except Exception:
        for path in reversed(created):
            if assets.does_asset_exist(path) and not assets.delete_asset(path):
                ue.log_warning("Discard the isolated copy after incomplete import of " + path)
        raise
