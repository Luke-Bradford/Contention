"""Build the optional opaque finish for a marked Run 13 LTV panel in a clean UE stage."""
import unreal as ue

from combat_import import FOLDER, LIB, MEL, TOOLS
from wreck_char import LOW, LINEAR, EXPOSED, SURFACE
from plate_shader import CHART

ROOT = FOLDER+'/Plate13'
PROP = ue.MaterialProperty
TYPE = ue.CustomMaterialOutputType
SAMPLER = ue.MaterialSamplerType
NAMES = ('LatchBase', 'HingeBase', 'HingeTop', 'LatchTop', 'Mark0', 'Mark1', 'Mark2', 'Mark3')

# Sheet.xy increases towards the hinge and up. Sheet.z rejects hardware,
# glazing, the back face and triangles sharing only an edge of the plate.
WEAR = """
float2 span = float2(Width,52.);
float2 cm = Sheet.xy*span;
float footprint = max(.12, length(fwidth(cm))*.33);
if (Sheet.z < .9999 || Width < 1.) return 0.;
float4 marks[4] = {Mark0, Mark1, Mark2, Mark3};
float3 wear = 0.;
[unroll] for(int j=0; j<4; ++j) {
    float4 m = marks[j];
    float r = abs(m.w);
    float2 offset = (Sheet.xy-m.xy)*span;
    if (r < .01 || dot(offset,offset) > (5.*r+footprint)*(5.*r+footprint)) continue;
    float sn, cs;
    sincos(m.z,sn,cs);
    float2 p = float2(dot(offset,float2(cs,sn)),dot(offset,float2(-sn,cs)))/r;
    float aa = clamp(footprint/r,.025,1.4);
    // Torn paint follows the sheet. Fade out individual chips before they shimmer.
    float2 tooth = cm*float2(1.17,1.79);
    float grit = (frac(52.982*frac(dot(floor(tooth),float2(.06711,.005837))))-.5)
                 * saturate(1.-footprint*.65);
    float pit, steel, ash;
    if (m.w > 0.) {
        float d = length(p*float2(.87,1.08));
        float grain = sin(p.y*7.+m.z)*cos(p.x*5.-m.z)*saturate(1.-aa*2.);
        float lip = d+.23*grit+.095*grain;
        pit = 1.-smoothstep(.54-aa,.65+aa,lip);
        steel = (1.-smoothstep(.87-aa,1.08+aa,lip+.5*grit))*(1.-pit);
        float plume = length((p-float2(.43,0.))*float2(.72,1.));
        ash = (1.-smoothstep(.66,2.6+aa,plume+.36*grit+.17*grain))*.84;
    } else {
        // One deep bite, tapering bright striations and a scuffed wake.
        float run = saturate((p.x+.3)/4.4);
        float y = p.y+.075*sin(3.*p.x+m.z)*saturate(1.-aa);
        float edge = length(float2(max(0.,max(-p.x,p.x-3.5)),y));
        float track = edge+.49*run+.23*grit;
        float fibres = .84+.16*cos(19.*y+grit)*saturate(1.-aa*4.);
        steel = (1.-smoothstep(.5-aa,.78+aa,track))*fibres*(1.-run*.46);
        pit = (1.-smoothstep(.2-aa,.34+aa,length(p*float2(1.,1.45))+.13*grit))*.8;
        ash = (1.-smoothstep(.35,1.31+aa,track))*.64;
    }
    wear = max(wear, float3(ash,steel,pit));
}
return wear;
"""


