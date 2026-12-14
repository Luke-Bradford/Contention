"""Insert courtyard meshes at their original parcel pivots in the copied street."""
import json,sys
from pathlib import Path
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
import import_court as c
import works
from sky_project import BUILD,WORK,COPY,DEST,DAY,INDEX,LEVEL,HERE,digest,read,independent

c.ROOT="/Game/"+DEST.removeprefix("Content/")
c.OUT=BUILD
OLD="/Game/Bench/Court/Works/"
MAP="/Game/Maps/BenchmarkCourtWorks"
MEL=c.MEL
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
INPUT=digest(HERE/"sky_import.py")


def load(path):
    asset=u.load_asset(path)
    if not asset:
        raise RuntimeError(path)
    return asset


def texture(plot,key):
    name="T_Yard"+plot+key
    t=c.ingest(BUILD/(name+".tga"),name)
    cs=u.TextureCompressionSettings
    c.rig.setp(t,srgb=False,compression_settings=cs.TC_NORMALMAP if key=="Normal" else cs.TC_MASKS)
    c.LIB.save_loaded_asset(t)
    return t


def wall(name,source,tex,plot):
    n="MI_Yard"+plot["plot"]["name"]+"_"+name
    path=c.ROOT+"/"+n
    mi=load(path) if c.LIB.does_asset_exist(path) else c.TOOLS.create_asset(n,c.ROOT,
        u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi,source)
    if name=="OchreWash":
        MEL.set_material_instance_vector_parameter_value(mi,"Tint",u.LinearColor(*plot["tint"],1))
    for param,t in tex.items():
        if param=="WornEdges" and name=="Kiln":
            continue
        MEL.set_material_instance_texture_parameter_value(mi,param,t)
    MEL.update_material_instance(mi)
    for param,t in tex.items():
        if param=="WornEdges" and name=="Kiln":
            continue
        if MEL.get_material_instance_texture_parameter_value(mi,param)!=t:
            raise ValueError(n+" "+param)
    if name=="OchreWash":
        tint=MEL.get_material_instance_vector_parameter_value(mi,"Tint")
        if max(abs(x-y) for x,y in zip((tint.r,tint.g,tint.b),plot["tint"]))>.0001:
            raise ValueError(n)
    c.LIB.save_loaded_asset(mi)
    return mi


def bind(sm,row,mats):
    slots=list(sm.static_materials)
    names=[str(a.material_slot_name) for a in slots]
    if sorted(names)!=sorted(row["slots"]):
        raise ValueError(names)
    for item,k in zip(slots,names):
        item.set_editor_property("material_interface",mats[k])
    sm.set_editor_property("static_materials",slots)
    for i,k in enumerate(names):
        if sm.get_material(i)!=mats[k]:
            raise ValueError(k)


def record(actor):
    p=actor.get_actor_location()
    r=actor.get_actor_rotation()
    s=actor.get_actor_scale3d()
    comp=actor.static_mesh_component
    sm=comp.static_mesh
    return [sm.get_path_name(),[round(v,4) for v in (p.x,p.y,p.z,r.roll,r.pitch,r.yaw,s.x,s.y,s.z)],
            [comp.get_material(i).get_path_name() for i in range(comp.get_num_materials())]]


def scene():
    return [a for a in ACTORS.get_all_level_actors() if isinstance(a,u.StaticMeshActor)]


def objects():
    return sorted(record(a) for a in scene())


def run():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Use the isolated skyline project only")
    level=independent(COPY/LEVEL,COPY)
    if digest(level)!=read(INDEX)["files"][LEVEL][0]:
        raise ValueError("Check original Daylight scene")
    assets=read(BUILD/"plots.json")["assets"]
    meshes={}
    for name,row in assets.items():
        tex={key:texture(row["plot"]["name"],kind)
             for key,kind in (("Scuff","Wear"),("Relief","Relief"),("WornEdges","Normal"))}
        mats={}
        for key in row["slots"]:
            base=load(OLD+"M_Court_"+key)
            mats[key]=wall(key,base,tex,row) if key in works.WALL else base
        meshes[name]=c.mesh(name,row,mats,nanite=True,bind=bind)
    pathdata=read(BUILD/"plots.json")["paths"]
    paving=c.mesh("SM_CourtPaths",pathdata,{k:load(OLD+"M_Court_"+k) for k in pathdata["slots"]},
                  nanite=True,bind=bind)
    if not LEVELS.load_level(MAP):
        raise RuntimeError(MAP)
    original=objects()
    if original!=read(DAY/"street.json")["meshes"]:
        raise ValueError("Different baseline")
    expected=original.copy()
    changes={}
    for name,row in assets.items():
        p=row["plot"]
        x,y=p["xy"]
        tr=[x*100,-y*100,round(100*works.grade(x,y),4),0,0,p["yaw"],1,1,1]
        actor,=[a for a in scene() if a.static_mesh_component.static_mesh.get_name()=="SM_"+p["original"]
                and record(a)[1]==tr]
        old=record(actor)
        expected.remove(old)
        comp=actor.static_mesh_component
        for i in range(comp.get_num_materials()):
            comp.set_material(i,None)
        sm=meshes[name]
        comp.set_static_mesh(sm)
        actor.set_actor_label(name)
        new=record(actor)
        if old[1]!=new[1] or new[0]!=sm.get_path_name() or any(comp.get_material(i)!=sm.get_material(i)
                for i in range(comp.get_num_materials())):
            raise ValueError("Placement or material override "+name)
        expected.append(new)
        changes[name]=dict(before=old,after=new)
    paths=c.place(paving)
    paths.set_actor_label("SM_CourtPaths")
    expected.append(record(paths))
    if len(changes)!=5 or objects()!=sorted(expected):
        raise ValueError("Unexpected courtyard changes")
    c.rig.save_level(MAP)
    if not LEVELS.load_level(MAP) or objects()!=sorted(expected):
        raise ValueError("Check reloaded courtyard")
    compression={}
    cs=u.TextureCompressionSettings
    for row in assets.values():
        for k in ("Normal","Wear","Relief"):
            name="T_Yard"+row["plot"]["name"]+k
            tex=load(c.ROOT+"/"+name)
            expected=cs.TC_NORMALMAP if k=="Normal" else cs.TC_MASKS
            if tex.get_editor_property("srgb") or tex.get_editor_property("compression_settings")!=expected:
                raise ValueError("Check texture "+name)
            compression[name]="normal" if k=="Normal" else "masks"
    info=dict(inputs=digest(BUILD/"verified.json"),script=INPUT,compression=compression,
              map=digest(level),meshes=objects(),changes=changes,
              files={p.relative_to(COPY).as_posix():digest(p) for p in (COPY/DEST).glob("*.uasset")})
    independent(WORK/"Blocks/report.json",WORK).write_text(json.dumps(info,indent=1))
    u.log("Checked five skyline plots")


run()
