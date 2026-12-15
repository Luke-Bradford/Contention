"""Bind each Vale plot to an intact Brodek mesh in the isolated UE project only."""
from pathlib import Path
import json,sys
import unreal as ue
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_snapshot import ROOT as REPO,FIELD,independent,digest

ROOT=FIELD/'BrodekVale'
TRIAL=ROOT/'Battle/Trial'
FOLDER='/Game/Environment/Buildings/Meshes/SM_'
DIRECTORY=TRIAL/'Content/Environment/Buildings/Meshes'
REPORT=ROOT/'Battle/models.json'
LIB=ue.EditorAssetLibrary

def path(key):
    if not key.isidentifier():raise ValueError(key)
    return independent(DIRECTORY/('SM_'+key+'.uasset'),TRIAL)

def describe(mesh):
    return [(str(s.material_slot_name),s.material_interface.get_path_name()) for s in mesh.static_materials]

def finishes(mesh,source,src):
    slots=list(mesh.static_materials)
    expected=describe(source)
    # The early Run 20 runoff mask uses the same UV1 islands. Keep the later
    # exposed brick, chalk and roof treatment and swap only the lime runoff.
    if src in ('village_church','village_house_2','village_house_3','farmhouse'):
        i=next(i for i,(k,_) in enumerate(expected) if k=='LimeRender')
        mat=source.static_materials[i].material_interface
        target='/Game/Bench/BrodekVale/MI_Lime_'+src
        variant=LIB.load_asset(target) if LIB.does_asset_exist(target) else None
        tex=LIB.load_asset('/Game/Environment/Buildings/Textures/T_B_'+src+'_Ageing')
        edit=ue.MaterialEditingLibrary
        if not variant:
            variant=LIB.duplicate_asset(mat.get_path_name().split('.')[0],target)
            if not variant or not tex:raise ValueError(target)
            edit.set_material_instance_texture_parameter_value(variant,'Ageing',tex)
            edit.update_material_instance(variant)
            if not LIB.save_loaded_asset(variant,False):raise ValueError(target)
        if not tex or edit.get_material_instance_texture_parameter_value(variant,'Ageing')!=tex:
            raise ValueError('Check plaster '+src)
        expected[i]=('LimeRender',variant.get_path_name())
        if slots[i].material_interface!=variant:
            slots[i].set_editor_property('material_interface',variant)
            mesh.set_editor_property('static_materials',slots)
            if not LIB.save_loaded_asset(mesh,False):raise ValueError(mesh.get_name())
    return expected

def run():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=TRIAL:
        raise RuntimeError('Run only in the Brodek Vale trial')
    layout=json.loads((ROOT/'layout.json').read_bytes())['models']
    original={b['id'] for b in json.loads((REPO/'data/maps/greybox_01/map.json').read_bytes())['features'] if b['type']=='building'}
    plots={b['id'] for b in json.loads((TRIAL/'data/maps/brodek_vale/map.json').read_bytes())['features'] if b['type']=='building'}
    if original & plots or plots!=set(layout) or not {v['source'] for v in layout.values()}<=original:
        raise ValueError('Invalid plot bindings')
    previous=json.loads(REPORT.read_bytes()) if REPORT.exists() else {}
    saved={}
    for key,entry in layout.items():
        src=entry['source']
        source=LIB.load_asset(FOLDER+src)
        if not source or not describe(source):raise ValueError(src)
        package=path(key)
        stamp=digest(path(src))
        if package.exists():
            old=previous.get(key,{})
            if old.get('source')!=src or old.get('original')!=stamp or old.get('package')!=digest(package):
                raise ValueError('Inspect existing private package '+key)
            mesh=LIB.load_asset(FOLDER+key)
            if key=='church' and old.get('variant')=='parish':
                if [list(p) for p in describe(mesh)]!=old['materials']:raise ValueError('Check parish slots')
                saved[key]=old
                continue
        else:
            # Duplicate through the asset registry so package and object names
            # match the map ID. Materials, lightmap UVs and sockets stay intact.
            mesh=LIB.duplicate_asset(FOLDER+src,FOLDER+key)
            if not mesh or not LIB.save_loaded_asset(mesh,False):raise RuntimeError(key)
        expected=finishes(mesh,source,src)
        if mesh.get_name()!='SM_'+key or describe(mesh)!=expected:
            raise ValueError('Mesh or material mismatch '+key)
        saved[key]=dict(source=src,original=stamp,package=digest(package),materials=describe(mesh))
        REPORT.write_text(json.dumps({**previous,**saved},indent=1))
    REPORT.write_text(json.dumps(saved,indent=1))
    ue.log('Verified Brodek Vale models '+str(len(saved)))
run()
