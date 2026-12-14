"""Reimport the meshes and revise their cloth shaders. Reopen the inherited posed group in Unreal."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from bend_project import parent, PARENTS, TEAMS,MESH,WORK,SOURCE,UNIFORMS,MODES,BUILD,FILES,digest,read,independent
from march_cast import JOINT

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
home=TRIAL.parent
mode=home.name
if mode not in MODES or TRIAL!=WORK/mode/"Trial":
    raise ValueError("Private copies only")
LIB=u.EditorAssetLibrary
MEL=u.MaterialEditingLibrary
SKELETAL=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
TOOLS=u.AssetToolsHelpers.get_asset_tools()
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
MAP="/Game/Maps/Battle"


def inspect_mesh(mesh):
    return dict(mesh=mesh.get_path_name(),lods=SKELETAL.get_lod_count(mesh),
        skeleton=mesh.get_editor_property("skeleton").get_path_name(),
        physics=mesh.get_editor_property("physics_asset").get_path_name(),
        slots={str(s.get_editor_property("material_slot_name")):s.get_editor_property("material_interface").get_path_name()
               for s in mesh.get_editor_property("materials")})


def check_wear(mat,person):
    for key,val in (("Cut",person["cut"]),("Weather",person["weather"])):
        raw=MEL.get_material_instance_vector_parameter_value(mat,key)
        if max(abs(a-b) for a,b in zip([raw.r,raw.g,raw.b],val))>.00002:
            raise ValueError("Readback "+mat.get_name()+" "+key)


def verify_cast(actors,records):
    for r in records:
        body=actors[r["actor"]]
        comp=body.get_component_by_class(u.SkeletalMeshComponent)
        p=body.get_actor_location()
        mat=comp.get_material(r["slot"])
        anim=comp.get_editor_property("animation_data")
        if (max(abs(a-b) for a,b in zip((p.x,p.y,p.z),r["ref"]["pose"]))>.01 or
                abs(body.get_actor_rotation().yaw-r["ref"]["yaw"])>.002 or
                anim.get_editor_property("anim_to_play").get_path_name()!=r["clip"] or
                abs(anim.get_editor_property("saved_position")-r["time"])>.00001 or
                anim.get_editor_property("saved_play_rate")!=0 or
                comp.get_skeletal_mesh_asset().get_path_name()!=r["mesh"] or
                mat.get_path_name()!=r["mat"] or body.get_actor_enable_collision()):
            raise ValueError(r["actor"])
        if comp.get_editor_property("receives_decals"):
            raise ValueError("Decals on clothing")
        check_wear(mat,r["person"])
        if r["gear"]:
            item=actors[r["gear"]]
            part=item.static_mesh_component
            if (part.get_editor_property("receives_decals") or item.get_attach_parent_actor()!=body or str(item.get_attach_parent_socket_name())!=JOINT or
                    part.static_mesh.get_name()!=r["person"]["model"] or item.get_actor_enable_collision() or
                    part.get_editor_property("relative_location").length()>.001 or
                    max(abs(getattr(part.get_editor_property("relative_rotation"),axis)) for axis in ("pitch","yaw","roll"))>.01):
                raise ValueError("Inspect "+r["gear"])


def dress(team,path,orig,data):
    wanted={k:u.load_asset(v) for k,v in orig["slots"].items()}
    folder,model=path.rsplit("/",1)
    lods=data[team]["lods"]
    task=u.AssetImportTask()
    task.filename=str(BUILD/lods[0]["fbx"])
    task.destination_path=folder
    task.destination_name=model
    task.automated=True
    task.replace_existing=True
    task.save=False
    TOOLS.import_asset_tasks([task])
    if not any(obj.get_path_name()==orig["mesh"] for obj in task.get_objects()):
        raise ValueError("Expected "+path)
    mesh=u.load_asset(path)
    for i in (1,2):
        if SKELETAL.import_lod(mesh,i,str(BUILD/lods[i]["fbx"]))!=i:
            raise ValueError("Reimport "+team)
    slots=[]
    for s in mesh.get_editor_property("materials"):
        name=s.get_editor_property("material_slot_name")
        slots.append(u.SkeletalMaterial(material_interface=wanted[str(name)],material_slot_name=name))
    mesh.set_editor_property("materials",slots)
    if not LIB.save_loaded_asset(mesh,False):
        raise ValueError(team)
    return mesh


def finish(package):
    mat=u.load_asset("/Game/"+package[8:-7])
    node=MEL.get_material_property_input_node(mat,u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(node,u.MaterialExpressionCustom):
        raise ValueError(package)
    code=node.get_editor_property("code")
    start,end=code.rsplit("return lerp(base,Dye",1)
    if "// Boot leather and webbing" not in start:raise ValueError("Boot finish missing")
    marker="// Contoured knee panels"
    shader=(HERE/"bend.ush").read_text()
    if not shader.startswith(marker) or ("M_March_" in package)!=("Climate." in start):
        raise ValueError(package)
    shader=shader.replace("FACTION_ADC","1." if "_adc." in package else "0.")
    code=start.split(marker)[0].rstrip()+"\n"+shader+"\nreturn lerp(base,Dye"+end
    node.set_editor_property("code",code)
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):
        raise ValueError(package)


def main():
    ref=parent(mode)/"fit.json"
    meta=UNIFORMS/"Tailored/record.json"
    inputs=[Path(__file__).resolve(),HERE/"bend.ush",ref,meta,SOURCE.parent/"Carry"/mode/"runtime.json",BUILD/"motion.json",BUILD/"report.json",BUILD/"readback.json"]
    data=read(BUILD/"report.json")
    for files in (data["inputs"],read(BUILD/"readback.json")):
        for k,v in files.items():
            if digest(Path(k))!=v:
                raise ValueError("Stale "+k)
    cast=read(ref)["actors"]
    models=read(meta)["models"]
    state="incomplete"
    try:
        for team in TEAMS:
            orig=models[team]
            path=orig["mesh"].split(".")[0]
            if path!="/Game/"+MESH[team][8:-7] or inspect_mesh(u.load_asset(path))!=orig:
                raise ValueError("Original mesh "+team)
            if inspect_mesh(dress(team,path,orig,data))!=orig:
                raise ValueError("Changed rig or materials "+team)
            for package in PARENTS[team]:
                finish(package)
        if not LEVELS.load_level(MAP):
            raise ValueError("Load level")
        actors={a.get_name():a for a in ACTORS.get_all_level_actors()}
        verify_cast(actors,cast)
        state="saved"
    finally:
        doc=dict(mode=mode,state=state,actors=cast,models=models,inputs={str(p):digest(p) for p in inputs},
                 files={k:digest(independent(TRIAL/k,TRIAL)) for k in sorted(FILES)})
        independent(home/"fit.json",home).write_text(json.dumps(doc,indent=1))
    u.log("Verified private Bend "+mode)


if __name__=="__main__":
    main()
