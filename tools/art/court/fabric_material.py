"""Bind a private garment surface to an existing Kit slot without changing the character."""
from pathlib import Path
import unreal as u
import town_edge_surfaces as surfaces
import level_rig as rig

MEL=u.MaterialEditingLibrary
ST=u.MaterialSamplerType
MP=u.MaterialProperty
TEX="/Game/Units/Textures/T_SoldierKit_adc_"
SOURCE=Path(__file__).with_name("fabric.ush")

# A little slack in the trouser panels. Fade it well before the coarse
# rig is visible. Normal offsets are in cm, scaled down near the hem.
DRAPE="""
float suit=(UV0.x<.5 && UV0.y<.5)?1.0:0.0;
float z=Rest.z;
float leg=smoothstep(15.,24.,z)*(1.-smoothstep(67.,83.,z));
float phase=z*1.04+.26*Rest.y+.14*abs(Rest.x)+2.*sin(.19*Rest.x+.18*Rest.y);
float compression=1.-smoothstep(0.,14.,min(abs(z-52.),abs(z-22.)));
float ripple=.57*sin(phase)+.32*sin(.6*phase+Rest.x*.31-1.47)+.11*sin(phase*1.9);
float slack=.77+.14*sin(Rest.x*.52+z*.14)+(.25+.57*compression)*ripple;
return NormalW*(suit*leg*clamp(slack,0.,1.65)*(1.-smoothstep(860.,2100.,CameraCm)));
"""


def drape(g,xyz,uv):
    pins=dict(Rest=(xyz,""),UV0=uv,NormalW=(g.n(u.MaterialExpressionVertexNormalWS),""),
              CameraCm=(g.n(u.MaterialExpressionDistance),""))
    distance=pins["CameraCm"][0]
    g.link(g.n(u.MaterialExpressionObjectPositionWS),"",distance,"A")
    g.link(g.n(u.MaterialExpressionCameraPositionWS),"",distance,"B")
    inputs=[]
    for name in pins:
        field=u.CustomInput()
        field.set_editor_property("input_name",name)
        inputs.append(field)
    expr=g.n(u.MaterialExpressionCustom,inputs=inputs,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
             description="Trouser slack",code=DRAPE)
    for name,pin in pins.items():
        g.link(*pin,expr,name)
    return expr,""


def build(mat,default_cut):
    if mat.get_path_name()!="/Game/Bench/Field/Kit/M_ADCWornCloth.M_ADCWornCloth":
        raise ValueError("Unexpected cloth material")
    MEL.delete_all_material_expressions(mat)
    g=surfaces.G(mat)
    uv=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=0),""
    wear=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    xyz=g.n(u.MaterialExpressionPreSkinnedPosition)
    interp=g.n(u.MaterialExpressionVertexInterpolator)
    g.link(xyz,"",interp,"")
    def tex(name,sampler):
        obj=u.load_asset(TEX+name)
        if not obj:
            raise ValueError(name)
        return g.tex(name,sampler,obj,uv),"RGB"
    pins=dict(RestCm=(interp,""),Layout=uv,Wash=wear,CutInfo=g.vec("Cut",(*default_cut,1.)),
              Dye=tex("BaseColor",ST.SAMPLERTYPE_COLOR),Tooth=tex("Normal",ST.SAMPLERTYPE_NORMAL),
              Fibre=tex("ORM",ST.SAMPLERTYPE_MASKS))
    inputs=[]
    for name in pins:
        field=u.CustomInput()
        field.set_editor_property("input_name",name)
        inputs.append(field)
    channels=dict(Warp=MP.MP_NORMAL,FinishORM=None)
    dtype=u.CustomMaterialOutputType.CMOT_FLOAT3
    aux=[]
    for name in channels:
        out=u.CustomOutput()
        rig.setp(out,output_name=name,output_type=dtype)
        aux.append(out)
    expr=g.n(u.MaterialExpressionCustom,inputs=inputs,additional_outputs=aux,
             output_type=dtype,description="Dry drill and wet cuffs",code=SOURCE.read_text(encoding="utf8"))
    for name,pin in pins.items():
        g.link(*pin,expr,name)
    def bind(value,property):
        if not MEL.connect_material_property(*value,property):
            raise ValueError("Unconnected "+str(property))
    bind((expr,""),MP.MP_BASE_COLOR)
    bind((expr,"Warp"),MP.MP_NORMAL)
    bind(drape(g,xyz,uv),MP.MP_WORLD_POSITION_OFFSET)
    for ch,prop in zip("rgb",(MP.MP_AMBIENT_OCCLUSION,MP.MP_ROUGHNESS,MP.MP_METALLIC)):
        bind(g.mask((expr,"FinishORM"),ch),prop)
    mat.set_editor_property("used_with_skeletal_mesh",True)
    MEL.recompile_material(mat)
    if not u.EditorAssetLibrary.save_loaded_asset(mat,False):
        raise RuntimeError("Cannot save cloth")
