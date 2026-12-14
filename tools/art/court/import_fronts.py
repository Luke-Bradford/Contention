"""Edit the independent street copy in Saved. Keep the apartment and neighbouring props."""
import json,sys
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import import_court as c
import works
from front_details import PRINTS
from front_project import WORK,COPY,BUILD,INDEX,DEST,LEVEL,read,independent,digest

c.ROOT="/Game/"+DEST.removeprefix("Content/")+"/Parcels"
c.OUT=BUILD
OLD="/Game/Bench/Court/Works/"
MAP="/Game/Maps/BenchmarkCourtWorks"
MEL=c.MEL
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)


def load(path):
    asset=u.load_asset(path)
    if not asset:
        raise RuntimeError(path)
    return asset


def texture(key):
    name="T_Front"+key
    t=c.ingest(BUILD/(name+".tga"),name)
    cs=u.TextureCompressionSettings
    c.rig.setp(t,srgb=False,compression_settings=cs.TC_NORMALMAP if key=="Normal" else cs.TC_MASKS)
    c.LIB.save_loaded_asset(t)
    return t


def wall(name,source,tex,plot):
    n="MI_Front"+str(plot["id"])+"_"+name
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


def glazing():
    name="M_DisplayFilm"
    path=c.ROOT+"/"+name
    if c.LIB.does_asset_exist(path):
        mat=load(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,c.ROOT,u.Material,u.MaterialFactoryNew())
    c.rig.setp(mat,blend_mode=u.BlendMode.BLEND_TRANSLUCENT,two_sided=True,
        translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g=c.G(mat)
    coords=g.n(u.MaterialExpressionTextureCoordinate),""
    tex=load("/Game/Bench/Court/Proof/T_Concrete042A_Color")
    film=g.tex("Film",c.ST.SAMPLERTYPE_COLOR,tex,coords),"R"
    reflect=g.n(u.MaterialExpressionFresnel,exponent=3.18,base_reflect_fraction=.046),""
    fog=g.add(.194,g.mul(film,.51))
    col=g.lerp(g.vec("Tint",(.097,.133,.136,1)),g.vec("Sky",(.321,.383,.451,1)),reflect)
    for link,prop in ((g.sat(g.add(fog,g.mul(reflect,.57))),c.MP.MP_OPACITY),
                      (col,c.MP.MP_BASE_COLOR),(g.add(.081,g.mul(film,.31)),c.MP.MP_ROUGHNESS),
                      (g.const(.428),c.MP.MP_SPECULAR)):
        if not MEL.connect_material_property(*link,prop):
            raise ValueError(prop)
    c.finish(mat)
    return mat


def paper():
    name="M_LocalPrints"
    path=c.ROOT+"/"+name
    if c.LIB.does_asset_exist(path):
        mat=load(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,c.ROOT,u.Material,u.MaterialFactoryNew())
    c.rig.setp(mat,used_with_nanite=True)
    g=c.G(mat)
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    index=g.mask((g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""),"r")
    for i,key in enumerate(PRINTS):
        t=c.ingest(WORK.parent/"Field"/(key+".png"),"T_StreetPrint"+str(i))
        c.rig.setp(t,srgb=True,max_texture_size=512,address_x=u.TextureAddress.TA_CLAMP,
                  address_y=u.TextureAddress.TA_CLAMP)
        c.LIB.save_loaded_asset(t)
        shot=g.tex("Print"+str(i),c.ST.SAMPLERTYPE_COLOR,t,uv),"RGB"
        col=shot if not i else g.lerp(col,shot,g.sat(g.add(index,1-i)))
    for link,prop in ((g.add(g.mul(col,.85),.032),c.MP.MP_BASE_COLOR),(g.const(.46),c.MP.MP_ROUGHNESS)):
        if not MEL.connect_material_property(*link,prop):
            raise ValueError(prop)
    c.finish(mat)
    return mat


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
    special={}
    fixed=[]
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor,u.StaticMeshActor):
            name=actor.static_mesh_component.static_mesh.get_name()
            if name.startswith(("SM_Works","SM_Front","SM_Flat30_","SM_Display")):
                if name in special:
                    raise ValueError(name)
                special[name]=actor
            else:
                fixed.append(record(actor))
    return sorted(fixed),special


