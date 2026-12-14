"""Private worked farmyard. Reuse Battle’s existing tyre placements."""
from pathlib import Path
import json,sys,shutil,hashlib
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from apron_project import BASE,WORK,TRIAL,LEVEL,DEST,SPARE,FOLDER,GROUND,TYRE,BUILD,read,digest,independent
from apron_kit import PHASE
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c

MAP="/Game/Maps/Battle"
c.ROOT="/Game/"+DEST.removeprefix("Content/")
SLOT_DIR="/Game/"+FOLDER.removeprefix("Content/")
MP=u.MaterialProperty
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def save(obj):
    if not c.LIB.save_loaded_asset(obj,False):
        raise ValueError(obj.get_name())


def masks():
    maps={}
    for key in ("FarmMix","FarmNormal","Bead"):
        path=BUILD/(key+".png")
        name="T_"+key+"_"+digest(path)[:10]
        asset=c.ROOT+"/"+name
        if c.LIB.does_asset_exist(asset):
            tex=load(asset)
        else:
            tex=c.ingest(path,name)
            mode=u.TextureCompressionSettings
            c.rig.setp(tex,srgb=False,compression_settings=mode.TC_NORMALMAP if key=="FarmNormal" else mode.TC_MASKS)
            save(tex)
        maps[key]=tex
    return maps


def material(slot,charts,suffix):
    name="M_Apron_"+slot+"_"+suffix
    if c.LIB.does_asset_exist(c.ROOT+"/"+name):
        return load(c.ROOT+"/"+name)
    mat=c.TOOLS.create_asset(name,c.ROOT,u.Material,u.MaterialFactoryNew())
    if slot in ("Tyre","Wheel"):
        c.rig.setp(mat,used_with_instanced_static_meshes=True)
    g=c.G(mat)
    def put(p,prop):
        if not c.MEL.connect_material_property(*p,prop):
            raise ValueError(str(prop))
    def vec(label,colour):
        return g.vec(label,(*colour,1))
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    def texture(label,scan,scale,normal=False):
        folder={"Ground106":"Field/Allotment","Gravel043":"Court/Works","Metal064":"Court/Proof"}[scan]
        channel="NormalDX" if normal else "Color"
        kind=c.ST.SAMPLERTYPE_NORMAL if normal else c.ST.SAMPLERTYPE_COLOR
        source=load("/Game/Bench/"+folder+"/T_"+scan+"_"+channel)
        return g.tex(label,kind,source,g.mul(uv,scale))
    def cover(prop,level=.5):
        c.rig.setp(mat,blend_mode=u.BlendMode.BLEND_MASKED,opacity_mask_clip_value=level)
        put(prop,MP.MP_OPACITY_MASK)
    if slot=="Silt":
        mix=g.tex("Apron",c.ST.SAMPLERTYPE_MASKS,charts["FarmMix"],uv)
        relief=g.tex("Rut",c.ST.SAMPLERTYPE_NORMAL,charts["FarmNormal"],uv)
        gravel,damp,cut=(mix,"R"),(mix,"G"),(mix,"B")
        clay=texture("Loam","Ground106",31.6)
        stone=texture("Ballast","Gravel043",47.1)
        grain=texture("Fines","Ground106",8.35)
        cover(g.mul((mix,"A"),g.add(.543,g.mul((stone,"G"),2.45))),.372)
        water=g.sat(g.mul(g.add(damp,-.552),2.26))
        # Break the edge of each gravel lane at individual stones.
        gravel=g.sat(g.add(gravel,g.mul(g.add((stone,"G"),-.157),1.47)))
        dry=g.lerp((clay,"RGB"),g.mul((stone,"RGB"),vec("Chalk",(1.35,1.11,.91))),gravel)
        earth=g.mul(dry,g.add(.211,g.mul((grain,"G"),1.29)))
        shade=g.add(1.05,g.add(g.mul(damp,-.469),g.mul(cut,-.515)))
        shade=g.mul(shade,g.add(.435,g.mul((mix,"A"),.565)))
        colour=g.lerp(g.mul(earth,shade),vec("Silt",(.037,.027,.019)),g.mul(water,.53))
        rough=g.lerp(g.add(.945,g.mul(damp,-.441)),g.const(.164),g.mul(water,water))
        flat=vec("Flat",(0,0,1))
        base=g.lerp((texture("Clods","Ground106",31.6,True),"RGB"),
                    (texture("Stones","Gravel043",47.1,True),"RGB"),gravel)
        ripple=g.add((relief,"RGB"),g.mul(g.add(base,vec("Level",(0,0,-1))),.75))
        normal=g.lerp(ripple,flat,g.mul(water,.958))
    elif slot=="Stubble":
        c.rig.setp(mat,two_sided=True)
        colour=g.n(u.MaterialExpressionVertexColor),""
        rough=g.const(.86)
        normal=vec("Flat",(0,0,1))
    else:
        space=u.MaterialPositionTransformSource
        origin=g.n(u.MaterialExpressionTransformPosition,
                   transform_source_type=space.TRANSFORMPOSSOURCE_INSTANCE,
                   transform_type=space.TRANSFORMPOSSOURCE_WORLD)
        g.link(g.n(u.MaterialExpressionConstant3Vector),"",origin,"")
        phase=g.add(g.mul(g.mask((origin,""),"r"),PHASE[0]/100),
                    g.mul(g.mask((origin,""),"g"),PHASE[1]/100))
        patina=g._unary(u.MaterialExpressionFrac,phase)
        if slot=="Wheel":
            cover(g.add(1,g.mul(-1,g._unary(u.MaterialExpressionFloor,g.mul(patina,2)))))
        bead=g.tex("Wear",c.ST.SAMPLERTYPE_MASKS,charts["Bead"],
                   (g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""))
        put((bead,"R"),MP.MP_AMBIENT_OCCLUSION)
        grain=texture("Pits","Metal064",1.7)
        dry=texture("DriedMud","Ground106",1.4)
        base=g.mul((g.n(u.MaterialExpressionVertexColor),""),g.add(.64,g.mul(patina,.78)))
        colour=g.mul(base,g.add(.669,g.mul((grain,"R"),1.23)))
        if slot=="Wheel":
            rust=g.sat(g.add(g.mul(g.add((grain,"R"),g.mul((grain,"B"),-1)),4.18),g.mul((bead,"G"),.45)))
            colour=g.lerp(colour,g.mul((grain,"RGB"),vec("Rust",(.83,.49,.26))),rust)
            put(g.const(.18),MP.MP_METALLIC)
        dirt=g.sat(g.add(g.mul((bead,"B"),.36),g.mul(g.add((dry,"G"),-.135),1.79)))
        colour=g.lerp(colour,g.mul((dry,"R"),vec("Loam",(.86,.594,.401))),g.mul(dirt,.496))
        colour=g.mul(colour,g.add(.41,g.mul((bead,"R"),.59)))
        rough=g.add(.53,g.mul((bead,"B"),.32))
        normal=g.lerp(vec("Flat",(0,0,1)),(texture("Relief","Metal064",1.7,True),"RGB"),.24)
    put(normal,MP.MP_NORMAL)
    put(colour,MP.MP_BASE_COLOR)
    put(rough,MP.MP_ROUGHNESS)
    c.finish(mat)
    return mat


