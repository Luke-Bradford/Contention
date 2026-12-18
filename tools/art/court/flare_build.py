"""Build material-only variants in a private stage with the original Gable and RoofSmoke packs."""
import column_import as column
import gable_import as gable
import unreal as ue
from gable import PARAMS
from gable_import import MEL, asset
from plume import MARCH, STOP

NEW = '/Game/Bench/Court/Flare'
COLUMNS = ('M_RoofSmoke', 'M_RoofPlume')


def build():
    before = gable.ROOT, column.BASE
    if before != ('/Game/Bench/Court/Gable', '/Game/Bench/Court/RoofSmoke'):
        raise ValueError('Use the original private packs')
    if gable.LIB.does_directory_exist(NEW):
        raise ValueError('Use a clean stage')
    field, bed = [asset(gable.ROOT+'/'+n) for n in ('V_Gable', 'T_GableBed')]
    smoke = asset(column.BASE+'/V_RoofSmoke')
    try:
        gable.ROOT = column.BASE = NEW
        gable.make(field, bed)
        column.make(smoke)
        column.make(smoke, 'M_RoofPlume', column.RAY + MARCH + column.SHADE + STOP + column.RESULT)
    finally:
        gable.ROOT, column.BASE = before


def verify():
    for name in ('M_Gable', *COLUMNS):
        mat = asset(NEW+'/'+name)
        if name == 'M_Gable':
            names = set(PARAMS)
            textures = {asset(gable.ROOT+'/V_Gable'), asset(gable.ROOT+'/T_GableBed')}
        else:
            names = set(column.INPUTS)
            textures = {asset(column.BASE+'/V_RoofSmoke')}
        if (not mat.get_editor_property('used_with_instanced_static_meshes')
                or not mat.get_editor_property('two_sided') or not mat.get_editor_property('disable_depth_test')
                or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_TRANSLUCENT
                or mat.get_editor_property('shading_model') != ue.MaterialShadingModel.MSM_UNLIT
                or set(map(str, MEL.get_scalar_parameter_names(mat))) != names
                or not textures.issubset(MEL.get_material_used_textures(mat))):
            raise ValueError(name)
    for name in COLUMNS:
        asset(column.BASE+'/'+name)
