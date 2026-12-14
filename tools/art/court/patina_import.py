"""Only extend the two private lime finishes. All models remain byte-identical."""
from pathlib import Path
import sys,json
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from patina_project import (WORK,BUILD,PLANS,HOUSES,MODES,OUT,EDIT,PATHS,LIME,CORNER,SOURCE,
                            read,digest,independent,signatures)
import import_court as c

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in MODES[1:] or TRIAL!=WORK/MODE/"Trial":raise ValueError("Private house trial only")
c.ROOT="/Game/"+OUT[8:]
MEL=c.MEL
LIB=c.LIB
COLOURS=("Wash","Lower","Prior","Border")


def load(path):
    item=u.load_asset("/Game/"+path[8:-7])
    if not item:raise ValueError(path)
    return item


def save(item):
    if not LIB.save_loaded_asset(item,False):raise ValueError("Save failed "+item.get_name())


def add_layer(parent,texture,record):
    g=c.G(parent)
    port=u.MaterialProperty.MP_BASE_COLOR
    base=MEL.get_material_property_input_node(parent,port)
    if not base or isinstance(base,u.MaterialExpressionCustom):raise ValueError("Check original render")
    chart=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    layer=g.tex("Patina",c.ST.SAMPLERTYPE_MASKS,texture,chart)
    inputs=dict(Base=(base,""),Pigment=(g.n(u.MaterialExpressionVertexColor),""),
                Weather=(layer,"RGB"),Course=(layer,"A"))
    for key in COLOURS:
        inputs[key]=g.vec(key,(*record["colours"][key],1.))
    pins=[]
    for key in inputs:
        k=u.CustomInput()
        k.set_editor_property("input_name",key)
        pins.append(k)
    expr=g.n(u.MaterialExpressionCustom,inputs=pins,description="Address limewash",
             code=(HERE/"patina.ush").read_text(encoding="utf8"),
             output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    for label,pin in inputs.items():g.link(*pin,expr,label)
    if not MEL.connect_material_property(expr,"",port):raise ValueError("Finish")
    MEL.recompile_material(parent)
    save(parent)


def main():
    build=BUILD/MODE
    plan=read(build/"bake.json")
    for p,sha in plan["files"].items():
        if digest(Path(p))!=sha:raise ValueError(p)
    for path in (*PATHS,*EDIT):
        if digest(independent(TRIAL/path,TRIAL))!=digest(SOURCE/path):raise ValueError(path)
    parent=load(LIME)
    corner=load(CORNER)
    if corner.get_editor_property("parent")!=parent:raise ValueError("Check parent")
    mats=[parent,corner]
    slots={}
    for path in PATHS:
        mesh=load(path)
        slot,=[s for s in mesh.static_materials if str(s.material_slot_name)=="Lime"]
        if slot.material_interface!=mats[int(path==PATHS[-1])]:raise ValueError("Check lime slot "+path)
        slots[path]=slot.material_interface.get_path_name()
    textures=[]
    LIB.make_directory(c.ROOT)
    for site in HOUSES:
        name="T_"+site
        tex=c.ingest(build/(name+".tga"),name)
        c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
                   address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
        if tex.blueprint_get_size_x()!=4096 or tex.blueprint_get_size_y()!=2048:raise ValueError("Texture dimensions")
        save(tex)
        textures.append(tex)
    first,second=[plan["rows"][site] for site in HOUSES]
    add_layer(parent,textures[0],first)
    MEL.set_material_instance_texture_parameter_value(corner,"Patina",textures[1])
    for key in COLOURS:
        MEL.set_material_instance_vector_parameter_value(corner,key,u.LinearColor(*second["colours"][key],1.))
    MEL.update_material_instance(corner)
    save(corner)
    if MEL.get_material_instance_texture_parameter_value(corner,"Patina")!=textures[1]:
        raise ValueError("Check texture binding")
    for key in COLOURS:
        value=MEL.get_material_instance_vector_parameter_value(corner,key)
        if max(abs(a-b) for a,b in zip(second["colours"][key],[value.r,value.g,value.b]))>.00001:
            raise ValueError(key)
    files=EDIT|{OUT+"/T_"+name+".uasset" for name in HOUSES}
    info=dict(mode=MODE,slots=slots,records=plan["rows"],inputs=signatures(MODE),
              models={k:digest(TRIAL/k) for k in PATHS},files={k:digest(TRIAL/k) for k in sorted(files)})
    independent(TRIAL.parent/"bindings.json",TRIAL.parent).write_text(json.dumps(info,indent=1))
    u.log("Verified limewash for six static models")


main()
