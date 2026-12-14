"""Unreal import for the street shop in the independent Battle project."""
from pathlib import Path
import json
import sys
import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
import import_court as c
import asset_import as api
from shop_plan import KEY,Shop
from shop_project import WORK,COPY,BUILD,DEST,NAME,ASSET,LIGHT,DAMAGE,independent,digest

TARGET="/Game/"+DEST.removeprefix("Content/")
c.ROOT=TARGET
api.SCRATCH=TARGET+"/Checked"
MP=ue.MaterialProperty
SURFACES={
    "Cement":("Concrete034",.59,.916,0),
    "Render":("Plaster007",.995,.907,0),
    "Brick":("Bricks105",.639,.995,0),
    "Felt":("Asphalt031",1.99,.973,0),
    "Wood":("Wood099",1.631,.973,0),
    "Paint":("PaintedPlaster017",1.36,.91,.036),
    "Cloth":("Plaster002",1.102,.933,0),
    "Metal":("Metal064",.91,.714,.416),
}


def save(obj):
    if not c.LIB.save_loaded_asset(obj,False):
        raise RuntimeError(obj.get_name())


def load(path):
    obj=ue.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def mask(filename):
    tex=c.ingest(BUILD/filename,"T_"+Path(filename).stem)
    c.rig.setp(tex,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_MASKS,
               address_x=ue.TextureAddress.TA_CLAMP,address_y=ue.TextureAddress.TA_CLAMP)
    save(tex)
    return tex


