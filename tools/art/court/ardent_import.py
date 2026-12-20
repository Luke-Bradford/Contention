"""Import into a physical Reload stage only. Keep one instanced material per part kind."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from ardent_skin import FINISH, OPENING, SLOTS
from brew import private_stage
from vale_hauler_import import import_part, rules

DEST = '/Game/Bench/Court/Ardent'


def finish(name, lift, *, dest=DEST, code=FINISH, cutout=None, displacement=None):
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, dest, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('used_with_instanced_static_meshes', True)
    mel = ue.MaterialEditingLibrary

    def node(kind, x, y, **settings):
        item = mel.create_material_expression(mat, kind, x, y)
        for k, v in settings.items():
            item.set_editor_property(k, v)
        return item

    def connect(src, dst, pin):
        if not mel.connect_material_expressions(src, '', dst, pin):
            raise ValueError(pin)

    def interpolated(src, y):
        vertex = node(ue.MaterialExpressionVertexInterpolator, -940, y)
        connect(src, vertex, '')
        return vertex

    data = {s: interpolated(node(ue.MaterialExpressionPerInstanceCustomData, -1370, i*155, data_index=i),
                            i*155) for i, s in enumerate(SLOTS)}
    data["Rest"] = interpolated(node(ue.MaterialExpressionPreSkinnedPosition, -1370, -150), -150)
    data["Tint"] = node(ue.MaterialExpressionVertexColor, -940, -370)
    data["Soil"] = node(ue.MaterialExpressionTextureObject, -940, -620,
                        texture=ue.load_asset('/Game/Environment/Vale/T_Ground112_Color'))
    data["Lift"] = node(ue.MaterialExpressionConstant, -940, 825, r=lift)
    shade = node(ue.MaterialExpressionCustom, -620, -250, code=code,
                 output_type=ue.CustomMaterialOutputType.CMOT_FLOAT4)
    inputs = []
    for key in data:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", key)
        inputs.append(pin)
    shade.set_editor_property("inputs", inputs)
    for key, expr in data.items():
        connect(expr, shade, key)
    for rgb, prop in ((True, ue.MaterialProperty.MP_BASE_COLOR), (False, ue.MaterialProperty.MP_ROUGHNESS)):
        mask = node(ue.MaterialExpressionComponentMask, -290, 0 if rgb else 240, r=rgb, g=rgb, b=rgb, a=not rgb)
        connect(shade, mask, '')
        if not mel.connect_material_property(mask, '', prop):
            raise ValueError(str(prop))
    if name == "M_Ardent_Plate":
        cutout = cutout or (OPENING, ("Rest", "HitX", "HitZ", "Damage"))
    if cutout:
        opacity, keys = cutout
        mat.set_editor_property("two_sided", name != "M_Ardent_Plate")
        mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
        cut = node(ue.MaterialExpressionCustom, -530, 600, code=opacity,
                   output_type=ue.CustomMaterialOutputType.CMOT_FLOAT1)
        pins = []
        for key in keys:
            pin = ue.CustomInput()
            pin.set_editor_property("input_name", key)
            pins.append(pin)
        cut.set_editor_property("inputs", pins)
        for key in keys:
            connect(data[key], cut, key)
        if not mel.connect_material_property(cut, '', ue.MaterialProperty.MP_OPACITY_MASK):
            raise ValueError("Missing plate opening")
    if displacement:
        # Use the un-interpolated position and instance channels on the vertex path.
        vector, channels = displacement
        move = node(ue.MaterialExpressionCustom, -580, 1050, code=vector,
                    output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3)
        feeds = []
        for key in channels:
            pin = ue.CustomInput()
            pin.set_editor_property("input_name", key)
            feeds.append(pin)
        move.set_editor_property("inputs", feeds)
        for i, key in enumerate(channels):
            src = (node(ue.MaterialExpressionPreSkinnedPosition, -1100, 1060) if key == "Rest" else
                   node(ue.MaterialExpressionPerInstanceCustomData, -1100, 1060+160*i, data_index=SLOTS.index(key)))
            connect(src, move, key)
        if not mel.connect_material_property(move, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET):
            raise ValueError("Missing vertex movement")
    mel.recompile_material(mat)
    if not ue.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(name)
    return mat


def run(folder):
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    private_stage(project.parent, project)
    if (project/'Content/Bench/Court/Ardent').exists():
        raise ValueError("Expected fresh Ardent destination")
    release = json.loads(Path(__file__).with_name("ardent_damage.json").read_bytes())
    for name, pin in release.items():
        if sha256((folder/name).read_bytes()).hexdigest() != pin:
            raise ValueError(name)
    rows = json.loads((folder/"parts.json").read_bytes())
    for row in rows:
        name = row["name"]
        if row != json.loads((folder/(name+'.json')).read_bytes()) or row["sha256"] != release[name+'.fbx']:
            raise ValueError(name)
        rules.check_record(row)
    for row, lift in zip(rows, (0., 1.87, 1.24), strict=True):
        name = row["name"]
        mat = finish('M_' + name[3:], lift)
        actual = import_part(folder/(name+'.fbx'), row, mat, DEST)
        if actual["triangles"] != row["triangles"] or actual["materials"] != [mat.get_path_name()]:
            raise ValueError("Unexpected import " + name)
        ue.log("SKIRT imported " + name)
