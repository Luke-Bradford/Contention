"""Unreal readback of the saved packages, sockets and project dependencies."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fall_project import SITES,TRIAL,WORK,independent,digest,read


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
    roots=[]
    for key in SITES:
        info=record["info"][key]
        asset=info["bindings"]["asset"]
        roots.append(asset.split(".")[0])
        mesh=u.load_asset(asset)
        if not isinstance(mesh,u.StaticMesh):
            raise ValueError("Check saved mesh "+key)
        mats=[s.material_interface.get_path_name() for s in mesh.static_materials]
        if info["bindings"]["materials"]!=mats:
            raise ValueError("Unexpected binding "+key)
        for label,want in zip(("Footprint_Min","Footprint_Max"),info["walls_cm"],strict=True):
            v=mesh.find_socket(label).get_editor_property("relative_location")
            if [round(t,5) for t in (v.x,v.y,v.z)]!=want:
                raise ValueError("Missing wall corner "+key)
    links={}
    todo=roots.copy()
    while todo:
        path=todo.pop()
        if path in links:
            continue
        if path not in roots and not path.startswith("/Game/Bench/"):
            raise ValueError("Inspect additional dependency "+path)
        deps=registry.get_dependencies(path,options)
        if deps is None:
            raise ValueError("Unregistered "+path)
        paths=sorted(set(str(k) for k in deps if str(k).startswith("/Game/")))
        links[path]=paths
        todo.extend(paths)
    for key,root in zip(SITES,roots,strict=True):
        mats=record["info"][key]["bindings"]["materials"]
        if set(links[root])!={p.split(".")[0] for p in mats}:
            raise ValueError("Check direct references for "+key)
    hashes={}
    for k in sorted(links):
        rel="Content/"+k.removeprefix("/Game/")+".uasset"
        hashes[rel]=digest(independent(TRIAL/rel,TRIAL))
    out=dict(packages=digest(WORK/"packages.json"),graph=links,files=hashes)
    independent(WORK/"registry.json",WORK).write_text(json.dumps(out,indent=1))
    u.log("Verified Fall package graph "+str(len(links)))


main()
