"""Bind pine foliage and scanned bark to the three Battle pine names in the Grove trial."""
from pathlib import Path
import json
import sys
import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
import asset_import as api
import import_court as c
from grove_project import COPY,BUILD,WORK,MODELS,FOLDER,DEST,digest,independent

c.ROOT="/Game/"+DEST.removeprefix("Content/")
api.SCRATCH=c.ROOT+"/Checked"
BARK=Path("D:/Contention/tools/lookdev/models/fir_tree_01/textures")
MP=ue.MaterialProperty


def texture(path,name,style):
    tex=c.ingest(path,name)
    tc=ue.TextureCompressionSettings
    if style=="normal":
        c.rig.setp(tex,srgb=False,flip_green_channel=True,compression_settings=tc.TC_NORMALMAP)
    elif style=="data":
        c.rig.setp(tex,srgb=False,compression_settings=tc.TC_MASKS)
    else:
        c.rig.setp(tex,srgb=True,compression_settings=tc.TC_DEFAULT)
    if not c.LIB.save_loaded_asset(tex,False):
        raise ValueError("Save "+name)
    return tex


def graph(name):
    path=c.ROOT+"/"+name
    if c.LIB.does_asset_exist(path):
        mat=ue.load_asset(path)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,c.ROOT,ue.Material,ue.MaterialFactoryNew())
    c.rig.setp(mat,used_with_instanced_static_meshes=True)
    return c.G(mat)


def finish(g,links):
    # Broad sweeps of prevailing wind across the same map. Coordinates, never
    # frame number or instance order, choose the static bend. All lengths in cm.
    pos=g.n(ue.MaterialExpressionWorldPosition),""
    x,y=g.mask(pos,"r"),g.mask(pos,"g")
    age=g.n(ue.MaterialExpressionVertexColor),"A"
    def wave(a,b,c):
        phase=g.add(g.add(g.mul(x,a),g.mul(y,b)),c)
        return g._unary(ue.MaterialExpressionSine,phase)
    sweep=g.mul(g.vec("Wind cm",(78.,31.,0.,1)),wave(.0002222,.000061,.262))
    gust=g.mul(g.vec("Return cm",(-13.,41.,0.,1)),wave(-.000143,.000291,.13))
    links[MP.MP_WORLD_POSITION_OFFSET]=g.mul(age,g.add(sweep,gust))
    for prop,pin in links.items():
        if not c.MEL.connect_material_property(*pin,prop):
            raise ValueError(str(prop))
    c.finish(g.m)
    return g.m


def wood(files):
    g=graph("M_PineBark")
    layers={}
    for channel,style in (("diff","color"),("nor_gl","normal"),("arm","data")):
        path=BARK/("fir_tree_01_bark_"+channel+"_1k.jpg")
        files.append(path)
        layers[style]=texture(path,"T_Trunk_"+style,style)
    uv=g.n(ue.MaterialExpressionTextureCoordinate),""
    age=g.n(ue.MaterialExpressionVertexColor)
    albedo=g.tex("Bark",c.ST.SAMPLERTYPE_COLOR,layers["color"],uv),"RGB"
    normal=g.tex("Plates",c.ST.SAMPLERTYPE_NORMAL,layers["normal"],uv),"RGB"
    arm=g.tex("Surface",c.ST.SAMPLERTYPE_MASKS,layers["data"],uv)
    deep=g.vec("Grey",(.92,.884,.837,1))
    copper=g.vec("Copper",(2.41,1.327,.863,1))
    lichen=g.vec("Lichen",(.593,.914,.573,1))
    # Edge of the papery upper bark follows local colour breaks on each plate.
    patch=g.sat(g.add(g.mul(g.mask(albedo,"r"),7.9),-.291))
    t=g.sat(g.add(g.add(g.mul((age,"G"),1.23),-.24),g.mul(patch,.45)))
    tint=g.lerp(deep,copper,t)
    tint=g.lerp(tint,lichen,g.mul((age,"B"),patch))
    col=g.mul(g.mul(tint,albedo),g.mul((age,"R"),1.32))
    return finish(g,{MP.MP_BASE_COLOR:col,MP.MP_NORMAL:normal,MP.MP_SPECULAR:g.const(.226),
                     MP.MP_ROUGHNESS:g.add(.18,g.mul((arm,"G"),.77)),MP.MP_AMBIENT_OCCLUSION:(arm,"R")})


