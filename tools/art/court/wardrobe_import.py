"""Connect the existing two role-zero materials and the four tested packs to #862."""
import json,sys
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from wardrobe_project import (body,WORK,TRIAL,KITS,CHANGE,inputs,read,digest,independent)

if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
    raise ValueError("Private infantry copy only")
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
    LIB.make_directory("/Game/Units/Kits")
    packs={}
    for path,src in KITS.items():
        if LIB.does_asset_exist(asset(path)):raise ValueError(path)
        pack=LIB.duplicate_asset(asset(src),asset(path))
        if not pack or pack.get_path_name().split(".")[0]!=asset(path):raise ValueError(path)
        mats=[s.material_interface.get_path_name() for s in pack.static_materials]
        if not any("M_Travel" in s for s in mats):raise ValueError(mats)
        items[path]=pack
        packs[path]=dict(source=src,materials=mats)
    for item in items.values():
        if not LIB.save_loaded_asset(item,False):raise ValueError(item.get_name())
    row=dict(inputs=inputs(),kits=packs,outfits=outfits,files={k:digest(TRIAL/k) for k in CHANGE})
    independent(WORK/"bindings.json",WORK).write_text(json.dumps(row,indent=1))
    u.log("Verified four personal packs and two cloth parents")


main()
