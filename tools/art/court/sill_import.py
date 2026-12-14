"""Check three decorative components in an isolated copy. No actors are placed."""
import json,re,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_project import WORK,read,digest
from rose_fit import IMPORTER,check_importer
pins=check_importer()
sys.path.insert(0,str(IMPORTER))
import asset_import as api
import import_court as c

ROOT=WORK/"Sills"
OUT=ROOT/"Check"
DEST="/Game/Bench/Field/Sills/Distance"
DIST=ROOT/"Distance"
c.ROOT=DEST


def material():
    def finish(name,maps,g,colour,rough):
        return g.mul((g.n(u.MaterialExpressionVertexColor),""),colour),rough
    c.block.SURFACES["SillTint"]=(None,1.,(1.,1.,1.),.77,0.)
    obj=c.material("SillTint",{},finish)
    obj.set_editor_property("two_sided",True)
    c.MEL.recompile_material(obj)
    if not c.LIB.save_loaded_asset(obj,False):
        raise ValueError("Could not save the shared plant material")
    return obj


def inspect(mesh,r,mat):
    desc=mesh.get_static_mesh_description(0)
    api.check_against_record(mesh,api.rules.check_record(r))
    info=api.describe(mesh)
    body=mesh.get_editor_property("body_setup")
    agg=body.get_editor_property("agg_geom")
    info["hulls"]=sum(len(agg.get_editor_property(s+"_elems")) for s in ("convex","box","sphere","sphyl"))
    if (info["materials"]!=[mat.get_path_name()] or not mat.get_editor_property("two_sided")
        or info["hulls"]!=0 or info["nanite"]):
        raise ValueError("Unexpected material or collision "+str(info))
    # This engine build exposes positions and UVs on StaticMeshDescription,
    # but no vertex colour getter. Inspect the rendered LOD in an ASCII FBX.
    options=u.FbxExportOption()
    c.rig.setp(options,ascii=True,vertex_color=True,collision=False,level_of_detail=False,export_source_mesh=False)
    task=u.AssetExportTask()
    path=OUT/(r["name"]+".fbx")
    c.rig.setp(task,object=mesh,automated=True,prompt=False,replace_identical=True,filename=str(path),options=options)
    if not u.Exporter.run_asset_export_task(task):
        raise ValueError("Could not export "+r["name"])
    values=re.search(r"\bColors:\s*\*(\d+)\s*\{\s*a:\s*([^}]+)",path.read_text(encoding="utf8",errors="replace"))
    if not values:
        raise ValueError("Missing FBX colours")
    data=[float(x) for x in values[2].split(",") if x.strip()]
    if len(data)!=int(values[1]) or len(data)%4 or desc.get_vertex_instance_count()==0:
        raise ValueError("Invalid FBX colour stream")
    tints=set(zip(data[::4],data[1::4],data[2::4]))
    info["colours"]=len(tints)
    u.log("Sill readback "+str(info))
    if len(tints)<10 or info["triangles"]!=r["triangles"]:
        raise ValueError("Check triangles or vertex colours "+r["name"])
    return info


def main():
    if (Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=OUT/"Trial"
        or Path(api.__file__).resolve().parent!=IMPORTER):
        raise ValueError("Expected the isolated plant check project")
    probe=u.SystemLibrary.get_command_line().lower().find("-sillreadback")>=0
    data=read(DIST/"components.json")
    if digest(HERE/"sill_export.py")!=data["script"] or digest(ROOT/"RoseDistance.blend")!=data["source"]:
        raise ValueError("Check the source models")
    mat=u.load_asset(DEST+"/M_Court_SillTint") if probe else material()
    records={}
    for k,r in data["components"].items():
        path=DIST/r["file"]
        if digest(path)!=r["sha256"] or read(path.with_suffix(".json"))!=r:
            raise ValueError("Changed component "+k)
        if probe:
            mesh=u.load_asset(DEST+"/"+r["name"])
        else:
            # The building preset automatically generates a blocking body.
            # These are small decorative meshes, turn that off before import.
            ui=u.FbxImportUI()
            c.rig.setp(ui,import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,
                       import_animations=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH)
            c.rig.setp(ui.static_mesh_import_data,combine_meshes=True,generate_lightmap_u_vs=False,
                       auto_generate_collision=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
                       vertex_color_import_option=u.VertexColorImportOption.REPLACE)
            mesh=api._import_once(str(path),DEST,r["name"],ui)
            api.check_against_record(mesh,api.rules.check_record(r))
            slots=list(mesh.static_materials)
            slots[0].set_editor_property("material_interface",mat)
            mesh.set_editor_property("static_materials",slots)
            if not c.LIB.save_loaded_asset(mesh,False):
                raise ValueError("Failed to save "+k)
        records[k]=inspect(mesh,r,mat)
    folder=OUT/"Trial/Content"/DEST.removeprefix("/Game/")
    packages={p.name:digest(p) for p in folder.glob("*.uasset")}
    if len(packages)!=4:
        raise ValueError("Unexpected component package count")
    report=dict(bindings=records,files=packages,manifest=digest(DIST/"components.json"),importer=pins,
        script=digest(Path(__file__)))
    if probe and read(OUT/"Import.json")!=report:
        raise ValueError("Different after restart")
    title="Readback" if probe else "Import"
    (OUT/(title+".json")).write_text(json.dumps(report,indent=1))
    u.log("Verified three sill models "+title)


main()
