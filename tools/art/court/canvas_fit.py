"""Adjust the fabric within the existing travel material on the six-person study."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from canvas_project import TEXTILE,WORK,SOURCE,digest,read,independent
from march_cast import JOINT
from march_geometry import SWATCH,build

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
home=TRIAL.parent
mode=home.name
if mode!="Individual" or TRIAL!=WORK/mode/"Trial":
    raise ValueError("Private study only")
LIB=u.EditorAssetLibrary
MEL=u.MaterialEditingLibrary
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
MAP="/Game/Maps/Battle"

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
    ref=SOURCE/mode/"fit.json"
    data=read(ref)
    inputs=[Path(__file__).resolve(),HERE/"canvas.ush",HERE/"march.ush",HERE/"march_geometry.py",
            HERE/"canvas_project.py",ref,SOURCE/mode/"Trial"/TEXTILE]
    mat=u.load_asset("/Game/"+TEXTILE[8:-7])
    node=MEL.get_material_property_input_node(mat,u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(node,u.MaterialExpressionCustom) or list(SWATCH).index("slate")!=3:
        raise ValueError("Inspect travel fabric")
    for lod in range(3):
        for kit in ("drybag","bedroll","wrap","pannier"):
            part=build(kit,lod)
            if part.swatches.count("slate")!=(part.triangles["sack"] if kit=="drybag" else 0):
                raise ValueError("Check canvas mask "+kit)
    code=node.get_editor_property("code").replace("\r\n","\n")
    base=code.split("// Roll-top canvas")[0].rstrip()
    if not base.endswith((HERE/"march.ush").read_text().strip().split("return (tone==8")[0].rstrip()):
        base=base.split("return (tone==8")[0].rstrip()
    original=(HERE/"march.ush").read_text().strip().split("return (tone==8")[0].rstrip()
    if not base.endswith(original):
        raise ValueError("Unexpected travel material")
    state="incomplete"
    try:
        node.set_editor_property("code",base+"\n"+(HERE/"canvas.ush").read_text())
        MEL.recompile_material(mat)
        if not LIB.save_loaded_asset(mat,False) or not LEVELS.load_level(MAP):
            raise ValueError("Material or map")
        actors={a.get_name():a for a in ACTORS.get_all_level_actors()}
        verify_cast(actors,data["actors"])
        for row in data["actors"]:
            if row["gear"] and actors[row["gear"]].static_mesh_component.get_material(0)!=mat:
                raise ValueError(row["gear"])
        state="saved"
    finally:
        doc=dict(mode=mode,state=state,actors=data["actors"],models=data["models"],
                 inputs={str(p):digest(p) for p in inputs},files={TEXTILE:digest(independent(TRIAL/TEXTILE,TRIAL))})
        independent(home/"fit.json",home).write_text(json.dumps(doc,indent=1))
    u.log("Verified private Canvas "+mode)


if __name__=="__main__":
    main()
