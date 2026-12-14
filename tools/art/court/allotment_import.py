"""Place two decorative, non-colliding rear plots in the independent Battle level."""
from pathlib import Path
import json,sys,shutil
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from allotment_project import BASE,WORK,REFERENCES,TRIAL,LEVEL,DEST,NAMES,BUILD,read,digest,independent
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c

MAP="/Game/Maps/Battle"
c.ROOT="/Game/"+DEST.removeprefix("Content/")
LEVELS=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def connect(node,channel,pin):
    if not c.MEL.connect_material_property(node,channel,pin):
        raise ValueError(("Connection",pin))


def savoy():
    maps={}
    for key in ("Veins","Curl"):
        path=BUILD/(key+".png")
        name="T_"+key+"_"+digest(path)[:10]
        asset=c.ROOT+"/"+name
        tex=u.load_asset(asset) if c.LIB.does_asset_exist(asset) else c.ingest(path,name)
        mode=u.TextureCompressionSettings
        c.rig.setp(tex,srgb=False,compression_settings=mode.TC_NORMALMAP if key=="Curl" else mode.TC_MASKS)
        c.LIB.save_loaded_asset(tex,False)
        maps[key]=tex
    c.block.SURFACES["Savoy"]=(None,1.,(1.,1.,1.),.73,0.)
    def leaf(_,textures,g,col,rough):
        c.rig.setp(g.m,blend_mode=u.BlendMode.BLEND_MASKED,shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,
                   two_sided=True,opacity_mask_clip_value=.42)
        uv=g.n(u.MaterialExpressionTextureCoordinate),""
        mask=g.tex("Veins",c.ST.SAMPLERTYPE_MASKS,maps["Veins"],uv)
        curl=g.tex("Curl",c.ST.SAMPLERTYPE_NORMAL,maps["Curl"],uv)
        colour=g.mul((g.n(u.MaterialExpressionVertexColor),""),g.mul((mask,"R"),1.75))
        connect(mask,"G",c.MP.MP_OPACITY_MASK)
        connect(mask,"B",c.MP.MP_AMBIENT_OCCLUSION)
        connect(curl,"RGB",c.MP.MP_NORMAL)
        connect(*g.mul(colour,.29),c.MP.MP_SUBSURFACE_COLOR)
        return colour,rough
    return c.material("Savoy",{},leaf)


def earth(name,scan,inputs):
    maps={}
    for channel in ("Color","NormalDX","AmbientOcclusion","Roughness"):
        if scan=="Ground106":
            src=c.CC0/scan/f"{scan}_2K-JPG_{channel}.jpg"
            inputs[str(src)]=digest(src)
            maps[scan,channel]=c.texture(scan,channel)
        else:
            maps[scan,channel]=load(f"/Game/Bench/Court/Works/T_{scan}_{channel}")
    c.block.SURFACES[name]=(scan,1.,(1.,1.,1.),1.,0.)
    def wet(_,textures,g,col,rough):
        paint=g.n(u.MaterialExpressionVertexColor)
        c.rig.setp(g.m,blend_mode=u.BlendMode.BLEND_MASKED,opacity_mask_clip_value=.35)
        coords=g.n(u.MaterialExpressionTextureCoordinate),""
        grain=g.tex("Margin",c.ST.SAMPLERTYPE_COLOR,maps[scan,"Color"],g.mul(coords,.73))
        # Stony high points extend into the turf, with grass visible between them.
        cut=g.mul((paint,"A"),g.add(.369,g.mul((grain,"G"),3.12)))
        connect(*cut,c.MP.MP_OPACITY_MASK)
        water=g.sat(g.add(.83,g.mul((paint,"R"),-.92)))
        darken=g.add(1.,g.mul(water,-.26))
        dull=g.add(.35,g.mul(rough,.63))
        return g.mul(g.mul(col,(paint,"")),darken),g.lerp(dull,g.const(.49),water)
    return c.material(name,maps,wet)


def mesh(name,mats):
    rec=read(BUILD/(name+".json"))
    ui=u.FbxImportUI()
    c.rig.setp(ui,import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,
        import_animations=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH)
    c.rig.setp(ui.static_mesh_import_data,combine_meshes=True,generate_lightmap_u_vs=False,
               auto_generate_collision=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
               vertex_color_import_option=u.VertexColorImportOption.REPLACE)
    obj=api._import_once(str(BUILD/(name+".fbx")),c.ROOT,name,ui)
    api.check_against_record(obj,api.rules.check_record(rec))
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
    return obj,dict(mesh=info,hulls=hulls,pivot=[*rec["gate"],.10],address=rec["address"])


def inventory():
    return sorted((a.get_name(),a.get_class().get_name()) for a in ACTORS.get_all_level_actors())


def run():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL
        or Path(api.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Use the private garden copy")
    level=independent(TRIAL/LEVEL,TRIAL)
    independent(TRIAL/DEST,TRIAL)
    inputs={**pins,**read(BUILD/"checked.json")}
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Regenerate "+file)
    for file in (HERE/"allotment_import.py",HERE/"allotment_project.py",BUILD/"checked.json",
                 REFERENCES,HERE/"import_court.py"):
        inputs[str(file)]=digest(file)
    if digest(BASE/LEVEL)!=read(WORK/"copy.json")[LEVEL][0]:
        raise ValueError("Changed original level")
    if digest(level)!=digest(BASE/LEVEL):
        if not (WORK/"saved_level.sha256").exists() or digest(level)!=(WORK/"saved_level.sha256").read_text():
            raise ValueError("Inspect unexpected private level edits")
        shutil.copyfile(BASE/LEVEL,level)
    source=read(REFERENCES)["gardens"]["SM_Court_PorchGarden"]["mesh"]
    mats={k:load(p) for k,p in zip(source["slots"],source["materials"],strict=True)}
    if not mats["SillTint"].get_editor_property("two_sided"):
        raise ValueError("Leaf shading")
    mats["Dug"]=earth("Dug","Ground106",inputs)
    mats["Ballast"]=earth("Ballast","Gravel043",inputs)
    mats["Savoy"]=savoy()
    assets={key:mesh(key,mats) for key in NAMES}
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
    packages=[level]+[p for p in (TRIAL/DEST).rglob("*") if p.is_file()]
    result=dict(sources=inputs,gardens={k:a[1] for k,a in assets.items()},original=before,
        files={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL)) for p in packages})
    (WORK/"packages.json").write_text(json.dumps(result,indent=1))
    u.log("Verified both Allotment gardens")


run()
