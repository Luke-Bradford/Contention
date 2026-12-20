"""Private UE material trials. Keep existing sampling, articulation and damage inputs."""

import unreal as ue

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


COVER = """
// Keep the source map outside the planting study and at the edge of its mask.
float2 edge = min(AreaUV.xy,1.-AreaUV.xy);
float fade = saturate(Amount)*smoothstep(.03,.11,min(edge.x,edge.y));
float bank = TrackData.r-.5;
float roots = TrackData.g;
float growth = TrackData.b;
float bare = Mask.g;
float wet = smoothstep(.04,.72,Mask.b);
float tuft = smoothstep(.066,.22,Grass.g);
float3 hay = lerp(Grass.rgb,GrassB.rgb,.4);
float3 soil = lerp(Clay.rgb,Stones.rgb,.39);
float3 clods = lerp(soil,Mud.rgb,.32);
float3 loam = clods*float3(.58,.53,.52);
float straw = smoothstep(.60,.89,growth+.43*(Clay.r-.21)+.37*bank+.47*(GrassB.g-.15));
float3 green = hay*float3(.36,.404,.41)+float3(.012,.014,.007);
float3 dead = hay*float3(.58,.38,.49)+float3(.055,.038,.014);
float3 bed = lerp(dead,green,straw);
float earth = smoothstep(.09,.52,bare+.39*bank+.92*(.13-Grass.r)+.4*(.18-Clay.r));
float3 fallow = lerp(loam,dead*.86,smoothstep(.36,.64,growth+.29*tuft-.34*bare+.34*bank));
float3 cut = lerp(fallow,loam,earth);
float grassy = smoothstep(.42,.64,growth+.08*(tuft-.5));
float3 field = lerp(cut,lerp(bed,loam,.72*earth),grassy);
float crop = smoothstep(-.008,.016,Field.g-Field.r)*(1.-grassy);
float3 plants = lerp(Field.rgb*float3(.43,.51,.42),green,.32)*(.85+.27*tuft);
field = lerp(field,plants,crop);
field = lerp(Field.rgb,field,.83)*(1.-.47*wet)*(1.-.63*roots);
field *= clamp(1.+bank*(.35+.61*grassy),.72,1.26);
// Keep use marks and colour in the worked plots. The dry grass mask also
// overlaps the main road. Preserve that road's darker, neutral base.
float gravel = grassy*(1.-smoothstep(-.008,.0,Field.g-Field.r))*(1.-smoothstep(.115,.20,Field.g));
float3 tilled = Prior.rgb*lerp(float3(.86,.79,.74),float3(.67,.68,.63),crop);
field = lerp(field,tilled,.49*(1.-grassy));
field = lerp(field,Prior.rgb,max(gravel,1.-smoothstep(.01,.17,growth)));
"""

WHEELS = """float rough = Dry.r;
// Lane survey vertex paint gives the width and the broken grassy crown.
// The pressure mask and the actual surface use the same wheel centres.
float ridge = (Lane.r*255.-128.)/100.;
float rut = saturate(-ridge);
float damp = Lane.g;
float trace = smoothstep(.045,.55,rut+.29*damp+.13*(.5-tuft));
float3 wash = clods*float3(.70,.64,.59)*(.94+.32*ridge);
float3 packed = lerp(soil,Mud.rgb,.62)*float3(.54,.49,.45)*(1.-.50*damp);
float3 wheel = lerp(wash,packed,trace);
float crown = smoothstep(.09,.55,Strip.g+.36*(tuft-.54)+.38*(Lane.b-.32));
float3 road = lerp(wheel,lerp(green,dead,.33)*.82,crown);
float lip = saturate(Strip.b*1.23);
float3 bankSide = lerp(field,lerp(loam,dead,.48),lip);
float2 laneUV = AreaUV.xy*2.-float2(.5,.375);
float inLane = all(laneUV>0.) && all(laneUV<1.) ? 1. : 0.;
float lane = max(Strip.r,inLane*smoothstep(.09,.39,Lane.b+.75*rut));
float3 cover = lerp(bankSide,road,lane);
"""

PARKED = """cover = lerp(cover,packed*.65,Press);
rough = lerp(rough,clamp(.85+.066*ridge-.56*damp,.28,.96),lane);
rough = lerp(rough,.57,Press);
"""

FINISH = """return float4(lerp(Prior.rgb,cover,fade),lerp(Dry.r,rough,fade));
"""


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


def meadow(mat, growth, *, pasture="", contact=PARKED):
    scans = sources(mat)
    pins = {key: (n, "RGB") for key, n in scans.items()}
    paint = node(mat, ue.MaterialExpressionVertexColor)
    pins["Strip"] = (paint, "")
    pins["Press"] = (paint, "A")
    surface = COVER + pasture + WHEELS + contact + FINISH
    tread_material.connect(mat, growth, prefix="Root", surface=surface, height=reed_study.RELIEF, surface_inputs=pins)
    lib.recompile_material(mat)
