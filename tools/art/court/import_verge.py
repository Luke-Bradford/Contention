"""UE Python commandlet for a single disposable copy of Battle, under Saved/Court/Field/Verge."""
import sys
from pathlib import Path
import json
import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
import import_court as c
import asset_import as api
from verge_project import COPY,BUILD,WORK,MODELS,FOLDER,DEST,INDEX,digest,independent

c.ROOT="/Game/"+DEST.removeprefix("Content/")
api.SCRATCH=c.ROOT+"/Checked"
mp=ue.MaterialProperty


def graph(name,masked):
    path=c.ROOT+"/"+name
    if c.LIB.does_asset_exist(path):
        mat=ue.load_asset(path)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,c.ROOT,ue.Material,ue.MaterialFactoryNew())
    c.rig.setp(mat,used_with_instanced_static_meshes=True,two_sided=True)
    if masked:
        c.rig.setp(mat,blend_mode=ue.BlendMode.BLEND_MASKED,opacity_mask_clip_value=.31)
    return c.G(mat)


def connect(pin,prop):
    if not c.MEL.connect_material_property(*pin,prop):
        raise ValueError(str(prop))


def finish(g,base,rough=.83):
    connect(base,mp.MP_BASE_COLOR)
    connect(g.const(rough),mp.MP_ROUGHNESS)
    connect(g.const(.216),mp.MP_SPECULAR)
    c.finish(g.m)
    return g.m


def channel(g,name):
    return g.n(ue.MaterialExpressionVertexColor),name


def mask(name,hashes):
    file=BUILD/(name+".png")
    if digest(file)!=hashes[file.name]:
        raise ValueError(file)
    obj=c.ingest(file,"T_"+name)
    c.rig.setp(obj,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_MASKS,
               address_x=ue.TextureAddress.TA_CLAMP,address_y=ue.TextureAddress.TA_CLAMP)
    if not c.LIB.save_loaded_asset(obj,False):
        raise RuntimeError(name)
    return obj


def cane():
    g=graph("M_Cane",False)
    return finish(g,channel(g,""))


def leaf(kind,atlas):
    g=graph("M_"+kind,True)
    c.rig.setp(g.m,shading_model=ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,opacity_mask_clip_value=.25)
    uv=(g.n(ue.MaterialExpressionTextureCoordinate),"")
    sample=g.tex("Sprays",c.ST.SAMPLERTYPE_MASKS,atlas,uv)
    connect((sample,"R"),mp.MP_OPACITY_MASK)
    tones={"Hawthorn":((.074,.078,.039),(.152,.109,.061)),
           "Beech":((.112,.054,.021),(.237,.128,.059)),
           "Holly":((.035,.056,.029),(.082,.099,.052))}
    a,b=tones[kind]
    # Derive tint from fixed map position. Rebuilding an instance list cannot reshuffle shades.
    pos=g.n(ue.MaterialExpressionWorldPosition),""
    phase=g.add(g.mul(g.mask(pos,"r"),.00187),g.mul(g.mask(pos,"g"),.00111))
    t=g.add(g.mul(g._unary(ue.MaterialExpressionSine,phase),.41),.5)
    foliage=g.lerp(g.vec("Cold",(*a,1)),g.vec("Dry",(*b,1)),t)
    bark=g.vec("Winter bark",(.079,.055,.033,1))
    hue=g.lerp(bark,foliage,(sample,"B"))
    value=g.mul(channel(g,""),g.add(g.mul((sample,"G"),1.53),.34))
    body=g.mul(hue,value)
    connect(g.mul(body,.48),mp.MP_SUBSURFACE_COLOR)
    return finish(g,body,.73 if kind=="Holly" else .86)


