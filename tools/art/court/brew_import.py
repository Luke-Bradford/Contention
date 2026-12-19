"""Build the optional brew-up material beside its original Hull907 dependencies."""
from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from brew import DIMS, NAME, SLOTS
from brew_shader import SHADERS
import hull_import
from muzzle_import import LIB, MEL, asset, make, upload, volume

ROOT = '/Game/Bench/Court/Brew'
PIN = json.loads(Path(__file__).with_name('brew_release.json').read_bytes())['sha256']['T_Brew.png']


def run(folder, verify=False):
    if sha256((folder/f'T_{NAME}.png').read_bytes()).hexdigest() != PIN:
        raise ValueError('Wrong ignition field')
    hot = asset(hull_import.ROOT+'/V_HullFire')
    smoke = asset(hull_import.COLUMN)
    if not verify:
        if LIB.does_directory_exist(ROOT):
            raise FileExistsError(ROOT)
        tex = upload(folder, 'T_'+NAME, root=ROOT)
        gas = volume(tex, NAME, root=ROOT, dims=DIMS)
        make(NAME, hot, root=ROOT, slots=SLOTS, shaders=SHADERS, fallout=smoke, ignition=gas)
    tex, gas, mat = [asset(f'{ROOT}/{k}_{NAME}') for k in 'TVM']
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    dims = gas.blueprint_get_built_texture_size()
    if ((dims.x, dims.y, dims.z) != DIMS[NAME] or gas.get_editor_property('source2d_texture') != tex
            or gas.get_editor_property('srgb') or not gas.get_editor_property('never_stream')
            or gas.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
            or gas.get_editor_property('filter') != ue.TextureFilter.TF_BILINEAR
            or gas.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS):
        raise ValueError('Incorrect volume')
    if (not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT
            or mat.get_editor_property('shading_model') != ue.MaterialShadingModel.MSM_UNLIT
            or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')):
        raise ValueError('Incorrect material')
    if verify and (set(map(str, MEL.get_scalar_parameter_names(mat))) != set(SLOTS[NAME])
                   or any(v not in MEL.get_material_used_textures(mat) for v in (hot, smoke, gas))):
        raise ValueError('Incorrect bindings')
    ue.log(f'BURST volume verify={verify} bytes={gas.blueprint_get_memory_size()}')
