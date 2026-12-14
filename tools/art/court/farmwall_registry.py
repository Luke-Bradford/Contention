"""Unreal readback of the farm wall materials, saved packages and project dependencies."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from farmwall_project import TRIAL,WORK,independent,digest,read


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
    roots=sorted(record["parents"])
    for path,parent in record["parents"].items():
        mat=u.load_asset(path)
        if mat.get_editor_property("parent").get_path_name().split(".")[0]!=parent:
            raise ValueError("Check "+path)
    links={}
    todo=roots.copy()
    while todo:
        path=todo.pop()
        if path in links:
            continue
        if path not in roots and not path.startswith(("/Game/Bench/","/Game/Environment/Dressing/Textures/")):
            raise ValueError("Inspect additional dependency "+path)
        deps=registry.get_dependencies(path,options)
        if deps is None:
            raise ValueError("Unregistered "+path)
        paths=sorted(set(str(k) for k in deps if str(k).startswith("/Game/")))
        links[path]=paths
        todo.extend(paths)
    for path,parent in record["parents"].items():
        deps=links[parent]
        if (parent not in links[path] or not all(any(d.startswith("/Game/Bench/Field/Farmwall/T_Farm"+s+"_") for d in deps)
                                               for s in ("Stone","Relief"))):
            raise ValueError("Inspect saved parent")
    hashes={}
    for k in sorted(links):
        rel="Content/"+k.removeprefix("/Game/")+".uasset"
        hashes[rel]=digest(independent(TRIAL/rel,TRIAL))
    out=dict(packages=digest(WORK/"packages.json"),graph=links,files=hashes)
    independent(WORK/"registry.json",WORK).write_text(json.dumps(out,indent=1))
    u.log("Verified farmwall package graph "+str(len(links)))


main()