def build(side, *, fold=None, folder=None, scored=False):
    """The static bent finish and the optional hit history share the original paint response."""
    char = side == 'char'
    dest = ROOT if folder is None else folder
    if scored and fold is None:
        raise ValueError('Scored folds need a crease texture')
    name = ('M_Plate13_' if fold is None else 'M_Scored_' if scored else 'M_Fold_')+side
    mat = TOOLS.create_asset(name, dest, ue.Material, ue.MaterialFactoryNew())
    if not mat or mat.get_path_name() != f'{dest}/{name}.{name}':
        raise ValueError(name)
    mat.set_editor_property('used_with_nanite', True)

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
                   use_custom_primitive_data=fold is None or i >= 4, primitive_data_index=i*4)
              for i, label in enumerate(NAMES if fold is None or scored else NAMES[:4])]
    local = node(ue.MaterialExpressionPreSkinnedPosition, -2050, -1240)
    coord = code('Hinged sheet', CHART, -1560, -1090,
                 dict(PositionCm=local, A=params[0], B=params[1], C=params[2], D=params[3]))
    sheet = node(ue.MaterialExpressionVertexInterpolator, -1210, -930)
    link(coord, sheet)
    # Scored doors keep fixed corners even when the presenter clears
    # all primitive data. Their mark indices still match PaintData.
    if fold is None or scored:
        sources = dict(Sheet=sheet, Width=(params[0], 'A'))
        for i in range(4, 8):
            full = node(ue.MaterialExpressionAppendVector, -1540, i*205-1050)
            link(params[i], full, 'A')
            link((params[i], 'A'), full, 'B')
            sources[NAMES[i]] = full
        strikes = code('Scorch, bare steel, cavity', WEAR, -960, -540, sources)
    if fold is None:
        mask = strikes
    else:
        # The folded surface is fixed per mesh, independent of the strikes.
        uv = node(ue.MaterialExpressionComponentMask, -990, -920, r=True, g=True, b=False, a=False)
        link(sheet, uv)
        tex = node(ue.MaterialExpressionTextureSampleParameter2D, -760, -930,
                   texture=fold, parameter_name='Fold', sampler_type=SAMPLER.SAMPLERTYPE_LINEAR_COLOR)
        link(uv, tex, 'UVs')
        # Through the mips, preserve the dark fold against paint and
        # the exposed shoulder against a much darker, charred sheet.
        low, high, chips, depth = ((.11, .60, 'Steel*1.7', .75) if char
                                   else (.05, .46, '(Steel-.13)*1.2', .82))
        mask = code('Crease and chipped edges', f"""
float gate = step(.9999, Sheet.z);
float pressure = smoothstep({low}, {high}, Dirt);
float chips = saturate({chips});
return gate*float3(pressure, chips, {depth}*pressure*(1.-chips));
""", -480, -720, dict(Sheet=sheet, Steel=(tex, 'B'), Dirt=(tex, 'A')))
    vertex = node(ue.MaterialExpressionVertexColor, -1090, 200)
    inputs = dict(Paint=vertex, Wear=mask)
    if char:
        def rgb(c):
            return f'float3{c}'
        albedo = f'{rgb(LOW)} + Paint*({rgb(LINEAR)} + Paint*{rgb(EXPOSED)})'
        rough, metal = (str(x) for _, x in SURFACE)
        edge = 'float3(.142,.108,.081)' if fold is None else 'float3(.26,.22,.17)'
    else:
        def sample(key, y, sampler):
            path = f'/Game/Units/Vehicles/Run13/T_{side}_{key}'
            tex = LIB.load_asset(path)
            if not tex:
                raise ValueError(path)
            return node(ue.MaterialExpressionTextureSample, -1060, y, texture=tex, sampler_type=sampler)
        inputs['Atlas'] = sample('basecolor', 470, SAMPLER.SAMPLERTYPE_COLOR)
        albedo = 'Atlas*pow(max(Paint,0.),2.2)'
        orm = sample('orm', 780, SAMPLER.SAMPLERTYPE_MASKS)
        output(orm, PROP.MP_AMBIENT_OCCLUSION, 'R')
        normal = sample('normal', 1110, SAMPLER.SAMPLERTYPE_NORMAL)
        if fold is None:
            output(normal, PROP.MP_NORMAL)
        rough, metal = 'Orm.g', 'Orm.b'
        edge = 'float3(.395,.363,.311)'
    if fold is not None:
        # Slopes are in physical sheet axes. Convert them to the existing
        # tangent frame so the finish also works on rotated wreck meshes.
        slope = code('Sheet slope', """
float3 u = (B-A)/max(1., length(B-A));
float3 v = D-A-u*dot(u,D-A);
v /= max(1.,length(v));
return step(.9999,Sheet.z)*(u*(2.*Map.r-1.)+v*(2.*Map.g-1.));
""", -460, -1120, dict(Sheet=sheet, Map=tex, A=params[0], B=params[1], D=params[3]))
        space = ue.MaterialVectorCoordTransformSource
        axes = ue.MaterialVectorCoordTransform
        world = node(ue.MaterialExpressionTransform, -175, -1100,
                     transform_source_type=space.TRANSFORMSOURCE_INSTANCE, transform_type=axes.TRANSFORM_WORLD)
        link(slope, world)
        tangent = node(ue.MaterialExpressionTransform, 50, -1100,
                       transform_source_type=space.TRANSFORMSOURCE_WORLD, transform_type=axes.TRANSFORM_TANGENT)
        link(world, tangent)
        base = node(ue.MaterialExpressionConstant3Vector, -180, -890,
                    constant=ue.LinearColor(0., 0., 1., 1.)) if char else normal
        shaded = code('Buckle', 'return normalize(Base+float3(Tilt.xy,0.));',
                      310, -970, dict(Base=base, Tilt=tangent))
        output(shaded, PROP.MP_NORMAL)
    formula = f"""
float3 original = {albedo};
float3 ash = lerp(original, float3(.013,.009,.006), Wear.x);
float3 scraped = lerp(ash, {edge}, Wear.y);
float3 surface = lerp(scraped, float3(.003,.002,.002), Wear.z);
"""
    finish = dict(Wear=mask)
    if scored:
        # Apply fresh damage over the folded finish. max() would let
        # dark troughs erase a scrape or bare ridges erase its soot.
        inputs['Hit'] = finish['Hit'] = strikes
        exposed = 'float3(.142,.108,.081)' if char else edge
        formula += f"""
surface = lerp(surface, float3(.013,.009,.006), Hit.x);
surface = lerp(surface, {exposed}, Hit.y);
surface = lerp(surface, float3(.003,.002,.002), Hit.z);
"""
    output(code('Paint loss', formula+'return surface;', -460, -200, inputs), PROP.MP_BASE_COLOR)
    if not char:
        finish['Orm'] = orm
    for label, value, prop, y, steel, soot in (
            ('Roughness', rough, PROP.MP_ROUGHNESS, 360, .42 if char else .31, .93),
            ('Metallic', metal, PROP.MP_METALLIC, 700, .46 if char else .68, .04)):
        for layer in ('Wear', 'Hit') if scored else ('Wear',):
            value = (f'lerp(lerp(lerp({value}, {soot}, {layer}.x), {steel}, {layer}.y), '
                     f'{soot}, {layer}.z)')
        body = f'return {value};'
        output(code(label, body, -410, y, finish, TYPE.CMOT_FLOAT1), prop)
    MEL.recompile_material(mat)
    return mat


def run():
    if LIB.does_directory_exist(ROOT):
        raise ValueError(f'Use a clean stage without {ROOT}')
    materials = [build(side) for side in ('adc', 'edp', 'char')]
    for mat in materials:
        if not LIB.save_loaded_asset(mat, False):
            raise RuntimeError(mat.get_path_name())
