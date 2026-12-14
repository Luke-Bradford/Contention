"""Wheel material layers shared by the existing private fleet instances."""
import unreal as u
import import_court as c
from rim_project import HERE,BUILD,OUT,PAINT,digest
MP=c.MP
MEL=c.MEL
LIB=c.LIB


def texture(tag):
    c.ROOT="/Game/"+OUT[8:]
    name="T_Rim_"+tag
    path=c.ROOT+"/"+name
    if LIB.does_asset_exist(path):
        tex=u.load_asset(path)
    else:
        tex=c.ingest(BUILD/(name+".tga"),name)
    setting=u.TextureCompressionSettings
    c.rig.setp(tex,srgb=False,compression_settings=setting.TC_NORMALMAP if tag=="Normal" else setting.TC_MASKS)
    if not LIB.save_loaded_asset(tex,False):raise ValueError(path)
    return tex


def surface():
    mat=u.load_asset("/Game/"+PAINT[8:-7])
    if not mat:raise ValueError(PAINT)
    g=c.G(mat)
    def original(field):
        return MEL.get_material_property_input_node(mat,field)
    def write(field,source):
        if not MEL.connect_material_property(*source,field):raise ValueError(field)
    def chart(i):
        return g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=i),""
    if digest(HERE/"fabric.ush")!="8a8f25566b2b02477757f05e6bd57d933b69c18951b4856526b65eef66416b86":
        raise ValueError("Check noise function")
    code=(HERE/"fabric.ush").read_text().split("float3 p=RestCm;")[0]+(HERE/"rim.ush").read_text()
    current=original(MP.MP_BASE_COLOR)
    if current.get_editor_property("description")=="Rim":
        current.set_editor_property("code",code)
    else:
        if current.get_editor_property("description")!="Fleet":raise ValueError("Expected fleet paint")
        motion=original(MP.MP_WORLD_POSITION_OFFSET)
        orm=original(MP.MP_ROUGHNESS)
        if not motion or orm!=original(MP.MP_METALLIC) or orm!=original(MP.MP_AMBIENT_OCCLUSION):
            raise ValueError("Check original wheel graph")
        normal=original(MP.MP_NORMAL)
        uv=chart(0)
        mask=g.tex("Rim bake",c.ST.SAMPLERTYPE_MASKS,texture("Finish"),uv)
        n=g.tex("Rim detail",c.ST.SAMPLERTYPE_NORMAL,texture("Normal"),uv)
        pos=g.n(u.MaterialExpressionVertexInterpolator)
        g.link(g.n(u.MaterialExpressionPreSkinnedPosition),"",pos,"")
        spin=chart(2)
        region=chart(4)
        pins=dict(Body=(current,""),Pivot=chart(1),Spin=spin,Region=region,Mask=(mask,""),
                  LocalCm=(pos,""),Tint=g.vec("FleetPaint",(1.,1.,1.,1.)),Soil=g.vec("FleetSoil",(0.,0.,.4,1.)))
        inputs=[]
        for k in pins:
            item=u.CustomInput()
            item.set_editor_property("input_name",k)
            inputs.append(item)
        node=g.n(u.MaterialExpressionCustom,code=code,inputs=inputs,description="Rim",
                 output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        for name,(src,out) in pins.items():g.link(src,out,node,name)
        write(MP.MP_BASE_COLOR,(node,""))
        wheel=g.sat(g.mul(g.mask(spin,"r"),4.))
        rubber=g.sat(g.add(2.,g.mul(g.mask(region,"r"),-1.)))
        metal=g.lerp(g.const(.38),g.const(.01),rubber)
        rough=g.lerp(g.const(.54),g.add(.69,g.mul((mask,"B"),.126)),rubber)
        ao=g.lerp(g.mask(region,"g"),(mask,"R"),rubber)
        write(MP.MP_ROUGHNESS,g.lerp((orm,"G"),rough,wheel))
        write(MP.MP_METALLIC,g.lerp((orm,"B"),metal,wheel))
        write(MP.MP_AMBIENT_OCCLUSION,g.lerp((orm,"R"),ao,wheel))
        write(MP.MP_NORMAL,g.lerp((normal,""),(n,""),g.mul(wheel,rubber)))
        if motion!=original(MP.MP_WORLD_POSITION_OFFSET):raise ValueError("Motion changed")
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat,False):raise ValueError("Save fleet finish")
