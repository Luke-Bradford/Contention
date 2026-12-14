"""Verify the long-bevel repair in a separate Unreal project and retain all opening IDs."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bloom_project import FIELD,HOUSES,GABLE,WORK as BLOOM,TRIAL as SOURCE,digest,independent,read
from verge_project import check_files
from rose_fit import IMPORTER,check_importer
WORK=FIELD/"Bevel"
TRIAL=WORK/"Trial"
BUILD=WORK/"Build"
DEST="Content/Bench/Field/Bevel"


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private bevel trial required")
    check_files(SOURCE,WORK,set(),DEST,False)
    independent(TRIAL/DEST,TRIAL)
    inputs={**check_importer(),**read(BUILD/"checked.json")}
    for file,sha in inputs.items():
        if digest(Path(file))!=sha:
            raise ValueError("Check "+file)
    sys.path.insert(0,str(IMPORTER))
    import asset_import as api
    if Path(api.__file__).resolve().parent!=IMPORTER:
        raise ValueError("Wrong importer")
    api.SCRATCH="/Game/Bench/Field/Bevel/Checked"
    records=read(BLOOM/"packages.json")
    result={}
    for key in HOUSES:
        name=Path(key).stem
        spec=read(BUILD/(name+".json"))
        prior=records["bindings"][key]
        folder="/Game/Bench/Field/Bevel/Reference"
        model=api.import_mesh(str(BUILD/(name+".fbx")),folder,spec,
                              name=name,nanite=False,vertex_colours=True)
        ns=model.get_editor_property("nanite_settings")
        ns.enabled=True
        if key==GABLE:
            # High-cost reference to isolate the automatic reduction step. Keep out of Battle.
            ns.set_editor_property("fallback_target",u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles",1.)
        model.set_editor_property("nanite_settings",ns)
        slots=list(model.static_materials)
        for slot,reference in zip(slots,prior["materials"],strict=True):
            material=u.load_asset(reference)
            if not material:
                raise ValueError("Missing "+reference)
            slot.set_editor_property("material_interface",material)
        model.set_editor_property("static_materials",slots)
        info=api.describe(model)
        if key==GABLE and info["triangles"]!=spec["triangles"]:
            raise ValueError("Reference reduction was active")
        for term in ("min_cm","max_cm","nanite","slots","materials"):
            if info[term]!=prior[term]:
                raise ValueError("Check "+term+" on "+key)
        desc=model.get_static_mesh_description(0)
        seen=set()
        for i in range(desc.get_vertex_instance_count()):
            v=u.VertexInstanceID()
            v.set_editor_property("id_value",i)
            point=desc.get_vertex_instance_uv(v,2)
            code=int(point.x*256)
            if code:
                if abs(point.y-spec["openings"][str(code)]["seed"])>.001:
                    raise ValueError("Changed seed")
                seen.add(code)
        if sorted(seen)!=records["windows"][key]:
            raise ValueError("Changed openings")
        if not api.eal.save_loaded_asset(model,False):
            raise ValueError("Check save")
        result[name]=dict(info=info,openings=sorted(seen),before=spec["before"],
            extra=spec["triangles"]-spec["previous_triangles"],
            sha256=digest(independent(TRIAL/DEST/"Reference"/(name+".uasset"),TRIAL)))
    (WORK/"result.json").write_text(json.dumps(result,indent=1))
    u.log("Verified both bevel imports")


main()
