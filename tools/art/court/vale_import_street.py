"""Place the street layer only in the dedicated private Vale Battle map."""
from pathlib import Path
import sys,json
import unreal as ue
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/'Saved/Court/Brodek/Importer')]
from field_snapshot import FIELD,independent,digest
import asset_import as api

ROOT=FIELD/'BrodekVale'
TRIAL=ROOT/'Battle/Trial'
FILES=ROOT/'Street'
from vale_materials import FOLDER,LIB,finish

def assign(rec,folder):
    name=rec['name']
    path=FILES/(name+'.fbx')
    if digest(path)!=rec['file']:raise ValueError('Restage '+name)
    mesh=api.import_mesh(str(path),folder,name=name,nanite=False,vertex_colours=True)
    if name=='SM_church':
        # FBX reimport retains the original tapered tower in the authored
        # glTF distance meshes. Don't mix the two churches at different zooms.
        tools=ue.new_object(ue.StaticMeshEditorSubsystem)
        if mesh.get_num_lods()>1:tools.remove_lods(mesh)
        if mesh.get_num_lods()!=1:raise ValueError('A previous tower survived the import')
        ue.log('Vale church LODs '+str(mesh.get_num_lods()))
    labels=[str(s.material_slot_name) for s in mesh.static_materials]
    # Interchange retains unused trailing slots from the previous survey mesh.
    count=len(rec['slots'])
    if sorted(labels[:count])!=sorted(rec['slots']):raise ValueError('Check slots '+str(labels))
    if len(labels)>count:
        mesh.set_editor_property('static_materials',list(mesh.static_materials)[:count])
        labels=labels[:count]
    for i,key in enumerate(labels):mesh.set_material(i,finish(key))
    if not LIB.save_loaded_asset(mesh,False):raise ValueError(name)
    return mesh

def bind_church(rec):
    report=ROOT/'Battle/models.json'
    records=json.loads(report.read_bytes())
    entry=records['church']
    folder='/Game/Environment/Buildings/Meshes'
    package=independent(TRIAL/'Content/Environment/Buildings/Meshes/SM_church.uasset',TRIAL)
    if entry['package']!=digest(package):raise ValueError('Inspect local church package')
    if 'parish' in rec:
        mesh=assign(rec['parish'],folder)
        entry['variant']='parish'
    else:
        if entry.get('variant'):raise ValueError('Restore the clock tower base through vale_models.py first')
        return
    entry['package']=digest(package)
    entry['materials']=[(str(s.material_slot_name),s.material_interface.get_path_name()) for s in mesh.static_materials]
    report.write_text(json.dumps(records,indent=1))

def run():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError('Use the private Vale copy')
    umap=independent(TRIAL/'Content/Maps/Battle.umap',TRIAL)
    rec=json.loads((FILES/'road.json').read_bytes())
    name='SM_ValeStreet'
    package=independent(TRIAL/('Content/Bench/BrodekVale/'+name+'.uasset'),TRIAL)
    fbx=FILES/(name+'.fbx')
    if digest(fbx)!=rec['file'] or digest(TRIAL/'data/maps/brodek_vale/map.json')!=rec['plan']:
        raise ValueError('Build and stage the latest geometry')
    mesh=assign(rec,FOLDER)
    bind_church(rec)
    level=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    if not level.load_level('/Game/Maps/Battle'):raise ValueError('Private Battle map missing')
    actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
    found=[a for a in actors.get_all_level_actors() if a.get_actor_label()==name]
    if len(found)>1:raise ValueError('Duplicate street')
    x,y,z=rec['centre']
    loc=ue.Vector(x*100,-y*100,z*100)
    actor=found[0] if found else actors.spawn_actor_from_class(ue.StaticMeshActor,loc,ue.Rotator())
    actor.modify()
    actor.set_actor_label(name)
    actor.set_actor_enable_collision(False)
    comp=actor.get_component_by_class(ue.StaticMeshComponent)
    comp.set_static_mesh(mesh)
    comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    if comp.static_mesh!=mesh:raise ValueError('Street mesh')
    if not level.save_current_level():raise ValueError('Could not save private level')
    rec.update(package=digest(package),battle=digest(umap))
    (FILES/'placed.json').write_text(json.dumps(rec,indent=1))
    ue.log('Vale frontage loaded')
run()
