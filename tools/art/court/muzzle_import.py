"""Build the two muzzle components under /Game/Bench/Court/Bore in a private UE 5.8 project."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from muzzle import COMMON, HEIGHTS
from muzzle_shader import CODE
from ruin_fire_import import KIND, LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Bore'
PARAMS = {'Lift': COMMON+HEIGHTS, 'Jet': COMMON}
DIMS = {'Lift': (512, 512, 48), 'Jet': (256, 128, 128)}


def upload(folder, name, grey=False, *, root=ROOT):
    job = ue.AssetImportTask()
    for k, v in dict(filename=str(folder/(name+'.png')), destination_path=root, destination_name=name,
                     automated=True, replace_existing=False, save=False).items():
        job.set_editor_property(k, v)
    TOOLS.import_asset_tasks([job])
    tex, = job.get_objects()
    if tex.get_name() != name:
        raise ValueError(name)
    mode = ue.TextureMipGenSettings
    tex.set_editor_property('srgb', False)
    modes = ue.TextureCompressionSettings
    tex.set_editor_property('compression_settings', modes.TC_GRAYSCALE if grey else modes.TC_MASKS)
    tex.set_editor_property('mip_gen_settings', mode.TMGS_NO_MIPMAPS)
    tex.set_editor_property('filter', ue.TextureFilter.TF_BILINEAR)
    tex.set_editor_property('never_stream', True)
    save(tex)
    return tex


def volume(tex, name, *, root=ROOT, dims=DIMS):
    field = TOOLS.create_asset('V_'+name, root, ue.VolumeTexture, ue.VolumeTextureFactory())
    for k, v in dict(source2d_texture=tex, source2d_tile_size_x=dims[name][0],
                     source2d_tile_size_y=dims[name][1],
                     srgb=False, compression_settings=ue.TextureCompressionSettings.TC_MASKS,
                     mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                     filter=ue.TextureFilter.TF_BILINEAR, never_stream=True).items():
        field.set_editor_property(k, v)
    save(field)
    return field


def make(name, tex, *, root=ROOT, slots=PARAMS, shaders=CODE, fallout=None, surface=None, additive=False,
         ignition=None):
    mat = TOOLS.create_asset('M_'+name, root, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('used_with_instanced_static_meshes', True)
    mat.set_editor_property('blend_mode', ue.BlendMode.BLEND_ADDITIVE if additive else ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('two_sided', True)
    mat.set_editor_property('disable_depth_test', True)  # HLSL clips to opaque depth.

    def node(kind, x, y, **props):
        n = MEL.create_material_expression(mat, kind, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(a, b, label='', pin=''):
        if not MEL.connect_material_expressions(a, pin, b, label):
            raise ValueError(f'Failed to link {label}')

    def export(a, prop, pin=''):
        if not MEL.connect_material_property(a, pin, prop):
            raise ValueError(str(prop))

    def vertex(value, y):
        n = node(ue.MaterialExpressionVertexInterpolator, -900, y)
        link(value, n)
        return n

    def scalar(label, x, y):
        return node(ue.MaterialExpressionScalarParameter, x, y, parameter_name=label, default_value=0.)

    inputs = dict(LocalCm=vertex(node(ue.MaterialExpressionPreSkinnedPosition, -1280, -330), -330))
    masks = KIND.SAMPLERTYPE_MASKS
    if tex is not None:
        inputs['Field'] = node(ue.MaterialExpressionTextureObject, -1210, -620, texture=tex, sampler_type=masks)
    basis = ue.MaterialPositionTransformSource
    camera = node(ue.MaterialExpressionTransformPosition, -1280, -900,
                  transform_source_type=basis.TRANSFORMPOSSOURCE_WORLD,
                  transform_type=basis.TRANSFORMPOSSOURCE_INSTANCE)
    link(node(ue.MaterialExpressionCameraPositionWS, -1540, -900), camera)
    inputs.update(LocalEyeCm=vertex(camera, -900),
                  RearDepth=node(ue.MaterialExpressionPixelDepth, -1100, -1060))
    inputs.update(OpaqueDepth=node(ue.MaterialExpressionSceneDepth, -1100, -1240),
                  Side=node(ue.MaterialExpressionTwoSidedSign, -1100, -170))
    if name == 'Lift':
        inputs['Bed'] = node(ue.MaterialExpressionTextureObjectParameter, -1150, -1490,
                             parameter_name='GroundAtlas', texture=asset(ROOT+'/T_Bed'),
                             sampler_type=KIND.SAMPLERTYPE_LINEAR_GRAYSCALE)
    if surface is not None:
        label, atlas = surface
        inputs['Bed'] = node(ue.MaterialExpressionTextureObjectParameter, -1150, -1490,
                             parameter_name=label, texture=atlas, sampler_type=KIND.SAMPLERTYPE_LINEAR_COLOR)
    if fallout is not None:
        inputs['Fallout'] = node(ue.MaterialExpressionTextureObject, -1150, -1490,
                                 texture=fallout, sampler_type=masks)
    if ignition is not None:
        inputs['Ignition'] = node(ue.MaterialExpressionTextureObject, -1150, -1680,
                                  texture=ignition, sampler_type=masks)
    params, code = slots[name], shaders[name]
    for i, key in enumerate(params):
        data = node(ue.MaterialExpressionPerInstanceCustomData, -1250, i*160, data_index=i, const_default_value=0.)
        link(scalar(key, -1540, i*160), data)
        inputs[key] = vertex(data, i*160)
    shade = node(ue.MaterialExpressionCustom, -620, -260, code=code,
                 description=name, output_type=ue.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for key in inputs:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', key)
        pins.append(pin)
    shade.set_editor_property('inputs', pins)
    for key, value in inputs.items():
        link(value, shade, key)
    colour = node(ue.MaterialExpressionComponentMask, -355, -250, r=True, g=True, b=True, a=False)
    alpha = node(ue.MaterialExpressionComponentMask, -355, 80, r=False, g=False, b=False, a=True)
    link(shade, colour)
    link(shade, alpha)
    export(colour, PROP.MP_EMISSIVE_COLOR)
    export(alpha, PROP.MP_OPACITY)
    MEL.recompile_material(mat)
    save(mat)


def run(folder, verify, *, front=False):
    raw = (folder/'bore.json').read_bytes()
    release = 'front_release.json' if front else 'muzzle_release.json'
    pin = json.loads(Path(__file__).with_name(release).read_bytes())['sha256']['bore.json']
    if sha256(raw).hexdigest() != pin:
        raise ValueError('Changed muzzle release')
    records = json.loads(raw)
    for name in (*PARAMS, 'Bed'):
        if sha256((folder/f'T_{name}.png').read_bytes()).hexdigest() != records[name]['sha256']:
            raise ValueError(name)
    if not verify:
        if LIB.does_asset_exist(ROOT+'/T_Bed') or any(
                LIB.does_asset_exist(f'{ROOT}/{k}_{n}') for k in 'TVM' for n in PARAMS):
            raise FileExistsError('Use a clean private stage')
        upload(folder, 'T_Bed', True)
        for name in PARAMS:
            make(name, volume(upload(folder, 'T_'+name), name))
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ground = asset(ROOT+'/T_Bed')
    groups = {n: [asset(f'{ROOT}/{k}_{n}') for k in 'TVM'] for n in PARAMS}
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    ue.log(f"BORE atlas {ground.blueprint_get_size_x()}x{ground.blueprint_get_size_y()} "
           f"{ground.get_editor_property('srgb')} {ground.get_editor_property('compression_settings')}")
    if (ground.get_editor_property('srgb') or (ground.blueprint_get_size_x(), ground.blueprint_get_size_y()) != (256, 256)
            or ground.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_GRAYSCALE):
        raise ValueError('Bad terrain atlas')
    for name in PARAMS:
        tex, field, mat = groups[name]
        size = field.blueprint_get_built_texture_size()
        if (field.get_editor_property('source2d_texture') != tex
                or (size.x, size.y, size.z) != DIMS[name]
                or field.get_editor_property('srgb') or not field.get_editor_property('never_stream')
                or field.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
                or field.get_editor_property('filter') != ue.TextureFilter.TF_BILINEAR
                or field.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS):
            raise ValueError(f'Bad volume {name}')
        if (not mat.get_editor_property('used_with_instanced_static_meshes')
                or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT
                or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')):
            raise ValueError(f'Bad material {name}')
        if verify and (set(map(str, MEL.get_scalar_parameter_names(mat))) != set(PARAMS[name])
                       or field not in MEL.get_material_used_textures(mat)):
            raise ValueError(f'Incorrect inputs {name}')
        if verify and name == 'Lift' and (ground not in MEL.get_material_used_textures(mat)
                                          or 'GroundAtlas' not in map(str, MEL.get_texture_parameter_names(mat))):
            raise ValueError('Missing ground texture input')
        ue.log(f'BORE checked {name} verify={verify} bytes={field.blueprint_get_memory_size()}')


if __name__ == '__main__':
    run(Path(os.environ['CONTENTION_BORE']), os.environ.get('CONTENTION_BORE_VERIFY') == '1')
