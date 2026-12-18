"""Unreal 5.8. Import or independently verify the private instanced roof column."""
from hashlib import sha256
import json
import os
from pathlib import Path

import unreal as ue

BASE = '/Game/Bench/Court/RoofSmoke'
NAME = 'M_RoofSmoke'
FIELD = 'V_RoofSmoke'
SHEET = 'T_RoofSlices'
LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
MEL = ue.MaterialEditingLibrary
INPUTS = dict(Cycle=.1, Load01=1., CosYaw=1., SinYaw=0., Lean=0.,
              SunX=.6, SunY=.5, Skylight=1., Ember=1., StartM=0., EndM=32.)
RAY = """
// March back faces only. Clip against the camera and opaque scene in view-depth space.
if (Side > 0 || Load01 <= 0 || EndM <= StartM || RearDepth <= 0) return float4(0,0,0,0);
float3 toward = (EyeCm - HitCm) * 0.01;
float toEye = length(toward);
float3 v = toward / max(toEye, 1e-4);
float2 along = float2(CosYaw,SinYaw);
float2 across = float2(-SinYaw,CosYaw);
float shear = clamp(Lean,0,1.25);
float3 p = LocalCm * 0.01;
p.x += (p.x-p.z)*(32.0/18.0)*shear;
p += 0.5;
float3 ray = float3((dot(v.xy,along)-v.z*shear)/18.0, dot(v.xy,across)/18.0, v.z/32.0);
float3 inv = (step(0,ray)*2-1)/max(abs(ray),1e-7);
float3 ta = (float3(0,0,saturate(StartM/32.0))-p)*inv;
float3 tb = (float3(1,1,saturate(EndM/32.0))-p)*inv;
float3 lo = min(ta,tb), hi = max(ta,tb);
float nearM = min(toEye, min(hi.x,min(hi.y,hi.z)));
float farM = max(toEye*saturate(1.0-OpaqueDepth/RearDepth), max(lo.x,max(lo.y,lo.z)));
if (nearM <= farM) return float4(0,0,0,0);
// Each cell carries a 48 x 48 x 64 field. Both endpoints are inset half a voxel.
float frame = frac(Cycle)*64;
float2 frames = float2(floor(frame),fmod(floor(frame)+1,64));
float2 sx = fmod(frames,4), sy = fmod(floor(frames/4),4), sz = floor(frames/16);
float3 tileA = float3(sx.x,sy.x,sz.x);
float3 tileB = float3(sx.y,sy.y,sz.y);
float2 sun = float2(SunX,SunY);
float day = max(0,Skylight);
float heat = saturate(Ember);
float span = nearM-farM;
float lod = smoothstep(65.,155.,toEye);
"""
LEGACY = """\
int count = (int)clamp(ceil(span*lerp(1.42,.84,lod)),5.,lerp(36.,20.,lod));
"""
UNIFORM = """\
float ds = span / count;
float3 delta = ray*ds;
float3 marchPos = p + ray*(nearM-0.5*ds);
float3 colour = 0;
float remain = 1;
[loop]
for(int i=0;i<count;i++) {
"""
SHADE = """\
    float3 inset = float3(.5/48.,.5/48.,.5/64.);
    float3 uv = clamp(marchPos,inset,1-inset);
    float4 a = Field.SampleLevel(FieldSampler,(tileA+uv)*.25,0);
    float4 b = Field.SampleLevel(FieldSampler,(tileB+uv)*.25,0);
    float4 val = lerp(a,b,frac(frame));
    float height = marchPos.z*32;
    float ends = smoothstep(StartM-0.001,StartM+1.4,height) * saturate((EndM-height)/2.5);
    float absorb = 1-exp2(-2.1*val.a*val.a*ds*saturate(Load01)*ends);
    float light = saturate(val.r + .46*dot(sun,2*val.gb-1));
    float glow = heat * exp2(-height*.59) * (1.25-light);
    // Carbon darkens the dense interior in a developed fire. Preserve the
    // backlit fringe, the warm foot and the original cold tail at extinction.
    float soot = smoothstep(.35,1.,heat)*saturate(1.6*val.a+.65*(1.-light));
    float3 sky = float3(.088,.082,.075)*day*(.14+light*1.32);
    float3 radiance = sky*(1.-.82*soot) + float3(.36,.084,.016)*glow;
    colour += remain*absorb*radiance;
    remain *= 1-absorb;
"""
FINISH = """\
    if (remain < .008) break;
    marchPos -= delta;
}
"""
RESULT = """\
return float4(colour/max(1-remain,1e-5),1-remain);
"""
CODE = RAY + LEGACY + UNIFORM + SHADE + FINISH + RESULT


def save(asset):
    if not LIB.save_loaded_asset(asset, False):
        raise RuntimeError(asset.get_name())


