"""Two shared surface graphs in the isolated Reveal game. Use the existing mesh packages."""
from pathlib import Path
import sys,json
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from reveal_project import WORK,TRIAL,BASE,DEST,HOUSES,HIP,digest,read,independent,check_binding
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c
from rose_house import LAYERS

c.ROOT="/Game/"+DEST.removeprefix("Content/")
ST=c.ST
SRC="/Game/Bench/Court/Proof/T_"
MASK=ST.SAMPLERTYPE_MASKS
COLOR=ST.SAMPLERTYPE_COLOR
NORMAL=ST.SAMPLERTYPE_NORMAL
room_source=HERE/"reveal_room.ush"


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError("Missing "+path)
    return obj


def bind(pin,prop):
    if not c.MEL.connect_material_property(*pin,prop):
        raise ValueError("Cannot connect "+str(prop))


def sample(g,key,channel,uv):
    sampler={"NormalDX":NORMAL,"Color":COLOR,"Roughness":MASK,"AmbientOcclusion":MASK}[channel]
    tex=g.tex(key+channel,sampler,load(SRC+key+"_"+channel),uv)
    return tex,"RGB" if sampler!=MASK else "R"


def custom(g,**inputs):
    fields=[]
    for key in inputs:
        f=u.CustomInput()
        f.set_editor_property("input_name",key)
        fields.append(f)
    expr=g.n(u.MaterialExpressionCustom,inputs=fields,description="Window recess",
             output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,code=room_source.read_text(encoding="utf8"))
    for name,pin in inputs.items():
        g.link(pin[0],pin[1],expr,name)
    return expr,""


def pane(name,maps,g,colour,rough):
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    ids=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=2),""
    residue=sample(g,"PaintedPlaster017","Roughness",uv)
    seed=g.mask(ids,"g")
    body=custom(g,Pane=uv,Facade=(g.n(u.MaterialExpressionPixelNormalWS),""),
                Eye=(g.n(u.MaterialExpressionCameraVectorWS),""),RangeCm=(g.n(u.MaterialExpressionPixelDepth),""),
                Key=seed,Film=residue)
    # The glazing is dielectric. Use the roughness baked per opening and keep
    # the stronger weather film below the sill side of the sash.
    wear=g.sat(g.mul(g.add(g.mask(uv,"g"),-.781),5.6))
    original=g.n(u.MaterialExpressionVertexColor),"A"
    rough=g.add(g.mul(original,.74),g.mul(residue,g.add(.072,g.mul(.25,wear))))
    return body,rough


def lime(name,maps,g,colour,rough):
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    wall=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    tint=g.n(u.MaterialExpressionVertexColor),""
    water=g.tex("Water",MASK,load("/Game/Bench/Field/Rose/T_Rain"),wall)
    coat=g.tex("Coat",MASK,load("/Game/Bench/Field/Rose/T_Coat"),wall)
    # Keep the previously surveyed fields. Split the two boundaries using
    # fine aggregate anchored to the existing metric UVs, never to the screen.
    scan="Plaster007"
    base=sample(g,scan,"Color",uv)
    n=sample(g,scan,"NormalDX",uv)
    r=sample(g,scan,"Roughness",uv)
    paint=g.mul(wall,17.23)
    fade=g.sat(g.add(.27,g.mul((coat,"R"),1.91)))
    base=g.lerp(base,sample(g,"Plaster002","Color",paint),fade)
    n=g.lerp(n,sample(g,"Plaster002","NormalDX",paint),fade)
    body=g.lerp(tint,g.mul(base,tint),.86)
    body=g.lerp(body,sample(g,"Plaster002","Color",uv),g.mul((coat,"R"),.38))
    # Using integer repeats avoids new seams where UV0 was rebased by whole tiles.
    stone=g.mul(uv,3.)
    aggregate=sample(g,"Concrete042A","NormalDX",stone)
    grain=g.add(g.mul(g.mask(aggregate,"r"),1.47),g.mul(g.mask(n,"g"),1.121))
    # Small chips break the broad edge of the failed coat. A second scale
    # follows the granular substrate without moving the underlying wear map.
    grain=g.add(grain,g.mul(g.mask(sample(g,"Concrete034","NormalDX",uv),"g"),.947))
    # Bound the displacement so an intact section cannot acquire holes.
    grain=g.add(g.mul(g.sat(g.add(g.mul(grain,2.31),.5)),.76),-.38)
    exposed=g.sat(g.mul(g.add(g.add((coat,"G"),grain),-.39),4.54))
    core=g.sat(g.mul(g.add(g.add((coat,"B"),g.mul(grain,.76)),-.301),4.12))
    core=g.mul(core,exposed)
    rubble=sample(g,"Concrete042A","Color",uv)
    body=g.mul(body,g.add(.852,g.mul(grain,.137)))
    body=g.lerp(body,g.mul(rubble,.79),exposed)
    # Use the wall axes rather than normalised chart coordinates for the brick coursing.
    courses=g.mul(uv,2.)
    brick=g.mul(sample(g,"Bricks105","Color",courses),g.vec("Core",(.338,.256,.235,1)))
    brick=g.lerp(brick,g.mul(rubble,.74),.263)
    body=g.lerp(body,brick,core)
    flat=g.vec("Flat",(0,0,1,1))
    normal=g.lerp(flat,n,.54)
    normal=g.lerp(normal,aggregate,exposed)
    normal=g.lerp(normal,sample(g,"Bricks105","NormalDX",courses),core)
    # Shadow an undercut along the remaining edge instead of outlining the entire patch.
    rim=g.mul(exposed,g.add(1,g.mul(exposed,-1)))
    body=g.mul(body,g.add(1,g.mul(rim,-.94)))
    bind(g._unary(u.MaterialExpressionNormalize,normal),c.MP.MP_NORMAL)
    body=g.lerp(body,g.vec("Silt",(.04,.032,.019,1)),g.mul((water,"R"),.694))
    body=g.lerp(body,g.vec("Algae",(.041,.048,.024,1)),g.mul((water,"G"),.731))
    rough=g.add(.564,g.mul(.408,g.mul(r,rough)))
    return body,g.lerp(rough,g.const(.927),exposed)