def surface(slot,layers):
    name="M_Grocer_"+slot
    if c.LIB.does_asset_exist(TARGET+"/"+name):
        mat=load(TARGET+"/"+name)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,TARGET,ue.Material,ue.MaterialFactoryNew())
    g=c.G(mat)
    def put(data,prop):
        if not c.MEL.connect_material_property(*data,prop):
            raise ValueError(name+" "+str(prop))
    def vec(name,rgb):
        return g.vec(name,(*rgb,1))
    def coord(idx):
        return g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=idx),""
    def sample(label,src,channel="Color",where=None):
        kind={"Color":c.ST.SAMPLERTYPE_COLOR,"NormalDX":c.ST.SAMPLERTYPE_NORMAL,
              "Roughness":c.ST.SAMPLERTYPE_MASKS}[channel]
        return g.tex(label,kind,load("/Game/Bench/Court/Proof/T_"+src+"_"+channel),where or uv)
    def coating(k):
        return g.tex(k,c.ST.SAMPLERTYPE_MASKS,layers[k],coord(1 if k!="Cavity" else 3))
    vertex=g.n(ue.MaterialExpressionVertexColor)
    col=(vertex,"")
    uv=coord(0)
    if slot=="Glass":
        c.rig.setp(mat,blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,two_sided=True,
                   translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        fresnel=g.n(ue.MaterialExpressionFresnel,exponent=3.36,base_reflect_fraction=.037),""
        seed=g.mask(coord(2),"g")
        grime=sample("Glass film","Concrete042A","Color",g.add(uv,seed)),"R"
        haze=g.sat(g.add(g.add(.124,g.mul(seed,.137)),g.mul(grime,.57)))
        put(g.sat(g.add(haze,g.mul(fresnel,.559))),MP.MP_OPACITY)
        put(g.lerp(g.mul(col,.744),vec("Reflection",(.345,.392,.411)),fresnel),MP.MP_BASE_COLOR)
        put(g.add(.137,g.mul(grime,.393)),MP.MP_ROUGHNESS)
        put(g.const(.391),MP.MP_SPECULAR)
        c.finish(mat)
        return mat
    src,gain,polish,metal=SURFACES[slot]
    base=sample("Colour",src)
    rough=g.mul((sample("Grain",src,"Roughness"),"R"),polish)
    relief=sample("Surface",src,"NormalDX"),"RGB"
    normal=g.lerp(vec("Flat",(0,0,1)),relief,.271 if slot in ("Metal","Paint","Cloth") else .756)
    body=g.mul(g.mul((base,"RGB"),gain),col)
    if slot in ("Cement","Render","Felt"):
        cavity=coating("Cavity")
        ao=g.add(.411,g.mul((cavity,"R"),.589))
        put(ao,MP.MP_AMBIENT_OCCLUSION)
        body=g.mul(body,g.add(.688,g.mul(ao,.312)))
        body=g.mul(body,g.add(g.add(1,g.mul((cavity,"B"),-.416)),g.mul((cavity,"G"),.211)))
    if slot in ("Render","Cement"):
        rain=coating("Rain")
        wet=g.sat(g.mul((rain,"R"),1.246))
        grit=sample("Blister","Concrete042A")
        edge=g.sat(g.mul(g.add((grit,"R"),-.064),12.2))
        if slot=="Render":
            coat=coating("Coat")
            chip=g.sat(g.add(g.mul((coat,"G"),1.46),g.mul(edge,-.544)))
            core=g.sat(g.add(g.mul((coat,"B"),1.38),g.mul(edge,-.572)))
            # Keep the chart continuous across separate masonry panels. Only
            # the older patches should carry the distinctive green staining.
            wash=sample("Lime","Plaster002","Color",g.mul(coord(1),14.873)),"RGB"
            old=g.sat(g.add(.718,g.mul((coat,"R"),-1.367)))
            lime=g.mul(g.mul(wash,col),.888)
            body=g.lerp(lime,body,old)
            body=g.lerp(body,g.mul(wash,vec("Repair",(.472,.451,.393))),g.mul((coat,"R"),.688))
            body=g.lerp(body,g.mul((grit,"RGB"),1.228),chip)
            brick=sample("Core","Bricks105","Color",g.mul(uv,2)),"RGB"
            body=g.lerp(body,g.mul(brick,vec("Kiln",(.489,.42,.357))),core)
        body=g.lerp(body,vec("Damp",(.047,.041,.033)),g.mul(wet,.739))
        body=g.lerp(body,vec("Algae",(.057,.073,.037)),g.sat(g.mul((rain,"G"),.793)))
        rough=g.lerp(rough,g.const(.63),wet)
    if slot=="Metal":
        oxide=g.sat(g.mul(g.add(g.add((base,"R"),g.mul((base,"B"),-1)),-.063),8.3))
        neglect=g.sat(g.mul(g.add((vertex,"A"),-.24),1.3))
        stain=g.mul(oxide,g.add(.192,g.mul(neglect,.472)))
        body=g.lerp(g.mul(col,g.add(.493,g.mul((base,"R"),1.411))),body,stain)
        rough=g.add(.336,g.mul(rough,.512))
    if slot=="Paint":
        enamel=g.sat(g.mul(g.add((vertex,"A"),-.352),3.2))
        broken=sample("Scratches","Concrete042A","Color",g.mul(uv,2.489)),"R"
        wear=g.mul(g.sat(g.mul(g.add(broken,-.217),6.731)),enamel)
        body=g.lerp(body,vec("Undercoat",(.187,.146,.108)),g.mul(wear,.617))
        rough=g.lerp(rough,g.add(.321,wear),g.mul(enamel,.734))
    put(normal,MP.MP_NORMAL)
    put(g.const(metal),MP.MP_METALLIC)
    put(g.sat(rough),MP.MP_ROUGHNESS)
    put(body,MP.MP_BASE_COLOR)
    c.finish(mat)
    return mat


def install(name,record,mats,path):
    mesh=api.import_mesh(str(BUILD/(name+".fbx")),"/Game/Environment/Buildings/Meshes",record,
                         name=name,nanite=False,vertex_colours=True)
    slots=list(mesh.static_materials)
    for slot in slots:
        slot.set_editor_property("material_interface",mats[str(slot.material_slot_name)])
    mesh.set_editor_property("static_materials",slots)
    save(mesh)
    actual=api.describe(mesh)
    if actual["materials"]!=[mats[s].get_path_name() for s in record["slots"]]:
        raise RuntimeError("Shop material order")
    path.write_text(json.dumps(actual,indent=1))


def main():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=COPY:
        raise ValueError("Independent shop trial only")
    independent(COPY/DEST,COPY)
    package=independent(COPY/ASSET,COPY)
    damaged=independent(COPY/DAMAGE,COPY)
    light=json.loads((BUILD/(LIGHT+".json")).read_bytes())
    panes=json.loads((BUILD/"shop_panes.json").read_bytes())
    if panes["source"]!=digest(BUILD/(NAME+".blend")) or len(panes["sheets"])!=116:
        raise ValueError("Run the shop Blender readback again")
    record=json.loads((BUILD/(NAME+".json")).read_bytes())
    files=json.loads((BUILD/"shop.json").read_bytes())
    weather=json.loads((BUILD/"shop_weather.json").read_bytes())
    if (record["plan"]!=json.loads(json.dumps(Shop().describe())) or record["plan"]!=weather["plan"]
        or set(record["slots"])!=set(SURFACES)|{"Glass"}):
        raise ValueError("Check the shop record")
    files.update(weather["masks"])
    files.update(json.loads((BUILD/"shop_glass.json").read_bytes()))
    if (light["name"]!=LIGHT or light["change"]["opening"]!=3 or
        any(light[k]!=record[k] for k in ("plan","openings","bounds","slots","pivot_m","linen"))):
        raise ValueError("Incompatible shop light state")
    for path,sha in files.items():
        if digest(BUILD/path)!=sha:
            raise ValueError("Rebuild "+path)
    layers={k:mask(KEY+"_"+k+".png") for k in ("Rain","Coat")}
    layers["Cavity"]=mask("shop_cavity.png")
    mats={slot:surface(slot,layers) for slot in record["slots"]}
    bindings=WORK/"bindings.json"
    install(NAME,record,mats,bindings)
    install(LIGHT,light,mats,WORK/"light.json")
    paths=[HERE/(n+".py") for n in ("shop_plan","shop_walls","shop_front","shop_roof","shop_weather",
           "home_plan","home_mesh","field_mesh","wall_weather","variation","export_shop","import_shop")]
    paths.extend([HERE/"shop_panes.py",HERE/"shop_readback.py",BUILD/"shop_panes.json",
                  HERE/"shop_glass.py",HERE/"export_shop_glass.py",bindings,package,damaged,
                  WORK/"light.json",BUILD/"shop_glass.json",BUILD/"shop.json",BUILD/"shop_weather.json"])
    paths.extend(BUILD/f for f in files)
    paths.extend(sorted((COPY/DEST).glob("*.uasset")))
    (WORK/"sources.json").write_text(json.dumps({str(p):digest(p) for p in paths},indent=1))
    ue.log("Imported village shop")


main()
