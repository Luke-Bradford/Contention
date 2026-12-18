"""The run 13 vertex paint is brighter than the old BurntSteel kit. Keep both materials separate."""
from math import isclose

import unreal as ue

from combat_import import FOLDER, LIB, MEL, TOOLS

FOLDER13 = FOLDER+'/Wreck13'
NAME = 'M_Wreck13Char'
PATH = FOLDER13+'/'+NAME
LOW = (.005, .004, .004)
LINEAR = (.100, .083, .063)
EXPOSED = (.168, .103, .084)
PROP = ue.MaterialProperty
SURFACE = ((PROP.MP_ROUGHNESS, .72), (PROP.MP_METALLIC, .24))


def build():
    m = TOOLS.create_asset(NAME, FOLDER13, ue.Material, ue.MaterialFactoryNew())
    if not m or m.get_path_name() != PATH+'.'+NAME:
        raise RuntimeError('Cannot create '+PATH)
    m.set_editor_property('used_with_nanite', True)

    def tint(colour, y):
        result = MEL.create_material_expression(m, ue.MaterialExpressionConstant3Vector, -980, y)
        result.set_editor_property('constant', ue.LinearColor(*colour, 1.))
        return result

    def pair(kind, x, y, a, b):
        result = MEL.create_material_expression(m, kind, x, y)
        for source, pin in ((a, 'A'), (b, 'B')):
            if not MEL.connect_material_expressions(source, '', result, pin):
                raise RuntimeError(pin)
        return result

    # A raised charcoal floor keeps relief in the soot. The quadratic term retains oxide and ash.
    v = MEL.create_material_expression(m, ue.MaterialExpressionVertexColor, -980, -270)
    exposed = pair(ue.MaterialExpressionMultiply, -760, -120, v, tint(EXPOSED, -45))
    slope = pair(ue.MaterialExpressionAdd, -590, 30, exposed, tint(LINEAR, 160))
    body = pair(ue.MaterialExpressionMultiply, -420, -140, v, slope)
    grade = pair(ue.MaterialExpressionAdd, -250, 0, body, tint(LOW, 365))
    if not MEL.connect_material_property(grade, '', PROP.MP_BASE_COLOR):
        raise RuntimeError('Base colour')
    for i, (prop, value) in enumerate(SURFACE):
        node = MEL.create_material_expression(m, ue.MaterialExpressionConstant, -230, 220+i*140)
        node.set_editor_property('r', value)
        if not MEL.connect_material_property(node, '', prop):
            raise RuntimeError(str(prop))
    MEL.recompile_material(m)
    return m


def validate(m):
    """Check the saved graph before allowing it onto any wreck."""
    if (not isinstance(m, ue.Material) or m.get_path_name() != PATH+'.'+NAME
            or not m.get_editor_property('used_with_nanite') or MEL.get_num_material_expressions(m) != 10):
        raise ValueError('Unexpected material at '+PATH)

    def inputs(node, kind):
        if not isinstance(node, kind):
            raise ValueError('Unexpected expression on '+PATH)
        return MEL.get_inputs_for_material_expression(m, node)

    colour = MEL.get_material_property_input_node(m, PROP.MP_BASE_COLOR)
    body, low = inputs(colour, ue.MaterialExpressionAdd)
    vertex, slope = inputs(body, ue.MaterialExpressionMultiply)
    exposed, linear = inputs(slope, ue.MaterialExpressionAdd)
    other, high = inputs(exposed, ue.MaterialExpressionMultiply)
    if not isinstance(vertex, ue.MaterialExpressionVertexColor) or vertex != other:
        raise ValueError('Missing shared vertex colour')
    for node, expected in ((low, LOW), (linear, LINEAR), (high, EXPOSED)):
        if not isinstance(node, ue.MaterialExpressionConstant3Vector):
            raise ValueError('Expected constant colour')
        c = node.get_editor_property('constant')
        if not all(isclose(a, b, abs_tol=1e-6) for a, b in zip((c.r, c.g, c.b), expected)):
            raise ValueError('Changed wreck colour curve')
    for prop, value in SURFACE:
        node = MEL.get_material_property_input_node(m, prop)
        if (not isinstance(node, ue.MaterialExpressionConstant)
                or not isclose(node.get_editor_property('r'), value, abs_tol=1e-6)):
            raise ValueError(str(prop))


def material(verify):
    if LIB.does_asset_exist(PATH):
        m = LIB.load_asset(PATH)
        validate(m)
        return m
    if verify:
        raise ValueError('Missing '+PATH)
    m = build()
    validate(m)
    if not LIB.save_loaded_asset(m, False):
        raise RuntimeError('Failed to save '+PATH)
    return m
