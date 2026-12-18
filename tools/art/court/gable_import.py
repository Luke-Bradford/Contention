"""Import the #1035 fallen-rafter fire into a private UE 5.8 project."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gable import PARAMS
from gable_shader import CODE
from ruin_fire_import import KIND, LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Gable'
DIMS = 256, 192, 128


def upload(folder, name, grey=False):
    job = ue.AssetImportTask()
    for k, v in dict(filename=str(folder/(name+'.png')), destination_path=ROOT, destination_name=name,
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


def volume(tex):
    field = TOOLS.create_asset('V_Gable', ROOT, ue.VolumeTexture, ue.VolumeTextureFactory())
    for k, v in dict(source2d_texture=tex, source2d_tile_size_x=DIMS[0],
                     source2d_tile_size_y=DIMS[1],
                     srgb=False, compression_settings=ue.TextureCompressionSettings.TC_MASKS,
                     mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                     filter=ue.TextureFilter.TF_BILINEAR, never_stream=True).items():
        field.set_editor_property(k, v)
    save(field)
    return field


def make(tex, bed):
    mat = TOOLS.create_asset('M_Gable', ROOT, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('used_with_instanced_static_meshes', True)
    mat.set_editor_property('blend_mode', ue.BlendMode.BLEND_TRANSLUCENT)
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
    obj = node(ue.MaterialExpressionTextureObject, -1210, -620, texture=tex, sampler_type=masks)
    basis = ue.MaterialPositionTransformSource
    camera = node(ue.MaterialExpressionTransformPosition, -1280, -900,
                  transform_source_type=basis.TRANSFORMPOSSOURCE_WORLD,
                  transform_type=basis.TRANSFORMPOSSOURCE_INSTANCE)
    link(node(ue.MaterialExpressionCameraPositionWS, -1540, -900), camera)
    inputs.update(Field=obj, LocalEyeCm=vertex(camera, -900),
                  RearDepth=node(ue.MaterialExpressionPixelDepth, -1100, -1060))
    inputs.update(OpaqueDepth=node(ue.MaterialExpressionSceneDepth, -1100, -1240),
                  Side=node(ue.MaterialExpressionTwoSidedSign, -1100, -170))
    inputs['Bed'] = node(ue.MaterialExpressionTextureObject, -1150, -1490, texture=bed,
                         sampler_type=KIND.SAMPLERTYPE_LINEAR_GRAYSCALE)
    for i, key in enumerate(PARAMS):
        data = node(ue.MaterialExpressionPerInstanceCustomData, -1250, i*160, data_index=i, const_default_value=0.)
        link(scalar(key, -1540, i*160), data)
        inputs[key] = vertex(data, i*160)
    shade = node(ue.MaterialExpressionCustom, -620, -260, code=CODE,
                 description='Gable', output_type=ue.CustomMaterialOutputType.CMOT_FLOAT4)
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


def run(folder, verify):
    raw = (folder/'gable.json').read_bytes()
    pin = json.loads(Path(__file__).with_name('gable_release.json').read_bytes())['sha256']['gable.json']
    if sha256(raw).hexdigest() != pin:
        raise ValueError('Changed gable release')
    records = json.loads(raw)
    for name in ('T_Gable.png', 'T_GableBed.png'):
        if sha256((folder/name).read_bytes()).hexdigest() != records['textures'][name]:
            raise ValueError(name)
    if not verify:
        if any(LIB.does_asset_exist(ROOT+'/'+n) for n in ('T_Gable', 'T_GableBed', 'V_Gable', 'M_Gable')):
            raise FileExistsError('Use a clean private stage')
        make(volume(upload(folder, 'T_Gable')), upload(folder, 'T_GableBed', True))
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    bed = asset(ROOT+'/T_GableBed')
    tex, field, mat = [asset(f'{ROOT}/{k}_Gable') for k in 'TVM']
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    if (bed.get_editor_property('srgb') or (bed.blueprint_get_size_x(), bed.blueprint_get_size_y()) != (256, 128)
            or bed.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_GRAYSCALE):
        raise ValueError('Bad contact atlas')
    size = field.blueprint_get_built_texture_size()
    if (field.get_editor_property('source2d_texture') != tex
            or (size.x, size.y, size.z) != DIMS
            or field.get_editor_property('srgb') or not field.get_editor_property('never_stream')
            or field.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
            or field.get_editor_property('filter') != ue.TextureFilter.TF_BILINEAR
            or field.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS):
        raise ValueError('Bad volume')
    if (not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT
            or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')):
        raise ValueError('Bad material')
    if verify and (set(map(str, MEL.get_scalar_parameter_names(mat))) != set(PARAMS)
                   or not {bed, field}.issubset(MEL.get_material_used_textures(mat))):
        raise ValueError('Incorrect inputs')
    ue.log(f'GABLE checked verify={verify} bytes={field.blueprint_get_memory_size()}')


if __name__ == '__main__':
    run(Path(os.environ['CONTENTION_GABLE']), os.environ.get('CONTENTION_GABLE_VERIFY') == '1')
