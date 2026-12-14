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
FOLDER='/Game/Bench/BrodekVale'
LIB=ue.EditorAssetLibrary
MEL=ue.MaterialEditingLibrary

from vale_surfaces import SETS,file_for
TOOLS=ue.AssetToolsHelpers.get_asset_tools()

def sample(key,kind):
    label='T_'+SETS[key][0]+'_'+kind
    path=FOLDER+'/'+label
    if LIB.does_asset_exist(path):return LIB.load_asset(path)
    task=ue.AssetImportTask()
    for k,v in dict(filename=str(file_for(key,kind)),destination_name=label,destination_path=FOLDER,
                    automated=True,replace_existing=False,save=False).items():
        task.set_editor_property(k,v)
    TOOLS.import_asset_tasks([task])
    tex,=task.get_objects()
    if tex.get_name()!=label:raise ValueError(tex.get_name())
    mode=ue.TextureCompressionSettings
    if kind!='Color':
        tex.set_editor_property('srgb',False)
        tex.set_editor_property('compression_settings',mode.TC_NORMALMAP if kind=='NormalDX' else mode.TC_MASKS)
    if not LIB.save_loaded_asset(tex,False):raise ValueError(path)
    return tex

def finish(key):
    name='M_Vale_'+key
    path=FOLDER+'/'+name
    if LIB.does_asset_exist(path):return LIB.load_asset(path)
    mat=TOOLS.create_asset(name,FOLDER,ue.Material,ue.MaterialFactoryNew())
    mat.set_editor_property('two_sided',True)
    def node(t,x,y):return MEL.create_material_expression(mat,t,x,y)
    def output(n,prop,pin=''):
        if not MEL.connect_material_property(n,pin,prop):raise ValueError(prop)
    vc=node(ue.MaterialExpressionVertexColor,-760,-190)
    prop=ue.MaterialProperty
    if SETS[key][0]:
        typ=ue.MaterialSamplerType
        def source(kind,y,mode):
            tex=node(ue.MaterialExpressionTextureSample,-765,y)
            tex.set_editor_property('texture',sample(key,kind))
            tex.set_editor_property('sampler_type',mode)
            return tex
        tint=node(ue.MaterialExpressionMultiply,-284,-110)
        if not MEL.connect_material_expressions(vc,'',tint,'A'):raise ValueError(key)
        if not MEL.connect_material_expressions(source('Color',0,typ.SAMPLERTYPE_COLOR),'RGB',tint,'B'):raise ValueError(key)
        output(tint,prop.MP_BASE_COLOR)
        output(source('NormalDX',360,typ.SAMPLERTYPE_NORMAL),prop.MP_NORMAL,'RGB')
        output(source('Roughness',720,typ.SAMPLERTYPE_MASKS),prop.MP_ROUGHNESS,'R')
    else:
        output(vc,prop.MP_BASE_COLOR)
        rough=node(ue.MaterialExpressionConstant,-300,300)
        rough.set_editor_property('r',.761)
        output(rough,prop.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):raise ValueError(path)
    return mat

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
