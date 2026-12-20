"""Private stage. Keep the original paint, packed maps and motion graph under the impact finish."""
import unreal as ue

from combat_import import LIB, MEL
from wreck_char import PATH as CHAR

ROOT = '/Game/Bench/Court/Patina'
PROP = ue.MaterialProperty
TYPE = ue.CustomMaterialOutputType
NAMES = [label+str(i) for i in range(4) for label in ('Scar', 'Axis')]

WEAR = """
float4 scars[4] = {Scar0, Scar1, Scar2, Scar3};
float4 axes[4] = {Axis0, Axis1, Axis2, Axis3};
float3 dx = ddx(Rest), dy = ddy(Rest);
float3 facet = cross(dx,dy);
float3 wear = 0.;
[unroll] for (int i = 0; i < 4; ++i) {
    float4 scar = scars[i], axis = axes[i];
    float r = abs(scar.w);
    if (r < .1) break;
    bool gun = axis.w > 5.;
    if (Motion > -9. && (gun != (Motion < -.5) || Motion > .01)) continue;
    float3 n = axis.xyz, delta = Rest-scar.xyz;
    float depth = dot(delta,n);
    float reach = r*4.8;
    // The wreck uses simplified Nanite triangles. Allow a shallow
    // offset on the curved gun but keep deep gaps and back faces clean.
    float thickness = Motion < -9. ? min(3.5,.72*r) : min(1.8,.20*r);
    if (dot(delta,delta) > reach*reach || abs(depth) > thickness ||
        dot(facet,n) < (gun ? .38 : .64)*length(facet)) continue;
    float3 t = normalize(cross(abs(n.z)>.95 ? float3(0,1,0) : float3(0,0,1),n));
    float sn,cs;
    sincos(axis.w - (gun ? 10. : 0.),sn,cs);
    float3 forward = cs*t+sn*cross(n,t);
    float2 p = float2(dot(delta,forward),dot(delta,cross(n,forward)))/r;
    float aa = max(.025,.33*(length(dx)+length(dy))/r);
    float fade = saturate(1.45-.54*aa);
    aa = min(aa,1.25);
    // Tear the rim at the scale of the strike. Suppress grain before it aliases.
    float grain = sin(p.x*9.+axis.z)*cos(p.y*11.-axis.x)*saturate(1.-aa*3.);
    float noise = .08*grain+.12*sin(4.*p.y+sin(5.*p.x))*saturate(1.-aa);
    float ash,steel,pit;
    if (scar.w>0.) {
        float d = length(p*float2(.85,1.12))+noise;
        float peel = .11*cos(13.*p.y+grain)*saturate(1.-aa*3.);
        pit = 1.-smoothstep(.44-aa,.67+aa,d);
        steel = 1.-smoothstep(.82-aa,1.02+aa,d+peel);
        ash = .86*(1.-smoothstep(.67,2.12+aa,d-.16*p.x));
    } else {
        float run = saturate(p.x/3.4);
        float cut = length(float2(p.x-3.4*run,p.y+.08*sin(3.*p.x)));
        float track = cut+.46*run+noise;
        float grooves = .84+.16*cos(20.*p.y+grain)*saturate(1.-aa*5.);
        pit = .64*(1.-smoothstep(.17-aa,.46+aa,length(p)+noise));
        steel = grooves*(1.-smoothstep(.49-aa,.78+aa,track))*(1.-.37*run);
        ash = .59*(1.-smoothstep(.48,1.39+aa,track));
    }
    wear = max(wear,float3(ash,steel,pit)*fade);
}
return wear;
"""


def source(side):
    return CHAR if side=='char' else '/Game/Units/Vehicles/Run13/M_Vehicle_'+side


def path(side):
    return ROOT+'/M_Patina_'+side


