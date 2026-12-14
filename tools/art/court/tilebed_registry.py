"""Unreal readback of the barn roof, saved packages and project dependencies."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tilebed_project import BARN, TRIAL,WORK,independent,digest,read


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private trial only")
    record=read(WORK/"packages.json")
    registry=u.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(True)
    registry.wait_for_completion()
    options=u.AssetRegistryDependencyOptions()
    for attr in ("include_hard_package_references","include_soft_package_references"):
        options.set_editor_property(attr,True)
    from tilebed_import import MODEL,load,metrics
    mesh=load(MODEL)
    info=metrics(mesh,u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem))
    saved=record["states"]["Laid"]
    if digest(TRIAL/BARN)!=saved["sha"] or info!={k:v for k,v in saved.items() if k!="sha"}:
        raise ValueError("Check reloaded roof "+str(info))
    mat=load(record["material"])
    if (not mat.get_editor_property("used_with_nanite") or
            not mat.get_editor_property("used_with_instanced_static_meshes")):
        raise ValueError("Check supported permutations")
    refs={k.split(".")[0] for k in info["slots"].values()}
    bound={str(k) for k in registry.get_dependencies(MODEL,options) if str(k).startswith("/Game/")}
    if refs!=bound:
        raise ValueError("Expected only the named slot materials "+str(refs^bound))
    root=record["material"].split(".")[0]
    textures={str(k) for k in registry.get_dependencies(root,options) if str(k).startswith("/Game/")}
    files={}
    for path in textures|refs|{MODEL}:
        rel="Content/"+path[6:]+".uasset"
        files[rel]=digest(independent(TRIAL/rel,TRIAL))
    graph={MODEL:sorted(refs),root:sorted(textures)}
    result=dict(files=files,graph=graph,packages=digest(WORK/"packages.json"),metrics=info)
    independent(WORK/"registry.json",WORK).write_text(json.dumps(result,indent=1))
    u.log("Verified tilebed package graph")


main()
