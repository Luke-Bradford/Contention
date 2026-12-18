"""Import and recheck the penetration smoke volume in a private Unreal stage."""
from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from muzzle_import import LIB, MEL, asset, make, upload, volume
from vent_bake import DIMS, NAME
from vent_shader import SHADERS, SLOTS

ROOT = '/Game/Bench/Court/Vent'


def run(folder, verify=False):
    sheet = 'T_'+NAME
    pins = json.loads(Path(__file__).with_name('vent_release.json').read_bytes())['sha256']
    if sha256((folder/(sheet+'.png')).read_bytes()).hexdigest() != pins[sheet+'.png']:
        raise ValueError('Wrong vent field')
    if not verify:
        if LIB.does_directory_exist(ROOT):
            raise FileExistsError('Use a private project without '+ROOT)
        tex = upload(folder, sheet, root=ROOT)
        field = volume(tex, NAME, root=ROOT, dims=DIMS)
        make(NAME, field, root=ROOT, slots=SLOTS, shaders=SHADERS)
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
                   or field not in MEL.get_material_used_textures(mat)):
        raise ValueError('Incorrect bindings')
    ue.log(f'VENT volume verify={verify} bytes={field.blueprint_get_memory_size()}')
