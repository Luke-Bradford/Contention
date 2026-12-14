"""Replace only the body LODs in the private copy. Retain the game's placement and animation."""
import sys,json
from pathlib import Path
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
import import_court as c
from motor_project import BUILD,WORK,COPY,SOURCE,DEST,ASSET,HERE,read,digest,independent

c.ROOT="/Game/"+DEST.removeprefix("Content/")
BODY="/Game/"+ASSET.removeprefix("Content/").removesuffix(".uasset")
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
MP=u.MaterialProperty


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def make(slot):
    name="M_Transport"+slot
    if c.LIB.does_asset_exist(c.ROOT+"/"+name):
        mat=load(c.ROOT+"/"+name)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,c.ROOT,u.Material,u.MaterialFactoryNew())
    g=c.G(mat)
    def put(x,prop):
        if not c.MEL.connect_material_property(*x,prop):
            raise ValueError(str(prop))
    def rgb(name,colour):
        return g.vec(name,(*colour,1))
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    grain=g.tex("Dust",c.ST.SAMPLERTYPE_COLOR,load("/Game/Bench/Court/Proof/T_Concrete034_Color"),g.mul(uv,1.72)),"R"
    if slot=="Glazing":
        c.rig.setp(mat,blend_mode=u.BlendMode.BLEND_TRANSLUCENT,two_sided=True,
                   translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        edge=g.n(u.MaterialExpressionFresnel,exponent=3.4,base_reflect_fraction=.041),""
        height=g.mask((g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=4),""),"g")
        reflection=g.mask((g.n(u.MaterialExpressionReflectionVectorWS),""),"b")
        sky=g.sat(g.add(g.mul(reflection,.72),g.mul(height,.284)))
        put(g.sat(g.add(g.add(.291,g.mul(grain,.284)),g.mul(edge,.57))),MP.MP_OPACITY)
        colour=g.lerp(rgb("Green",(.026,.055,.055)),rgb("Sky",(.218,.273,.338)),
                      g.sat(g.add(g.mul(sky,.57),edge)))
        put(g.const(.62),MP.MP_SPECULAR)
        rough=g.add(.088,g.mul(grain,.206))
        metal=g.const(.08)
    else:
        c.rig.setp(mat,two_sided=True)
        v=g.n(u.MaterialExpressionVertexColor),""
        colour=g.mul(g.mul(v,v),g.add(.761,g.mul(grain,1.37)))
        rough=g.mask((g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""),"r")
        rough=g.sat(g.add(rough,g.mul(grain,.149)))
        metal=g.const(.157)
    put(colour,MP.MP_BASE_COLOR)
    put(rough,MP.MP_ROUGHNESS)
    put(metal,MP.MP_METALLIC)
    c.finish(mat)
    return mat


def patina(source):
    # Duplicate the project material to retain wheel motion, tangents and the atlas.
    name="M_RoadFilm_"+digest(HERE/"motor_import.py")[:10]
    path=c.ROOT+"/"+name
    if c.LIB.does_asset_exist(path):
        return load(path)
    mat=c.TOOLS.duplicate_asset(name,c.ROOT,source)
    g=c.G(mat)
    query=c.MEL.get_material_property_input_node
    original=query(mat,MP.MP_BASE_COLOR)
    motion=query(mat,MP.MP_WORLD_POSITION_OFFSET)
    if not motion or not original:
        raise ValueError("Missing original material layers")
    uv=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=3),""
    mask=g.mask((g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=4),""),"r")
    def sample(label,source,scale):
        return g.tex(label,c.ST.SAMPLERTYPE_COLOR,load("/Game/Bench/Court/Proof/T_"+source+"_Color"),
                     g.mul(uv,scale)),"R"
    grit=sample("Road grain","Concrete034",2.28)
    spots=sample("Rain marks","Metal064",.874)
    # The original faction colour remains visible under a broken, low dirt band.
    grain=g.sat(g.add(g.mul(grit,2.41),g.mul(spots,.78)))
    tone=g.mul((original,""),g.add(.634,g.mul(grain,.85)))
    deposit=g.sat(g.mul(g.add(g.add(g.mul(mask,.69),g.mul(spots,1.15)),-.59),3.6))
    dry=g.mul(g.vec("Dry road",(.177,.138,.087,1)),g.add(.613,g.mul(grain,.85)))
    colour=g.lerp(tone,dry,g.mul(deposit,.56))
    if not c.MEL.connect_material_property(*colour,MP.MP_BASE_COLOR) or query(mat,MP.MP_WORLD_POSITION_OFFSET)!=motion:
        raise ValueError("Paint graph")
    c.finish(mat)
    return mat


def numbers(transform):
    v=transform.translation
    r=transform.rotation
    s=transform.scale3d
    return [v.x,v.y,v.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z]


def inspect(model):
    component=u.StaticMeshComponent()
    component.set_static_mesh(model)
    return dict(slots=[str(s.material_slot_name) for s in model.static_materials],
                mats=[s.material_interface.get_path_name() if s.material_interface else "" for s in model.static_materials],
                anchors=sorted([str(k),numbers(component.get_socket_transform(k))] for k in component.get_all_socket_names()),
                lods=[dict(tris=model.get_static_mesh_description(i).get_triangle_count(),
                         uv=TOOLS.get_num_uv_channels(model,i),sections=model.get_num_sections(i),
                         mapping=[TOOLS.get_lod_material_slot(model,i,k) for k in range(model.get_num_sections(i))])
                      for i in range(model.get_num_lods())])


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Wrong project")
    file=independent(COPY/ASSET,COPY)
    if digest(file)!=digest(SOURCE/ASSET):
        raise ValueError("Begin with original package")
    plan=read(BUILD/"body.json")
    for path,sha in plan["files"].items():
        if digest(Path(path))!=sha:
            raise ValueError(path)
    model=load(BODY)
    original=inspect(model)
    u.log("Body before "+str(original))
    mats={"ltv_vehicle":patina(model.get_material(0))}
    for slot in ("Interior","Glazing"):
        mats[slot]=make(slot)
    for i in range(3):
        if TOOLS.import_lod(model,i,str(BUILD/f"body{i}.fbx"))!=i:
            raise ValueError(f"Reimport level {i}")
        settings=TOOLS.get_lod_build_settings(model,i)
        settings.set_editor_property("generate_lightmap_u_vs",False)
        settings.set_editor_property("use_full_precision_u_vs",True)
        TOOLS.set_lod_build_settings(model,i,settings)
    u.log("Body imported "+str(inspect(model)))
    for i,s in enumerate(model.static_materials):
        model.set_material(i,mats[str(s.material_slot_name)])
    after=inspect(model)
    if (after["slots"]!=list(mats) or after["anchors"]!=original["anchors"] or
        after["mats"]!=[mat.get_path_name() for mat in mats.values()] or
        after["lods"]!=[dict(tris=d["tris"],uv=5,sections=3,mapping=[0,1,2]) for d in plan["lods"]]):
        raise ValueError("Check body "+str(after))
    if not c.LIB.save_loaded_asset(model,False):
        raise ValueError("Save failed")
    files={p.relative_to(COPY).as_posix():digest(p) for p in (COPY/DEST).glob("*.uasset")}
    report=dict(original=original,after=after,files=files,body=digest(file),build=digest(BUILD/"body.json"),
                importer=digest(HERE/"motor_import.py"))
    (WORK/"body.json").write_text(json.dumps(report,indent=1))
    u.log("Checked light transport body")


main()
