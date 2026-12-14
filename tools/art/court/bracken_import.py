"""Bind dry, folded bracken to the live HISM slots inside the private project."""
import sys,json
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
from bracken_project import TRIAL,DEST,EXTRA,MODELPATHS,MODELS,MATERIAL,BUILD,FOLDER,WORK,REPORT,inputs,read,digest,independent
import asset_import as api
import import_court as c
lib,mel,mp=c.LIB,c.MEL,c.MP
c.ROOT="/Game/"+DEST[8:]
api.SCRATCH=c.ROOT+"/Checked"


def bind(value,prop):
    if not mel.connect_material_property(*value,prop):raise ValueError(str(prop))


def plants():
    tex=c.ingest(BUILD/"Fronds.png","T_Fronds")
    c.rig.setp(tex,srgb=False,compression_settings=u.TextureCompressionSettings.TC_MASKS,
               address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
    if [tex.blueprint_get_size_x(),tex.blueprint_get_size_y()]!=[1024,1024] or not lib.save_loaded_asset(tex,False):
        raise ValueError("Foliage texture")
    mat=c.TOOLS.create_asset("M_Fronds",c.ROOT,u.Material,u.MaterialFactoryNew())
    c.rig.setp(mat,used_with_instanced_static_meshes=True,two_sided=True,
               blend_mode=u.BlendMode.BLEND_MASKED,opacity_mask_clip_value=.235,
               shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    g=c.G(mat)
    uv=(g.n(u.MaterialExpressionTextureCoordinate),"")
    sample=g.tex("WinterFern",c.ST.SAMPLERTYPE_MASKS,tex,uv)
    fade=g.n(u.MaterialExpressionPerInstanceFadeAmount)
    dither=g.n(u.MaterialExpressionMaterialFunctionCall)
    dither.set_material_function(u.load_asset(
        "/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA.DitherTemporalAA"))
    g.link(fade,"",dither,"Alpha Threshold")
    bind(g.mul((sample,"R"),(dither,"")),mp.MP_OPACITY_MASK)
    # Coarse areas of paler litter with smaller, cooler pockets. All positions are fixed.
    w=(g.n(u.MaterialExpressionWorldPosition),"")
    x,y=g.mask(w,"r"),g.mask(w,"g")
    def wave(a,b):
        return g._unary(u.MaterialExpressionSine,g.add(g.mul(x,a),g.mul(y,b)))
    v=g.add(g.add(g.mul(wave(.00068,.0012),.31),g.mul(wave(.0033,-.0021),.19)),.5)
    cold=g.vec("Shade",(.52,.66,.57,1))
    sun=g.vec("Last leaf",(1.18,1.08,.94,1))
    colour=g.mul((g.n(u.MaterialExpressionVertexColor),""),g.lerp(cold,sun,v))
    paper=g.mul(colour,g.add(g.mul((sample,"G"),1.42),.24))
    ribs=g.lerp(g.vec("Dark pinnae",(.85,.76,.71,1)),g.vec("Bleached stem",(1.21,1.42,1.45,1)),(sample,"B"))
    body=g.mul(paper,ribs)
    bind(body,mp.MP_BASE_COLOR)
    bind(g.mul(body,.32),mp.MP_SUBSURFACE_COLOR)
    bind(g.const(.86),mp.MP_ROUGHNESS)
    bind(g.const(.125),mp.MP_SPECULAR)
    mel.recompile_material(mat)
    if not lib.save_loaded_asset(mat,False):raise ValueError("Frond material")
    return mat


def terrain():
    mat=u.load_asset("/Game/"+MATERIAL[8:-7])
    g=c.G(mat)
    def entry(prop):return mel.get_material_property_input_node(mat,prop)
    props=[mp.MP_ROUGHNESS,mp.MP_BASE_COLOR,mp.MP_NORMAL]
    before=[entry(k) for k in props]
    spec=entry(mp.MP_SPECULAR)
    if spec.get_class().get_name()!="MaterialExpressionConstant":raise ValueError("Inspect specular")
    pins=dict(World=g.n(u.MaterialExpressionWorldPosition),SurfaceRough=before[0],
              OriginalSpec=spec,Wet=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),
              Paving=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=0))
    args=[]
    for name in pins:
        pin=u.CustomInput()
        pin.set_editor_property("input_name",name)
        args.append(pin)
    node=g.n(u.MaterialExpressionCustom,description="Dry edge of the south field",
             code=(HERE/"dry_grass.ush").read_text(),inputs=args,output_type=u.CustomMaterialOutputType.CMOT_FLOAT1)
    for name,n in pins.items():g.link(n,"",node,name)
    bind((node,""),mp.MP_SPECULAR)
    if entry(mp.MP_SPECULAR)!=node or before!=[entry(k) for k in props]:raise ValueError("Ground pins")
    mel.recompile_material(mat)
    if not lib.save_loaded_asset(mat,False):raise ValueError("Ground material")
    return dict(spec=spec.get_editor_property("r"),preserved=[n.get_name() for n in before])


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private woods only")
    if REPORT.exists() or any((TRIAL/DEST).rglob("*.uasset")):raise ValueError("Fresh copy only")
    idx=read(WORK/"copy.json")
    for k in MODELPATHS|{MATERIAL}:
        if digest(independent(TRIAL/k,TRIAL))!=idx[k][0]:raise ValueError(k)
    source=inputs()
    folder="/Game/"+FOLDER[8:]
    lib.make_directory(c.ROOT)
    old={n:api.describe(u.load_asset(folder+"/"+n)) for n in MODELS}
    new={}
    mat=plants()
    for name in MODELS:
        rec=read(BUILD/(name+".json"))
        model=api.import_mesh(str(BUILD/(name+".fbx")),folder,rec,name=name,nanite=False,vertex_colours=True)
        slots=list(model.static_materials)
        if len(slots)!=1 or str(slots[0].material_slot_name)!="bracken":raise ValueError("Frond slot")
        slots[0].set_editor_property("material_interface",mat)
        model.set_editor_property("static_materials",slots)
        u.EditorStaticMeshLibrary.remove_collisions(model)
        if not lib.save_loaded_asset(model,False):raise ValueError(name)
        new[name]=api.describe(model)
    result=dict(old=old,new=new,terrain=terrain(),inputs=source,
                files={k:digest(TRIAL/k) for k in MODELPATHS|EXTRA|{MATERIAL}})
    independent(REPORT,WORK).write_text(json.dumps(result,indent=1))
    u.log("Verified the two bracken meshes and southern verge")


main()
