"""Create the four dressed fence slots and their one shared finish in the Timber copy."""
from pathlib import Path
import sys,json
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
import import_court as c
from picket_project import WORK,TRIAL,BUILD,DEST,HERE,FILES,NAMES,read,digest,independent
from picket_form import STYLES
from shed_kit import HASH

c.ROOT="/Game/"+DEST.removeprefix("Content/")
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
MP=u.MaterialProperty


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def finish():
    path=c.ROOT+"/M_Oak"
    if c.LIB.does_asset_exist(path):
        mat=load(path)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset("M_Oak",c.ROOT,u.Material,u.MaterialFactoryNew())
    c.rig.setp(mat,used_with_instanced_static_meshes=True,used_with_nanite=True)
    g=c.G(mat)
    def put(pin,prop):
        if not c.MEL.connect_material_property(*pin,prop):
            raise RuntimeError(str(prop))
    def pivot(m):
        space=u.MaterialPositionTransformSource
        node=g.n(u.MaterialExpressionTransformPosition,transform_source_type=space.TRANSFORMPOSSOURCE_INSTANCE,
                 transform_type=space.TRANSFORMPOSSOURCE_WORLD)
        g.link(g.n(u.MaterialExpressionConstant3Vector,constant=u.LinearColor(m,0,0,1)),"",node,"")
        return node,""
    def fract(v):
        return g._unary(u.MaterialExpressionFrac,v)
    def vary(a,b):
        return g.add(a,g.mul(b,-1))
    def rgb(label,colour):
        return g.vec(label,(*colour,1))
    def uv(i):
        return g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=i),""
    def pair(i):
        chart=uv(i)
        # The FBX importer changes V to 1-V. Undo it for data, keep UV0 native.
        return g.mask(chart,"r"),vary(1,g.mask(chart,"g"))

    # The two metre panel can be longer at a gateway. Correct part of the extra
    # width on boards and all of it on posts. The long rails keep full span.
    pos=pivot(0)
    axis=vary(pivot(100),pos)
    direction=g._unary(u.MaterialExpressionNormalize,axis)
    width,lift=pair(2)
    along=g.mul(vary(g.mul(direction,100),axis),width)
    a,b,k,m=HASH
    angle=g.add(g.mul(g.mask(pos,"r"),a*m/100),g.mul(g.mask(pos,"g"),b*m/100))
    address=fract(g.mul(fract(angle),k))
    uid,code=pair(1)
    style=g._unary(u.MaterialExpressionFloor,code)
    coat=g.mul(fract(code),2)
    # A fixed patch of ground always has the same grain and repair pattern.
    key=fract(g.mul(fract(g.add(uid,address)),17.271))
    raised=g.mul(g.add(g.mul(key,6),-3),lift)
    dz=g.mul((g.n(u.MaterialExpressionConstant3Vector,constant=u.LinearColor(0,0,1,1)),""),raised)
    put(g.add(dz,along),MP.MP_WORLD_POSITION_OFFSET)
    z,contact=pair(3)
    ao=g.sat(contact)
    edge=g.sat(g.mul(g.add(contact,-1),1.65))
    metal=g.sat(g.mul(vary(.52,coat),8))
    coords=g.add(uv(0),g.append2(g.mul(address,.933),g.mul(address,1.613)))
    def sample(label,texture,sampler,uv,channel):
        t=load("/Game/Bench/Court/Proof/T_"+texture)
        return g.tex(label,sampler,t,uv),channel
    timber=sample("Timber","Wood099_Color",c.ST.SAMPLERTYPE_COLOR,coords,"RGB")
    normal=sample("Grain","Wood099_NormalDX",c.ST.SAMPLERTYPE_NORMAL,coords,"RGB")
    rough=sample("Porosity","Wood099_Roughness",c.ST.SAMPLERTYPE_MASKS,coords,"R")
    mottling=sample("Flake","Metal064_Color",c.ST.SAMPLERTYPE_COLOR,g.mul(coords,2.47),"R")
    patches=sample("Dust","Concrete034_Color",c.ST.SAMPLERTYPE_COLOR,g.mul(coords,.617),"R")
    pigment=rgb(STYLES[0].name,STYLES[0].paint)
    wear=g.const(STYLES[0].chipped)
    for i,s in enumerate(STYLES[1:]):
        weight=g.sat(g.add(style,-i))
        pigment=g.lerp(pigment,rgb(s.name,s.paint),weight)
        wear=g.lerp(wear,g.const(s.chipped),weight)
    lightness=g.mask(timber,"g")
    raw=g.lerp(g.mul(timber,.436),g.mul(rgb("Silver",(.74,.79,.753)),lightness),.586)
    paint=g.mul(pigment,g.add(.496,g.mul(3.23,lightness)))
    # Worn tips, rain near the feet and occasional exposed replacement boards.
    blend=g.add(g.mul(mottling,1.57),g.mul(patches,.613))
    fade=g.add(g.add(blend,g.mul(wear,.59)),g.mul(edge,.404))
    chip=g.sat(g.mul(g.add(fade,-.852),6.72))
    repair=g.sat(g.mul(g.add(key,-.931),27))
    bare=g.sat(g.add(chip,g.add(repair,vary(1,coat))))
    wood=g.lerp(paint,raw,bare)
    wood=g.mul(wood,g.add(g.add(.627,g.mul(key,.412)),g.mul(address,.25)))
    earth=g.sat(g.add(g.mul(z,-4.4),g.add(.48,g.mul(blend,.68))))
    wood=g.lerp(wood,rgb("Damp",(.038,.041,.023)),g.mul(earth,.53))
    hardware=g.lerp(rgb("Oxide",(.058,.036,.021)),rgb("Zinc",(.187,.175,.148)),g.sat(g.mul(mottling,2.8)))
    put(g.mul(g.lerp(wood,hardware,metal),g.add(.47,g.mul(ao,.53))),MP.MP_BASE_COLOR)
    put(g.lerp(rough,g.const(.63),metal),MP.MP_ROUGHNESS)
    put(metal,MP.MP_METALLIC)
    put(ao,MP.MP_AMBIENT_OCCLUSION)
    put(g.lerp(normal,rgb("Flat",(0,0,1)),metal),MP.MP_NORMAL)
    c.finish(mat)
    return mat


