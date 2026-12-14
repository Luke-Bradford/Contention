"""Two role-zero uniforms, their original rigs and the existing walking cycle."""
from pathlib import Path
import sys,json,shutil
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from sleeve_project import WORK,BUILD,MESH,BASE,LEVEL,MODES,TEAMS,DEST,CHANGE,read,digest,independent
import level_rig as rig

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
root=TRIAL.parent
mode=root.name
if mode not in MODES or TRIAL!=WORK/mode/"Trial":
    raise ValueError("Private infantry studies only")
LIB=u.EditorAssetLibrary
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
SKELETAL=u.new_object(u.SkeletalMeshEditorSubsystem)
TARGET="/Game/"+DEST[8:]
MAP="/Game/Maps/Battle"
# Match the same step on the two different rigs.
STAGE=(("adc",519.78,501.73,48,.41),("edp",519.78,500.47,126,.41))


def load(key):
    obj=u.load_asset(key)
    if not obj:
        raise ValueError("Missing "+key)
    return obj


def inspect_mesh(mesh):
    return dict(mesh=mesh.get_path_name(),lods=SKELETAL.get_lod_count(mesh),
        skeleton=mesh.get_editor_property("skeleton").get_path_name(),
        physics=mesh.get_editor_property("physics_asset").get_path_name(),
        slots={str(s.get_editor_property("material_slot_name")):s.get_editor_property("material_interface").get_path_name()
               for s in mesh.get_editor_property("materials")})


def existing():
    return sorted(a.get_name() for a in ACTORS.get_all_level_actors())


def main():
    for rel in CHANGE:
        dest=independent(TRIAL/rel,TRIAL)
        if digest(dest)!=digest(BASE/rel):
            if digest(dest)!=read(root/"record.json")["files"][rel]:
                raise ValueError("Unknown trial change")
            shutil.copyfile(BASE/rel,dest)
    models={}
    inputs=["sleeve_fit.py","sleeve_project.py"]
    for team in TEAMS:
        path="/Game/"+MESH[team][8:-7]
        mesh=load(path)
        orig=inspect_mesh(mesh)
        if orig["lods"]!=3 or set(orig["slots"])!={"Kit","Face"}:
            raise ValueError(orig)
        if mode=="Tailored":
            from sleeve_import import dress
            mesh=dress(team,path,orig,TARGET)
        models[team]=inspect_mesh(mesh)
        if models[team]!=dict(orig,slots=dict(orig["slots"],Kit=models[team]["slots"]["Kit"])):
            raise ValueError("Changed bindings")
    if mode=="Tailored":
        inputs+=["sleeve_import.py","fabric.ush","fabric_cut.py","variation.py","sleeve.ush"]
    if not LEVELS.load_level(MAP):
        raise ValueError("Open Battle")
    before=existing()
    records=[]
    for team,east,north,yaw,phase in STAGE:
        mesh=load(models[team]["mesh"])
        clip=load(f"/Game/Units/Soldiers/Anims_{team}_0/A_Walk")
        if clip.get_editor_property("skeleton")!=mesh.get_editor_property("skeleton"):
            raise ValueError(team)
        pose=(east*100,-north*100,10.)
        actor=rig.spawn(u.SkeletalMeshActor,pose,(0,0,yaw))
        actor.set_actor_label("Sleeve_"+team)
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
        records.append(dict(team=team,actor=actor.get_name(),pose=pose,yaw=yaw,phase=phase,time=time,clip=clip.get_path_name()))
    rig.save_level(MAP)
    if not LEVELS.load_level(MAP) or existing()!=sorted(before+[r["actor"] for r in records]):
        raise RuntimeError("Check changed actors")
    for r in records:
        actor,=[a for a in ACTORS.get_all_level_actors() if a.get_name()==r["actor"]]
        comp=actor.get_component_by_class(u.SkeletalMeshComponent)
        anim=comp.get_editor_property("animation_data")
        p=actor.get_actor_location()
        if (inspect_mesh(comp.get_skeletal_mesh_asset())!=models[r["team"]] or actor.get_actor_enable_collision()
            or anim.get_editor_property("anim_to_play").get_path_name()!=r["clip"]
            or max(abs(x-y) for x,y in zip([p.x,p.y,p.z],r["pose"]))>.01
            or abs(actor.get_actor_rotation().yaw-r["yaw"])>.002 or anim.get_editor_property("saved_play_rate")!=0
            or abs(anim.get_editor_property("saved_position")-r["time"])>.00001):
            raise RuntimeError("Check reloaded "+r["team"])
    paths=CHANGE|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    metadata=dict(mode=mode,models=models,actors=records,build=digest(BUILD/"report.json") if mode=="Tailored" else "",
        inputs={key:digest(HERE/key) for key in inputs},files={k:digest(independent(TRIAL/k,TRIAL)) for k in sorted(paths)})
    (root/"record.json").write_text(json.dumps(metadata,indent=1))
    u.log("Verified private Sleeve "+mode)


main()
