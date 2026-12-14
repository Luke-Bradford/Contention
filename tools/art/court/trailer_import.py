"""Import the trailer meshes into a private copy with the stock prop lookup."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from trailer_project import (WORK,TRIAL,BASE,BUILD,FOLDER,DEST,NAMES,FILES,PLOTS,MAP,DRESSING,
                             placement,read,digest,independent)
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c

c.ROOT="/Game/"+DEST.removeprefix("Content/")
SLOT_DIR="/Game/"+FOLDER.removeprefix("Content/")
MP=u.MaterialProperty


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def save(obj):
    if not c.LIB.save_loaded_asset(obj,False):
        raise ValueError(obj.get_name())


def material(key,slot,mask):
    name="M_"+key+"_"+slot
    if c.LIB.does_asset_exist(c.ROOT+"/"+name):
        mat=load(c.ROOT+"/"+name)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,c.ROOT,u.Material,u.MaterialFactoryNew())
    # Battle draws trailers via UInstancedStaticMeshComponent even when a
    # slot currently has one placement. Compile this permutation before saving.
    c.rig.setp(mat,used_with_instanced_static_meshes=True)
    g=c.G(mat)
    def put(p,prop):
        if not c.MEL.connect_material_property(*p,prop):
            raise ValueError(str(prop))
    def vec(label,colour):
        return g.vec(label,(*colour,1))
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    def texture(label,scan,amount=1.,normal=False):
        channel="NormalDX" if normal else "Color"
        sample=c.ST.SAMPLERTYPE_NORMAL if normal else c.ST.SAMPLERTYPE_COLOR
        source=load("/Game/Bench/Court/Proof/T_"+scan+"_"+channel)
        return g.tex(label,sample,source,g.mul(uv,amount))
    paint=g.n(u.MaterialExpressionVertexColor)
    col=paint,""
    a=paint,"A"
    road=texture("Dust","Concrete034",2.275),"R"
    if slot=="Parts":
        metal=g._unary(u.MaterialExpressionFloor,g.mul(a,2))
        rough=g.add(g.mul(a,2),g.mul(metal,-1))
        grain=texture("Pitting","Metal064",2.47)
        colour=g.mul(col,g.add(.622,g.add(g.mul((grain,"R"),.721),g.mul(road,.922))))
        colour=g.lerp(colour,vec("Dried mud",(.093,.064,.038)),g.mul(road,.237))
        bump=g.const(.125)
        scan="Metal064"
    else:
        chart=g.tex("Wear",c.ST.SAMPLERTYPE_MASKS,mask,
                    (g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""))
        ao=chart,"R"
        put(ao,MP.MP_AMBIENT_OCCLUSION)
        dirty=g.sat(g.add(g.add(g.mul((chart,"B"),.58),g.mul(a,.49)),g.add(g.mul(road,1.13),-.307)))
        edge=chart,"G"
        if slot=="Boards":
            scan="Wood099"
            boards=texture("Saw marks",scan)
            grain=g.mul((boards,"R"),2.83)
            colour=g.mul(col,g.add(.323,grain))
            flake=g.sat(g.mul(g.add(g.add(grain,g.mul(edge,.75)),-1.18),1.56))
            colour=g.lerp(colour,vec("Wood fibres",(.393,.269,.145)),g.mul(flake,.694))
            rough=g.add(.671,g.mul(dirty,.228))
            metal=g.const(0.)
            bump=g.const(.773)
        else:
            scan="Metal064"
            oxide=texture("Pits",scan)
            raw=g.add((oxide,"R"),g.mul((oxide,"B"),-1))
            pit=g.sat(g.mul(g.add(raw,-.037),7.91))
            wear=g.sat(g.mul(g.add(g.add(g.mul(edge,.598),g.mul(pit,.424)),g.add(g.mul(dirty,.303),-.568)),3.55))
            colour=g.mul(col,g.add(.739,g.mul((oxide,"R"),.811)))
            rust=g.mul((oxide,"RGB"),vec("Weathered iron",(.794,.521,.305)))
            colour=g.lerp(colour,rust,wear)
            rough=g.sat(g.add(.441,g.add(g.mul(wear,.33),g.mul(dirty,.201))))
            metal=g.const(.146)
            bump=g.add(.118,g.mul(wear,.667))
        colour=g.mul(colour,g.add(.514,g.mul(ao,.486)))
        colour=g.lerp(colour,vec("Road film",(.113,.088,.065)),g.mul(dirty,.476))
    normal=texture("Relief",scan,normal=True)
    put(g.lerp(vec("Flat",(0,0,1)),(normal,"RGB"),bump),MP.MP_NORMAL)
    put(colour,MP.MP_BASE_COLOR)
    put(metal,MP.MP_METALLIC)
    put(rough,MP.MP_ROUGHNESS)
    c.finish(mat)
    if not mat.get_editor_property("used_with_instanced_static_meshes"):
        raise ValueError("Material cannot be instanced "+name)
    return mat


def mesh(key,record,mats):
    ui=u.FbxImportUI()
    c.rig.setp(ui,import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,
        import_animations=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH)
    c.rig.setp(ui.static_mesh_import_data,combine_meshes=True,generate_lightmap_u_vs=False,
               auto_generate_collision=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
               vertex_color_import_option=u.VertexColorImportOption.REPLACE)
    obj=api._import_once(str(BUILD/(key+".fbx")),SLOT_DIR,key,ui)
    api.check_against_record(obj,record)
    # The old single-slot asset has Nanite enabled. Its reduced fallback
    # must not be mistaken for the full model during the matched comparison.
    settings=obj.get_editor_property("nanite_settings")
    settings.enabled=False
    obj.set_editor_property("nanite_settings",settings)
    # The existing trailer also retains the old simplified collision hull on reimport.
    u.new_object(u.StaticMeshEditorSubsystem).remove_collisions(obj)
    slots=list(obj.static_materials)
    for slot in slots:
        slot.set_editor_property("material_interface",mats[str(slot.material_slot_name)])
    obj.set_editor_property("static_materials",slots)
    info=api.describe(obj)
    agg=obj.get_editor_property("body_setup").get_editor_property("agg_geom")
    hulls=sum(len(agg.get_editor_property(s+"_elems")) for s in ("convex","box","sphere","sphyl"))
    if (hulls or info["nanite"] or info["triangles"]!=record["triangles"] or
        info["materials"]!=[mats[k].get_path_name() for k in info["slots"]]):
        raise ValueError(("Check import",hulls,info))
    save(obj)
    return dict(mesh=info,hulls=hulls)


def run():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL
        or Path(api.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Use isolated trailer trial")
    inputs={**pins,**read(BUILD/"checked.json")}
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Rebuild "+file)
    for p in (Path(__file__).resolve(),HERE/"import_court.py",BUILD/"checked.json",BASE/MAP,BASE/DRESSING):
        inputs[str(p)]=digest(p)
    independent(TRIAL/DEST,TRIAL)
    for filename in FILES:
        independent(TRIAL/filename,TRIAL)
    sites=placement(read(TRIAL/MAP),read(TRIAL/DRESSING))
    models={}
    for name,plot in zip(NAMES,PLOTS,strict=True):
        record=read(BUILD/(name+".json"))
        if record["front"]!="+X" or record["plot"]!=plot or sites[plot]["name"]!=name:
            raise ValueError("Slot "+name)
        png=BUILD/(name+".png")
        tex=c.ingest(png,"T_"+name+"_"+digest(png)[:10])
        c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS)
        save(tex)
        mats={slot:material(name,slot,tex) for slot in record["slots"]}
        models[name]=mesh(name,record,mats)
    packages=[TRIAL/k for k in FILES]+[p for p in (TRIAL/DEST).rglob("*") if p.is_file()]
    data=dict(sources=inputs,models=models,sites=sites,
              files={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL)) for p in packages})
    (WORK/"packages.json").write_text(json.dumps(data,indent=1))
    u.log("Verified both trailer models")


run()