def build(side, *, destination=None, coat=None):
    char = side=='char'
    dest = destination or path(side)
    mat = LIB.duplicate_asset(source(side), dest)
    if not mat or mat.get_path_name().split('.')[0]!=dest:
        raise ValueError(side)

    def original(prop):
        obj = MEL.get_material_property_input_node(mat, prop)
        if not obj:
            raise ValueError(str(prop))
        return obj, MEL.get_material_property_input_node_output_name(mat, prop)

    def node(kind, x, y, **props):
        obj = MEL.create_material_expression(mat, kind, x, y)
        for key, value in props.items():
            obj.set_editor_property(key, value)
        return obj

    def link(src, dst, label=''):
        obj, pin = src if isinstance(src, tuple) else (src, '')
        if not MEL.connect_material_expressions(obj, pin, dst, label):
            raise ValueError(f'Cannot connect {pin} to {label}')

    def code(label, body, x, y, sources, kind=TYPE.CMOT_FLOAT3):
        obj = node(ue.MaterialExpressionCustom, x, y, code=body, description=label, output_type=kind)
        pins = []
        for key in sources:
            pin = ue.CustomInput()
            pin.set_editor_property('input_name', key)
            pins.append(pin)
        obj.set_editor_property('inputs', pins)
        for key, src in sources.items():
            link(src, obj, key)
        return obj

    def output(src, prop, pin=''):
        if not MEL.connect_material_property(src, pin, prop):
            raise ValueError(str(prop))

    params = [node(ue.MaterialExpressionVectorParameter, -2050, i*205-1050,
                   parameter_name=label, default_value=ue.LinearColor(0., 0., 0., 0.),
                   use_custom_primitive_data=True, primitive_data_index=i*4)
              for i, label in enumerate(NAMES)]
    local = node(ue.MaterialExpressionPreSkinnedPosition, -2050, -1240)
    rest = node(ue.MaterialExpressionVertexInterpolator, -1690, -1240)
    link(local, rest)
    if char:
        motion = node(ue.MaterialExpressionConstant, -1710, -1450, r=-10.)
    else:
        uv = node(ue.MaterialExpressionTextureCoordinate, -1940, -1450, coordinate_index=2)
        motion = node(ue.MaterialExpressionComponentMask, -1710, -1450, r=True, g=False, b=False, a=False)
        link(uv, motion)
    sources = dict(Rest=rest, Motion=motion)
    for i, param in enumerate(params):
        full = node(ue.MaterialExpressionAppendVector, -1540, i*205-1050)
        link(param, full, 'A')
        link((param, 'A'), full, 'B')
        sources[NAMES[i]] = full
    mask = code('Scorch, exposed metal, pit', WEAR, -1110, -960, sources)
    edge = 'float3(.142,.108,.081)' if char else 'float3(.395,.363,.311)'
    formula = f"""
float3 ash = lerp(Paint, float3(.013,.009,.006), Wear.x);
float3 scraped = lerp(ash, {edge}, Wear.y);
return lerp(scraped, float3(.002,.001,.001), Wear.z);
"""
    base = original(PROP.MP_BASE_COLOR)
    if coat:
        base = coat(code, base, rest, sources)
    inputs = dict(Paint=base, Wear=mask)
    output(code('Paint loss', formula, -460, -200, inputs), PROP.MP_BASE_COLOR)
    for label, prop, y, steel, soot in (
            ('Roughness', PROP.MP_ROUGHNESS, 360, .42 if char else .31, .93),
            ('Metallic', PROP.MP_METALLIC, 700, .46 if char else .68, .04)):
        body = f'return lerp(lerp(lerp(Original, {soot}, Wear.x), {steel}, Wear.y), {soot}, Wear.z);'
        output(code(label, body, -410, y, dict(Original=original(prop), Wear=mask), TYPE.CMOT_FLOAT1), prop)
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat, False):
        raise ValueError(dest)


def run():
    if LIB.does_directory_exist(ROOT):
        raise ValueError('Use a clean stage')
    for side in ('adc', 'edp', 'char'):
        build(side)
