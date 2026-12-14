"""Keep all surface properties except sampled fabric colour. No geometry, skeleton or animation work."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from twill_project import (WORK,roles,inputs,shader,MESH,variants,DEST,PARENT,CLOTH,ATLAS,independent,digest)
import import_court as c

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in ("Trace","Fabric") or TRIAL!=WORK/MODE/"Trial":raise ValueError("Private EDP material only")
MEL,LIB=c.MEL,c.LIB
SKEL=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def asset(key):return "/Game/"+key[8:-7]


def clone(src,key):
    if LIB.does_asset_exist(asset(key)):raise ValueError(key)
    item=LIB.duplicate_asset(asset(src),asset(key))
    if not item or item.get_path_name().split(".")[0]!=asset(key):raise ValueError(key)
    return item


def save(item):
    if not LIB.save_loaded_asset(item,False):raise ValueError(item.get_name())


def surface(parent,idx):
    g=c.G(parent)
    out=u.MaterialProperty.MP_BASE_COLOR
    base=MEL.get_material_property_input_node(parent,out)
    if not isinstance(base,u.MaterialExpressionMultiply):raise ValueError("Recheck kit graph")
    pins=dict(Cloth=(base,""),Layout=(g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=0),""))
    if MODE=="Trace":
        pins["Mark"]=g.vec("ProbeColour",tuple(1. if i==idx else .002 for i in (1,2,3))+(1.,))
    else:
        at=g.n(u.MaterialExpressionVertexInterpolator)
        g.link(g.n(u.MaterialExpressionPreSkinnedPosition),"",at,"")
        pins["RestCm"]=(at,"")
        for n,key in enumerate(("Bolt","RollDye","Bleach","Damp","Soil","ClothTone")):
            expr=g.n(u.MaterialExpressionScalarParameter,parameter_name="Drill"+key,default_value=0.,
                     use_custom_primitive_data=True,primitive_data_index=n)
            if expr.get_editor_property("primitive_data_index")!=n:raise ValueError(key)
            pins[key]=(expr,"")
    names=[]
    for key in pins:
        item=u.CustomInput()
        item.set_editor_property("input_name",key)
        names.append(item)
    node=g.n(u.MaterialExpressionCustom,code=shader(MODE).read_text(encoding="utf8"),inputs=names,
             description="EDP canvas",output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    for key,pin in pins.items():g.link(*pin,node,key)
    if not MEL.connect_material_property(node,"",out):raise ValueError("Failed to connect cloth")
    MEL.recompile_material(parent)
    save(parent)


def slots(mesh):
    return {str(s.get_editor_property("material_slot_name")):s.get_editor_property("material_interface").get_path_name()
            for s in mesh.get_editor_property("materials")}


def main():
    LIB.make_directory("/Game/"+DEST[8:])
    original=u.load_asset(asset(CLOTH))
    if original.get_editor_property("parent")!=u.load_asset(asset(PARENT)):raise ValueError("Kit material")
    names=("BaseColor","Normal","ORM")
    texture=lambda item,k:MEL.get_material_instance_texture_parameter_value(item,k)
    if texture(original,"BaseColor")!=u.load_asset(asset(ATLAS)):raise ValueError("Check source")
    gain=MEL.get_material_instance_scalar_parameter_value(original,"Brightness")
    ids=roles(MODE)
    row=dict(mode=MODE,inputs=inputs(MODE),roles=list(ids),models={},files={},gain=gain)
    for i in ids:
        mesh=u.load_asset(asset(MESH[i]))
        old=slots(mesh)
        if set(old)!={"Kit","Face"} or old["Kit"]!=original.get_path_name():raise ValueError(old)
        before=(SKEL.get_lod_count(mesh),mesh.get_editor_property("skeleton"),mesh.get_editor_property("physics_asset"))
        a,b=variants(i)
        parent=clone(PARENT,a)
        surface(parent,i)
        cloth=clone(CLOTH,b)
        MEL.set_material_instance_parent(cloth,parent)
        MEL.update_material_instance(cloth)
        if cloth.get_editor_property("parent")!=parent or any(texture(cloth,k)!=texture(original,k) for k in names):
            raise ValueError("Material inheritance")
        if MEL.get_material_instance_scalar_parameter_value(cloth,"Brightness")!=gain:raise ValueError("Changed gain")
        save(cloth)
        materials=list(mesh.get_editor_property("materials"))
        slot,=[s for s in materials if str(s.get_editor_property("material_slot_name"))=="Kit"]
        slot.set_editor_property("material_interface",cloth)
        mesh.set_editor_property("materials",materials)
        if (SKEL.get_lod_count(mesh),mesh.get_editor_property("skeleton"),mesh.get_editor_property("physics_asset"))!=before:
            raise ValueError("Check body")
        save(mesh)
        row["models"][str(i)]=dict(old=old,new=slots(mesh),lods=before[0])
        for k in (a,b,MESH[i]):row["files"][k]=digest(TRIAL/k)
    independent(TRIAL.parent/"bindings.json",TRIAL.parent).write_text(json.dumps(row,indent=1))
    u.log("Verified EDP material slots and source textures")


main()