def foliage(files):
    g=graph("M_PineNeedles")
    c.rig.setp(g.m,blend_mode=ue.BlendMode.BLEND_MASKED,shading_model=ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,
               two_sided=True,opacity_mask_clip_value=.242)
    info=json.loads((BUILD/"pine_masks.json").read_bytes())
    path=BUILD/info["name"]
    if digest(path)!=info["sha"]:
        raise ValueError("Check needle coverage")
    files.append(path)
    tex=texture(path,"T_Pine","data")
    uv=g.n(ue.MaterialExpressionTextureCoordinate),""
    group=g.n(ue.MaterialExpressionVertexColor)
    mask=g.tex("Spray",c.ST.SAMPLERTYPE_MASKS,tex,uv)
    w=g.n(ue.MaterialExpressionWorldPosition),""
    # Tone shifts run across a group of trees. Neighbours share conditions.
    phase=g.add(g.mul(g.mask(w,"r"),.0002222),g.mul(g.mask(w,"g"),.000061))
    shift=g.add(g.mul(g._unary(ue.MaterialExpressionSine,g.add(phase,.262)),.348),.168)
    hue=g.sat(g.add(g.mul((group,"G"),.87),shift))
    leaf=g.lerp(g.vec("Blue",(.026,.047,.037,1)),g.vec("Gold",(.075,.088,.037,1)),hue)
    twig=g.vec("Wood",(.147,.079,.041,1))
    base=g.lerp(twig,leaf,(mask,"B"))
    color=g.mul(base,g.mul(g.add(.24,g.mul((mask,"G"),1.66)),(group,"R")))
    # Cambered spray normals describe a whole cluster. Avoid flipping a cluster
    # into black on the back of each of its tiny two-sided needles.
    normal=g.mul(g.vec("Cluster normal",(0,0,1,1)),(g.n(ue.MaterialExpressionTwoSidedSign),""))
    return finish(g,{MP.MP_NORMAL:normal,MP.MP_BASE_COLOR:color,MP.MP_ROUGHNESS:g.const(.798),MP.MP_SPECULAR:g.const(.162),
                     MP.MP_OPACITY_MASK:(mask,"R"),MP.MP_SUBSURFACE_COLOR:g.mul(color,.432)})


def main():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=COPY:
        raise RuntimeError("Independent pine study only")
    independent(COPY/DEST,COPY)
    files=[HERE/k for k in ("pine_growth.py","pine_needles.py","export_grove.py","import_grove.py","grove_survey.py")]
    files.extend([BUILD/"grove.json",BUILD/"pine_masks.json",WORK/"stock.json"])
    records=json.loads((BUILD/"grove.json").read_bytes())
    originals=json.loads((WORK/"stock.json").read_bytes())
    surfaces={"Bole":wood(files),"Needles":foliage(files)}
    folder="/Game/"+FOLDER.removeprefix("Content/")
    report={}
    for name in MODELS:
        file=BUILD/(name+".fbx")
        meta=BUILD/(name+".json")
        spec=json.loads(meta.read_bytes())
        path=independent(COPY/FOLDER/(name+".uasset"),COPY)
        if (spec["stock"]!=originals[name]["sha"] or
                records[name]!=dict(fbx=digest(file),record=digest(meta),readback=[{},{}])):
            raise ValueError("Stale export "+name)
        model=api.import_mesh(str(file),folder,spec,name=name,nanite=False,vertex_colours=True)
        slots=list(model.static_materials)
        if [str(s.material_slot_name) for s in slots]!=spec["slots"]:
            raise ValueError("Inspect reimport "+name)
        for slot in slots:
            slot.set_editor_property("material_interface",surfaces[str(slot.material_slot_name)])
        model.set_editor_property("static_materials",slots)
        ue.EditorStaticMeshLibrary.remove_collisions(model)
        if not c.LIB.save_loaded_asset(model,False):
            raise RuntimeError(name)
        report[name]=api.describe(model)
        files.extend([file,meta,path])
    bindings=WORK/"bindings.json"
    bindings.write_text(json.dumps(report,indent=1))
    files.append(bindings)
    files.extend(sorted((COPY/DEST).glob("*.uasset")))
    (WORK/"sources.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))
    ue.log("Imported pine models")


main()
