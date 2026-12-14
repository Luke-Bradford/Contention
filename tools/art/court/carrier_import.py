"""Reimport only the starting cab mesh and paint into a disposable copy of Battle."""
from pathlib import Path
import sys,json,math
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
from carrier_project import ASSET,PAINT,SOURCE,WORK,PLAN,BUILD,EDIT,MAP,read,digest,independent,signatures
import import_court as c
TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if TRIAL!=WORK/"Current/Trial":raise ValueError("Private project only")
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
MEL,MP=c.MEL,c.MP

def inspect(model):
    c=u.StaticMeshComponent()
    c.set_static_mesh(model)
    anchors=[]
    for key in c.get_all_socket_names():
        m=c.get_socket_transform(key)
        p,r,s=m.translation,m.rotation,m.scale3d
        anchors.append([str(key),[p.x,p.y,p.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z]])
    return dict(slots=[str(s.material_slot_name) for s in model.static_materials],
                mats=[s.material_interface.get_path_name() for s in model.static_materials],
                anchors=sorted(anchors),
                lods=[dict(tris=model.get_num_triangles(i),uv=TOOLS.get_num_uv_channels(model,i),
                           sections=model.get_num_sections(i),
                           mapping=[TOOLS.get_lod_material_slot(model,i,k) for k in range(model.get_num_sections(i))])
                      for i in range(model.get_num_lods())])



def section(api,model,lod,part):
    xyz,tri,norm,uv,tangent=api.get_section_from_static_mesh(model,lod,part)
    if not len(xyz)==len(norm)==len(tangent) or not len(xyz):raise ValueError("No vertex buffers")
    bad=0
    low=2.
    angle=0.
    worst=[]
    small=0
    bounds=[[],[],[]]
    for p,n,t in zip(xyz,norm,tangent):
        vec=t.get_editor_property("tangent_x")
        length=min(math.sqrt(v.x*v.x+v.y*v.y+v.z*v.z) for v in (n,vec))
        dot=abs(n.x*vec.x+n.y*vec.y+n.z*vec.z)
        low=min(low,length)
        angle=max(angle,dot)
        if length<.8 or dot>.2:
            bad+=1
            small+=int(length<.8)
            for axis,value in zip(bounds,[p.x,p.y,p.z]):axis.append(value)
            if len(worst)<8:worst.append([round(v,3) for v in (p.x,p.y,p.z,length,dot)])
    return dict(vertices=len(xyz),triangles=len(tri)//3,shortest=low,maxDot=angle,bad=bad,short=small,
                bounds=[[min(a),max(a)] for a in bounds] if bad else [],sample=worst)



def paint():
    mat=u.load_asset("/Game/"+PAINT[8:-7])
    g=c.G(mat)
    def previous(field):return MEL.get_material_property_input_node(mat,field)
    motion=previous(MP.MP_WORLD_POSITION_OFFSET)
    rim=previous(MP.MP_BASE_COLOR)
    if not motion or rim.get_editor_property("description")!="Rim":raise ValueError("Wrong cab material")
    code=rim.get_editor_property("code").replace("\r","")
    marker=(HERE/"footboard_metal.ush").read_text()
    if code.count(marker)!=1:raise ValueError("Missing footboard")
    letter=(HERE/"footboard_door.ush").read_text()
    block=letter[letter.index("struct Letters {"):letter.index("Letters ink;")+len("Letters ink;")]
    shader=(HERE/"carrier.ush").read_text().replace("/*FLEET_DIGITS*/",block)
    rim.set_editor_property("code",code.replace(marker,shader+"\n"+marker))
    def chart(i):return g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=i),""
    k=g.mask(chart(4),"r")
    new=g.sat(g.add(k,-20.))
    tyre=g.mul(new,g.sat(g.add(22.,g.mul(k,-1.))))
    metal=g.mask(chart(1),"g")
    n=g.tex("Spare tread",c.ST.SAMPLERTYPE_NORMAL,u.load_asset("/Game/Bench/Field/Rim/T_Rim_Normal"),chart(0))
    for prop,target,mask in [(MP.MP_METALLIC,metal,new),(MP.MP_NORMAL,(n,""),tyre)]:
        pin=g.lerp((previous(prop),""),target,mask)
        if not MEL.connect_material_property(*pin,prop):raise ValueError("Check connectivity")
    if previous(MP.MP_WORLD_POSITION_OFFSET)!=motion:raise ValueError("Unexpected motion graph")
    MEL.recompile_material(mat)
    return mat


def main():
    original=read(SOURCE/"model.json")
    current={k:digest(independent(TRIAL/k,TRIAL)) for k in EDIT}
    if current!=original["files"]:raise ValueError("Use a fresh cab")
    plan=read(PLAN)
    for file,sha in plan["files"].items():
        if digest(Path(file))!=sha:raise ValueError(file)
    model=u.load_asset("/Game/"+ASSET[8:-7])
    expected=original["drawn"]
    if inspect(model)!=expected:raise ValueError("Cab already changed")
    mat=paint()
    settings=read(SOURCE/"basis.json")["trials"][-1]["settings"]
    for i,r in enumerate(plan["levels"]):
        if expected["lods"][i]["tris"]!=r["original"]:raise ValueError(i)
        if TOOLS.import_lod(model,i,str(BUILD/r["fbx"]))!=i:raise ValueError(i)
        opts=TOOLS.get_lod_build_settings(model,i)
        for key,value in {**settings[i],"generate_lightmap_u_vs":False,"use_full_precision_u_vs":True}.items():
            opts.set_editor_property(key,value)
        TOOLS.set_lod_build_settings(model,i,opts)
        expected["lods"][i]["tris"]=r["triangles"]
    for i,path in enumerate(expected["mats"]):model.set_material(i,u.load_asset(path))
    drawn=inspect(model)
    if drawn!=expected:raise ValueError("Unexpected sections "+str(drawn))
    api=next(getattr(u,k) for k in ("ProceduralMeshLibrary","KismetProceduralMeshLibrary")
             if hasattr(u,k) and hasattr(getattr(u,k),"get_section_from_static_mesh"))
    levels=[[section(api,model,i,j) for j in range(3)] for i in range(3)]
    old=read(SOURCE/"normals.json")["levels"]
    for i,parts in enumerate(levels):
        for j,part in enumerate(parts):
            previous=old[i][j]
            u.log("Rear trim LOD "+str((i,j,part["triangles"],part["bad"],part["short"],part["sample"][:2])))
            if (part["triangles"]!=previous["triangles"]+(0 if j else plan["levels"][i]["added"])
                or part["bad"]>previous["bad"] or part["short"] or part["maxDot"]>max(.02,previous["maxDot"]+.001)):
                raise ValueError("Inspect section "+str((i,j,part)))
    for item in (mat,model):
        if not c.LIB.save_loaded_asset(item,False):raise ValueError("Save failed")
    if digest(TRIAL/MAP)!=digest(SOURCE/"Trial"/MAP):raise ValueError("Level changed")
    entry=dict(mode="Current",files={k:digest(TRIAL/k) for k in EDIT},original=current,
               inputs=signatures(),drawn=drawn,levels=levels)
    independent(TRIAL.parent/"model.json",TRIAL.parent).write_text(json.dumps(entry,indent=1))
    u.log("Verified rear carrier")


main()
