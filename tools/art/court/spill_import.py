"""Import the two spill materials into an isolated staging project."""
from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from hull_import import ROOT as HULL
from muzzle_import import make, upload
from rim_import import ROOT as RIM
from ruin_fire_import import KIND, LIB, MEL, PROP, TOOLS, asset, save
from spill_shader import ATLAS, BURN, CHART, COVER, EMBERS, MOVE, NAME, NORMAL, PAINT, SLOTS

ROOT = '/Game/Bench/Court/Spill'
TYPE = ue.CustomMaterialOutputType
RAW = ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP


def atlas(folder, name, *, root=ROOT):
    tex = upload(folder, name, root=root)
    tex.set_editor_property('compression_settings', RAW)
    save(tex)
    return tex


def surface(tex):
    m = TOOLS.create_asset('M_Spill', ROOT, ue.Material, ue.MaterialFactoryNew())
    m.set_editor_property('used_with_instanced_static_meshes', True)
    m.set_editor_property('blend_mode', ue.BlendMode.BLEND_MASKED)
    m.set_editor_property('opacity_mask_clip_value', .43)
    m.set_editor_property('tangent_space_normal', False)

    def node(kind, x, y, **props):
        result = MEL.create_material_expression(m, kind, x, y)
        for k, v in props.items():
            result.set_editor_property(k, v)
        return result

    def link(a, b, label=''):
        if not MEL.connect_material_expressions(a, '', b, label):
            raise ValueError(label)

    def shader(code, x, y, kind=TYPE.CMOT_FLOAT3, **inputs):
        expr = node(ue.MaterialExpressionCustom, x, y, code=code, output_type=kind)
        pins = []
        for name in inputs:
            pin = ue.CustomInput()
            pin.set_editor_property('input_name', name)
            pins.append(pin)
        expr.set_editor_property('inputs', pins)
        for k, v in inputs.items():
            link(v, expr, k)
        return expr

    def vertex(expr, y):
        out = node(ue.MaterialExpressionVertexInterpolator, -645, y)
        link(expr, out)
        return out

    def channels(expr, y, rgb):
        out = node(ue.MaterialExpressionComponentMask, -208, y, r=rgb, g=rgb, b=rgb, a=not rgb)
        link(expr, out)
        return out

    pos = node(ue.MaterialExpressionPreSkinnedPosition, -1640, -630)
    params = {key: node(ue.MaterialExpressionPerInstanceCustomData, -1610, 128*i-450, data_index=i)
              for i, key in enumerate(SLOTS)}
    bed = node(ue.MaterialExpressionTextureObjectParameter, -960, -820, parameter_name=ATLAS,
               texture=tex, sampler_type=KIND.SAMPLERTYPE_LINEAR_COLOR)
    move = shader(MOVE, -416, -790, LocalCm=pos, Bed=bed, CellId=params['CellId'], SpanCm=params['SpanCm'])
    values = {k: vertex(params[k], i*137-520) for i, k in enumerate(SLOTS)
              if k not in ('SpanCm', 'LeanX', 'LeanY')}
    chart = shader(CHART, -490, 0, TYPE.CMOT_FLOAT4, LocalCm=vertex(pos, -660), Bed=bed,
                   **{k: v for k, v in values.items() if k!='Scorch'})
    paint = shader(PAINT, -330, -260, TYPE.CMOT_FLOAT4, Chart=chart, Scorch=values['Scorch'])
    mask = shader(COVER, -270, 0, TYPE.CMOT_FLOAT1, Chart=chart)
    glow = shader(EMBERS, -270, 232, Chart=chart)
    normal = shader(NORMAL, -270, 531, P=node(ue.MaterialExpressionWorldPosition, -550, 531))
    for expr, prop in ((move, PROP.MP_WORLD_POSITION_OFFSET), (channels(paint, -300, True), PROP.MP_BASE_COLOR),
                       (channels(paint, -154, False), PROP.MP_ROUGHNESS), (glow, PROP.MP_EMISSIVE_COLOR),
                       (mask, PROP.MP_OPACITY_MASK), (normal, PROP.MP_NORMAL)):
        if not MEL.connect_material_property(expr, '', prop):
            raise ValueError(str(prop))
    MEL.recompile_material(m)
    save(m)


def run(folder, verify=False):
    pins = json.loads(Path(__file__).with_name('spill_release.json').read_bytes())['sha256']
    if sha256((folder/'T_Spill.png').read_bytes()).hexdigest()!=pins['Bake/T_Spill.png']:
        raise ValueError('Changed neutral atlas')
    mesh = asset(RIM+'/SM_Rim')
    field = asset(HULL+'/V_HullFire')
    if mesh.get_static_mesh_description(0).get_triangle_count()!=1568:
        raise ValueError('Wrong receiver grid')
    if not verify:
        if LIB.does_directory_exist(ROOT):
            raise FileExistsError('Use a clean staging directory')
        tex = atlas(folder, 'T_Spill')
        surface(tex)
        make(NAME, field, root=ROOT, slots={NAME: SLOTS}, shaders={NAME: BURN}, surface=(ATLAS, tex))
    tex = asset(ROOT+'/T_Spill')
    film = asset(ROOT+'/M_Spill')
    fire = asset(ROOT+'/M_'+NAME)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    if ((tex.blueprint_get_size_x(), tex.blueprint_get_size_y())!=(1024, 1024)
            or tex.get_editor_property('srgb') or not tex.get_editor_property('never_stream')
            or tex.get_editor_property('filter')!=ue.TextureFilter.TF_BILINEAR
            or tex.get_editor_property('mip_gen_settings')!=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS
            or tex.get_editor_property('compression_settings')!=RAW):
        raise ValueError('Wrong atlas layout')
    for mat in (film, fire):
        if (not mat.get_editor_property('used_with_instanced_static_meshes')
                or (verify and (tex not in MEL.get_material_used_textures(mat)
                                or ATLAS not in map(str, MEL.get_texture_parameter_names(mat))))):
            raise ValueError('Missing spill binding')
    if (film.get_editor_property('blend_mode')!=ue.BlendMode.BLEND_MASKED
            or film.get_editor_property('tangent_space_normal')
            or fire.get_editor_property('blend_mode')!=ue.BlendMode.BLEND_TRANSLUCENT
            or not fire.get_editor_property('disable_depth_test') or not fire.get_editor_property('two_sided')
            or (verify and (field not in MEL.get_material_used_textures(fire)
                            or set(map(str, MEL.get_scalar_parameter_names(fire)))!=set(SLOTS)))):
        raise ValueError('Wrong spill materials')
    ue.log(f'SPILL checked materials verify={verify}')
