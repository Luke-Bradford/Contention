"""Bind the placement values on a shared lime material. No new textures or model edits."""
import json,sys
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pigment_project import WORK,base,inputs,parameters,MODES,HOUSES,CHANNELS,read,digest,independent
import import_court as c

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in MODES or TRIAL!=WORK/MODE/"Trial":raise ValueError("Private placement test only")


def save(obj):
    if not c.LIB.save_loaded_asset(obj,False):raise ValueError(obj.get_name())


def main():
    load=lambda p:u.load_asset("/Game/"+p[8:-7])
    wall=load(base.LIME)
    second=load(base.CORNER)
    if second.get_editor_property("parent")!=wall:raise ValueError("Different material")
    for path in base.PATHS:
        slot,=[s for s in load(path).static_materials if str(s.material_slot_name)=="Lime"]
        if slot.material_interface!=(second if path==base.HIP else wall):raise ValueError(path)
    node=c.MEL.get_material_property_input_node(wall,u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(node,u.MaterialExpressionCustom):raise ValueError("Missing weather surface")
    g=c.G(wall)
    pins=list(node.get_editor_property("inputs"))
    if [str(x.get_editor_property("input_name")) for x in pins]!=[
            "Base","Pigment","Weather","Course","Wash","Lower","Prior","Border"]:
        raise ValueError("Changed original inputs")
    config=parameters(MODE)
    live=MODE=="Live"
    added={}
    for index,key in enumerate(CHANNELS):
        pin=u.CustomInput()
        pin.set_editor_property("input_name",key)
        pins.append(pin)
        value=0. if live else config[HOUSES[0]][key]
        parameter=g.n(u.MaterialExpressionScalarParameter,parameter_name=key,default_value=value,
                      use_custom_primitive_data=live,primitive_data_index=index)
        if (parameter.get_editor_property("use_custom_primitive_data")!=live or
            parameter.get_editor_property("primitive_data_index")!=index):raise ValueError(key)
        added[key]=parameter
    node.set_editor_property("inputs",pins)
    node.set_editor_property("code",(HERE/"pigment.ush").read_text(encoding="utf8"))
    for key,parameter in added.items():g.link(parameter,"",node,key)
    c.MEL.recompile_material(wall)
    save(wall)
    if not live:
        for key,value in config[HOUSES[1]].items():
            c.MEL.set_material_instance_scalar_parameter_value(second,key,value)
        c.MEL.update_material_instance(second)
        for key,value in config[HOUSES[1]].items():
            if abs(c.MEL.get_material_instance_scalar_parameter_value(second,key)-value)>1e-6:raise ValueError(key)
        save(second)
    home=TRIAL.parent
    scale=read(home/"scale.json")["scale"]
    row=dict(mode=MODE,scale=scale,parameters=config,inputs=inputs(scale),files={k:digest(TRIAL/k) for k in base.EDIT})
    independent(home/"bindings.json",home).write_text(json.dumps(row,indent=1))
    u.log("Verified placement material for six static models")


main()
