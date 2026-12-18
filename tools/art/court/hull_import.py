"""Build or recheck the optional Wreck13 volume in a clean staging project."""
from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from hull_fire import DIMS, NAME, SLOTS
from hull_shader import SHADERS
from muzzle_import import LIB, MEL, asset, make, upload, volume

ROOT = '/Game/Bench/Court/HullFire'
COLUMN = '/Game/Bench/Court/RoofSmoke/V_RoofSmoke'


def run(folder, verify=False):
    sheet = 'T_'+NAME
    pins = json.loads(Path(__file__).with_name('hull_fire_release.json').read_bytes())['sha256']
    if sha256((folder/(sheet+'.png')).read_bytes()).hexdigest() != pins[sheet+'.png']:
        raise ValueError('Wrong gas atlas')
    if sha256((folder/'hull_light.json').read_bytes()).hexdigest() != pins['hull_light.json']:
        raise ValueError('Wrong firelight curve')
    smoke = asset(COLUMN)
    size = smoke.blueprint_get_built_texture_size()
    if ((size.x, size.y, size.z) != (192, 192, 256) or smoke.get_editor_property('srgb')
            or not smoke.get_editor_property('never_stream')
            or smoke.get_editor_property('filter') != ue.TextureFilter.TF_BILINEAR
            or smoke.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS):
        raise ValueError('Incorrect smoke volume')
    if not verify:
        if LIB.does_directory_exist(ROOT):
            raise FileExistsError('Use a private project without '+ROOT)
        tex = upload(folder, sheet, root=ROOT)
        field = volume(tex, NAME, root=ROOT, dims=DIMS)
        make(NAME, field, root=ROOT, slots=SLOTS, shaders=SHADERS, fallout=smoke)
    tex, field, mat = [asset(f'{ROOT}/{k}_{NAME}') for k in 'TVM']
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    dims = field.blueprint_get_built_texture_size()
    if ((dims.x, dims.y, dims.z) != DIMS[NAME] or field.get_editor_property('source2d_texture') != tex
            or field.get_editor_property('srgb') or not field.get_editor_property('never_stream')
            or field.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
            or field.get_editor_property('filter') != ue.TextureFilter.TF_BILINEAR
            or field.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS):
        raise ValueError('Incorrect volume')
    if (not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT
            or mat.get_editor_property('shading_model') != ue.MaterialShadingModel.MSM_UNLIT
            or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')):
        raise ValueError('Incorrect material')
    if verify and (set(map(str, MEL.get_scalar_parameter_names(mat))) != set(SLOTS[NAME])
                   or any(v not in MEL.get_material_used_textures(mat) for v in (field, smoke))):
        raise ValueError('Incorrect bindings')
    ue.log(f'HULL volume verify={verify} bytes={field.blueprint_get_memory_size()}')
