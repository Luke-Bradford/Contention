"""Use the original trim section. Hook in the exterior finishes only for new vertices."""
import unreal as u
from nose_project import HERE,OUT,BUILD,read
import import_court as c

MP=u.MaterialProperty
MEL=c.MEL
LIB=c.LIB


def surface():
    target="/Game/"+OUT[8:]+"/M_Front"
    if not LIB.does_asset_exist(target):
        LIB.make_directory(target.rsplit("/",1)[0])
        mat=LIB.duplicate_asset("/Game/Bench/Field/Motor/M_TransportInterior",target)
    else:
        mat=u.load_asset(target)
    if not mat:
        raise ValueError(target)
    g=c.G(mat)
    palette=read(BUILD/"trim.json")["palette"]
    table="\n".join(f"if (swatch=={i}) base=float3({rgb[0]},{rgb[1]},{rgb[2]});"
                    for i,(rgb,rough,metal,tag) in enumerate(palette))
    code=(HERE/"nose.ush").read_text().replace("/*SWATCHES*/",table)
    def prior(field):
        return MEL.get_material_property_input_node(mat,field),""
    previous=prior(MP.MP_BASE_COLOR)
    if isinstance(previous[0],u.MaterialExpressionCustom):
        previous[0].set_editor_property("code",code)
    else:
        def write(source,field):
            if not MEL.connect_material_property(*source,field):
                raise ValueError(field)
        def coords(index):
            return g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=index),""
        finish=coords(4)
        local=g.n(u.MaterialExpressionVertexInterpolator)
        g.link(g.n(u.MaterialExpressionPreSkinnedPosition),"",local,"")
        values=dict(Pigment=previous,Treatment=finish,Chart=coords(3),LocalCm=(local,""),
                    Sky=(g.n(u.MaterialExpressionReflectionVectorWS),""),
                    Eye=(g.n(u.MaterialExpressionCameraVectorWS),""))
        inputs=[]
        for key in values:
            pin=u.CustomInput()
            pin.set_editor_property("input_name",key)
            inputs.append(pin)
        node=g.n(u.MaterialExpressionCustom,code=code,inputs=inputs,
                 output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for key,value in values.items():
            g.link(*value,node,key)
        write((node,""),MP.MP_BASE_COLOR)
        use=g.sat(g.add(g.mask(finish,"r"),-1.))
        write(g.lerp(prior(MP.MP_METALLIC),g.mask(finish,"g"),use),MP.MP_METALLIC)
        write(g.lerp(prior(MP.MP_ROUGHNESS),g.mask(coords(1),"r"),use),MP.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):
        raise ValueError(target)
    return mat
