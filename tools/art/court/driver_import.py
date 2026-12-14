"""Stage the seated driver only on the private starting vehicle."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from driver_project import WORK,BUILD,PLAN,CREW,ASSET,TRIM,FILES,DRIVE,LEVEL,SOURCE,read,digest,independent,signatures

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in CREW or TRIAL!=WORK/MODE/"Trial":raise ValueError("Expected a private Battle project")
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
    for p in FILES:
        if digest(independent(TRIAL/p,TRIAL))!=digest(SOURCE/p):raise ValueError(p)
    plan=read(PLAN)
    for p,sha in plan["files"].items():
        if digest(Path(p))!=sha:raise ValueError(p)
    model=u.load_asset("/Game/"+ASSET[8:-7])
    expected=read(DRIVE/"Current/model.json")["drawn"]
    if inspect(model)!=expected:raise ValueError("Check original model")
    mat=u.load_asset("/Game/"+TRIM[8:-7])
    if mat.get_path_name()!=expected["mats"][1]:raise ValueError("Check trim")
    mel=u.MaterialEditingLibrary
    node=mel.get_material_property_input_node(mat,u.MaterialProperty.MP_BASE_COLOR)
    code=node.get_editor_property("code")
    mark="if(kind<2) return base;"
    if code.count(mark)!=1 or "Treatment.x>=7.99" in code:raise ValueError("Unexpected trim shader")
    node.set_editor_property("code",code.replace(mark,(HERE/"driver.ush").read_text()+"\n"+mark))
    mel.recompile_material(mat)
    for i,entry in enumerate(plan["models"][CREW[MODE]]):
        if expected["lods"][i]["tris"]!=entry["original"]:raise ValueError(i)
        expected["lods"][i]["tris"]=entry["triangles"]
        if TOOLS.import_lod(model,i,str(BUILD/entry["fbx"]))!=i:raise ValueError(i)
        settings=TOOLS.get_lod_build_settings(model,i)
        settings.set_editor_property("generate_lightmap_u_vs",False)
        settings.set_editor_property("use_full_precision_u_vs",True)
        TOOLS.set_lod_build_settings(model,i,settings)
    for i,path in enumerate(expected["mats"]):
        model.set_material(i,u.load_asset(path))
    drawn=inspect(model)
    if drawn!=expected:raise ValueError("Check model "+str(drawn))
    for obj in (mat,model):
        if not u.EditorAssetLibrary.save_loaded_asset(obj,False):raise ValueError("Save failed")
    if digest(TRIAL/LEVEL)!=digest(SOURCE/LEVEL):raise ValueError("Map changed")
    info=dict(mode=MODE,crew=CREW[MODE],files={p:digest(TRIAL/p) for p in FILES},inputs=signatures(),drawn=drawn)
    independent(TRIAL.parent/"model.json",TRIAL.parent).write_text(json.dumps(info,indent=1))
    u.log("Verified seated driver")


main()