def mesh(name,mats):
    rec=read(BUILD/(name+".json"))
    ui=u.FbxImportUI()
    c.rig.setp(ui,import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,
        import_animations=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH)
    c.rig.setp(ui.static_mesh_import_data,combine_meshes=True,generate_lightmap_u_vs=False,
               auto_generate_collision=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
               vertex_color_import_option=u.VertexColorImportOption.REPLACE)
    obj=api._import_once(str(BUILD/(name+".fbx")),SLOT_DIR if name==TYRE else c.ROOT,name,ui)
    api.check_against_record(obj,api.rules.check_record(rec))
    settings=obj.get_editor_property("nanite_settings")
    settings.enabled=False
    obj.set_editor_property("nanite_settings",settings)
    tools=u.new_object(u.StaticMeshEditorSubsystem)
    tools.remove_collisions(obj)
    opts=tools.get_lod_build_settings(obj,0)
    opts.set_editor_property("generate_lightmap_u_vs",False)
    opts.set_editor_property("use_full_precision_u_vs",True)
    tools.set_lod_build_settings(obj,0,opts)
    if obj.get_num_lods()!=1 or tools.get_num_uv_channels(obj,0)!=(2 if name==TYRE else 1):
        raise ValueError("Unexpected LOD or UVs "+name)
    slots=list(obj.static_materials)
    for slot in slots:
        slot.set_editor_property("material_interface",mats[str(slot.material_slot_name)])
    obj.set_editor_property("static_materials",slots)
    info=api.describe(obj)
    agg=obj.get_editor_property("body_setup").get_editor_property("agg_geom")
    hulls=sum(len(agg.get_editor_property(s+"_elems")) for s in ("convex","box","sphere","sphyl"))
    if (hulls or info["nanite"] or info["triangles"]!=rec["triangles"] or
        info["materials"]!=[mats[k].get_path_name() for k in info["slots"]]):
        raise ValueError("Check "+str(info))
    if not c.LIB.save_loaded_asset(obj,False):
        raise ValueError(name)
    details=dict(mesh=info,hulls=hulls)
    if name==GROUND:
        details.update(pivot=[*rec["origin"],.10],address=rec["address"])
    return obj,details


