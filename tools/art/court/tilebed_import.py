"""Run off screen in the independent roof project. Keep the intact barn's game path and slots."""
import sys,json,shutil
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import import_court as c
from tilebed_project import (REFERENCE,BASE,WORK,TRIAL,BUILD,BARN,DEST,DEPOT,STATES,independent,read,digest,signatures)

c.ROOT="/Game/"+DEST[8:]
MODEL="/Game/"+BARN[8:-7]


def load(path):
    result=u.load_asset(path)
    if not result:
        raise ValueError(path)
    return result


def save(obj):
    if not c.LIB.save_loaded_asset(obj,False):
        raise ValueError(obj.get_path_name())


def material(key):
    def texture(file,normal):
        path=BUILD/(file+".png")
        label="T_"+file+"_"+digest(path)[:10]
        if c.LIB.does_asset_exist(c.ROOT+"/"+label):
            return load(c.ROOT+"/"+label)
        tex=c.ingest(path,label)
        comp=u.TextureCompressionSettings
        c.rig.setp(tex,srgb=not normal,compression_settings=comp.TC_NORMALMAP if normal else comp.TC_DEFAULT)
        save(tex)
        return tex
    cover=load("/Game/Bench/Field/Pantile/T_ClayWear_"+digest(REFERENCE/"Build/ClayWear.png")[:10])
    chips=texture("Fired",False)
    roll=texture("Roll",True)
    name="M_Tilebed_"+key
    if c.LIB.does_asset_exist(c.ROOT+"/"+name):
        return load(c.ROOT+"/"+name)
    mat=c.TOOLS.create_asset(name,c.ROOT,u.Material,u.MaterialFactoryNew())
    c.rig.setp(mat,used_with_nanite=True,used_with_instanced_static_meshes=True)
    g=c.G(mat)
    def vec(k,v):
        return g.vec(k,(*v,1))
    def put(x,field):
        if not c.MEL.connect_material_property(*x,field):
            raise ValueError(str(field))
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    detail=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    chart=g.tex("Seepage",c.ST.SAMPLERTYPE_MASKS,cover,uv)
    grit=load("/Game/Bench/Court/Proof/T_Concrete034_Color")
    rough=load("/Game/Bench/Court/Proof/T_Concrete034_NormalDX")
    grain=g.tex("Grain",c.ST.SAMPLERTYPE_COLOR,grit,g.mul(detail,1.23))
    relief=g.tex("Pore",c.ST.SAMPLERTYPE_NORMAL,rough,g.mul(detail,1.23))
    body=g.n(u.MaterialExpressionVertexColor),""
    # White vertex colour is reserved for the contiguous courses. Individual
    # clay tiles, felt and laths retain their original, darker vertex pigments.
    baked=g.sat(g.mul(g.add(g.mask(body,"b"),-.4),2.))
    baked_clay=g.tex("TileRuns",c.ST.SAMPLERTYPE_COLOR,chips,uv)
    body=g.lerp(body,(baked_clay,"RGB"),baked)
    w=26.68/110
    gauge=(6.34**2+(9.912-4.82732)**2)**.5/28
    u1=g.add(g.mul(g.mask(detail,"r"),1.16/w),55.)
    v1=g.mul(g.mask(detail,"g"),.994/gauge)
    folded=g.tex("Roll",c.ST.SAMPLERTYPE_NORMAL,roll,g.append2(u1,v1))
    soot,moss,salt=(chart,"R"),(chart,"G"),(chart,"B")
    clay=g.mul(body,g.add(.592,g.mul((grain,"G"),1.25)))
    muted=g.mul(clay,g.add(.96,g.mul(soot,-.681)))
    # Keep the variations in fired clay visible through thin growth.
    growth=g.mul(vec("Growth",(.043,.053,.024)),g.add(.69,g.mul((grain,"G"),2.37)))
    colour=g.lerp(muted,growth,g.mul(moss,.87))
    colour=g.lerp(colour,vec("Lichen",(.315,.301,.164)),g.mul(salt,.71))
    spec=g.sat(g.add(.71,g.add(g.mul(moss,.239),g.mul(soot,-.169))))
    put(colour,c.MP.MP_BASE_COLOR)
    put(spec,c.MP.MP_ROUGHNESS)
    surface=g.lerp(vec("Level",(0,0,1)),(folded,"RGB"),baked)
    put(g.lerp(surface,(relief,"RGB"),.491),c.MP.MP_NORMAL)
    c.finish(mat)
    return mat


