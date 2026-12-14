"""Unreal readback of the yard and spare wheel, saved packages and project dependencies."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from apron_project import TRIAL,WORK,independent,digest,read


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
    bindings={}
    tools=u.new_object(u.StaticMeshEditorSubsystem)
    for key in ("ground","wheel"):
        info=record[key]
        name=info["mesh"]["asset"].split(".")[1]
        asset=info["mesh"]["asset"]
        roots.append(asset.split(".")[0])
        mesh=u.load_asset(asset)
        if not isinstance(mesh,u.StaticMesh):
            raise ValueError("Check saved mesh "+name)
        mats=[s.material_interface.get_path_name() for s in mesh.static_materials]
        if info["mesh"]["materials"]!=mats:
            raise ValueError("Unexpected binding "+name)
        for slot in mesh.static_materials:
            if key=='wheel' and not slot.material_interface.get_editor_property("used_with_instanced_static_meshes"):
                raise ValueError("Missing instanced shader "+slot.material_interface.get_name())
        if mesh.get_num_triangles(0)!=info["mesh"]["triangles"] or mesh.get_editor_property("nanite_settings").enabled:
            raise ValueError("Check triangle readback "+name)
        agg=mesh.get_editor_property("body_setup").get_editor_property("agg_geom")
        if any(len(agg.get_editor_property(s+"_elems")) for s in ("convex","box","sphere","sphyl")):
            raise ValueError("Stale collision on "+name)
        if (mesh.get_num_lods()!=1 or mesh.get_num_sections(0)!=2 or
            tools.get_num_uv_channels(mesh,0)!=(2 if key=="wheel" else 1) or
            not tools.get_lod_build_settings(mesh,0).get_editor_property("use_full_precision_u_vs")):
            raise ValueError("Check saved UVs and sections on "+name)
        for slot in mesh.static_materials:
            label=str(slot.material_slot_name)
            material=slot.material_interface
            if ((material.get_editor_property("blend_mode")==u.BlendMode.BLEND_MASKED)!=(label in ("Wheel","Silt"))
                or (label=="Stubble" and not material.get_editor_property("two_sided"))):
                raise ValueError("Check material "+label)
        bindings[roots[-1]]={p.split(".")[0] for p in mats}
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
    if any(set(links[k])!=v for k,v in bindings.items()):
        raise ValueError("Check apron references")
    hashes={}
    for k in sorted(links):
        rel="Content/"+k.removeprefix("/Game/")+".uasset"
        hashes[rel]=digest(independent(TRIAL/rel,TRIAL))
    out=dict(packages=digest(WORK/"packages.json"),graph=links,files=hashes)
    independent(WORK/"registry.json",WORK).write_text(json.dumps(out,indent=1))
    u.log("Verified apron package graph "+str(len(links)))


main()