def run():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Private Fronts copy only")
    if digest(independent(COPY/LEVEL,COPY))!=read(INDEX)["files"][LEVEL][0]:
        raise ValueError("Start from the original map")
    mode=(WORK/"stage.txt").read_text()
    if mode not in ("Loss","Fronts"):
        raise ValueError(mode)
    assets=read(BUILD/"fronts.json")["assets"]
    meshes={}
    displays={k.replace("Front","Display"):r for k,r in assets.items() if r["sheets"]}
    if mode=="Fronts":
        tex={k:texture(t) for k,t in (("Scuff","Wear"),("Relief","Relief"),("WornEdges","Normal"))}
        for name,row in assets.items():
            mats={}
            for key in row["slots"]:
                source=paper() if key=="Print" else load(OLD+"M_Court_"+key)
                mats[key]=wall(key,source,tex,row["plot"]) if key in works.WALL else source
            meshes[name]=c.mesh(name,row,mats,nanite=True,bind=bind)
        glass=glazing()
        for name,row in displays.items():
            meshes[name]=c.mesh(name,row["sheets"],{"Sheet":glass},nanite=False,bind=bind)
    else:
        previous=read(WORK/"Fronts/report.json")
        if previous["inputs"]!=digest(BUILD/"verified.json"):
            raise ValueError("Rebuild the intact street first")
        for k,v in previous["files"].items():
            if digest(COPY/k)!=v:
                raise ValueError(k)
        meshes={key:load(c.ROOT+"/"+key) for key in (*assets,*displays)}
    if not LEVELS.load_level(MAP):
        raise RuntimeError(MAP)
    fixed,actors=scene()
    original={key:record(actor) for key,actor in actors.items()}
    if set(original)!={"SM_Works21","SM_Works23","SM_Works30","SM_Works37","SM_Flat30_8_Whole","SM_Flat30_17_Whole"}:
        raise ValueError(original)
    for name,row in assets.items():
        actor=actors["SM_Works"+str(row["plot"]["id"])]
        actor.static_mesh_component.set_static_mesh(meshes[name])
        x,y=row["centre"]
        actor.set_actor_location(u.Vector(x*100,-y*100,0),False,True)
        actor.set_actor_label(name)
    for key,row in displays.items():
        actor=c.place(meshes[key],*row["centre"])
        actor.set_actor_label(key)
    if mode=="Loss":
        for idx in works.SITES:
            name=f"SM_Flat30_{idx}_"
            actors[name+"Whole"].static_mesh_component.set_static_mesh(load(OLD+name+"Lost"))
    now,current=scene()
    target={k:record(v) for k,v in current.items()}
    if fixed!=now or target["SM_Works30"]!=original["SM_Works30"]:
        raise ValueError("Fixed street changed")
    for k,row in {**assets,**displays}.items():
        x,y=row["centre"]
        if target[k][1][:3]!=[round(x*100,4),round(-y*100,4),0]:
            raise ValueError(target[k])
        comp=current[k].static_mesh_component
        if any(comp.get_material(i)!=meshes[k].get_material(i) for i in range(comp.get_num_materials())):
            raise ValueError("Unexpected overrides "+k)
    c.rig.save_level(MAP)
    out=WORK/mode/"report.json"
    info=dict(mode=mode,inputs=digest(BUILD/"verified.json"),script=digest(HERE/"import_fronts.py"),
              fixed=fixed,original=original,target=target,map=digest(COPY/LEVEL),
              files={p.relative_to(COPY).as_posix():digest(p) for p in (COPY/DEST/"Parcels").glob("*.uasset")})
    out.write_text(json.dumps(info,indent=1))
    if not LEVELS.load_level(MAP):
        raise RuntimeError(MAP)
    after,actors=scene()
    if after!=fixed or {k:record(v) for k,v in actors.items()}!=target:
        raise ValueError("Reopened street changed")
    u.log("Checked private street "+mode)


run()
