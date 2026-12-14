"""Place three loads in the private Battle copy. Keep every existing actor and paint."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
import import_court as c
from haul_project import WORK,BUILD,PLAN,DEST,MAP,KINDS,ids,stamp,read,digest,independent,prior
from fleet_livery import roster

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
home=TRIAL.parent
mode=home.name
if mode not in ("Packed","Mixed") or TRIAL!=WORK/mode/"Trial":raise ValueError("Private luggage trial only")
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
LEVEL="/Game/Maps/Battle"
c.ROOT="/Game/"+DEST[8:]
c.OUT=BUILD
MP=u.MaterialProperty


def material():
    mat=c.TOOLS.create_asset("M_Haul",c.ROOT,u.Material,u.MaterialFactoryNew())
    if not mat:raise ValueError("Expected fresh material")
    g=c.G(mat)
    p=g.n(u.MaterialExpressionVertexInterpolator)
    g.link(g.n(u.MaterialExpressionPreSkinnedPosition),"",p,"")
    tex=[(g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=i),"") for i in range(2)]
    pins=dict(Weave=tex[0],Bake=tex[1],LocalCm=(p,""))
    inputs=[]
    for name in pins:
        item=u.CustomInput()
        item.set_editor_property("input_name",name)
        inputs.append(item)
    shader=(HERE/"fabric.ush").read_text().split("float3 p=RestCm;")[0]+(HERE/"haul.ush").read_text()
    node=g.n(u.MaterialExpressionCustom,code=shader,inputs=inputs,output_type=u.CustomMaterialOutputType.CMOT_FLOAT4)
    for k,src in pins.items():g.link(*src,node,k)
    rgb=g.n(u.MaterialExpressionComponentMask,r=True,g=True,b=True,a=False)
    g.link(node,"",rgb,"")
    for v,field in [((rgb,""),MP.MP_BASE_COLOR),(g.mask((node,""),"a"),MP.MP_ROUGHNESS),
                    (g.add(1.,g.mul(g.mask(tex[1],"g"),-1.)),MP.MP_AMBIENT_OCCLUSION),
                    (g.const(.24),MP.MP_SPECULAR)]:
        if not c.MEL.connect_material_property(*v,field):raise ValueError(str(field))
    c.MEL.recompile_material(mat)
    if not c.LIB.save_loaded_asset(mat,False):raise ValueError("Save cloth")
    return mat


def import_mesh(rows,mat):
    row=rows[0]
    obj=c.mesh(row["name"],dict(slots=["Travel"],triangles=row["triangles"],
            size=[(a-b)/100 for a,b in zip(row["high"],row["low"])]),{"Travel":mat})
    for i,r in enumerate(rows):
        if i and TOOLS.import_lod(obj,i,str(BUILD/r["fbx"]))!=i:raise ValueError("Level")
        opts=TOOLS.get_lod_build_settings(obj,i)
        opts.set_editor_property("generate_lightmap_u_vs",False)
        opts.set_editor_property("recompute_normals",False)
        TOOLS.set_lod_build_settings(obj,i,opts)
    obj.set_material(0,mat)
    if not c.LIB.save_loaded_asset(obj,False):raise ValueError("Save luggage")
    return obj


def inventory(obj,rows):
    if (obj.get_num_lods()!=3 or len(obj.static_materials)!=1 or obj.get_material(0).get_path_name()!=
        c.ROOT+"/M_Haul.M_Haul"):raise ValueError("Expected cloth")
    data=[]
    for i,row in enumerate(rows):
        tris=obj.get_num_triangles(i)
        if (tris!=row["triangles"] or TOOLS.get_num_uv_channels(obj,i)!=2
            or obj.get_num_sections(i)!=1 or TOOLS.get_lod_material_slot(obj,i,0)!=0):
            raise ValueError("Unexpected sections")
        data.append(tris)
    box=obj.get_bounding_box()
    for v,key in ((box.min,"low"),(box.max,"high")):
        if max(abs(a-b) for a,b in zip((v.x,v.y,v.z),rows[0][key]))>.025:raise ValueError("Bounds")
    return data


def actors():
    if not LEVELS.load_level(LEVEL):raise ValueError("Open private Battle")
    return {a.get_name():a for a in ACTORS.get_all_level_actors()}


def check(a,r,key):
    v=a.get_actor_location()
    if (a.get_actor_enable_collision() or a.static_mesh_component.get_editor_property("receives_decals")
        or max(abs(q-p) for q,p in zip((v.x,v.y,v.z,a.get_actor_rotation().yaw),r["pose"],strict=True))>.01
        or a.static_mesh_component.static_mesh.get_path_name()!=key):
        raise ValueError("Check location or model "+key)


def inspect(lookup,rows,targets,models):
    data={}
    for r in rows:
        k=r["id"]
        parent=lookup[r["actor"]]
        check(parent,r,r["model"])
        mat=parent.static_mesh_component.get_material(0)
        if mat.get_name()!="MI_Transport_"+k:raise ValueError("Wrong cab tint")
        look=roster()[k]
        for name,values in (("FleetPaint",look["shade"] if mode=="Mixed" else roster()["22"]["shade"]),
                            ("FleetSoil",look["film"])):
            value=c.MEL.get_material_instance_vector_parameter_value(mat,name)
            if max(abs(a-b) for a,b in zip((value.r,value.g,value.b),values))>.00002:raise ValueError("Paint")
        if r["extra"]:
            cargo=lookup[r["extra"]]
            check(cargo,r,targets.get(k,r["cargo"]))
            if cargo.get_attach_parent_actor()!=parent:raise ValueError("Attachment")
            if k in targets:
                comp=cargo.static_mesh_component
                if comp.get_material(0)!=comp.static_mesh.get_material(0):raise ValueError("Override")
                data[k]=dict(model=targets[k],pose=r["pose"],actor=r["actor"],extra=r["extra"],
                             counts=inventory(comp.static_mesh,models[KINDS[k]]))
    return data


def main():
    plan=read(PLAN)
    for src,sha in plan["files"].items():
        if digest(Path(src))!=sha:raise ValueError("Changed source")
    rows=read(prior.WORK.parent/"Fleet"/("Individual" if mode=="Mixed" else "Control")/"fit.json")["actors"]
    old=actors()
    inspect(old,rows,{},plan["models"])
    names=set(old)
    c.LIB.make_directory(c.ROOT)
    mat=material()
    targets={}
    for r in rows:
        k=r["id"]
        if k not in ids(mode):continue
        obj=import_mesh(plan["models"][KINDS[k]],mat)
        targets[k]=obj.get_path_name()
        old[r["extra"]].static_mesh_component.set_static_mesh(obj)
    c.rig.save_level(LEVEL)
    fresh=actors()
    if set(fresh)!=names:raise ValueError("Unexpected different actors")
    data=inspect(fresh,rows,targets,plan["models"])
    if set(data)!=set(ids(mode)):raise ValueError("Lost a load")
    keys={MAP}|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    record=dict(mode=mode,inputs=stamp(mode),files={k:digest(independent(TRIAL/k,TRIAL)) for k in keys},models=data)
    independent(home/"model.json",home).write_text(json.dumps(record,indent=1))
    u.log("Verified roof attachments "+mode)


main()
