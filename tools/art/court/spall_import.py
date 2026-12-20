"""Save masked siblings of the two original materials and one attic per plan, in a private stage."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

import brew
from course_import import LIB, MESH, ROOT, install, load, verify
from spall import GABLES, SLOTS, origin

MEL = ue.MaterialEditingLibrary
PROP = ue.MaterialProperty
BASE = ROOT + "/Materials/"
MASTER = BASE + "M_Building"
HERE = Path(__file__).parent


def path(name, slot):
    return BASE + "MI_Spall_" + name + "_" + slot


def save(obj):
    obj.modify(True)
    if not LIB.save_loaded_asset(obj, False):
        raise RuntimeError(obj.get_name())


def duplicate(old, new):
    obj = LIB.duplicate_asset(old, new)
    if not obj or obj.get_path_name().split(".")[0] != new:
        raise RuntimeError(new)
    return obj


def build_master():
    mat = duplicate(MASTER, BASE + "M_Spall")
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)

    def node(kind, x, y, **kw):
        obj = MEL.create_material_expression(mat, kind, x, y)
        for key, value in kw.items():
            obj.set_editor_property(key, value)
        return obj

    def link(src, dst, label="", pin=""):
        if not MEL.connect_material_expressions(src, pin, dst, label):
            raise ValueError(label)

    def custom(label, code, x, y, **sources):
        obj = node(ue.MaterialExpressionCustom, x, y, code=code, description=label,
                   output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3)
        pins = []
        for key in sources:
            pin = ue.CustomInput()
            pin.set_editor_property("input_name", key)
            pins.append(pin)
        obj.set_editor_property("inputs", pins)
        for key, src in sources.items():
            if isinstance(src, tuple):
                link(src[0], obj, key, src[1])
            else:
                link(src, obj, key)
        return obj

    rest = node(ue.MaterialExpressionVertexInterpolator, -1700, -1400)
    link(node(ue.MaterialExpressionPreSkinnedPosition, -2070, -1400), rest)
    pivot = node(ue.MaterialExpressionVectorParameter, -1700, -1200, parameter_name="Pivot")
    uv = node(ue.MaterialExpressionTextureCoordinate, -1740, -440, coordinate_index=1)
    sources = dict(Local=rest, Pivot=pivot, Code=uv)
    for i, key in enumerate(("South", "North")):
        y = -960 + i * 220
        param = node(ue.MaterialExpressionVectorParameter, -2070, y, parameter_name=key,
                     use_custom_primitive_data=True, primitive_data_index=i * 4,
                     default_value=ue.LinearColor(0., 0., 0., 0.))
        full = node(ue.MaterialExpressionAppendVector, -1700, y)
        link(param, full, "A")
        link(param, full, "B", "A")
        sources[key] = full

    damage = custom("Missing tiles, blast dirt, split edge", (HERE / "spall_mask.ush").read_text("ascii"),
                    -1230, -1100, **sources)
    mask = node(ue.MaterialExpressionComponentMask, -860, -1100, r=True, g=False, b=False, a=False)
    link(damage, mask)
    if not MEL.connect_material_property(mask, "", PROP.MP_OPACITY_MASK):
        raise ValueError("Opacity mask")
    original = MEL.get_material_property_input_node(mat, PROP.MP_BASE_COLOR)
    pin = MEL.get_material_property_input_node_output_name(mat, PROP.MP_BASE_COLOR)
    colour = custom("Soot and exposed clay", """
float3 ash = lerp(Colour, Colour * .077 + float3(.007,.005,.004), Damage.y);
return lerp(ash, float3(.26,.132,.078), .66 * Damage.z);
""", -410, -600, Colour=(original, pin), Damage=damage)
    if not MEL.connect_material_property(colour, "", PROP.MP_BASE_COLOR):
        raise ValueError("Colour")
    MEL.recompile_material(mat)
    save(mat)
    return mat


def run(root, folder, *, reopen=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    names = [BASE + "M_Spall"]
    for name in GABLES:
        names.append(MESH + "SM_" + name + "_attic")
        names.extend(path(name, slot) for slot in SLOTS)
    if not reopen and any(map(LIB.does_asset_exist, names)):
        raise FileExistsError("Use a fresh stage")
    record = (HERE / "spall_attics.json").read_bytes()
    if (folder / "attics.json").read_bytes() != record:
        raise ValueError("Unexpected export")
    rows = json.loads(record)
    for row in rows:
        file = folder / (row["asset"] + ".glb")
        if sha256(file.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(file)
    master = load(names[0]) if reopen else build_master()
    if master.get_editor_property("blend_mode") != ue.BlendMode.BLEND_MASKED:
        raise ValueError("Wrong blend mode")
    mask = MEL.get_material_property_input_node(master, PROP.MP_OPACITY_MASK)
    if not isinstance(mask, ue.MaterialExpressionComponentMask):
        raise ValueError("Missing spall coverage")
    inputs = MEL.get_inputs_for_material_expression(master, mask)
    if len(inputs) != 1 or not isinstance(inputs[0], ue.MaterialExpressionCustom):
        raise ValueError("Unexpected spall mask")
    # Accept CRLF/LF and a terminal newline. Spaces on each line still count.
    if inputs[0].get_editor_property("code").splitlines() != (HERE / "spall_mask.ush").read_text("ascii").splitlines():
        raise ValueError("Stale spall mask")
    for row in rows:
        name = row["source"]
        file = folder / (row["asset"] + ".glb")
        if not reopen:
            install(file, row)
        verify(load(MESH + row["asset"]), row, file.read_bytes())
        for slot in SLOTS:
            src = BASE + "MI_B_" + name + "_" + slot
            dest = path(name, slot)
            if load(src).get_editor_property("parent") != load(MASTER):
                raise ValueError("Inspect source material")
            if not reopen:
                mi = duplicate(src, dest)
                mi.set_editor_property("parent", master)
                MEL.set_material_instance_vector_parameter_value(mi, "Pivot", ue.LinearColor(*origin(name), 0., 0.))
                MEL.update_material_instance(mi)
                save(mi)
            obj = load(dest)
            val = MEL.get_material_instance_vector_parameter_value(obj, "Pivot")
            x, y = origin(name)
            if obj.get_editor_property("parent") != master or max(abs(val.r - x), abs(val.g - y)) > .0001:
                raise ValueError(dest)
    ue.log("SPALL verified seven packages")
