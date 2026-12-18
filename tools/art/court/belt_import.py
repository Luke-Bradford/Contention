"""UE 5.8 Python. Worn surfaces for the two *deployed* #1031 guns, in a private stage."""
import unreal as ue

from belt import check_frame
from ruin_fire_import import KIND, LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Belt'
SIDES = ('adc', 'edp')
MAPS = dict(BaseColor=KIND.SAMPLERTYPE_COLOR, Normal=KIND.SAMPLERTYPE_NORMAL, ORM=KIND.SAMPLERTYPE_MASKS)

# Contacts in crew_props.bipod's deployed frame after import, X forward, Y right.
# Use broad unbroken value masses for the two coarse LODs. Let the atlas break
# up the wear. No new noise texture or sharpened highlights at distance.
CODE = """
float x = LocalCm.x, y = LocalCm.y, z = LocalCm.z;
float3 rgb = Original * Gain;
float grit = saturate(0.58 + (Surface.g-0.72)*1.4 + (Original.g-0.06)*2.0);
float steel = 0.0, brass = 0.0;
float3 paint = rgb;

// Blackened sides under the rubbed cover. Stop short of stock, sight and barrel.
if (x > -14.25 && x < 38.0 && abs(y) < 4.8 && z > 28.8 && z < 35.6) {
    float top = smoothstep(34.1,35.1,z);
    float feed = (x > 1.4 && x < 10. && y < -2.6);
    float rim = smoothstep(1.5,2.6,abs(y));
    steel = top * (0.39 + 0.18*grit + 0.23*rim + 0.12*feed);
    paint *= 0.58;
}

// Lid in its own tilted frame, rim and latch ends on the upright tin.
float along = abs(x-4.2);
float lidZ = abs(-0.5972*(y+48.5) + 0.8021*(z-13.4));
if (y <= -22.9 && z <= 22.21 && along < 16.4) {
    float lid = (y < -43.01);
    float edge = lid ? max(along-13.7,lidZ-7.8) : max(along-13.7,z-18.6);
    float abrasion = smoothstep(0.3,1.8,edge);
    paint = rgb*(0.56 + 0.32*grit);
    paint += float3(0.16,0.14,0.085)*lid*(0.50 + 0.42*grit);
    steel = abrasion*(0.46+0.36*grit);
    // Opening survives at LOD2 after the web folds and case geometry go.
    if (along <= 14.41 && abs(y+33.) <= 8.96 && z >= 20.41) {
        paint = rgb*0.35;
        steel = 0.;
        float folds = smoothstep(4.8,5.6,abs(y+33.4));
        brass = (abs(x-4.9)<11.3 && abs(y+33.4)<6.1) * (0.59+0.2*folds);
    }
}

// Keep the links dark. Filter the narrow band down to its mean across pixels.
float bleed = max(0.1, min(fwidth(x), 3.));
if (x > 2. && x < 10.2 && y < -4.74 && y > -33.6 && z > 21.9 && z < 34.) {
    float link = 1. - smoothstep(0.2,0.95 + bleed*0.28,abs(x-6.6));
    brass = lerp(0.94-0.75*link,0.76,smoothstep(0.35,2.5,bleed));
    paint = rgb*0.50;
    steel = 0.;
}
float amount = saturate(steel + brass);
float3 alloy = lerp(float3(0.335,0.34,0.32), float3(0.48,0.305,0.105), brass);
WearRough = lerp(Surface.g,0.72 - 0.11*grit,amount);
WearMetal = lerp(Surface.b,0.74,amount);
return lerp(paint,alloy*(0.74 + 0.26*grit)*Gain,amount);
"""


def original(side):
    return asset('/Game/Units/Materials/MI_SoldierKit_'+side)


def gun(side):
    return asset(f'/Game/Units/Crew/SM_Crew_{side}_gpmg_deployed')


