"""Install one paint material and read the existing three saved appearance records in the isolated game."""
import json,sys
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/"unreal")]
import import_court as c
from enamel_project import WORK,BUILD,OUT,MAP,PAINT,read,digest,independent,record,SOURCES
from fleet_livery import roster

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if TRIAL!=WORK/"Current"/"Trial":raise ValueError("Expected private Enamel project")
LIB,MEL,MP=c.LIB,c.MEL,c.MP


def custom(g,name,code,pins,size):
    items=[]
    for key in pins:
        arg=u.CustomInput()
        arg.set_editor_property("input_name",key)
        items.append(arg)
    node=g.n(u.MaterialExpressionCustom,inputs=items,description=name,
             code=code,output_type=getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(size)))
    for k,pin in pins.items():g.link(*pin,node,k)
    return node,""


def paint():
    original=independent(TRIAL/PAINT,TRIAL)
    if digest(original)!=digest(SOURCES["Current"]/"Trial"/PAINT):raise ValueError("Restore master first")
    mat=u.load_asset("/Game/"+PAINT[8:-7])
    g=c.G(mat)
    def before(field):
        return MEL.get_material_property_input_node(mat,field)
    def write(field,src):
        if not MEL.connect_material_property(*src,field):raise ValueError(field)
    def inputs(node):
        return MEL.get_inputs_for_material_expression(mat,node)
    rim=before(MP.MP_BASE_COLOR)
    motion=before(MP.MP_WORLD_POSITION_OFFSET)
    if not motion or rim.get_editor_property("description")!="Rim":raise ValueError("Wrong base")
    fleet,=[e for e in inputs(rim) if isinstance(e,u.MaterialExpressionCustom) and e.get_editor_property("description")=="Fleet"]
    stock,=[e for e in inputs(fleet) if isinstance(e,u.MaterialExpressionLinearInterpolate)]
    pos,=[e for e in inputs(rim) if isinstance(e,u.MaterialExpressionVertexInterpolator)]
    spin=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=2),""
    c.ROOT="/Game/"+OUT[8:]
    tex=c.ingest(BUILD/"T_Enamel.tga","T_Enamel")
    c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS)
    if not LIB.save_loaded_asset(tex,False):raise ValueError("Texture save")
    def lookup(key,v):
        uv=custom(g,key,"float3 p=P*.01; return float2(2048.+684.*p.x,"+v+")/4096.;",{"P":(pos,"")},2)
        return g.tex("Panel weather",c.ST.SAMPLERTYPE_MASKS,tex,uv),"RGB"
    sides=lookup("Side charts","(p.y>0.?1364.:0.)+clamp((2.5-p.z)*608.,14.,1350.)")
    top=lookup("Bonnet chart","3410.-p.y*498.")
    text=(HERE/"fabric.ush").read_text().split("float3 p=RestCm;")[0]+(HERE/"enamel.ush").read_text()
    pins=dict(LocalCm=(pos,""),Pigment=(stock,""),Doors=sides,Bonnet=top,
              Soil=g.vec("FleetSoil",(0.,0.,.4,1.)),Tint=g.vec("FleetPaint",(1.,1.,1.,1.)))
    paint=custom(g,"Enamel",text,pins,4)
    body=g.n(u.MaterialExpressionComponentMask,r=True,g=True,b=True,a=False)
    g.link(*paint,body,"")
    g.link(body,"",rim,"Body")
    wheel=g.sat(g.mul(g.mask(spin,"r"),4.))
    write(MP.MP_ROUGHNESS,g.lerp(g.mask(paint,"a"),(before(MP.MP_ROUGHNESS),""),wheel))
    if motion!=before(MP.MP_WORLD_POSITION_OFFSET) or body not in inputs(rim) or fleet in inputs(rim):
        raise ValueError("Check cab and wheel material")
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):raise ValueError("Master save")
    for tag,values in roster().items():
        mi=u.load_asset("/Game/Bench/Field/Fleet/MI_Transport_"+tag)
        if mi.get_editor_property("parent")!=mat:raise ValueError(tag)
        for param,k in [("FleetPaint","shade"),("FleetSoil","film")]:
            v=MEL.get_material_instance_vector_parameter_value(mi,param)
            if any(abs(a-b)>.00002 for a,b in zip((v.r,v.g,v.b),values[k])):raise ValueError(param)
    record("Current")
    u.log("Verified Enamel cab and three finishes")


paint()
