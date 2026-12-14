"""Hold the existing parked cargo, placements and exact ochre paint tint constant."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from enamel_project import WORK,SOURCES,PAINT,MAP,RECOAT,record,read,digest,independent
from fleet_livery import roster,IDS
from fleet_project import WORK as FLEET
import import_court as c

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if TRIAL!=WORK/"Ochre"/"Trial":raise ValueError("Expected private uniform fleet")
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
LEVEL="/Game/Maps/Battle"


def check(actors,rows,varied):
    for r in rows:
        cab=actors[r["actor"]]
        cargo=actors[r["extra"]]
        if cargo.get_attach_parent_actor()!=cab:raise ValueError("Luggage detached")
        for item,tag in [(cargo,"cargo"),(cab,"model")]:
            v=item.get_actor_location()
            xyza=(v.x,v.y,v.z,item.get_actor_rotation().yaw)
            if (max(abs(a-b) for a,b in zip(xyza,r["pose"]))>.01 or
                item.static_mesh_component.static_mesh.get_path_name()!=r[tag] or item.get_actor_enable_collision()):
                raise ValueError("Unexpected position")
        key=r["id"] if varied else "22"
        mat=cab.static_mesh_component.get_material(0)
        if mat.get_name()!="MI_Transport_"+key:raise ValueError("Check vehicle "+key)
        for name,value in (("FleetPaint",roster()["22"]["shade"]),("FleetSoil",roster()[key]["film"])):
            got=c.MEL.get_material_instance_vector_parameter_value(mat,name)
            if max(abs(a-b) for a,b in zip((got.r,got.g,got.b),value))>.00002:raise ValueError(name)


def main():
    for key in RECOAT:
        if digest(TRIAL/key)!=digest(SOURCES["Ochre"]/"Trial"/key):raise ValueError("Expected clean group")
    for key in (PAINT,MAP):
        if digest(TRIAL/key)!=digest(WORK/"Current"/"Trial"/key):raise ValueError("Check paint")
    def actors():
        if not LEVELS.load_level(LEVEL):raise ValueError("Load private Battle")
        return {a.get_name():a for a in ACTORS.get_all_level_actors()}
    rows=read(FLEET/"Control/fit.json")["actors"]
    old=actors()
    check(old,rows,False)
    result={}
    for key,r in zip(IDS,rows,strict=True):
        if key!=r["id"]:raise ValueError("Check ID")
        cab=old[r["actor"]]
        mat=u.load_asset("/Game/Bench/Field/Fleet/MI_Transport_"+key)
        tint=roster()["22"]["shade"]
        if key!="22":
            c.MEL.set_material_instance_vector_parameter_value(mat,"FleetPaint",u.LinearColor(*tint,1.))
            c.MEL.update_material_instance(mat)
            if not c.LIB.save_loaded_asset(mat,False):raise ValueError("Save finish")
            cab.static_mesh_component.set_material(0,mat)
        result[key]=dict(paint=tint,soil=roster()[key]["film"],cargo=r["cargo"],pose=r["pose"])
    c.rig.save_level(LEVEL)
    new=actors()
    if set(old)!=set(new):raise ValueError("Unexpected actor change")
    check(new,rows,True)
    independent(TRIAL.parent/"roster.json",WORK).write_text(json.dumps(result,indent=1))
    record("Ochre")
    u.log("Verified Ochre cabs and three fixed loads")


main()
