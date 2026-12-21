"""Private UE material trials. Keep existing sampling, articulation and damage inputs."""

import unreal as ue

import alloy_surface
import gun_material
import reed_study
import tread_material
from alloy_inputs import inputs
from alder_import import DEST
from ruin_fire_import import asset

lib = ue.MaterialEditingLibrary
prop = ue.MaterialProperty

# Run 13 uses the top left two tiles for intact hull and deck paint.
# Leave glass, optics, bare hardware and rubber with the original ORM response.
COAT = """
float splash = (1.-smoothstep(.48,1.21,h+.28*grit))*saturate(.38+grit);
float3 enamel = Base*float3(.85,.93,.96);
float3 earth = float3(.074,.045,.027)*(.85+grit);
enamel = lerp(enamel,earth,splash);
"""
PAINT = "bool paint = UV.y < .25 && UV.x < .5;\n"
ROUGH = PAINT + "return paint ? clamp(Dry*.74,.39,.62) : Dry;"
NORMAL = PAINT + "return paint ? normalize(float3(Norm.xy*.36,Norm.z)) : Norm;"


def node(mat, kind, **props):
    expr = lib.create_material_expression(mat, kind, -2360, 4900)
    for name, value in props.items():
        expr.set_editor_property(name, value)
    return expr


def layer(mat, slot, kind, code, **sources):
    pins = []
    for key in sources:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", key)
        pins.append(pin)
    expr = node(mat, ue.MaterialExpressionCustom, code=code, output_type=kind, inputs=pins)
    for name, (source, port) in sources.items():
        if not lib.connect_material_expressions(source, port, expr, name):
            raise ValueError(name)
    if not lib.connect_material_property(expr, "", slot):
        raise ValueError(slot)


def plate(mat):
    finish = lib.get_material_property_input_node(mat, prop.MP_BASE_COLOR)
    if finish.get_editor_property("code") != gun_material.SLEEVE:
        raise ValueError("Expected the unmodified gun study")
    normal = lib.get_material_property_input_node(mat, prop.MP_NORMAL)
    orm = lib.get_material_property_input_node(mat, prop.MP_ROUGHNESS)
    if (normal.get_editor_property("texture").get_name() != "T_adc_normal"
            or orm.get_editor_property("texture").get_name() != "T_adc_orm"
            or lib.get_material_property_input_node_output_name(mat, prop.MP_ROUGHNESS) != "G"):
        raise ValueError("Expected ADC normal and roughness inputs")
    finish.set_editor_property("code", gun_material.WEAR + COAT + gun_material.BARREL)
    uv = node(mat, ue.MaterialExpressionTextureCoordinate, coordinate_index=0)
    layer(mat, prop.MP_NORMAL, ue.CustomMaterialOutputType.CMOT_FLOAT3, NORMAL, Norm=(normal, ""), UV=(uv, ""))
    layer(mat, prop.MP_ROUGHNESS, ue.CustomMaterialOutputType.CMOT_FLOAT1, ROUGH, Dry=(orm, "G"), UV=(uv, ""))
    lib.recompile_material(mat)


def grass():
    for key in ("Grass", "Reed"):
        mat = asset(DEST + "/M_Alder_" + key)
        tint = lib.get_material_property_input_node(mat, prop.MP_BASE_COLOR)
        if not isinstance(tint, ue.MaterialExpressionVertexColor):
            raise ValueError("Expected Alder vertex paint")
        mat.set_editor_property("tangent_space_normal", False)
        up = node(mat, ue.MaterialExpressionConstant3Vector, constant=ue.LinearColor(0, 0, 1, 0))
        if not lib.connect_material_property(up, "", prop.MP_NORMAL):
            raise ValueError("Blade lighting")
        lib.recompile_material(mat)


def sources(mat, *, with_growth=False):
    todo = [lib.get_material_property_input_node(mat, prop.MP_BASE_COLOR)]
    seen, samples, params = set(), [], {}
    while todo:
        expr = todo.pop()
        if not expr or expr.get_name() in seen:
            continue
        seen.add(expr.get_name())
        children = lib.get_inputs_for_material_expression(mat, expr)
        todo.extend(children)
        if isinstance(expr, ue.MaterialExpressionTextureSampleParameter2D):
            params[str(expr.get_editor_property("parameter_name"))] = expr
        elif isinstance(expr, ue.MaterialExpressionTextureSample) and children:
            tex = expr.get_editor_property("texture")
            if tex and isinstance(children[0], ue.MaterialExpressionMultiply):
                samples.append((tex.get_name(), children[0].get_editor_property("const_b"), expr))
    source = inputs(samples)
    source.update(Field=params["ValeAlbedo"], Mask=params["ValeSubstrate"], Lane=params["LaneMask"])
    if with_growth:
        source["Growth"] = params["RootMask"]
    return source


def meadow(mat, growth, *, pasture="", contact=alloy_surface.PARKED, margin=False):
    scans = sources(mat)
    pins = {key: (n, "RGB") for key, n in scans.items()}
    paint = node(mat, ue.MaterialExpressionVertexColor)
    pins["Strip"] = (paint, "")
    pins["Press"] = (paint, "A")
    if margin:
        pins["Verge"] = (node(mat, ue.MaterialExpressionTextureCoordinate, coordinate_index=1), "")
    surface = alloy_surface.surface(pasture, contact)
    tread_material.connect(mat, growth, prefix="Root", surface=surface, height=reed_study.RELIEF, surface_inputs=pins)
    lib.recompile_material(mat)
