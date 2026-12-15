"""Stage Vale with the shared Unreal importer. Never save a level or alter a source building."""
from pathlib import Path
import hashlib
import json
import os
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ROOT = Path(os.environ.get('CONTENTION_VALE', REPO/'Saved/Court/Field/BrodekVale'))
sys.path[:0] = [str(HERE), os.environ.get('CONTENTION_IMPORTER', str(REPO/'tools/unreal'))]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(api):
    street = ROOT/'Street'
    data = ROOT/'maps/brodek_vale'
    plan = json.loads((street/'road.json').read_bytes())
    if digest(data/'map.json')!=plan['plan'] or plan['centre']!=[500,500,0]:
        raise ValueError('Regenerate street after changing the plan')
    layout = json.loads((ROOT/'layout.json').read_bytes())['models']
    buildings = {b['id'] for b in json.loads((data/'map.json').read_bytes())['features'] if b['type']=='building'}
    if set(layout)!=buildings or layout['church']['source']!='village_church':
        raise ValueError('Stale building survey')
    records = {}
    for name,spec in [('SM_ValeStreet',plan),('SM_church',plan['parish'])]:
        row = api.read_record(str(street/(name+'.json')))
        path = street/(name+'.fbx')
        if row['name']!=name or digest(path)!=row['sha256'] or row['sha256']!=spec['file']:
            raise ValueError('Stale export '+name)
        records[name] = (path,row)
    return plan,layout,records


def run():
    import asset_import as api
    from vale_materials import finish,FOLDER,LIB
    plan,layout,records = inputs(api)
    placements = {}
    for key,row in layout.items():
        src = row['source']
        if not key.isidentifier() or not src.isidentifier():
            raise ValueError(key)
        path = FOLDER+'/SM_church' if key=='church' else '/Game/Environment/Buildings/Meshes/SM_'+src
        placements[key] = dict(source=src,asset=path,offset_m=row['offset'])
    report = dict(plan=plan['plan'],buildings=placements,meshes={},
                  street_cm=[50000,-50000,0],street_collision=False)
    for name,(path,row) in records.items():
        mesh = api.import_mesh(str(path),FOLDER,row,nanite=False,vertex_colours=True)
        for i,slot in enumerate(mesh.static_materials):
            mesh.set_material(i,finish(str(slot.material_slot_name)))
        if not LIB.save_loaded_asset(mesh,False):
            raise ValueError(name)
        report['meshes'][name] = api.describe(mesh)
    (ROOT/'Street/import.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    run()
