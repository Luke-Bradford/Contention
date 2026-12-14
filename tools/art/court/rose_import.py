"""Import the house into Rose/Trial only. The sealed Timber game remains the reference."""
from pathlib import Path
import json
import sys
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_fit import IMPORTER,check_importer,handoff
PINNED=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c
import village_glass
from rose_house import LAYERS
from rose_project import TRIAL,BUILD,WORK,DEST,MESH,SITE,NAME,SURVEY,independent,digest,read

c.ROOT="/Game/"+DEST.removeprefix("Content/")
api.SCRATCH=c.ROOT+"/Checked"


def save(asset):
    if not c.LIB.save_loaded_asset(asset,False):
        raise RuntimeError(asset.get_path_name())


def chart(tag):
    asset=c.ingest(BUILD/(tag+".png"),"T_"+tag)
    c.rig.setp(asset,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
               address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
    save(asset)
    return asset


def material(slot,charts):
    if slot=="Glass":
        return village_glass.instance(c.ROOT,village_glass.glass(c.ROOT),"Rose",0.)
    scan,span,roughness,metal=LAYERS[slot]
    name="Rose_"+slot
    c.block.SURFACES[name]=(None,span,(1,1,1),roughness,metal)

    def build(_,maps,g,col,rough):
        def sample(source,channel,uv):
            path=f"/Game/Bench/Court/Proof/T_{source}_{channel}"
            asset=u.load_asset(path)
            if not asset:
                raise ValueError(path)
            sampler={"NormalDX":c.ST.SAMPLERTYPE_NORMAL,"Roughness":c.ST.SAMPLERTYPE_MASKS,
                     "Color":c.ST.SAMPLERTYPE_COLOR}[channel]
            return g.tex("Rose"+source+channel,sampler,asset,uv),"R" if channel=="Roughness" else "RGB"
        uv=g.n(u.MaterialExpressionTextureCoordinate),""
        stone=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
        tint=g.n(u.MaterialExpressionVertexColor),""
        raw=sample(scan,"Color",uv)
        normal=sample(scan,"NormalDX",uv)
        r=g.mul(rough,sample(scan,"Roughness",uv))
        if slot in ("Clay","Lime","Mineral","Brick","Oak"):
            r=g.add(.564,g.mul(.408,r))
        if slot=="Lime":
            coat=g.tex("Coat",c.ST.SAMPLERTYPE_MASKS,charts["Coat"],stone)
            fade=g.sat(g.add(.27,g.mul((coat,"R"),1.91)))
            second=g.mul(stone,17.23)
            raw=g.lerp(raw,sample("Plaster002","Color",second),fade)
            normal=g.lerp(normal,sample("Plaster002","NormalDX",second),fade)
        flat=g.vec("Flat",(0,0,1,1))
        normal=g.lerp(flat,normal,.41 if slot=="Lime" else .66)
        if not c.MEL.connect_material_property(*normal,c.MP.MP_NORMAL):
            raise ValueError("Normal "+slot)
        body=g.lerp(tint,g.mul(raw,tint),.86 if slot in ("Brick","Lime","Oak") else .572)
        if slot=="Lime":
            body=g.lerp(body,sample("Plaster002","Color",uv),g.mul((coat,"R"),.38))
            body=g.lerp(body,sample("Concrete042A","Color",uv),(coat,"G"))
            core=g.mul(sample("Bricks105","Color",g.mul(stone,29.)),g.vec("Core",(.672,.411,.283,1)))
            body=g.lerp(body,core,(coat,"B"))
        if slot in ("Lime","Mineral","Enamel"):
            rain=g.tex("Water",c.ST.SAMPLERTYPE_MASKS,charts["Rain"],stone)
            body=g.lerp(body,g.vec("Silt",(.04,.032,.019,1)),g.mul((rain,"R"),.694))
            body=g.lerp(body,g.vec("Algae",(.041,.048,.024,1)),g.mul((rain,"G"),.731))
        return body,r
    return c.material(name,{},build)


def verify_ids(mesh,record):
    desc=mesh.get_static_mesh_description(0)
    ids=set()
    for i in range(desc.get_vertex_instance_count()):
        v=u.VertexInstanceID()
        v.set_editor_property("id_value",i)
        coord=desc.get_vertex_instance_uv(v,2)
        number=int(coord.x*256)
        if not number:
            continue
        pane=record["openings"][str(number)]
        if abs(coord.y-pane["seed"])>.001:
            raise ValueError("Household "+str(number))
        ids.add(str(number))
    if ids!=set(record["openings"]):
        raise ValueError("Opening identity lost")
    return sorted(map(int,ids))


def footprint(mesh,walls):
    # Use the surveyed wall bounds relative to the polygon area centroid.
    # A width/length pair gives symmetric markers on the wrong centre here.
    actual=[]
    for name,xyz in zip(api.FOOTPRINT_SOCKETS,walls,strict=True):
        if mesh.find_socket(name):
            raise ValueError("Unexpected existing marker "+name)
        mark=u.StaticMeshSocket(outer=mesh)
        mark.set_editor_property("socket_name",name)
        mark.set_editor_property("relative_location",u.Vector(*xyz))
        mesh.add_socket(mark)
        point=mesh.find_socket(name).get_editor_property("relative_location")
        actual.append([point.x,point.y,point.z])
        if max(abs(a-b) for a,b in zip(actual[-1],xyz))>.01:
            raise ValueError("Incorrect corner "+name)
    return actual


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Expected Rose/Trial")
    independent(TRIAL/MESH,TRIAL)
    independent(TRIAL/DEST,TRIAL)
    sources=read(BUILD/"checked.json")
    for p,sha in sources.items():
        if digest(Path(p))!=sha:
            raise ValueError("Rebuild "+p)
    record,walls=handoff(read(BUILD/(NAME+".json")))
    if Path(api.__file__).resolve().parent!=IMPORTER or Path(api.rules.__file__).resolve().parent!=IMPORTER:
        raise ValueError("Expected approved Battle importer")
    sources.update(PINNED)
    if (record["name"]!=NAME or record["building_id"]!=SITE or len(record["openings"])!=29 or
        record["source_sha256"]!=read(SURVEY/"walls.json")["source"]):
        raise ValueError("Check building identity")
    charts={key:chart(key) for key in ("Rain","Coat")}
    mats={s:material(s,charts) for s in record["slots"]}
    mesh=api.import_mesh(str(BUILD/(NAME+".fbx")),"/Game/Environment/Buildings/Meshes",record,
                         name=NAME,nanite=True,vertex_colours=True)
    bindings=list(mesh.static_materials)
    for entry in bindings:
        entry.set_editor_property("material_interface",mats[str(entry.material_slot_name)])
    mesh.set_editor_property("static_materials",bindings)
    ids=verify_ids(mesh,record)
    points=footprint(mesh,walls)
    save(mesh)
    actual=api.describe(mesh)
    if (actual["materials"]!=[mats[s].get_path_name() for s in record["slots"]] or
        not mesh.get_editor_property("nanite_settings").get_editor_property("enabled")):
        raise RuntimeError("Incorrect Rose bindings")
    files={MESH:digest(TRIAL/MESH)}
    for path in (TRIAL/DEST).rglob("*"):
        if path.is_file():
            files[path.relative_to(TRIAL).as_posix()]=digest(independent(path,TRIAL))
    for p in (BUILD/"checked.json",HERE/"rose_fit.py",HERE/"rose_import.py",HERE/"village_glass.py",HERE/"import_court.py"):
        sources[str(p)]=digest(p)
    (WORK/"packages.json").write_text(json.dumps(dict(files=files,sources=sources,bindings=actual,windows=ids,walls_cm=points),indent=1))
    u.log("Verified Rose materials and 29 window IDs")


main()