def chart_check(mesh,style):
    values=set()
    for i in range(mesh.get_vertex_instance_count()):
        v=u.VertexInstanceID()
        v.set_editor_property("id_value",i)
        if not mesh.is_vertex_instance_valid(v):
            raise ValueError("Missing wedge "+str(i))
        code,lift,contact=[1-mesh.get_vertex_instance_uv(v,k).y for k in (1,2,3)]
        metal=float(code-style<.26)
        if not 0<contact<=1.921:
            raise ValueError("Contact mask out of range")
        if lift<-.001 or lift>1.001 or (lift>.001 and (metal>.01 or abs(code-style-.5)>.001)):
            raise ValueError("Warp on fixed rail or cap "+str([style,code,lift,metal]))
        values.add((round(code-style,3),round(metal,3)))
    u.log("Decoded paint and metal flags "+str(sorted(values)))
    if values!={(0.,1.),(.16,1.),(.38,0.),(.325,0.),(.5,0.)} and values!={(.16,1.),(.38,0.),(.325,0.),(.5,0.)}:
        raise ValueError("Expected paint and metal flags")
    return sorted(values)


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Expected independent Timber copy")
    plan=read(BUILD/"models.json")
    for f,h in plan["files"].items():
        if digest(Path(f))!=h:
            raise ValueError("Rebuild "+f)
    for k in FILES:
        independent(TRIAL/k,TRIAL)
    independent(TRIAL/DEST,TRIAL)
    mat=finish()
    report=[]
    original=None
    for name,pair,file in zip(NAMES,plan["rows"],FILES):
        path="/Game/"+file.removeprefix("Content/").removesuffix(".uasset")
        model=load(path) if c.LIB.does_asset_exist(path) else c.LIB.duplicate_asset(original,path)
        if not original:
            original=path
        u.log("Picket source "+str([str(s.material_slot_name) for s in model.static_materials]))
        for level,row in enumerate(pair):
            f=BUILD/row["file"]
            if digest(f)!=row["sha"] or TOOLS.import_lod(model,level,str(f))!=level:
                raise ValueError("Import "+str(f))
            settings=TOOLS.get_lod_build_settings(model,level)
            c.rig.setp(settings,generate_lightmap_u_vs=False,use_full_precision_u_vs=True)
            TOOLS.set_lod_build_settings(model,level,settings)
        model.set_material(0,mat)
        bounds=model.get_bounding_box()
        levels=[dict(tris=model.get_static_mesh_description(i).get_triangle_count(),
                     uv=TOOLS.get_num_uv_channels(model,i),sections=model.get_num_sections(i),
                     slot=TOOLS.get_lod_material_slot(model,i,0)) for i in range(model.get_num_lods())]
        row=dict(name=model.get_name(),nanite=model.get_editor_property("nanite_settings").get_editor_property("enabled"),
                 bounds=[[v.x,v.y,v.z] for v in (bounds.min,bounds.max)],
                 mats=[s.material_interface.get_path_name() if s.material_interface else "" for s in model.static_materials],
                 lods=levels)
        u.log("Picket imported "+str(row))
        if (row["mats"]!=[mat.get_path_name()] or row["name"]!=name or
            levels!=[dict(tris=d["tris"],uv=4,sections=1,slot=0) for d in pair] or
            max(abs(bounds.min.x+100),abs(bounds.max.x-100),abs(bounds.max.z-121.2))>.12):
            raise ValueError("Fitted panel "+str(row))
        row["channels"]=[chart_check(model.get_static_mesh_description(i),NAMES.index(name)) for i in range(2)]
        if not c.LIB.save_loaded_asset(model,False):
            raise ValueError("Save "+path)
        report.append(row)
    hashes={k:digest(TRIAL/k) for k in (*FILES,DEST+"/M_Oak.uasset")}
    record=dict(files=hashes,panels=report,build=digest(BUILD/"models.json"),
                importer=digest(HERE/"picket_import.py"),hash=list(HASH))
    (WORK/"Timber/packages.json").write_text(json.dumps(record,indent=1))
    u.log("Checked four fence meshes")


main()
