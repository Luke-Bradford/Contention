"""Restore the two intact inserts and let the engine render real clouds on the test street."""
import json
from pathlib import Path
import sys
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
import level_rig
from day_project import read,street,independent,COPY,INDEX,WORK,LEVEL,SKY,digest

EDITOR=u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS=u.get_editor_subsystem(u.EditorActorSubsystem)
MAP="/Game/Maps/BenchmarkCourtWorks"
MAT="/Game/Bench/Court/Daylight/MI_BrokenCloud"
MEL=u.MaterialEditingLibrary


def cloud_material():
    base=u.load_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst")
    names=MEL.get_scalar_parameter_names(base)
    defaults={str(k):MEL.get_material_instance_scalar_parameter_value(base,k) for k in names}
    u.log("Cloud material defaults "+str(defaults))
    mat=(u.load_asset(MAT) if u.EditorAssetLibrary.does_asset_exist(MAT) else
         u.AssetToolsHelpers.get_asset_tools().create_asset("MI_BrokenCloud",MAT.rsplit("/",1)[0],
             u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew()))
    MEL.set_material_instance_parent(mat,base)
    for key,value in {"Cloud_GlobalCoverage":.115,"Cloud_GlobalDensity":.007,
                      "Layout_CloudGlobalScale":106.0}.items():
        MEL.set_material_instance_scalar_parameter_value(mat,key,value)
        if abs(MEL.get_material_instance_scalar_parameter_value(mat,key)-value)>.001:
            raise ValueError(key)
    MEL.update_material_instance(mat)
    u.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def scene():
    items=[]
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor,u.StaticMeshActor):
            p=actor.get_actor_location()
            r=actor.get_actor_rotation()
            s=actor.get_actor_scale3d()
            comp=actor.static_mesh_component
            items.append([comp.static_mesh.get_path_name(),
                [round(v,4) for v in (p.x,p.y,p.z,r.roll,r.pitch,r.yaw,s.x,s.y,s.z)],
                [comp.get_material(i).get_path_name() for i in range(comp.get_num_materials())]])
    return sorted(items)


def clouds():
    return [a for a in ACTORS.get_all_level_actors() if isinstance(a,u.VolumetricCloud)]


def run():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Use only the private daylight project")
    path=independent(COPY/LEVEL,COPY)
    intact=read(street.WORK/"Fronts/report.json")
    expected=sorted(intact["fixed"]+list(intact["target"].values()))
    if digest(path)!=read(INDEX)["files"][LEVEL][0] or not EDITOR.load_level(MAP) or clouds():
        raise ValueError("Unexpected input street")
    for actor in ACTORS.get_all_level_actors():
        if isinstance(actor,u.StaticMeshActor):
            c=actor.static_mesh_component
            name=c.static_mesh.get_name()
            if name in ("SM_Flat30_8_Lost","SM_Flat30_17_Lost"):
                c.set_static_mesh(u.load_asset(intact["target"][name[:-4]+"Whole"][0]))
    mat=cloud_material()
    sky=level_rig.spawn(u.VolumetricCloud).get_component_by_class(u.VolumetricCloudComponent)
    sky.set_material(mat)
    if scene()!=expected or len(clouds())!=1:
        raise ValueError("Intact street or cloud layer missing")
    level_rig.save_level(MAP)
    if not EDITOR.load_level(MAP) or scene()!=expected or len(clouds())!=1:
        raise ValueError("Street changed on reload")
    if clouds()[0].get_component_by_class(u.VolumetricCloudComponent).get_editor_property("material")!=mat:
        raise ValueError("Missing cloud material")
    info=dict(script=digest(Path(__file__)),map=digest(path),meshes=scene(),clouds=len(clouds()),
              sky=digest(independent(COPY/SKY,COPY)))
    if not EDITOR.load_level("/Game/Maps/Battle"):
        raise ValueError("Missing Battle level")
    info["battleClouds"]=len(clouds())
    independent(WORK/"street.json",WORK).write_text(json.dumps(info,indent=1))
    u.log("Checked both daylight maps")


run()
