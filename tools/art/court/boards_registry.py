"""Unreal readback of the new barn parent, saved packages and project dependencies."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from boards_project import BARN,SLOT,TRIAL,WORK,independent,digest,read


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
    obj=u.load_asset(record["slot"])
    model=u.load_asset("/Game/"+BARN[8:-7])
    parent=obj.get_editor_property("parent")
    if (parent.get_path_name()!=record["parent"] or not parent.get_editor_property("used_with_nanite")
            or not parent.get_editor_property("used_with_instanced_static_meshes")
            or [s.material_interface for s in model.static_materials].count(obj)!=1):
        raise ValueError("Unexpected timber binding")
    roots=[record["slot"].split(".")[0]]
    links={}
    todo=roots.copy()
    while todo:
        path=todo.pop()
        if path in links:
            continue
        if path not in roots and not path.startswith(("/Game/Bench/","/Game/Environment/Buildings/Textures/")):
            raise ValueError("Inspect additional dependency "+path)
        deps=registry.get_dependencies(path,options)
        if deps is None:
            raise ValueError("Unregistered "+path)
        paths=sorted(set(str(k) for k in deps if str(k).startswith("/Game/")))
        links[path]=paths
        todo.extend(paths)
    if record["parent"].split(".")[0] not in links[roots[0]]:
        raise ValueError("Inspect saved parent")
    hashes={}
    for k in sorted(links):
        rel="Content/"+k.removeprefix("/Game/")+".uasset"
        hashes[rel]=digest(independent(TRIAL/rel,TRIAL))
    out=dict(packages=digest(WORK/"packages.json"),graph=links,files=hashes)
    independent(WORK/"registry.json",WORK).write_text(json.dumps(out,indent=1))
    u.log("Verified boards package graph "+str(len(links)))


main()
