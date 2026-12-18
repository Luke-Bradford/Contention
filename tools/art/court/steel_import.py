"""UE 5.8 private stage, create once or verify on a fresh load."""
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from muzzle_import import LIB, MEL, asset, make
from steel_shader import CODE, SLOTS

ROOT = '/Game/Bench/Court/Steel'
PATH = ROOT+'/M_Strike'


def run(verify=False):
    if not verify:
        if LIB.does_asset_exist(PATH):
            raise FileExistsError(PATH)
        make('Strike', None, root=ROOT, slots={'Strike': SLOTS}, shaders={'Strike': CODE}, additive=True)
    mat = asset(PATH)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    if (not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_ADDITIVE
            or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')
            or mat.get_editor_property('shading_model') != ue.MaterialShadingModel.MSM_UNLIT
            or set(map(str, MEL.get_scalar_parameter_names(mat))) != set(SLOTS)):
        raise ValueError('Invalid strike material')
    ue.log(f'STEEL material checked verify={verify}')
