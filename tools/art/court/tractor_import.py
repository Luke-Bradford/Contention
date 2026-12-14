"""Import the tractor levels into a private copy with the stock prop lookup."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tractor_project import (WORK,TRIAL,BASE,BUILD,FOLDER,DEST,NAME,ASSET,MAP,DRESSING,
                             site,read,digest,independent)
from rose_fit import IMPORTER,check_importer
from tractor_slots import material_name,mask_key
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


def material(slot,mask):
    name=material_name(slot,mask_key())
    if c.LIB.does_asset_exist(c.ROOT+"/"+name):
        mat=load(c.ROOT+"/"+name)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,c.ROOT,u.Material,u.MaterialFactoryNew())
    # Battle draws tractors via UInstancedStaticMeshComponent even when a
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
    if slot=="Glass":
        c.rig.setp(mat,blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
                   translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        rim=g.n(u.MaterialExpressionFresnel,exponent=3.33,base_reflect_fraction=.026),""
        colour=g.lerp(col,vec("Sky",(.293,.381,.432)),rim)
        rough=g.add(.125,g.mul(road,.212))
        metal=g.const(.118)
        put(g.sat(g.add(g.add(.183,g.mul(rim,.65)),g.mul(road,.341))),MP.MP_OPACITY)
        put(g.const(.647),MP.MP_SPECULAR)
        bump=g.const(.013)
        scan="Concrete034"
    elif slot=="Parts":
        metal=g._unary(u.MaterialExpressionFloor,g.mul(a,2))
        rough=g.add(g.mul(a,2),g.mul(metal,-1))
        grain=texture("Pitting","Metal064",2.47)
        colour=g.mul(col,g.add(.622,g.add(g.mul((grain,"R"),.721),g.mul(road,.922))))
        soil=vec("Dried mud",(.123,.086,.051))
        # Lighter splashes break up the rubber, rim paint and weight stack.
        mottling=g.sat(g.mul(g.add(g.add(g.mul(road,1.64),g.mul((grain,"R"),.58)),-.563),5.81))
        colour=g.lerp(colour,soil,g.add(g.mul(road,.181),g.mul(mottling,.44)))
        bump=g.const(.125)
        scan="Metal064"
    else:
        chart=g.tex("Wear",c.ST.SAMPLERTYPE_MASKS,mask,
                    (g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""))
        ao=chart,"R"
        put(ao,MP.MP_AMBIENT_OCCLUSION)
        dirty=g.sat(g.add(g.add(g.mul((chart,"B"),.58),g.mul(a,.49)),g.add(g.mul(road,1.13),-.307)))
        edge=chart,"G"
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
    # The existing tractor also retains the old simplified collision hull on reimport.
    tools=u.new_object(u.StaticMeshEditorSubsystem)
    tools.remove_collisions(obj)
    lods=[]
    for i in range(3):
        stem=key+(f"_Detail{i}" if i else "")
        if i and tools.import_lod(obj,i,str(BUILD/(stem+".fbx")))!=i:
            raise ValueError("Import "+stem)
        opts=tools.get_lod_build_settings(obj,i)
        opts.set_editor_property("generate_lightmap_u_vs",False)
        opts.set_editor_property("use_full_precision_u_vs",True)
        tools.set_lod_build_settings(obj,i,opts)
        item=dict(tris=obj.get_num_triangles(i),uv=tools.get_num_uv_channels(obj,i),
                  mapping=[tools.get_lod_material_slot(obj,i,k) for k in range(obj.get_num_sections(i))])
        u.log("Imported tractor "+str(item))
        if item!=dict(tris=read(BUILD/(stem+".json"))["triangles"],uv=2,mapping=[0,1,2]):
            raise ValueError("Inspect "+stem)
        lods.append(item)
    if obj.get_num_lods()!=3:
        raise ValueError("Expected three detail levels")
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
    return dict(mesh=info,hulls=hulls,lods=lods)


def run():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL
        or Path(api.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Use isolated tractor trial")
    inputs={**pins,**read(BUILD/"checked.json")}
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Rebuild "+file)
    for p in (Path(__file__).resolve(),HERE/"import_court.py",HERE/"tractor_slots.py",BUILD/"checked.json",BASE/MAP,BASE/DRESSING):
        inputs[str(p)]=digest(p)
    independent(TRIAL/DEST,TRIAL)
    independent(TRIAL/ASSET,TRIAL)
    plot=site(read(TRIAL/MAP),read(TRIAL/DRESSING))
    record=read(BUILD/(NAME+".json"))
    if record["front"]!="+X" or record["plot"]!="greybox_01/"+plot["id"]:
        raise ValueError("Slot "+NAME)
    png=BUILD/(NAME+".png")
    tex=c.ingest(png,"T_"+NAME+"_"+mask_key())
    c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS)
    save(tex)
    mats={slot:material(slot,tex) for slot in record["slots"]}
    model=mesh(NAME,record,mats)
    packages=[TRIAL/ASSET]+[p for p in (TRIAL/DEST).rglob("*") if p.is_file()]
    data=dict(sources=inputs,site=plot,chart=mask_key(),**model,
              files={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL)) for p in packages})
    (WORK/"packages.json").write_text(json.dumps(data,indent=1))
    u.log("Verified tractor levels")


run()
