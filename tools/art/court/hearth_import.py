"""Build the opening effects under /Game/Bench/Court/Hearth in a private UE 5.8 project."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hearth_shader import FLAME, PANE, WALL
from ruin_fire_import import BASE, FAMILIES, KIND, LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Hearth'
GLOW = ('Cycle', 'Fire', 'MirrorFire')
GLASS = GLOW+('Coat', 'Heat', 'WidthRatio', 'HeightRatio', 'MarkTile', 'TemplateX', 'TemplateTop')
WARM = tuple(f'{key}{i}' for key in ('Coat', 'Heat') for i in range(5))
SLOTS = ('FirstTile', 'WindowCount')


def upload(folder, name, mip):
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
    tex.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property('mip_gen_settings', mode.TMGS_SIMPLE_AVERAGE if mip else mode.TMGS_NO_MIPMAPS)
    tex.set_editor_property('filter', ue.TextureFilter.TF_TRILINEAR if mip else ue.TextureFilter.TF_BILINEAR)
    tex.set_editor_property('never_stream', True)
    save(tex)
    return tex


def volume(tex):
    field = TOOLS.create_asset('V_Hearth', ROOT, ue.VolumeTexture, ue.VolumeTextureFactory())
    for k, v in dict(source2d_texture=tex, source2d_tile_size_x=192, source2d_tile_size_y=128,
                     srgb=False, compression_settings=ue.TextureCompressionSettings.TC_MASKS,
                     mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                     filter=ue.TextureFilter.TF_BILINEAR, never_stream=True).items():
        field.set_editor_property(k, v)
    save(field)
    return field


def make(name, textures, mode):
    flame = mode != 'wall'
    mat = TOOLS.create_asset(name, ROOT, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('used_with_instanced_static_meshes', True)
    mat.set_editor_property('used_with_nanite', not flame)
    if flame:
        mat.set_editor_property('blend_mode', ue.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
        mat.set_editor_property('two_sided', mode == 'hole')
        # The rear face can lie behind an opaque surface. FLAME clips the ray to scene depth.
        mat.set_editor_property('disable_depth_test', mode == 'hole')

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

    def sample(tex, sampler, y):
        return node(ue.MaterialExpressionTextureSample, -1180, y, texture=tex, sampler_type=sampler)

    def scalar(label, x, y):
        return node(ue.MaterialExpressionScalarParameter, x, y, parameter_name=label, default_value=0.)

    inputs = dict(LocalCm=vertex(node(ue.MaterialExpressionPreSkinnedPosition, -1280, -330), -330))
    masks = KIND.SAMPLERTYPE_MASKS
    obj = node(ue.MaterialExpressionTextureObject, -1210, -620, texture=textures[0], sampler_type=masks)
    if flame:
        basis = ue.MaterialPositionTransformSource
        camera = node(ue.MaterialExpressionTransformPosition, -1280, -900,
                      transform_source_type=basis.TRANSFORMPOSSOURCE_WORLD,
                      transform_type=basis.TRANSFORMPOSSOURCE_INSTANCE)
        link(node(ue.MaterialExpressionCameraPositionWS, -1540, -900), camera)
        inputs.update(Field=obj, LocalEyeCm=vertex(camera, -900),
                      RearDepth=node(ue.MaterialExpressionPixelDepth, -1100, -1060))
        if mode == 'hole':
            inputs.update(OpaqueDepth=node(ue.MaterialExpressionSceneDepth, -1100, -1240),
                          Side=node(ue.MaterialExpressionTwoSidedSign, -1100, -170))
        else:
            inputs['Streak'] = node(ue.MaterialExpressionTextureObject, -1180, -1370,
                                    texture=textures[1], sampler_type=masks)
    else:
        inputs.update(Streak=obj, Original=sample(textures[1], KIND.SAMPLERTYPE_COLOR, -920),
                      Shade=node(ue.MaterialExpressionVertexColor, -1120, -1100))
        for j, key in enumerate(SLOTS):
            inputs[key] = scalar(key, -820, -700+160*j)
        export(sample(textures[2], KIND.SAMPLERTYPE_NORMAL, -1450), PROP.MP_NORMAL)
        orm = sample(textures[3], masks, -1760)
        for pin, prop in zip('RGB', (PROP.MP_AMBIENT_OCCLUSION, PROP.MP_ROUGHNESS, PROP.MP_METALLIC)):
            export(orm, prop, pin)
    params, code = {'hole': (GLOW, FLAME), 'panel': (GLASS, PANE), 'wall': (WARM, WALL)}[mode]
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
    if flame:
        export(colour, PROP.MP_EMISSIVE_COLOR)
        export(alpha, PROP.MP_OPACITY)
    else:
        export(colour, PROP.MP_BASE_COLOR)
        glow = node(ue.MaterialExpressionMultiply, -140, 180)
        link(alpha, glow, 'A')
        link(node(ue.MaterialExpressionConstant3Vector, -380, 270,
                  constant=ue.LinearColor(.39, .067, .009, 1.)), glow, 'B')
        export(glow, PROP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    save(mat)


def run(folder, verify):
    raw = (folder/'hearth.json').read_bytes()
    release = json.loads(Path(__file__).with_name('hearth_release.json').read_bytes())
    if sha256(raw).hexdigest() != release['sha256']['hearth.json']:
        raise ValueError('Changed window release')
    for name, digest in json.loads(raw)['textures'].items():
        if sha256((folder/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    modes = ['hole', 'panel']+['wall']*len(FAMILIES)
    names = ['M_Hearth', 'M_HearthPane']+['M_Streak_'+f for f in FAMILIES]
    if not verify:
        if any(LIB.does_asset_exist(ROOT+'/'+k) for k in names+['T_Streak', 'T_Embers', 'V_Hearth']):
            raise ValueError('Use a fresh private stage')
        volume(upload(folder, 'T_Embers', False))
        upload(folder, 'T_Streak', True)
    fire, streak, sheet = [asset(ROOT+'/'+k) for k in ('V_Hearth', 'T_Streak', 'T_Embers')]
    groups = [[fire], [fire, streak]]+[[streak]+[asset(f'{BASE}/Textures/T_Ruin_{f}_{t}')
                                for t in ('basecolor', 'normal', 'orm')] for f in FAMILIES]
    if not verify:
        for name, group, mode in zip(names, groups, modes):
            make(name, group, mode)
    mats = [asset(ROOT+'/'+name) for name in names]
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    size = fire.blueprint_get_built_texture_size()
    if (fire.get_editor_property('source2d_texture') != sheet or (size.x, size.y, size.z) != (192, 128, 192)
            or (streak.blueprint_get_size_x(), streak.blueprint_get_size_y()) != (2048, 2048)):
        raise ValueError(f'Wrong texture layout {size}')
    for tex in (streak, sheet, fire):
        if (tex.get_editor_property('srgb') or not tex.get_editor_property('never_stream')
                or tex.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS):
            raise ValueError(tex.get_name())
    for mat, group, mode in zip(mats, groups, modes):
        blend = ue.BlendMode.BLEND_OPAQUE if mode == 'wall' else ue.BlendMode.BLEND_TRANSLUCENT
        if (not mat.get_editor_property('used_with_instanced_static_meshes')
                or mat.get_editor_property('used_with_nanite') != (mode == 'wall')
                or mat.get_editor_property('blend_mode') != blend
                or mat.get_editor_property('two_sided') != (mode == 'hole')
                or mat.get_editor_property('disable_depth_test') != (mode == 'hole')):
            raise ValueError(mat.get_name())
        if verify:
            expected = {'hole': GLOW, 'panel': GLASS, 'wall': WARM+SLOTS}[mode]
            params = set(map(str, MEL.get_scalar_parameter_names(mat)))
            used = MEL.get_material_used_textures(mat)
            if params != set(expected) or any(tex not in used for tex in group):
                raise ValueError(f'{mat.get_name()} {params} {used}')
    ue.log(f'HEARTH checked verify={verify} bytes={fire.blueprint_get_memory_size()} size={size}')


if __name__ == '__main__':
    run(Path(os.environ['CONTENTION_HEARTH']), os.environ.get('CONTENTION_HEARTH_VERIFY') == '1')
