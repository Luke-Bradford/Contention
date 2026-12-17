"""Unreal Python commandlet for a private Battle copy only. No shared Content imports."""
import json
import os
from pathlib import Path
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]/'tools/unreal'))
import asset_import as api
import asset_import_rules as rules
from vale_hauler_rules import check_targets, checked_briar, checked_kit, private_project

DEST = '/Game/Units/Vehicles'
BRUSH = '/Game/Environment/Dressing/Meshes'
LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()


def material(name, dest):
    mat = TOOLS.create_asset(name, dest, ue.Material, ue.MaterialFactoryNew())
    if dest == BRUSH:
        mat.set_editor_property('used_with_instanced_static_meshes', True)
        mat.set_editor_property('two_sided', True)
    mel = ue.MaterialEditingLibrary
    prop = ue.MaterialProperty
    tint = mel.create_material_expression(mat, ue.MaterialExpressionVertexColor, -320, 0)
    if not mel.connect_material_property(tint, '', prop.MP_BASE_COLOR):
        raise RuntimeError('Vertex colour')
    for i, (target, value) in enumerate(((prop.MP_ROUGHNESS, .72), (prop.MP_METALLIC, 0. if dest == BRUSH else .14))):
        node = mel.create_material_expression(mat, ue.MaterialExpressionConstant, -320, 170+i*140)
        node.set_editor_property('r', value)
        if not mel.connect_material_property(node, '', target):
            raise RuntimeError('Hauler shader')
    mel.recompile_material(mat)
    if not LIB.save_loaded_asset(mat, False):
        raise RuntimeError(name)
    return mat


def import_part(path, record, mat, dest):
    # The game points a vehicle down local +X. The shared static mesh importer
    # leaves -Y art facing +Y in UE. Rotate the FBX and the sockets together.
    ui = ue.FbxImportUI()
    for key, value in dict(import_mesh=True, import_as_skeletal=False, import_materials=False,
                           import_textures=False, import_animations=False,
                           mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH).items():
        ui.set_editor_property(key, value)
    sm = ui.static_mesh_import_data
    for key, value in dict(combine_meshes=True, generate_lightmap_u_vs=False, auto_generate_collision=False,
                           import_rotation=ue.Rotator(roll=0., pitch=0., yaw=-90. if dest == DEST else 0.),
                           normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
                           vertex_color_import_option=ue.VertexColorImportOption.REPLACE).items():
        sm.set_editor_property(key, value)
    task = ue.AssetImportTask()
    for key, value in dict(filename=str(path), destination_path=dest, destination_name=record['name'],
                           automated=True, replace_existing=False, save=False, options=ui).items():
        task.set_editor_property(key, value)
    TOOLS.import_asset_tasks([task])
    assets = [ue.load_asset(str(p).split('.')[0]) for p in task.get_editor_property('imported_object_paths')]
    mesh, = [obj for obj in assets if isinstance(obj, ue.StaticMesh)]
    expected = dest+'/'+record['name']+'.'+record['name']
    if mesh.get_path_name() != expected:
        raise ValueError(expected)
    api.check_against_record(mesh, record)
    mesh.set_material(0, mat)
    for name, xyz in rules.attach_sockets_cm(record):
        old = mesh.find_socket(name)
        if old:
            mesh.remove_socket(old)
        socket = ue.StaticMeshSocket(outer=mesh)
        socket.set_editor_property('socket_name', name)
        socket.set_editor_property('relative_location', ue.Vector(*xyz))
        mesh.add_socket(socket)
    if not LIB.save_loaded_asset(mesh, False):
        raise RuntimeError(expected)
    result = api.describe(mesh)
    result['sockets_cm'] = {}
    for name, xyz in rules.attach_sockets_cm(record):
        value = mesh.find_socket(name).get_editor_property('relative_location')
        if (value-ue.Vector(*xyz)).length() > .01:
            raise RuntimeError(name)
        result['sockets_cm'][name] = [value.x, value.y, value.z]
    return result


def run():
    root = private_project(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()), __file__)
    kit = Path(os.environ['CONTENTION_VALE_HAULER']).resolve(strict=True)
    if json.loads((kit/'truck.json').read_bytes()) != json.loads((HERE/'vale_hauler.json').read_bytes()):
        raise ValueError('Wrong truck release')
    jobs = checked_kit(kit, rules.check_record)
    brush = None
    if os.environ.get('CONTENTION_VALE_BRIAR'):
        brush = checked_briar(Path(os.environ['CONTENTION_VALE_BRIAR']), rules.check_record)
        names = [row['name'] for _, row in brush]
        check_targets(root/'Content/Environment/Dressing/Meshes', [*names, 'M_ValeBriar'])
    mat = material('M_ValeHauler', DEST)
    result = [import_part(path, row, mat, DEST) for path, row in jobs]
    for actual, expected in zip(result, json.loads((kit/'truck.json').read_bytes())['states']):
        if actual['triangles'] != expected['triangles'] or actual['materials'] != [mat.get_path_name()]:
            raise ValueError('Unexpected import '+expected['name'])
    (root/'Saved/vale_hauler_import.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    if brush:
        plant = material('M_ValeBriar', BRUSH)
        report = [import_part(path, row, plant, BRUSH) for path, row in brush]
        for actual, (_, expected) in zip(report, brush):
            if actual['triangles'] != expected['triangles'] or actual['materials'] != [plant.get_path_name()]:
                raise ValueError('Unexpected import '+expected['name'])
        (root/'Saved/vale_briar_import.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    ue.log('Vale hauler checked three states on the isolated stage')


if __name__ == '__main__':
    run()
