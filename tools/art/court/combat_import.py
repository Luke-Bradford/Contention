"""Unreal editor adapter for the shared mesh importer. No event or level changes."""
import hashlib
import json
import os
from pathlib import Path
import sys
import unreal as ue

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0,os.environ.get('CONTENTION_IMPORTER',str(REPO/'tools/unreal')))
import asset_import as api

ROOT = Path(os.environ.get('CONTENTION_COMBAT',REPO/'Saved/Court/Combat/Import'))
FOLDER = '/Game/Bench/Court/Combat'
LIB = ue.EditorAssetLibrary
MEL = ue.MaterialEditingLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()


def finish_material(mat, slot, created):
    usage = {'Loam': 'used_with_instanced_static_meshes', 'BurntSteel': 'used_with_nanite'}.get(slot)
    if usage and not mat.get_editor_property(usage):
        mat.set_editor_property(usage, True)
    elif not created:
        return mat
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat, False):
        raise RuntimeError(slot)
    return mat


def paint(slot):
    label = 'M_'+slot
    path = FOLDER+'/'+label
    if LIB.does_asset_exist(path):
        return finish_material(LIB.load_asset(path), slot, False)
    mat = TOOLS.create_asset(label,FOLDER,ue.Material,ue.MaterialFactoryNew())
    col = MEL.create_material_expression(mat,ue.MaterialExpressionVertexColor,-300,-50)
    prop = ue.MaterialProperty
    if not MEL.connect_material_property(col,'',prop.MP_BASE_COLOR):
        raise RuntimeError(slot)
    for target,value,y in [(prop.MP_ROUGHNESS,.72 if slot=='BurntSteel' else .91,180),
                           (prop.MP_METALLIC,.24 if slot=='BurntSteel' else 0.,360)]:
        node = MEL.create_material_expression(mat,ue.MaterialExpressionConstant,-300,y)
        node.set_editor_property('r',value)
        if not MEL.connect_material_property(node,'',target):
            raise RuntimeError(slot)
    return finish_material(mat, slot, True)


def texture(path, linear):
    task = ue.AssetImportTask()
    label = 'T_'+path.stem
    for key,value in dict(filename=str(path),destination_path=FOLDER+'/Textures',destination_name=label,
                          automated=True,save=False,replace_existing=True).items():
        task.set_editor_property(key,value)
    TOOLS.import_asset_tasks([task])
    tex, = task.get_objects()
    if tex.get_name()!=label:
        raise ValueError(label)
    tex.set_editor_property('srgb',not linear)
    # Preserve the alpha channel of the dirt normal. Decode RGB manually.
    settings = ue.TextureCompressionSettings
    tex.set_editor_property('compression_settings',settings.TC_MASKS if linear else settings.TC_DEFAULT)
    if tex.blueprint_get_size_x()!=tex.blueprint_get_size_y() or tex.blueprint_get_size_x() not in (1024,2048):
        raise ValueError(label)
    if not LIB.save_loaded_asset(tex,False):
        raise ValueError(label)
    return tex.get_path_name()


def checked(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise RuntimeError('Changed handoff '+str(path))


def run():
    doc = json.loads((ROOT/'combat.json').read_bytes())
    rows = {}
    for name in doc['files']:
        path = ROOT/name
        rec = api.read_record(str(path.with_suffix('.json')))
        checked(path,rec['sha256'])
        rows[name] = rec
    for name,stamp in doc['textures'].items():
        checked(ROOT/'Textures'/name,stamp)
    parts = os.environ.get('CONTENTION_GROUPS','Textures,Craters,Debris,Sections,Vehicles').split(',')
    if set(parts)-{'Textures','Craters','Debris','Sections','Vehicles'}:
        raise ValueError('Unknown group')
    examples = set(filter(None,os.environ.get('CONTENTION_EXAMPLES','').split(',')))
    available = {row['name'] for name,row in rows.items() if name.split('/')[0] in parts}
    if examples-available:
        raise ValueError('Unknown mesh selection '+str(examples-available))
    result = {}
    target = ROOT.parent/('import_'+('_'.join(parts))+('_selection' if examples else '')+'.json')
    if 'Textures' in parts:
        linear = {file for effect in doc['effects'] for file in effect['data_linear']}
        linear.update(e['texture'] for e in doc['effects'] if e['colour']=='linear emissive')
        for name in doc['textures']:
            result[name] = texture(ROOT/'Textures'/name,name in linear)
    for name,row in rows.items():
        group = name.split('/')[0]
        if group not in parts or (examples and row['name'] not in examples):
            continue
        mesh = api.import_mesh(str(ROOT/name),FOLDER+'/'+group,row,
                               nanite=group=='Vehicles',vertex_colours=True)
        for i,slot in enumerate(row['slots']):
            mesh.set_material(i,paint(slot))
        if not LIB.save_loaded_asset(mesh,False):
            raise RuntimeError(name)
        result[name] = api.describe(mesh)
        target.write_text(json.dumps(result,indent=1))
    if not result:
        raise ValueError('No matching assets')
    target.write_text(json.dumps(result,indent=1))
    ue.log('Combat art checked '+str(len(result)))


if __name__=='__main__':
    run()
