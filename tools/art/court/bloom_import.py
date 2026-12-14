"""Bind the assembled intact variants inside the isolated Bloom project."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bloom_project import WORK,TRIAL,BUILD,DEST,TINT,SURFACES,HOUSES,read,digest,independent,bindings
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api

api.SCRATCH="/Game/Bench/Field/Bloom/Checked"


def inspect(mesh,rec):
    desc=mesh.get_static_mesh_description(0)
    ids=set()
    for i in range(desc.get_vertex_instance_count()):
        v=u.VertexInstanceID()
        v.set_editor_property("id_value",i)
        coord=desc.get_vertex_instance_uv(v,2)
        num=int(coord.x*256)
        if num:
            if abs(coord.y-rec["openings"][str(num)]["seed"])>.001:
                raise ValueError("Changed room seed")
            ids.add(str(num))
    if ids!=set(rec["openings"]):
        raise ValueError("Mismatched openings")
    return sorted(map(int,ids))


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL or Path(api.__file__).resolve().parent!=IMPORTER:
        raise ValueError("Use the private Bloom project")
    independent(TRIAL/DEST,TRIAL)
    prior=read(SURFACES/"packages.json")
    sources={**pins,**read(BUILD/"checked.json")}
    for name,sha in sources.items():
        if digest(Path(name))!=sha:
            raise ValueError("Stale source "+name)
    for file in (HERE/"bloom_import.py",HERE/"bloom_project.py",BUILD/"checked.json",SURFACES/"packages.json"):
        sources[str(file)]=digest(file)
    out=dict(bindings={},walls_cm={},windows={},files={},sources=sources)
    for path,root in HOUSES.items():
        independent(TRIAL/path,TRIAL)
        name=Path(path).stem
        rec=read(BUILD/(name+".json"))
        old=read(root/"packages.json")
        if rec["slots"]!=old["bindings"]["slots"]+["SillTint"]:
            raise ValueError("Incorrect material order")
        mats=[u.load_asset(k) for k in prior["bindings"][path]["materials"]+[TINT]]
        if not all(mats) or not mats[-1].get_editor_property("two_sided"):
            raise ValueError("Missing plant material")
        mesh=api.import_mesh(str(BUILD/(name+".fbx")),"/Game/Environment/Buildings/Meshes",rec,
                             name=name,nanite=True,vertex_colours=True)
        slots=list(mesh.static_materials)
        for obj,mat in zip(slots,mats,strict=True):
            obj.set_editor_property("material_interface",mat)
        mesh.set_editor_property("static_materials",slots)
        out["windows"][path]=inspect(mesh,rec)
        corners=[]
        for marker,pos in zip(api.FOOTPRINT_SOCKETS,old["walls_cm"],strict=True):
            if mesh.find_socket(marker):
                raise ValueError("Unexpected footprint")
            socket=u.StaticMeshSocket(outer=mesh)
            socket.set_editor_property("socket_name",marker)
            socket.set_editor_property("relative_location",u.Vector(*pos))
            mesh.add_socket(socket)
            p=mesh.find_socket(marker).get_editor_property("relative_location")
            corners.append([p.x,p.y,p.z])
        if out["windows"][path]!=old["windows"] or corners!=old["walls_cm"]:
            raise ValueError("Check corner positions and opening identities")
        if not api.eal.save_loaded_asset(mesh,False):
            raise ValueError("Check package "+path)
        info=api.describe(mesh)
        bindings(path,info)
        out["bindings"][path]=info
        out["walls_cm"][path]=corners
        out["files"][path]=digest(TRIAL/path)
        u.log("Fitted "+name+" "+str(info))
    (WORK/"packages.json").write_text(json.dumps(out,indent=1))
    u.log("Verified both Bloom houses")


main()
