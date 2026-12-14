"""Use the checked Unreal importer inside a private project. No map edits."""
import sys,json,os
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fall_project import WORK,BUILD,TRIAL,PLANTS,GABLE,PACKAGES,SITES,DEST,read,digest,independent
from rose_fit import check_importer,IMPORTER,corners
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
api.SCRATCH="/Game/Bench/Field/Fall/Check"


def window_ids(mesh,record):
    # Enough to see every surviving room in Unreal, including its blind value.
    # The FBX readback additionally checks every loop of every pane.
    desc=mesh.get_static_mesh_description(0)
    wanted=record["openings"]
    groups={}
    for i in range(desc.get_vertex_instance_count()):
        vertex=u.VertexInstanceID()
        vertex.set_editor_property("id_value",i)
        uv=desc.get_vertex_instance_uv(vertex,2)
        k=int(uv.x*256)
        if k:
            if str(k) not in wanted or abs(uv.y-wanted[str(k)]["seed"])>.001:
                raise ValueError("Invalid window "+str(k))
            groups[k]=groups.get(k,0)+1
    if sorted(groups)!=sorted(map(int,wanted)):
        raise ValueError("Check window IDs")
    return sorted(groups)


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private Fall project only")
    if Path(api.__file__).resolve().parent!=IMPORTER:
        raise ValueError("Use the pinned importer")
    independent(TRIAL/DEST,TRIAL)
    action=os.environ["FALL_IMPORT"]
    if action not in ("Base","Stages"):
        raise ValueError(action)
    base=action=="Base"
    path=WORK/("base.json" if base else "packages.json")
    inputs={**pins,**read(BUILD/"checked.json")}
    for f,sha in inputs.items():
        if digest(Path(f))!=sha:
            raise ValueError("Changed source "+f)
    for f in (HERE/"fall_import.py",HERE/"fall_project.py",BUILD/"checked.json",PLANTS/"packages.json"):
        inputs[str(f)]=digest(f)
    if base:
        if any((TRIAL/k).exists() for k in PACKAGES[1:]):
            raise ValueError("Do not use the state project for the fallback capture")
        result=dict(files={},inputs=inputs,info={})
    else:
        result=read(WORK/"base.json")
        if digest(TRIAL/GABLE)!=result["files"][GABLE] or result["inputs"]!=inputs:
            raise ValueError("Recheck control")
    before=read(PLANTS/"packages.json")
    old=before["bindings"][GABLE]
    materials=dict(zip(old["slots"],old["materials"],strict=True))
    sockets=before["walls_cm"][GABLE]
    for i in ([0] if base else range(1,5)):
        dest=independent(TRIAL/PACKAGES[i],TRIAL)
        name=SITES[i]
        rec=read(BUILD/(name+".json"))
        if rec["name"]!=name or rec["state"]!=i or rec["walls_cm"]!=sockets:
            raise ValueError("Check identity "+name)
        if corners(rec["polygon_map_m"],rec["centroid_map_m"])!=sockets:
            raise ValueError("Mismatch in local bounds")
        paths=[materials[k] for k in rec["slots"]]
        mats=[u.load_asset(k) for k in paths]
        if not all(mats):
            raise ValueError("Missing house materials")
        mesh=api.import_mesh(str(BUILD/(name+".fbx")),"/Game/Environment/Buildings/Meshes",
                             rec,name=name,nanite=True,vertex_colours=True)
        slots=list(mesh.static_materials)
        for slot,mat in zip(slots,mats,strict=True):
            slot.set_editor_property("material_interface",mat)
        mesh.set_editor_property("static_materials",slots)
        found=[]
        for label,coords in zip(api.FOOTPRINT_SOCKETS,sockets,strict=True):
            if mesh.find_socket(label):
                raise ValueError(label)
            marker=u.StaticMeshSocket(outer=mesh)
            marker.set_editor_property("socket_name",label)
            marker.set_editor_property("relative_location",u.Vector(*coords))
            mesh.add_socket(marker)
            v=mesh.find_socket(label).get_editor_property("relative_location")
            found.append([round(q,5) for q in (v.x,v.y,v.z)])
        if found!=sockets or not api.eal.save_loaded_asset(mesh,False):
            raise ValueError("Failed to save footprint "+name)
        info=api.describe(mesh)
        if info["materials"]!=paths or not info["nanite"] or info["triangles"]<1:
            raise ValueError(info)
        ids=window_ids(mesh,rec)
        result["info"][name]=dict(bindings=info,windows=ids,walls_cm=found)
        result["files"][PACKAGES[i]]=digest(dest)
        u.log("Verified Fall "+name+" with "+str(len(ids))+" openings "+str(info))
    path.write_text(json.dumps(result,indent=1))
    u.log("Verified Fall import "+action)


main()