def new_volume(file):
    task = ue.AssetImportTask()
    for k, v in dict(filename=str(file), destination_path=BASE, destination_name=SHEET,
                     automated=True, replace_existing=False, save=False).items():
        task.set_editor_property(k, v)
    TOOLS.import_asset_tasks([task])
    tex, = task.get_objects()
    if tex.get_name() != SHEET:
        raise ValueError(file)
    tex.set_editor_property('srgb', False)
    tex.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    save(tex)
    vol = TOOLS.create_asset(FIELD, BASE, ue.VolumeTexture, ue.VolumeTextureFactory())
    for k, v in dict(source2d_texture=tex, source2d_tile_size_x=192, source2d_tile_size_y=192,
                     compression_settings=ue.TextureCompressionSettings.TC_MASKS, srgb=False,
                     mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                     filter=ue.TextureFilter.TF_BILINEAR, never_stream=True).items():
        vol.set_editor_property(k, v)
    save(vol)
    return vol


def make(vol, output=NAME, program=CODE):
    mat = TOOLS.create_asset(output, BASE, ue.Material, ue.MaterialFactoryNew())
    for k, v in dict(blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,
                     shading_model=ue.MaterialShadingModel.MSM_UNLIT, two_sided=True,
                     used_with_instanced_static_meshes=True, disable_depth_test=True).items():
        mat.set_editor_property(k, v)

    def node(cls, x, y, **props):
        n = MEL.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(a, b, name=''):
        if not MEL.connect_material_expressions(a, '', b, name):
            raise ValueError(name)

    local = node(ue.MaterialExpressionVertexInterpolator, -900, -220)
    link(node(ue.MaterialExpressionPreSkinnedPosition, -1250, -220), local)
    inputs = [('Field', node(ue.MaterialExpressionTextureObject, -950, -1120, texture=vol,
                             sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_MASKS)),
              ('Side', node(ue.MaterialExpressionTwoSidedSign, -960, -870)),
              ('EyeCm', node(ue.MaterialExpressionCameraPositionWS, -960, -740)),
              ('HitCm', node(ue.MaterialExpressionWorldPosition, -960, -610)),
              ('OpaqueDepth', node(ue.MaterialExpressionSceneDepth, -960, -480)),
              ('RearDepth', node(ue.MaterialExpressionPixelDepth, -960, -350)),
              ('LocalCm', local)]
    for i, (name, default) in enumerate(INPUTS.items()):
        instance = node(ue.MaterialExpressionPerInstanceCustomData, -960, i*158,
                        data_index=i, const_default_value=default)
        link(node(ue.MaterialExpressionScalarParameter, -1320, i*158,
                  parameter_name=name, default_value=default), instance)
        # Carry constants once per vertex. column_gpu.py checks two instances independently.
        vary = node(ue.MaterialExpressionVertexInterpolator, -740, i*158)
        link(instance, vary)
        inputs.append((name, vary))
    expr = node(ue.MaterialExpressionCustom, -570, -160, description='Roof smoke', code=program,
                output_type=ue.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for name, _ in inputs:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    expr.set_editor_property('inputs', pins)
    for name, src in inputs:
        link(src, expr, name)
    for rgb, prop in ((True, ue.MaterialProperty.MP_EMISSIVE_COLOR), (False, ue.MaterialProperty.MP_OPACITY)):
        mask = node(ue.MaterialExpressionComponentMask, -260, 0 if rgb else 230, r=rgb, g=rgb, b=rgb, a=not rgb)
        link(expr, mask)
        if not MEL.connect_material_property(mask, '', prop):
            raise ValueError(str(prop))
    MEL.recompile_material(mat)
    save(mat)


def run(root, verify):
    raw = (root/'column.json').read_bytes()
    if sha256(raw).hexdigest() != 'c0b60857de6ef6661ad8737603084fae746b0718b175e3b4c51a082b80e0739e':
        raise ValueError('Unexpected release. Check the bake before changing the pin.')
    doc = json.loads(raw)
    file = root/(SHEET+'.png')
    if doc['file'] != file.name or sha256(file.read_bytes()).hexdigest() != doc['sha256']:
        raise ValueError('Changed roof smoke source')
    names = [BASE+'/'+n for n in (SHEET, FIELD, NAME)]
    if not verify:
        if any(LIB.does_asset_exist(n) for n in names):
            raise FileExistsError('Use an empty stage')
        make(new_volume(file))
    tex, vol, mat = [LIB.load_asset(n) for n in names]
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    size = vol.blueprint_get_built_texture_size()
    if (not tex or vol.get_editor_property('source2d_texture') != tex
            or (size.x, size.y, size.z) != (192, 192, 256)
            or vol.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
            or vol.get_editor_property('filter') != ue.TextureFilter.TF_BILINEAR
            or vol.get_editor_property('srgb') or not vol.get_editor_property('never_stream')
            or vol.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS):
        raise ValueError(f'Invalid smoke volume {size}')
    if (not mat or not mat.get_editor_property('used_with_instanced_static_meshes')
            or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT
            or mat.get_editor_property('shading_model') != ue.MaterialShadingModel.MSM_UNLIT):
        raise ValueError('Material settings')
    if verify:
        params = set(map(str, MEL.get_scalar_parameter_names(mat)))
        if set(INPUTS) != params or vol not in MEL.get_material_used_textures(mat):
            raise ValueError(f'Invalid material {params}')
    ue.log(f'COLUMN1035 checked {size} bytes {vol.blueprint_get_memory_size()} verify={verify}')


if __name__ == '__main__':
    run(Path(os.environ['CONTENTION_COLUMN']), os.environ.get('CONTENTION_COLUMN_VERIFY') == '1')