def instance(parent):
    key="MI_Corner_Lime"
    path=c.ROOT+"/"+key
    mi=load(path) if c.LIB.does_asset_exist(path) else c.TOOLS.create_asset(
        key,c.ROOT,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    c.MEL.set_material_instance_parent(mi,parent)
    for k,source in (("Water","Rain"),("Coat","Coat")):
        tex=load("/Game/Bench/Field/Linden/T_Linden_"+source)
        c.MEL.set_material_instance_texture_parameter_value(mi,k,tex)
        c.MEL.update_material_instance(mi)
        if c.MEL.get_material_instance_texture_parameter_value(mi,k)!=tex:
            raise ValueError("Verify local masks at the barn")
    save(mi)
    return mi


def save(obj):
    if not c.LIB.save_loaded_asset(obj,False):
        raise ValueError("Cannot save "+obj.get_path_name())


def main():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL
        or Path(api.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Use the private Reveal project and pinned importer")
    for path in (*HOUSES,DEST):
        independent(TRIAL/path,TRIAL)
    bindings={}
    points={}
    surfaces={}
    for key,callback in (("Glass",pane),("Lime",lime)):
        _,span,rough,metal=LAYERS[key]
        name="Recess_"+key
        c.block.SURFACES[name]=(None,span,(1,1,1),rough,metal)
        surfaces[key]=c.material(name,{},callback)
    corner=instance(surfaces["Lime"])
    for path,root in HOUSES.items():
        original=read(root/"packages.json")["bindings"]
        mesh=load(original["asset"])
        # Read LOD0 before editing the material array. Reject stale bounds both
        # on the first load and after reopening a previously saved comparison.
        desc=mesh.get_static_mesh_description(0)
        if not desc or desc.get_vertex_instance_count()==0:
            raise ValueError("No source mesh for "+path)
        before=api.describe(mesh)
        if before!=original:
            check_binding(original,before)
        u.log("Verified source mesh "+path)
        slots=list(mesh.static_materials)
        for obj in slots:
            key=str(obj.material_slot_name)
            if key in surfaces:
                mat=corner if key=="Lime" and path==HIP else surfaces[key]
                obj.set_editor_property("material_interface",mat)
        mesh.set_editor_property("static_materials",slots)
        save(mesh)
        check_binding(original,api.describe(mesh))
        bindings[path]=api.describe(mesh)
        sockets=[mesh.find_socket(k).get_editor_property("relative_location") for k in api.FOOTPRINT_SOCKETS]
        points[path]=[[p.x,p.y,p.z] for p in sockets]
    files={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL))
           for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    files.update({p:digest(TRIAL/p) for p in HOUSES})
    scripts=(room_source,HERE/"reveal_import.py",HERE/"reveal_project.py",HERE/"import_court.py",
             HERE.parents[1]/"unreal/town_edge_surfaces.py",*(root/"packages.json" for root in HOUSES.values()))
    sources={**pins,**{str(p):digest(p) for p in scripts}}
    (WORK/"packages.json").write_text(json.dumps(dict(files=files,sources=sources,
        bindings=bindings,walls_cm=points),indent=1))
    u.log("Verified both Reveal houses")


main()
