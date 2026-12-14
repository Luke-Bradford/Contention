"""Stage only the existing ADC 0 character. Keep the source mesh, rig, face and motion intact."""
from pathlib import Path
import sys,json,shutil
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from fabric_project import BASE,WORK,LEVEL,MODES,ASSET,DEST,SOURCE,CLOTH,CHANGE,read,digest,independent
from fabric_cut import STAGE,cut
import level_rig as rig

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
root=TRIAL.parent
mode=root.name
if mode not in MODES or TRIAL!=WORK/mode/"Trial":
    raise ValueError("Only the independent Fabric copies may be used")
LIB=u.EditorAssetLibrary
MEL=u.MaterialEditingLibrary
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
TARGET="/Game/"+DEST.removeprefix("Content/")
MAP="/Game/Maps/Battle"
CLIP="/Game/Units/Soldiers/Anims_adc_0/A_Walk"


def load(key):
    obj=u.load_asset(key)
    if not obj:
        raise ValueError("Missing "+key)
    return obj


def inspect_mesh(mesh):
    return dict(mesh=mesh.get_path_name(),lods=u.new_object(u.SkeletalMeshEditorSubsystem).get_lod_count(mesh),
        skeleton=mesh.get_editor_property("skeleton").get_path_name(),
        physics=mesh.get_editor_property("physics_asset").get_path_name(),
        slots={str(s.get_editor_property("material_slot_name")):s.get_editor_property("material_interface").get_path_name()
               for s in mesh.get_editor_property("materials")})


def fit(parent,person):
    key="MI_Fabric_"+person.replace("/","_")
    path=TARGET+"/"+key
    mat=load(path) if LIB.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
        key,TARGET,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mat,parent)
    val=cut(person)
    # The local UE 5.8 setter always returns false. Check the actual value.
    MEL.set_material_instance_vector_parameter_value(mat,"Cut",u.LinearColor(*val,1.))
    MEL.update_material_instance(mat)
    verify_cut(mat,val)
    if not LIB.save_loaded_asset(mat,False):
        raise RuntimeError("Could not save "+person)
    return mat


def verify_cut(mat,expected):
    colour=MEL.get_material_instance_vector_parameter_value(mat,"Cut")
    if max(abs(x-y) for x,y in zip((colour.r,colour.g,colour.b),expected))>.00002:
        raise RuntimeError("Check "+mat.get_name()+" cloth choice")


def existing():
    return sorted(a.get_name() for a in ACTORS.get_all_level_actors())


def main():
    original=read(SOURCE/"bindings.json")
    local=independent(TRIAL/LEVEL,TRIAL)
    if digest(local)!=digest(BASE/LEVEL):
        if digest(local)!=read(root/"record.json")["files"][LEVEL]:
            raise RuntimeError("Unrecognised private level")
        shutil.copyfile(BASE/LEVEL,local)
    mesh=load(original["mesh"])
    if inspect_mesh(mesh)!=original or digest(TRIAL/ASSET)!=digest(BASE/ASSET):
        raise ValueError("Mesh changed")
    slot,=[i for i,s in enumerate(mesh.get_editor_property("materials"))
           if str(s.get_editor_property("material_slot_name"))=="Kit"]
    cloth=load(original["slots"]["Kit"])
    inputs=["fabric_fit.py","fabric_cut.py","variation.py"]
    materials={}
    if mode!="Control":
        import fabric_material
        inputs+=["fabric_material.py","fabric.ush"]
        LIB.make_directory(TARGET)
        fabric_material.build(cloth,cut(STAGE[0][0]))
        if mode=="Dyed":
            for person,*_ in STAGE[1:]:
                materials[person]=fit(cloth,person)
    if not LEVELS.load_level(MAP):
        raise RuntimeError("Cannot open private Battle")
    before=existing()
    clip=load(CLIP)
    records=[]
    for person,east,north,yaw,phase in STAGE:
        pose=(east*100,-north*100,10.)
        actor=rig.spawn(u.SkeletalMeshActor,pose,(0,0,yaw))
        actor.set_actor_label("Fabric_"+person.replace("/","_"))
        actor.set_actor_enable_collision(False)
        comp=actor.get_component_by_class(u.SkeletalMeshComponent)
        rig.setp(comp,component_use_fixed_skel_bounds=True,per_bone_motion_blur=False,
                 visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        comp.set_skeletal_mesh_asset(mesh)
        comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        anim=u.SingleAnimationPlayData()
        time=phase*clip.get_play_length()
        rig.setp(anim,anim_to_play=clip,saved_looping=True,saved_playing=True,saved_position=time,saved_play_rate=0.)
        comp.set_editor_property("animation_data",anim)
        if person in materials:
            comp.set_material(slot,materials[person])
        records.append(dict(person=person,actor=actor.get_name(),pose=pose,yaw=yaw,phase=phase,time=time,
            material=materials.get(person,cloth).get_path_name(),
            cut=None if mode=="Control" else cut(person if mode=="Dyed" else STAGE[0][0])))
    rig.save_level(MAP)
    if not LEVELS.load_level(MAP) or existing()!=sorted(before+[r["actor"] for r in records]):
        raise RuntimeError("Check changed actors")
    for r in records:
        actor,=[a for a in ACTORS.get_all_level_actors() if a.get_name()==r["actor"]]
        comp=actor.get_component_by_class(u.SkeletalMeshComponent)
        anim=comp.get_editor_property("animation_data")
        p=actor.get_actor_location()
        if r["person"] in materials:
            verify_cut(comp.get_material(slot),r["cut"])
        if (inspect_mesh(comp.get_skeletal_mesh_asset())!=original or actor.get_actor_enable_collision()
            or comp.get_material(slot).get_path_name()!=r["material"] or anim.get_editor_property("anim_to_play")!=clip
            or max(abs(x-y) for x,y in zip([p.x,p.y,p.z],r["pose"]))>.01
            or abs(actor.get_actor_rotation().yaw-r["yaw"])>.002 or anim.get_editor_property("saved_play_rate")!=0
            or abs(anim.get_editor_property("saved_position")-r["time"])>.00001):
            raise RuntimeError("Check reloaded "+r["person"])
    paths=CHANGE|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    metadata=dict(mode=mode,model=original,clip=clip.get_path_name(),actors=records,
        inputs={key:digest(HERE/key) for key in inputs},files={k:digest(independent(TRIAL/k,TRIAL)) for k in sorted(paths)})
    (root/"record.json").write_text(json.dumps(metadata,indent=1))
    u.log("Verified private Fabric "+mode)


main()