def inventory():
    return sorted((a.get_name(),a.get_class().get_name()) for a in ACTORS.get_all_level_actors())


def run():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL
        or Path(api.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Use the private apron copy")
    level=independent(TRIAL/LEVEL,TRIAL)
    spare=independent(TRIAL/SPARE,TRIAL)
    independent(TRIAL/DEST,TRIAL)
    inputs={**pins,**read(BUILD/"checked.json")}
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Regenerate "+file)
    for file in (HERE/"apron_import.py",HERE/"apron_project.py",BUILD/"checked.json",
                 HERE/"apron_runtime.py",HERE/"import_court.py"):
        inputs[str(file)]=digest(file)
    if digest(BASE/LEVEL)!=read(WORK/"copy.json")[LEVEL][0]:
        raise ValueError("Changed original level")
    if digest(level)!=digest(BASE/LEVEL):
        if not (WORK/"saved_level.sha256").exists() or digest(level)!=(WORK/"saved_level.sha256").read_text():
            raise ValueError("Inspect unexpected private level edits")
        shutil.copyfile(BASE/LEVEL,level)
    if digest(spare)!=digest(BASE/SPARE):
        if not (WORK/"packages.json").exists() or digest(spare)!=read(WORK/"packages.json")["files"][SPARE]:
            raise ValueError("Check private tyre before replacing")
    charts=masks()
    suffix=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:10]
    mats={s:material(s,charts,suffix) for s in ("Silt","Stubble","Tyre","Wheel")}
    wheel=mesh(TYRE,mats)[1]
    assets={GROUND:mesh(GROUND,mats)}
    if not LEVELS.load_level(MAP):
        raise ValueError("Cannot open Battle")
    before=inventory()
    expected=before.copy()
    for name,(obj,row) in assets.items():
        actor=c.place(obj,*row["pivot"])
        actor.set_actor_label(name)
        actor.static_mesh_component.set_collision_profile_name("NoCollision")
        # Keep the map's long tyre rut decals on the original terrain.
        actor.static_mesh_component.set_editor_property("receives_decals",False)
        actor.set_actor_enable_collision(False)
        row["actor"]=actor.get_name()
        expected.append((actor.get_name(),actor.get_class().get_name()))
    if inventory()!=sorted(expected):
        raise ValueError("Unexpected actor changes")
    c.rig.save_level(MAP)
    (WORK/"saved_level.sha256").write_text(digest(level))
    if not LEVELS.load_level(MAP) or inventory()!=sorted(expected):
        raise ValueError("Check level on reload")
    for name,(obj,row) in assets.items():
        actor,=[a for a in ACTORS.get_all_level_actors() if a.get_name()==row["actor"]]
        comp=actor.static_mesh_component
        pos=actor.get_actor_location()
        x,y,z=row["pivot"]
        if (comp.static_mesh.get_path_name()!=row["mesh"]["asset"] or actor.get_actor_enable_collision()
            or comp.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION or comp.get_editor_property("receives_decals")
            or max(abs(pos.x-100*x),abs(pos.y+100*y),abs(pos.z-100*z))>.001):
            raise ValueError((name,str(pos),comp.static_mesh.get_path_name(),comp.get_collision_enabled(),
                              actor.get_actor_enable_collision()))
    packages=[level,spare]+[p for p in (TRIAL/DEST).rglob("*") if p.is_file()]
    result=dict(sources=inputs,ground=assets[GROUND][1],wheel=wheel,suffix=suffix,original=before,
        files={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL)) for p in packages})
    (WORK/"packages.json").write_text(json.dumps(result,indent=1))
    u.log("Verified apron and spare wheel")


run()
