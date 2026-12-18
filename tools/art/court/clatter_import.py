"""Private UE 5.8 scratch project only. No shared gameplay assets or audio imports."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clatter_shader import CODE, SLOTS
from muzzle_import import LIB, MEL, asset, make, upload, volume

ROOT = '/Game/Bench/Court/Clatter'
DIMS = (192, 128, 64)


def run(folder, verify=False):
    pins = json.loads(Path(__file__).with_name('clatter_release.json').read_bytes())['sha256']
    if sha256((folder/'T_Clatter.png').read_bytes()).hexdigest() != pins['Bake/T_Clatter.png']:
        raise ValueError('Incorrect panel dust')
    paths = [ROOT+'/'+prefix+'_Clatter' for prefix in 'TVM']
    if not verify:
        if any(map(LIB.does_asset_exist, paths)):
            raise FileExistsError(ROOT)
        tex = upload(folder, 'T_Clatter', root=ROOT)
        field = volume(tex, 'Clatter', root=ROOT, dims={'Clatter': DIMS})
        make('Clatter', field, root=ROOT, slots={'Clatter': SLOTS}, shaders={'Clatter': CODE})
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    tex, field, mat = map(asset, paths)
    size = field.blueprint_get_built_texture_size()
    if (field.get_editor_property('source2d_texture') != tex
            or (size.x, size.y, size.z) != DIMS or field.get_editor_property('srgb')
            or not field.get_editor_property('never_stream')
            or field.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
            or field.get_editor_property('filter') != ue.TextureFilter.TF_BILINEAR
            or field.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS):
        raise ValueError('Bad panel volume')
    if (not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT
            or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')):
        raise ValueError('Bad landing material')
    if verify and (set(map(str, MEL.get_scalar_parameter_names(mat))) != set(SLOTS)
                   or field not in MEL.get_material_used_textures(mat)):
        raise ValueError('Wrong landing inputs')
    ue.log(f'CLATTER verify={verify} bytes={field.blueprint_get_memory_size()}')
