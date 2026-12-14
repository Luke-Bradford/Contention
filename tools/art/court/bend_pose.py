"""Use the same six clothed people, level and gear in the two static kneeling comparisons."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from bend_project import parent,LEVEL,POSES, PARENTS, TEAMS,MESH,WORK,SOURCE,UNIFORMS,MODES,BUILD,FILES,digest,read,independent
from march_cast import JOINT

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
home=TRIAL.parent
mode=home.name
if mode not in POSES or TRIAL!=WORK/mode/"Trial":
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



def main():
    source=parent(mode)/"fit.json"
    ref=read(source)
    records=ref["actors"]
    inputs=[source,Path(__file__).resolve(),HERE/"bend_project.py"]
    state="incomplete"
    if not LEVELS.load_level(MAP):
        raise ValueError("Open private level")
    actors={a.get_name():a for a in ACTORS.get_all_level_actors()}
    try:
        for j,row in enumerate(records):
            actor=actors[row["actor"]]
            comp=actor.get_component_by_class(u.SkeletalMeshComponent)
            path=row["clip"].replace("A_Walk","A_Kneel")
            clip=u.load_asset(path)
            sample=UNIFORMS/(row["person"]["team"]+"_poses.json")
            doc=read(sample)["clips"]["Kneel"]
            name=path.split(".")[0].replace("/Game/","Content/")+".uasset"
            inputs.extend([sample,TRIAL/name])
            if (not clip or abs(clip.get_play_length()-doc["duration"])>.0001 or
                    clip.get_editor_property("skeleton")!=comp.get_skeletal_mesh_asset().get_editor_property("skeleton")):
                raise ValueError(path)
            # Front figure at the most stretched ADC frame. Other members
            # sample two more points of the same captured idle loop.
            frame=(199,45,145)[j%3]
            t=frame/30.
            row["clip"]=path
            row["time"]=t
            row["ref"]["phase"]=t/doc["duration"]
            data=u.SingleAnimationPlayData()
            for k,v in dict(anim_to_play=clip,saved_looping=True,saved_playing=True,
                            saved_position=t,saved_play_rate=0.).items():
                data.set_editor_property(k,v)
            actor.modify()
            comp.modify()
            comp.set_editor_property("animation_data",data)
        if not LEVELS.save_current_level() or not LEVELS.load_level(MAP):
            raise ValueError("Reopen kneeling level")
        actors={a.get_name():a for a in ACTORS.get_all_level_actors()}
        verify_cast(actors,records)
        state="saved"
    finally:
        result=dict(mode=mode,state=state,actors=records,models=ref["models"],
                    files={LEVEL:digest(independent(TRIAL/LEVEL,TRIAL))},
                    inputs={str(p):digest(p) for p in inputs})
        independent(home/"fit.json",home).write_text(json.dumps(result,indent=1))
    u.log("Verified private Bend "+mode)


if __name__=="__main__":
    main()
