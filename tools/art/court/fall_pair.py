"""Test an explicit LOD0 with a matching high-detail Nanite source in the private Timber project."""
import json,sys,os
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fall_project import SITES,TRIAL,BASE,WORK,FIELD,BUILD,GABLE,read,digest,independent
from rose_fit import check_importer,IMPORTER

TEST=FIELD/"Fall/Timber"
LOW=TEST/"Build"
COPY=TEST/"Trial"
KEY=SITES[0]


def inspect(api,editor,obj,info,record):
    result=api.describe(obj)
    if not result["nanite"] or result["triangles"]!=record["triangles"]:
        raise ValueError(("Check fallback triangle count",result["triangles"],record["triangles"]))
    for k in ("asset","materials","slots"):
        if result[k]!=info["bindings"][k]:
            raise ValueError(k)
    name=editor.get_nanite_source_filename(obj)
    if not name.replace(chr(92),"/").endswith("/Mortar/Build/"+KEY+".fbx"):
        raise ValueError("Check high-detail source "+name)
    actual=[]
    for label in api.FOOTPRINT_SOCKETS:
        v=obj.find_socket(label).get_editor_property("relative_location")
        actual.append([round(t,5) for t in (v.x,v.y,v.z)])
    if actual!=info["walls_cm"]:
        raise ValueError("Footprint")
    mesh=obj.get_static_mesh_description(0)
    seen=set()
    for i in range(mesh.get_vertex_instance_count()):
        vertex=u.VertexInstanceID()
        vertex.set_editor_property("id_value",i)
        uv=mesh.get_vertex_instance_uv(vertex,2)
        num=int(uv.x*256)
        if num:
            if abs(uv.y-record["openings"][str(num)]["seed"])>.001:
                raise ValueError(num)
            seen.add(num)
    if sorted(seen)!=info["windows"]:
        raise ValueError("Opening lost")
    return dict(bindings=result,walls_cm=actual,windows=sorted(seen),high_source=name)


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Isolated test project only")
    inputs={**check_importer(),**read(LOW/"checked.json"),**read(BUILD/"checked.json")}
    for p,want in inputs.items():
        if digest(Path(p))!=want:
            raise ValueError("Input changed "+p)
    sys.path.insert(0,str(IMPORTER))
    import asset_import as api
    if Path(api.__file__).resolve().parent!=IMPORTER:
        raise ValueError("Check importer")
    api.SCRATCH="/Game/Bench/Field/Timber/Check"
    editor=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    if not editor or not u.get_editor_subsystem(u.AssetEditorSubsystem):
        raise ValueError("Run in the off-screen editor with asset and mesh editing enabled")
    info=read(WORK/"base.json")["info"][KEY]
    low=read(LOW/(KEY+".json"))
    high=BUILD/(KEY+".fbx")
    dest=independent(COPY/GABLE,COPY)
    if digest(high)!=low["source_sha256"]:
        raise ValueError("Rebuild the corresponding proxy")
    saved=independent(TEST/"paired.json",TEST)
    if os.environ["TIMBER_MODE"]=="Reopen":
        before=read(saved)
        if digest(dest)!=before["sha256"]:
            raise ValueError("Changed after save")
        mesh=u.load_asset(info["bindings"]["asset"])
        if inspect(api,editor,mesh,info,low)!=before["description"]:
            raise ValueError("Reopened mesh differs")
        u.log("Verified Timber Reopen")
        return
    if os.environ["TIMBER_MODE"]!="Pair":
        raise ValueError("Unknown action")
    u.log("Timber import LOD0")
    obj=api.import_mesh(str(LOW/(KEY+".fbx")),"/Game/Environment/Buildings/Meshes",low,name=KEY,
                        nanite=False,vertex_colours=True)
    slots=list(obj.static_materials)
    for slot,path in zip(slots,info["bindings"]["materials"],strict=True):
        slot.set_editor_property("material_interface",u.load_asset(path))
    obj.set_editor_property("static_materials",slots)
    for label,corner in zip(api.FOOTPRINT_SOCKETS,info["walls_cm"],strict=True):
        if obj.find_socket(label):
            raise ValueError("Unexpected socket "+label)
        marker=u.StaticMeshSocket(outer=obj)
        marker.set_editor_property("socket_name",label)
        marker.set_editor_property("relative_location",u.Vector(*corner))
        obj.add_socket(marker)
    u.log("Timber attach high resolution")
    if not editor.import_nanite_hi_res_mesh(obj,str(high),False):
        raise ValueError("High-detail mesh was not attached")
    if not api.eal.save_loaded_asset(obj,False):
        raise ValueError("Could not save private test")
    result=inspect(api,editor,obj,info,low)
    saved.write_text(json.dumps(dict(description=result,sha256=digest(dest),inputs=inputs),indent=1))
    u.log("Verified Timber Pair "+str(result["bindings"]["triangles"]))


main()