def meadow(wear,meta):
    g=graph("M_Blade",True)
    c.rig.setp(g.m,tangent_space_normal=False)
    # Keep Battle's distance fade. Ground cover receives sky light on both faces.
    fade=g.n(ue.MaterialExpressionPerInstanceFadeAmount)
    dither=g.n(ue.MaterialExpressionMaterialFunctionCall)
    dither.set_material_function(ue.load_asset(
        "/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA.DitherTemporalAA"))
    g.link(fade,"",dither,"Alpha Threshold")
    connect((dither,""),mp.MP_OPACITY_MASK)
    connect(g.vec("Up",(0,0,1,1)),mp.MP_NORMAL)
    w=g.n(ue.MaterialExpressionWorldPosition),""
    x,y=meta["origin"]
    width=meta["width"]
    u=g.add(g.mul(g.mask(w,"r"),.01/width),-x/width)
    v=g.add(g.mul(g.mask(w,"g"),-.01/width),-y/width)
    step=g.tex("Pressure",c.ST.SAMPLERTYPE_MASKS,wear,g.append2(u,v))
    c.rig.setp(step,mip_value_mode=ue.TextureMipValueMode.TMVM_MIP_LEVEL,const_mip_value=0)
    down=g.mul(g.vec("Down cm",(0,0,-85,1)),(step,"R"))
    connect(down,mp.MP_WORLD_POSITION_OFFSET)
    k=g.n(ue.MaterialExpressionPerInstanceRandom),""
    return finish(g,g.mul(channel(g,""),g.add(g.mul(k,.32),.97)))


def main():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Private vegetation trial only")
    independent(COPY/DEST,COPY)
    meta=json.loads((BUILD/"verge_masks.json").read_bytes())
    export=json.loads((BUILD/"verge.json").read_bytes())
    atlas=mask("WinterSprays",meta["files"])
    grass=meadow(mask("Footfall",meta["files"]),meta)
    stems=cane()
    leaves=[leaf(k,atlas) for k in ("Hawthorn","Beech","Holly")]
    result={}
    folder="/Game/"+FOLDER.removeprefix("Content/")
    baseline=WORK/"stock.json"
    if not baseline.exists():
        index=json.loads(INDEX.read_bytes())
        originals={}
        for key in MODELS:
            path=FOLDER+"/"+key+".uasset"
            if digest(independent(COPY/path,COPY))!=index[path][0]:
                raise RuntimeError("Expected original vegetation")
            originals[key]=api.describe(ue.load_asset(folder+"/"+key))
        baseline.write_text(json.dumps(originals,indent=1))
    paths=[HERE/n for n in ("import_verge.py","export_verge.py","verge_masks.py","home_roofs.py",
                             "home_mesh.py","home_walls.py","home_plan.py")]
    paths.extend((BUILD/"verge_masks.json",BUILD/"verge.json",baseline))
    for key in MODELS:
        spec=BUILD/(key+".json")
        fbx=BUILD/(key+".fbx")
        package=independent(COPY/FOLDER/(key+".uasset"),COPY)
        rec=json.loads(spec.read_bytes())
        if export[key]!=dict(fbx=digest(fbx),record=digest(spec),readback=[{},{}]):
            raise ValueError("Check geometry "+key)
        model=api.import_mesh(str(fbx),folder,rec,name=key,nanite=False,vertex_colours=True)
        materials={"Cane":stems,"Spray":leaves[0 if key[-1] in "0123" else 1 if key[-1] in "45" else 2],"Blade":grass}
        slots=list(model.static_materials)
        if [str(a.material_slot_name) for a in slots]!=rec["slots"]:
            raise ValueError("Slot change "+key+" "+str(api.describe(model)))
        for entry in slots:
            entry.set_editor_property("material_interface",materials[str(entry.material_slot_name)])
        model.set_editor_property("static_materials",slots)
        ue.EditorStaticMeshLibrary.remove_collisions(model)
        if not c.LIB.save_loaded_asset(model,False):
            raise RuntimeError(key)
        result[key]=api.describe(model)
        paths.extend([spec,fbx,package])
    report=WORK/"bindings.json"
    report.write_text(json.dumps(result,indent=1))
    paths.append(report)
    paths.extend(sorted((COPY/DEST).glob("*.uasset")))
    paths.extend(BUILD/name for name in meta["files"])
    (WORK/"sources.json").write_text(json.dumps({str(p):digest(p) for p in paths},indent=1))
    ue.log("Imported winter plants")


main()
