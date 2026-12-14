"""Read the starting unit and fit the reviewed cab without adding actors or changing the level."""
from pathlib import Path
import json, sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from drive_project import WORK,MODES,MOTOR,ASSET,RIM,PAINT,BUILD,LEVEL,CLEAN_MAP,body,digest,read,independent

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in MODES or TRIAL!=WORK/MODE/"Trial" or body(MODE).exists():
    raise ValueError("Expected a fresh isolated trial")
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def inspect(model):
    c=u.StaticMeshComponent()
    c.set_static_mesh(model)
    anchors=[]
    for key in c.get_all_socket_names():
        m=c.get_socket_transform(key)
        p,r,s=m.translation,m.rotation,m.scale3d
        anchors.append([str(key),[p.x,p.y,p.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z]])
    return dict(slots=[str(s.material_slot_name) for s in model.static_materials],
                mats=[s.material_interface.get_path_name() for s in model.static_materials],
                anchors=sorted(anchors),
                lods=[dict(tris=model.get_num_triangles(i),uv=TOOLS.get_num_uv_channels(model,i),
                           sections=model.get_num_sections(i),
                           mapping=[TOOLS.get_lod_material_slot(model,i,k) for k in range(model.get_num_sections(i))])
                      for i in range(model.get_num_lods())])


def main():
    asset=independent(TRIAL/ASSET,TRIAL)
    before=digest(asset)
    original=read(MOTOR/"body.json")
    model=u.load_asset("/Game/"+ASSET[8:-7])
    start=inspect(model)
    if start!=original["original" if MODE=="Original" else "after"]:
        raise ValueError("Check initial transport "+str(start))
    plan=read(BUILD/"wheels.json")
    if MODE=="Current":
        for p,sha in plan["files"].items():
            if digest(Path(p))!=sha:raise ValueError(p)
        reference=read(RIM/"Tyre/model.json")["model"]
        mats=[PAINT,*reference["materials"][1:]]
        for i,entry in enumerate(plan["models"]):
            if TOOLS.import_lod(model,i,str(BUILD/entry["fbx"]))!=i:raise ValueError(i)
            settings=TOOLS.get_lod_build_settings(model,i)
            settings.set_editor_property("generate_lightmap_u_vs",False)
            settings.set_editor_property("use_full_precision_u_vs",True)
            TOOLS.set_lod_build_settings(model,i,settings)
        for i,path in enumerate(mats):
            mat=u.load_asset(path)
            if not mat:raise ValueError(path)
            model.set_material(i,mat)
        drawn=inspect(model)
        expected=[dict(tris=l["tris"],uv=5,sections=3,mapping=[0,1,2]) for l in reference["levels"]]
        if drawn!=dict(slots=reference["slots"],mats=mats,anchors=start["anchors"],lods=expected):
            raise ValueError("Check cab "+str(drawn))
        if not u.EditorAssetLibrary.save_loaded_asset(model,False):raise ValueError("Save failed")
    if digest(TRIAL/LEVEL)!=CLEAN_MAP:raise ValueError("Map changed")
    info=dict(mode=MODE,before=before,after=digest(asset),source=start,drawn=inspect(model),
              importer=digest(HERE/"drive_import.py"),plan=digest(BUILD/"wheels.json"),
              runtime=digest(TRIAL.parent/"runtime.json"))
    independent(body(MODE),TRIAL.parent).write_text(json.dumps(info,indent=1))
    u.log("Verified Drive model "+MODE)


main()
