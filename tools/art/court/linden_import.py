"""Import the house by the barn into the independent Linden/Trial project only."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from linden_project import SITE,NAME,MESH,WORK,BUILD,DEST,TRIAL,PRIOR,digest,read,independent
from rose_fit import IMPORTER,check_importer,corners
pinned=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c

c.ROOT="/Game/"+DEST.removeprefix("Content/")
api.SCRATCH=c.ROOT+"/Checked"


def save(asset):
    if not c.LIB.save_loaded_asset(asset,False):
        raise ValueError(asset.get_path_name())


def paint(key):
    tex=c.ingest(BUILD/(key+".png"),"T_Linden_"+key)
    c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
               address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
    save(tex)
    return tex


def bindings(charts):
    base=read(PRIOR/"packages.json")["bindings"]
    result={}
    for slot,path in zip(base["slots"],base["materials"],strict=True):
        mat=u.load_asset(path)
        if not mat:
            raise ValueError(path)
        if slot in ("Lime","Enamel","Mineral"):
            key="MI_Linden_"+slot
            dest=c.ROOT+"/"+key
            mi=u.load_asset(dest) if c.LIB.does_asset_exist(dest) else c.TOOLS.create_asset(
                key,c.ROOT,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
            c.MEL.set_material_instance_parent(mi,mat)
            fields={"Water":charts["Rain"]}
            if slot=="Lime":
                fields["Coat"]=charts["Coat"]
            for k,v in fields.items():
                c.MEL.set_material_instance_texture_parameter_value(mi,k,v)
            c.MEL.update_material_instance(mi)
            for k,v in fields.items():
                if c.MEL.get_material_instance_texture_parameter_value(mi,k)!=v:
                    raise ValueError("Missing local texture "+slot+"/"+k)
            save(mi)
            mat=mi
        result[slot]=mat
    return result


def main():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL or
        Path(api.__file__).resolve().parent!=IMPORTER or Path(api.rules.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Use the isolated Linden project and pinned importer")
    independent(TRIAL/MESH,TRIAL)
    independent(TRIAL/DEST,TRIAL)
    signed=read(BUILD/"checked.json")
    for path,expected in signed.items():
        if digest(Path(path))!=expected:
            raise ValueError("Stale source "+path)
    polygon=next(b["polygon"] for b in read(TRIAL/"data/maps/greybox_01/map.json")["features"] if b["id"]==SITE)
    rec=read(BUILD/(NAME+".json"))
    if (rec["polygon_map_m"]!=polygon or rec["building_id"]!=SITE or rec["name"]!=NAME
        or len(rec["openings"])!=31 or "footprint_m" in rec):
        raise ValueError("Inspect measured plot")
    limits=corners(polygon,rec["centroid_map_m"])
    mats=bindings({k:paint(k) for k in ("Rain","Coat")})
    mesh=api.import_mesh(str(BUILD/(NAME+".fbx")),"/Game/Environment/Buildings/Meshes",rec,
                         name=NAME,nanite=True,vertex_colours=True)
    slots=list(mesh.static_materials)
    for entry in slots:
        entry.set_editor_property("material_interface",mats[str(entry.material_slot_name)])
    mesh.set_editor_property("static_materials",slots)
    desc=mesh.get_static_mesh_description(0)
    ids=set()
    for i in range(desc.get_vertex_instance_count()):
        v=u.VertexInstanceID()
        v.set_editor_property("id_value",i)
        tex=desc.get_vertex_instance_uv(v,2)
        address=int(tex.x*256)
        if address:
            if abs(tex.y-rec["openings"][str(address)]["seed"])>.001:
                raise ValueError("Unexpected room seed")
            ids.add(str(address))
    if ids!=rec["openings"].keys():
        raise ValueError("Lost glazing IDs")
    points=[]
    for label,xyz in zip(api.FOOTPRINT_SOCKETS,limits,strict=True):
        if mesh.find_socket(label):
            raise ValueError("Old footprint")
        socket=u.StaticMeshSocket(outer=mesh)
        c.rig.setp(socket,socket_name=label,relative_location=u.Vector(*xyz))
        mesh.add_socket(socket)
        p=mesh.find_socket(label).get_editor_property("relative_location")
        points.append([p.x,p.y,p.z])
        if any(abs(a-b)>.01 for a,b in zip(points[-1],xyz)):
            raise ValueError("Wall bounds moved")
    save(mesh)
    details=api.describe(mesh)
    if not details["nanite"] or details["materials"]!=[mats[k].get_path_name() for k in rec["slots"]]:
        raise ValueError("Inspect Linden materials")
    paths=[TRIAL/MESH]+[file for file in (TRIAL/DEST).rglob("*") if file.is_file()]
    packages={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL)) for p in paths}
    sources={**signed,**pinned}
    for p in (BUILD/"checked.json",PRIOR/"packages.json",HERE/"rose_fit.py",HERE/"linden_import.py",HERE/"import_court.py"):
        sources[str(p)]=digest(p)
    record=dict(files=packages,sources=sources,bindings=details,windows=sorted(map(int,ids)),walls_cm=points)
    (WORK/"packages.json").write_text(json.dumps(record,indent=1))
    u.log("Verified Linden materials and 31 window IDs")


main()
