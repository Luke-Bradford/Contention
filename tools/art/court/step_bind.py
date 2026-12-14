"""Rebind the two role-zero Bend materials for the isolated wardrobe comparison."""
import json,sys
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from step_fitted import bend as body,ROOT,TRIAL,RECORD,inputs,digest,independent

if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
    raise ValueError("Private fitted trial only")
LIB=u.EditorAssetLibrary
MEL=u.MaterialEditingLibrary
SKEL=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def asset(p):return "/Game/"+p[8:-7]


def main():
    items={}
    outfits={}
    for faction,path in body.MESH.items():
        mesh=u.load_asset(asset(path))
        old,new=[u.load_asset(asset(k)) for k in body.PARENTS[faction]]
        params={str(k) for k in MEL.get_vector_parameter_names(new)}
        if not {"Cut","Weather"}<=params:raise ValueError((faction,params))
        mats=list(mesh.get_editor_property("materials"))
        kit,=[v for v in mats if str(v.get_editor_property("material_slot_name"))=="Kit"]
        if kit.get_editor_property("material_interface")!=old:raise ValueError(path)
        kit.set_editor_property("material_interface",new)
        mesh.set_editor_property("materials",mats)
        slots={str(v.get_editor_property("material_slot_name")):v.get_editor_property("material_interface").get_path_name()
               for v in mesh.get_editor_property("materials")}
        if slots["Kit"]!=new.get_path_name() or set(slots)!={"Kit","Face"}:raise ValueError(slots)
        outfits[faction]=dict(slots=slots,lods=SKEL.get_lod_count(mesh),parameters=sorted(params))
        items[path]=mesh
    for item in items.values():
        if not LIB.save_loaded_asset(item,False):raise ValueError(item.get_name())
    if any(v["lods"]!=3 for v in outfits.values()):raise ValueError("Check LODs")
    row=dict(inputs=inputs(),outfits=outfits,files={k:digest(TRIAL/k) for k in body.FILES})
    independent(RECORD,ROOT).write_text(json.dumps(row,indent=1))
    u.log("Checked the two existing fitted bodies and kit materials")


main()
