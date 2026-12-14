"""Import only the two alternative meshes, retaining the full level, actors and materials."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from allotment_far_project import WORK,TRIAL,LEVEL,DEST,NAMES,MESHES,BUILD,BASE,SOURCE,read,digest,independent
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c

MAP="/Game/Maps/Battle"
c.ROOT="/Game/"+DEST.removeprefix("Content/")


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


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


def run():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL
        or Path(api.__file__).resolve().parent!=IMPORTER or digest(BASE/LEVEL)!=digest(TRIAL/LEVEL)):
        raise ValueError("Use the distance copy with the unmodified level")
    for k in MESHES:
        independent(TRIAL/k,TRIAL)
    inputs={**pins,**read(BUILD/"checked.json")}
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Regenerate "+file)
    for file in (Path(__file__).resolve(),HERE/"allotment_far_project.py",BUILD/"checked.json",
                 SOURCE/"packages.json",HERE/"import_court.py"):
        inputs[str(file)]=digest(file)
    prior=read(SOURCE/"packages.json")["gardens"]
    result={}
    for name in NAMES:
        ref=prior[name]["mesh"]
        mats={k:load(p) for k,p in zip(ref["slots"],ref["materials"],strict=True)}
        obj,row=mesh(name,mats)
        if (any(ref[k]!=row["mesh"][k] for k in ("asset","materials","slots"))
            or any(prior[name][k]!=row[k] for k in ("pivot","address","hulls"))):
            raise ValueError("Placement or material difference")
        result[name]=row
    data=dict(sources=inputs,gardens=result,files={k:digest(TRIAL/k) for k in MESHES})
    (WORK/"packages.json").write_text(json.dumps(data,indent=1))
    u.log("Verified both reduced gardens")


run()