def slots(mesh):
    return {str(s.material_slot_name):s.material_interface.get_path_name() for s in mesh.static_materials}


def metrics(mesh,sub):
    box=mesh.get_bounding_box()
    limits=[[round(v.x,3),round(v.y,3),round(v.z,3)] for v in (box.min,box.max)]
    hull=mesh.get_editor_property("body_setup").get_editor_property("agg_geom")
    return dict(bounds=limits,slots=slots(mesh),nanite=mesh.get_editor_property("nanite_settings").enabled,
        hulls=sum(len(hull.get_editor_property(k+"_elems")) for k in ("convex","box","sphere","sphyl")),
        levels=[dict(triangles=mesh.get_static_mesh_description(i).get_triangle_count(),
                     sections=mesh.get_num_sections(i),uv=sub.get_num_uv_channels(mesh,i))
                for i in range(mesh.get_num_lods())])


def run():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private project only")
    slot=independent(TRIAL/BARN,TRIAL)
    independent(TRIAL/DEST,TRIAL)
    DEPOT.mkdir(exist_ok=True)
    old=signatures().get("states",{})
    known={r["sha"] for r in old.values()}|{digest(BASE/BARN)}
    # An interrupted partial bake may have saved just one of the private states.
    known.update(digest(independent(p,DEPOT)) for p in DEPOT.glob("*.uasset"))
    if digest(slot) not in known:
        raise ValueError("Unexpected edit to trial barn")
    if digest(slot)!=digest(BASE/BARN):
        shutil.copyfile(independent(BASE/BARN,BASE),slot)
    records=read(BUILD/"report.json")
    pins=records["sources"]
    for p,h in pins.items():
        if digest(Path(p))!=h:
            raise ValueError("Re-export "+p)
    for file in (Path(__file__).resolve(),HERE/"import_court.py",BUILD/"report.json",HERE.parents[1]/"unreal/town_edge_surfaces.py"):
        pins[str(file)]=digest(file)
    mesh=load(MODEL)
    tools=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    before=metrics(mesh,tools)
    u.log("Barn source "+str(before))
    order=list(before["slots"])
    if len(order)!=8 or len(before["levels"])!=3 or before["hulls"] or not before["nanite"]:
        raise ValueError("Check original barn")
    key=digest(Path(__file__))[:7]+digest(BUILD/"Fired.png")[:6]+digest(BUILD/"Roll.png")[:6]
    mat=material(key)
    expected=dict(before["slots"],ClayTile=mat.get_path_name())
    states={}
    for state in STATES:
        levels=records["states"][state]["levels"]
        for lod,reference in enumerate(levels):
            file=BUILD/(state+str(lod)+".glb")
            if tools.import_lod(mesh,lod,str(file))!=lod:
                raise ValueError("Reimport "+str(file))
            desc=mesh.get_static_mesh_description(lod)
            count=desc.get_triangle_count()
            u.log(f"Clay {state} LOD {lod} {count} source {reference['triangles']}")
            if count!=reference["triangles"]:
                raise ValueError("Imported geometry differs")
        actual=[str(s.material_slot_name) for s in mesh.static_materials]
        if actual!=order:
            raise ValueError("Check inherited slots "+str(actual))
        mesh.set_material(order.index("ClayTile"),mat)
        mesh.modify(True)
        result=metrics(mesh,tools)
        if (result["slots"]!=expected or result["hulls"] or not result["nanite"]
            or len(result["levels"])!=3 or any(l["uv"]<2 for l in result["levels"])
            or max(abs(x-y) for a,b in zip(result["bounds"],before["bounds"]) for x,y in zip(a,b))>4):
            raise ValueError("Check result "+str(result))
        save(mesh)
        path=independent(DEPOT/(state+".uasset"),DEPOT)
        shutil.copyfile(slot,path)
        if digest(path)!=digest(slot):
            raise ValueError("Concurrent package edit")
        states[state]=dict(sha=digest(path),**result)
    packages={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL))
              for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    data=dict(reference=digest(REFERENCE/"packages.json"),sources=pins,original=before,
              files=packages,states=states,material=mat.get_path_name())
    (WORK/"packages.json").write_text(json.dumps(data,indent=1))
    u.log("Verified lighter courses")


if __name__=="__main__":
    run()
