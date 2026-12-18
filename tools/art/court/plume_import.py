"""Build just the alternative roof material in an isolated UE 5.8 copy of Roof1035."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import column_import as column
from plume import MARCH, STOP

PLUME = 'M_RoofPlume'


def run(folder, verify):
    column.run(folder, True)
    name = column.BASE+'/'+PLUME
    field = column.LIB.load_asset(column.BASE+'/'+column.FIELD)
    if not verify:
        if column.LIB.does_asset_exist(name):
            raise FileExistsError(name)
        column.make(field, PLUME, column.RAY + MARCH + column.SHADE + STOP + column.RESULT)
    material = column.LIB.load_asset(name)
    if (not material or not material.get_editor_property('used_with_instanced_static_meshes')
            or not material.get_editor_property('disable_depth_test') or not material.get_editor_property('two_sided')):
        raise ValueError('Unexpected smoke material settings')
    if verify:
        if set(map(str, column.MEL.get_scalar_parameter_names(material))) != set(column.INPUTS):
            raise ValueError('Changed column controls')
        if field not in column.MEL.get_material_used_textures(material):
            raise ValueError('Missing reference to the original volume')
    column.ue.log(f'DRAFT checked material verify={verify}')


if __name__ == '__main__':
    run(Path(os.environ['CONTENTION_COLUMN']), os.environ.get('CONTENTION_COLUMN_VERIFY') == '1')
