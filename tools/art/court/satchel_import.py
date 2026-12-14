"""Install one shared material and a second instance on already imported Battle bodies."""
from pathlib import Path
import sys,json
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from satchel_project import TRIAL,REPORT,PARENT,CLOTH,CLOTH2,BODY,DEST,variants,MESH,base,survey,inputs,code,digest,independent
import import_court as c
mel,lib=c.MEL,c.LIB
skel=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def path(k):return "/Game/"+k[8:-7]


def save(item):
    if not lib.save_loaded_asset(item,False):raise ValueError(item.get_path_name())


def slots(mesh):
    return {str(s.get_editor_property("material_slot_name")):s.get_editor_property("material_interface")
            for s in mesh.get_editor_property("materials")}


def body(mesh):
    return (skel.get_lod_count(mesh),mesh.get_editor_property("skeleton"),mesh.get_editor_property("physics_asset"))


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:raise ValueError("Private project only")
    if REPORT.exists() or lib.does_asset_exist(path(CLOTH2)):raise ValueError("Fresh import required")
    mesh=u.load_asset(path(BODY))
    first=u.load_asset(path(variants(1)[1]))
    parent=u.load_asset(path(PARENT))
    before=body(mesh)
    old=slots(mesh)
    if set(old)!={"Face","Kit"} or old["Kit"]!=u.load_asset(path(CLOTH)) or before[0]!=3:raise ValueError(old)
    if first.get_editor_property("parent")!=parent or slots(u.load_asset(path(MESH[1])))["Kit"]!=first:
        raise ValueError("Recheck first role")
    node=mel.get_material_property_input_node(parent,u.MaterialProperty.MP_BASE_COLOR)
    if node.get_editor_property("code").replace("\r","").strip()!=base.code().strip():raise ValueError("Unexpected starting code")
    pins=list(node.get_editor_property("inputs"))
    names=[str(i.get_editor_property("input_name")) for i in pins]
    if names!=["Cloth","Layout","RestCm","Bolt","RollDye","Bleach","Damp","Soil","ClothTone"]:
        raise ValueError(names)
    extra=u.CustomInput()
    extra.set_editor_property("input_name","BagRise")
    node.set_editor_property("inputs",pins+[extra])
    node.set_editor_property("code",code())
    g=c.G(parent)
    offset=g.n(u.MaterialExpressionScalarParameter,parameter_name="PocketRiseCm",default_value=0.)
    g.link(offset,"",node,"BagRise")
    mel.recompile_material(parent)
    save(parent)
    lib.make_directory("/Game/"+DEST[8:])
    second=lib.duplicate_asset(path(variants(1)[1]),path(CLOTH2))
    if not second or second.get_editor_property("parent")!=parent:raise ValueError("Shared parent")
    rise=survey()
    mel.set_material_instance_scalar_parameter_value(second,"PocketRiseCm",rise)
    mel.update_material_instance(second)
    for item,cm in ((first,0.),(second,rise)):
        for key in ("BaseColor","Normal","ORM"):
            tex=mel.get_material_instance_texture_parameter_value
            if tex(item,key)!=tex(old["Kit"],key) or not tex(item,key):raise ValueError(key)
        for key,expected in (("Brightness",1.),("PocketRiseCm",cm)):
            if abs(mel.get_material_instance_scalar_parameter_value(item,key)-expected)>.0001:raise ValueError(key)
    save(second)
    materials=list(mesh.get_editor_property("materials"))
    slot,=[s for s in materials if str(s.get_editor_property("material_slot_name"))=="Kit"]
    slot.set_editor_property("material_interface",second)
    mesh.set_editor_property("materials",materials)
    now=slots(mesh)
    if body(mesh)!=before or now["Kit"]!=second or now["Face"]!=old["Face"]:raise ValueError("Changed geometry or face")
    save(mesh)
    result=dict(inputs=inputs(),role=2,rise=rise,lods=before[0],face=[v["Face"].get_path_name() for v in (old,now)],
                files={k:digest(TRIAL/k) for k in (PARENT,BODY,CLOTH2)})
    independent(REPORT,TRIAL.parent.parent).write_text(json.dumps(result,indent=1))
    u.log("Verified second EDP canvas")


main()