def inputs(side):
    kit = original(side)
    textures = {k: MEL.get_material_instance_texture_parameter_value(kit, k) for k in MAPS}
    for name, tex in textures.items():
        if tex != asset(f'/Game/Units/Textures/T_SoldierKit_{side}_{name}'):
            raise ValueError(f'Unexpected kit binding {side} {name}')
    return textures, MEL.get_material_instance_scalar_parameter_value(kit, 'Brightness')


def master(defaults):
    mat = TOOLS.create_asset('M_Belt', ROOT, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('used_with_instanced_static_meshes', True)

    def node(kind, x, y, **props):
        obj = MEL.create_material_expression(mat, kind, x, y)
        for key, value in props.items():
            obj.set_editor_property(key, value)
        return obj

    def link(src, dst, label='', pin=''):
        if not MEL.connect_material_expressions(src, pin, dst, label):
            raise ValueError(f'Cannot connect {label}')

    maps = {name: node(ue.MaterialExpressionTextureSampleParameter2D, -1100, 255*i,
                       parameter_name=name, texture=defaults[name], sampler_type=sampler)
            for i, (name, sampler) in enumerate(MAPS.items())}
    local = node(ue.MaterialExpressionVertexInterpolator, -730, -350)
    link(node(ue.MaterialExpressionPreSkinnedPosition, -1100, -350), local)
    brightness = node(ue.MaterialExpressionScalarParameter, -1100, -150,
                      parameter_name='Brightness', default_value=1.)
    sources = dict(LocalCm=local, Original=maps['BaseColor'], Surface=maps['ORM'], Gain=brightness)
    code = node(ue.MaterialExpressionCustom, -440, -140, code=CODE, description='Receiver, tin and belt',
                output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for label in sources:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', label)
        pins.append(pin)
    code.set_editor_property('inputs', pins)
    outputs = []
    for label in ('WearRough', 'WearMetal'):
        pin = ue.CustomOutput()
        pin.set_editor_property('output_name', label)
        outputs.append(pin)
    code.set_editor_property('additional_outputs', outputs)
    for label, src in sources.items():
        link(src, code, label)
    for src, pin, prop in ((code, '', PROP.MP_BASE_COLOR), (code, 'WearRough', PROP.MP_ROUGHNESS),
                           (code, 'WearMetal', PROP.MP_METALLIC), (maps['Normal'], 'RGB', PROP.MP_NORMAL),
                           (maps['ORM'], 'R', PROP.MP_AMBIENT_OCCLUSION)):
        if not MEL.connect_material_property(src, pin, prop):
            raise ValueError(str(prop))
    MEL.recompile_material(mat)
    save(mat)
    return mat


def run(verify=False):
    source = {side: inputs(side) for side in SIDES}
    for side in SIDES:
        mesh = gun(side)
        if mesh.get_num_lods() != 3 or mesh.get_material(0) != original(side):
            raise ValueError(f'Check input gun and kit for {side}')
        for lod in range(3):
            points = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, lod, 0)[0]
            check_frame([(v.x, v.y, v.z) for v in points])
    if not verify:
        if LIB.does_directory_exist(ROOT):
            raise ValueError(f'Use a clean stage, {ROOT} already exists')
        parent = master(source['adc'][0])
    else:
        parent = asset(ROOT+'/M_Belt')
    for side, (textures, gain) in source.items():
        name = 'MI_Belt_'+side
        if not verify:
            mi = TOOLS.create_asset(name, ROOT, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
            MEL.set_material_instance_parent(mi, parent)
            for key, tex in textures.items():
                MEL.set_material_instance_texture_parameter_value(mi, key, tex)
            MEL.set_material_instance_scalar_parameter_value(mi, 'Brightness', gain)
            MEL.update_material_instance(mi)
            save(mi)
        mi = asset(ROOT+'/'+name)
        if (mi.get_editor_property('parent') != parent
                or MEL.get_material_instance_scalar_parameter_value(mi, 'Brightness') != gain
                or any(MEL.get_material_instance_texture_parameter_value(mi, k) != t for k, t in textures.items())):
            raise ValueError(f'Check output binding for {side}')
        ue.log(f'BELT checked {name} at kit brightness {gain}')
