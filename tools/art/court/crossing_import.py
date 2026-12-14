"""Hook two private asphalt panels into the existing ground colour and roughness."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from crossing_project import DEST,TRIAL,MATERIAL,GRAIN,MASK,BAKE,WORK,REPORT,inputs,independent,digest
import import_court as c
mel,lib=c.MEL,c.LIB


def pack(k):return "/Game/"+k[8:-7]


def custom(g,note,body,pins,dims):
    names=[]
    for key in pins:
        pin=u.CustomInput()
        pin.set_editor_property("input_name",key)
        names.append(pin)
    node=g.n(u.MaterialExpressionCustom,description=note,code=body,inputs=names,
             output_type=getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(dims)))
    for key,(source,port) in pins.items():g.link(source,port,node,key)
    return node


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private terrain only")
    if REPORT.exists() or lib.does_asset_exist(pack(MASK)):raise ValueError("Clean copy required")
    mat=u.load_asset(pack(MATERIAL))
    c.ROOT="/Game/"+DEST[8:]
    lib.make_directory(c.ROOT)
    rock=u.load_asset(pack(GRAIN))
    tex=c.ingest(BAKE,Path(MASK).stem)
    if not rock or not mat or tex.get_path_name().split(".")[0]!=pack(MASK):raise ValueError("Texture inputs")
    c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
               address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
    dims=[tex.blueprint_get_size_x(),tex.blueprint_get_size_y()]
    if dims!=[2048,4096] or not lib.save_loaded_asset(tex,False):raise ValueError("Mask")
    g=c.G(mat)
    props=u.MaterialProperty
    def source(prop):return mel.get_material_property_input_node(mat,prop)
    rgb=source(props.MP_BASE_COLOR)
    rough=source(props.MP_ROUGHNESS)
    normal=source(props.MP_NORMAL)
    if not all([rgb,rough,normal]):raise ValueError("Recheck map material")
    pieces=[v.get_class().get_name() for v in (rgb,rough,normal)]
    u.log("Road inputs "+str(pieces))
    xy=g.n(u.MaterialExpressionComponentMask,r=True,g=True,b=False,a=False)
    g.link(g.n(u.MaterialExpressionWorldPosition),"",xy,"")
    metres=g.mul((xy,""),.01)
    uv=custom(g,"Local road panels","""
        float y=-Metres.y;
        float south=step(y,512.);
        float ctr=lerp(514.+(y-724.)*(10./299.),500.+y/30.,south);
        return float2((Metres.x-ctr+6.)/24.+.5*(1.-south),
                      (y-lerp(875.,60.,south))/48.+.5);
        """,dict(Metres=metres),2)
    mask=g.tex("CrossingWear",u.MaterialSamplerType.SAMPLERTYPE_MASKS,tex,(uv,""))
    grain=g.tex("CrossingStone",u.MaterialSamplerType.SAMPLERTYPE_COLOR,rock,g.mul(metres,.424))
    grain.set_editor_property("sampler_source",u.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    mask.set_editor_property("sampler_source",u.SamplerSourceMode.SSM_CLAMP_WORLD_GROUP_SETTINGS)
    pins=dict(Metres=metres,Original=(rgb,""),OldRoughness=(rough,""),Aggregate=(grain,"RGB"),
              Finish=(mask,"RGB"),Opacity=(mask,"A"))
    out=custom(g,"Broken edges and worn surfacing",(HERE/"crossing.ush").read_text(encoding="utf8"),pins,4)
    for prop,is_colour in ((props.MP_BASE_COLOR,True),(props.MP_ROUGHNESS,False)):
        split=g.n(u.MaterialExpressionComponentMask,r=is_colour,g=is_colour,b=is_colour,a=not is_colour)
        g.link(out,"",split,"")
        if not mel.connect_material_property(split,"",prop):raise ValueError(prop)
    if source(props.MP_NORMAL)!=normal:raise ValueError("Surface normal")
    mel.recompile_material(mat)
    if not lib.save_loaded_asset(mat,False):raise ValueError("Terrain")
    row=dict(inputs=inputs(),files={k:digest(TRIAL/k) for k in (MATERIAL,MASK)},dimensions=dims,
             normal=[normal.get_name(),source(props.MP_NORMAL).get_name()],original=pieces)
    independent(REPORT,WORK).write_text(json.dumps(row,indent=1))
    u.log("Verified the two crossing surfaces")


main()
