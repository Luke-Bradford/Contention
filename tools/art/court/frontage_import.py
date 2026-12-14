"""Place two decorative, non-colliding foreground gardens in the independent Battle level."""
from pathlib import Path
import json,sys,shutil
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from frontage_project import BASE,WORK,PLANTS,TRIAL,LEVEL,DEST,GABLE,NAMES,BUILD,read,digest,independent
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


def surface(name,scan,tint):
    maps={(scan,k):load("/Game/Bench/Court/Proof/T_"+scan+"_"+k)
          for k in ("Color","Roughness","NormalDX","AmbientOcclusion")}
    c.block.SURFACES[name]=(scan,1.,tint,1.,0.)
    def finish(_,tex,g,col,r):
        return g.mul(col,(g.n(u.MaterialExpressionVertexColor),"")),g.add(.54,g.mul(r,.441))
    return c.material(name,maps,finish)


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
        raise ValueError("Use the private frontage copy")
    level=independent(TRIAL/LEVEL,TRIAL)
    independent(TRIAL/DEST,TRIAL)
    inputs={**pins,**read(BUILD/"checked.json")}
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Regenerate "+file)
    for file in (HERE/"frontage_import.py",HERE/"frontage_project.py",BUILD/"checked.json",
                 PLANTS/"packages.json",HERE/"import_court.py"):
        inputs[str(file)]=digest(file)
    if digest(BASE/LEVEL)!=read(WORK/"copy.json")[LEVEL][0]:
        raise ValueError("Changed original level")
    if digest(level)!=digest(BASE/LEVEL):
        if not (WORK/"saved_level.sha256").exists() or digest(level)!=(WORK/"saved_level.sha256").read_text():
            raise ValueError("Inspect unexpected private level edits")
        shutil.copyfile(BASE/LEVEL,level)
    house=read(PLANTS/"packages.json")["bindings"][GABLE]
    mats={k:load(p) for k,p in zip(house["slots"],house["materials"],strict=True)}
    mats["Soil"]=surface("GardenSoil","Ground108",(.522,.508,.479))
    mats["Mineral"]=surface("GardenFlag","Concrete047A",(1.46,1.59,1.97))
    mats["Clay"]=surface("GardenPaver","Concrete048",(1.38,1.49,1.69))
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
    u.log("Verified both Frontage gardens")


run()
