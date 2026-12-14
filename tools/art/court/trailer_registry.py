"""Unreal readback of the trailer profiles, saved packages and project dependencies."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from trailer_project import NAMES,TRIAL,WORK,independent,digest,read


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
    for key in NAMES:
        info=record["models"][key]
        asset=info["mesh"]["asset"]
        roots.append(asset.split(".")[0])
        mesh=u.load_asset(asset)
        if not isinstance(mesh,u.StaticMesh):
            raise ValueError("Check saved mesh "+key)
        mats=[s.material_interface.get_path_name() for s in mesh.static_materials]
        if info["mesh"]["materials"]!=mats:
            raise ValueError("Unexpected binding "+key)
        for slot in mesh.static_materials:
            if not slot.material_interface.get_editor_property("used_with_instanced_static_meshes"):
                raise ValueError("Missing instanced shader "+slot.material_interface.get_name())
        if mesh.get_num_triangles(0)!=info["mesh"]["triangles"] or mesh.get_editor_property("nanite_settings").enabled:
            raise ValueError("Check triangle readback "+key)
        agg=mesh.get_editor_property("body_setup").get_editor_property("agg_geom")
        if any(len(agg.get_editor_property(s+"_elems")) for s in ("convex","box","sphere","sphyl")):
            raise ValueError("Stale collision on "+key)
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
    for key,root in zip(NAMES,roots,strict=True):
        mats=record["models"][key]["mesh"]["materials"]
        if set(links[root])!={p.split(".")[0] for p in mats}:
            raise ValueError("Check direct references for "+key)
    hashes={}
    for k in sorted(links):
        rel="Content/"+k.removeprefix("/Game/")+".uasset"
        hashes[rel]=digest(independent(TRIAL/rel,TRIAL))
    out=dict(packages=digest(WORK/"packages.json"),graph=links,files=hashes)
    independent(WORK/"registry.json",WORK).write_text(json.dumps(out,indent=1))
    u.log("Verified trailer package graph "+str(len(links)))


main()
