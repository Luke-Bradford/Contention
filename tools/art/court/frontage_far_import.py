"""Reimport the two reduced meshes in a separate scene without moving either garden."""
import sys,json
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from frontage_far_check import LOW,TRIAL,WORK,ORIGINAL,DEST,NAMES,SPECIAL,read,digest,independent
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c

c.ROOT="/Game/"+DEST.removeprefix("Content/")


def mesh(name,mats):
    rec=read(LOW/(name+".json"))
    ui=u.FbxImportUI()
    c.rig.setp(ui,import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,
        import_animations=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH)
    c.rig.setp(ui.static_mesh_import_data,combine_meshes=True,generate_lightmap_u_vs=False,
               auto_generate_collision=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
               vertex_color_import_option=u.VertexColorImportOption.REPLACE)
    obj=api._import_once(str(LOW/(name+".fbx")),c.ROOT,name,ui)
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
        or Path(api.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Use the private distance copy")
    inputs={**pins,**read(LOW/"checked.json")}
    for path,sha in inputs.items():
        if digest(Path(path))!=sha:
            raise ValueError(path)
    for file in (Path(__file__).resolve(),LOW/"checked.json",ORIGINAL/"packages.json"):
        inputs[str(file)]=digest(file)
    for key in SPECIAL:
        independent(TRIAL/key,TRIAL)
    results={}
    for name in NAMES:
        old=read(ORIGINAL/"packages.json")["gardens"][name]["mesh"]
        mats={k:u.load_asset(p) for k,p in zip(old["slots"],old["materials"],strict=True)}
        obj,results[name]=mesh(name,mats)
    files={p:digest(TRIAL/p) for p in sorted(SPECIAL)}
    (WORK/"packages.json").write_text(json.dumps(dict(gardens=results,sources=inputs,files=files),indent=1))
    u.log("Verified both reduced gardens")


run()
