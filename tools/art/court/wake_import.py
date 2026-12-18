"""Build or verify the stand-alone trail material in a private UE 5.8 stage."""
from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from ruin_fire_import import KIND, LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Wake'
CODE = """
// #1062 stretches the quad in local X. Atlas columns run down V.
float2 st = saturate(PlaneUV.yx);
float2 pixels = st*float2(128.,512.);
float2 dx = ddx(pixels), dy = ddy(pixels);
float mip = min(4., .5*log2(max(1.,max(dot(dx,dx),dot(dy,dy)))));
float2 pad = .501*exp2(ceil(mip))/float2(128.,512.);
float2 uv = clamp(st,pad,1.-pad);
uv.x = (clamp(round(Variant),0.,3.)+uv.x)*.25;
float4 lanes = Texture2DSampleLevel(Strips, StripsSampler, uv, mip);
float coverage = lerp(lanes.a, lanes.g, smoothstep(0.,.24,Life));
coverage = lerp(coverage, lanes.b, smoothstep(.24,.66,Life));
// Even at the coarsest tap, vanish before the rectangle ends.
float2 edge = smoothstep(.015,.097,min(st,1.-st));
return float2(lanes.r, coverage*edge.x*edge.y);
"""


def load_strip(folder):
    src = folder/'T_Wake.png'
    job = ue.AssetImportTask()
    for k, v in dict(filename=str(src), destination_path=ROOT, destination_name='T_Wake',
                     automated=True, replace_existing=False, save=False).items():
        job.set_editor_property(k, v)
    TOOLS.import_asset_tasks([job])
    tex, = job.get_objects()
    if not isinstance(tex, ue.Texture2D) or tex.get_path_name() != ROOT+'/T_Wake.T_Wake':
        raise ValueError('Wrong imported texture')
    for k, v in settings().items():
        tex.set_editor_property(k, v)
    save(tex)
    return tex


def settings():
    return dict(srgb=False, compression_settings=ue.TextureCompressionSettings.TC_BC7,
                mip_gen_settings=ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE,
                filter=ue.TextureFilter.TF_TRILINEAR, never_stream=True)


def properties():
    return dict(used_with_instanced_static_meshes=True, two_sided=True,
                blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,
                shading_model=ue.MaterialShadingModel.MSM_DEFAULT_LIT,
                translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)


def make(tex):
    mat = TOOLS.create_asset('M_Wake', ROOT, ue.Material, ue.MaterialFactoryNew())
    for k, v in properties().items():
        mat.set_editor_property(k, v)

    def node(kind, x, y, **props):
        expr = MEL.create_material_expression(mat, kind, x, y)
        for k, v in props.items():
            expr.set_editor_property(k, v)
        return expr

    def link(a, b, label=''):
        if not MEL.connect_material_expressions(a, '', b, label):
            raise ValueError(f'Failed to link {label}')

    def export(a, prop):
        if not MEL.connect_material_property(a, '', prop):
            raise ValueError(str(prop))

    def param(i):
        kind = ue.MaterialExpressionPerInstanceCustomData if i else ue.MaterialExpressionPerInstanceCustomData3Vector
        return node(kind, -1060, 860-154*i, data_index=i)

    inputs = dict(PlaneUV=node(ue.MaterialExpressionTextureCoordinate, -1070, -315),
                  Strips=node(ue.MaterialExpressionTextureObject, -1090, -160, texture=tex,
                              sampler_type=KIND.SAMPLERTYPE_LINEAR_COLOR),
                  Variant=param(4), Life=param(5))
    result = node(ue.MaterialExpressionCustom, -714, -30, code=CODE, description='Rolling exhaust',
                  output_type=ue.CustomMaterialOutputType.CMOT_FLOAT2)
    pins = []
    for name in inputs:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    result.set_editor_property('inputs', pins)
    for name, expr in inputs.items():
        link(expr, result, name)

    def scale(colour, index, y):
        channel = node(ue.MaterialExpressionComponentMask, -490, y, r=colour, g=not colour, b=False, a=False)
        link(result, channel)
        mul = node(ue.MaterialExpressionMultiply, -320, y)
        link(channel, mul, 'A')
        link(param(index), mul, 'B')
        return mul

    export(scale(True, 0, 80), PROP.MP_BASE_COLOR)
    export(node(ue.MaterialExpressionConstant, -266, 240, r=1.), PROP.MP_ROUGHNESS)
    fade = node(ue.MaterialExpressionDepthFade, -120, 440, fade_distance_default=120.)
    link(scale(False, 3, 440), fade, 'Opacity')
    export(fade, PROP.MP_OPACITY)
    MEL.recompile_material(mat)
    save(mat)


def check_files(folder, verify):
    record = json.loads(Path(__file__).with_name('wake_release.json').read_bytes())
    base = 'Install/Content/Bench/Court/Wake/'
    packages = {base+name+'.uasset' for name in ('M_Wake', 'T_Wake')}
    if record['path'] != 'Saved/Court/Wake1062' or set(record['sha256']) != packages | {'T_Wake.png'}:
        raise ValueError('Unexpected delivery record')
    for name, pin in record['sha256'].items():
        files = [folder/name]
        if name in packages:
            if not verify:
                continue
            content = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir()))
            files.append(content/name.removeprefix('Install/Content/'))
        for path in files:
            if sha256(path.read_bytes()).hexdigest() != pin:
                raise ValueError(f'Changed trail file {path}')


def run(folder, verify):
    check_files(folder, verify)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not world.get_path_name().startswith('/Temp/Untitled'):
        raise ValueError('Use a blank private project')
    if not verify:
        if any(LIB.does_asset_exist(ROOT+'/'+n) for n in ('T_Wake', 'M_Wake')):
            raise FileExistsError('Use a fresh stage')
        make(load_strip(folder))
    tex = asset(ROOT+'/T_Wake')
    mat = asset(ROOT+'/M_Wake')
    if not isinstance(tex, ue.Texture2D) or not isinstance(mat, ue.Material):
        raise ValueError('Wrong material or texture class')
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    for obj, expected in ((tex, settings()), (mat, properties())):
        for k, v in expected.items():
            if obj.get_editor_property(k) != v:
                raise ValueError(f'Unexpected {k}')
    if ((tex.blueprint_get_size_x(), tex.blueprint_get_size_y()) != (512, 512)
            or tex not in MEL.get_material_used_textures(mat)):
        raise ValueError('Missing or invalid trail texture')
    ue.log(f'WAKE checked material verify={verify} bytes={tex.blueprint_get_memory_size()}')
