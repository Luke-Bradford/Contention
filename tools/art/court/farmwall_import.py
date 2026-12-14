"""Use the live walls' existing material slots. Do not add fixed geometry over runtime gaps."""
import json,sys
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import import_court as c
from farmwall_project import (WORK,TRIAL,BASE,DEST,ROOF,BUILD,SLOTS,NAMES,read,digest,independent)

c.ROOT="/Game/"+DEST[8:]
ROOT="/Game/Environment/Dressing/"
MP=c.MP


def load(path):
    result=u.load_asset(path)
    if not result:
        raise ValueError(path)
    return result


def bake(tag):
    path=BUILD/(tag+".png")
    label="T_Farm"+tag+"_"+digest(path)[:10]
    if c.LIB.does_asset_exist(c.ROOT+"/"+label):
        return load(c.ROOT+"/"+label)
    t=c.ingest(path,label)
    tc=u.TextureCompressionSettings
    c.rig.setp(t,srgb=False,compression_settings=tc.TC_MASKS if tag=="Stone" else tc.TC_NORMALMAP)
    if not c.LIB.save_loaded_asset(t,False):
        raise ValueError("Check "+label)
    return t


def location(g,cap):
    pos=g.n(u.MaterialExpressionWorldPosition),""
    x=g.add(g.mul(g.mask(pos,"r"),.01),-207.)
    y=g.add(g.mul(g.mask(pos,"g"),-.01),-386.)
    z=g.mul(g.mask(pos,"b"),.01)
    def absolute(t):
        return g._unary(u.MaterialExpressionAbs,t)
    def nonnegative(t):
        return g._unary(u.MaterialExpressionFloor,g.sat(g.add(1.,t)))
    e=g.add(absolute(x),-40.)
    n=g.add(absolute(y),-35.)
    horizontal=nonnegative(g.add(absolute(e),g.mul(absolute(n),-1.)))
    distance=g.lerp(e,n,horizontal)
    along=g.lerp(y,x,horizontal)
    side=g.lerp(g.add(2.,nonnegative(x)),nonnegative(y),horizontal)
    second=nonnegative(along)
    group=g.add(g.mul(side,2.),second)
    station=g.add(along,g.add(41.52,g.mul(-41.,second)))
    height=z
    if cap:
        # Turn the grain over both lips, allowing for the 4 mm raised cross-run.
        top=g.add(1.304,g.mul(horizontal,-.004))
        drop=g.sat(g.mul(g.add(top,g.mul(z,-1.)),1/.07))
        height=g.add(-.81,g.mul(distance,g.add(1.,g.mul(.18,drop))))
    u0=g.mul(station,1/42.04)
    v0=g.mul(g.add(group,g.mul(g.add(1.36,g.mul(height,-1.)),1/2.68)),.125)
    # Only the stone and the exposed coping. Leave the gate piers and all
    # other uses of the concrete and fieldstone instances on their old inputs.
    def within(t,limit):
        return g.sat(g.mul(g.add(limit,g.mul(absolute(t),-1.)),80.))
    region=g.mul(within(distance,.398),g.mul(within(x,40.44),within(y,35.44)))
    if cap:
        region=g.mul(region,within(g.add(z,-1.233),.161))
    # The overlapping halves meet at station zero. Use the continuous
    # metric coordinates for filtering, so the atlas jump won't blur a column.
    continuous=g.append2(g.mul(along,1/42.04),g.mul(height,-1/(8*2.68)))
    return g.append2(u0,v0),region,g.append2(along,height),continuous


def parent(label,cap,atlas,norm):
    path=c.ROOT+"/"+label
    if c.LIB.does_asset_exist(path):
        return load(path)
    original=ROOT+"M_Surface"
    mat=c.LIB.duplicate_asset(original,path)
    if not mat:
        raise ValueError("Unable to duplicate original master")
    g=c.G(mat)
    def vec(name,values):
        return g.vec(name,(*values,1.))
    def bind(field,source):
        previous=c.MEL.get_material_property_input_node(mat,field)
        if not previous:
            raise ValueError("Check source property "+str(field))
        output=c.MEL.get_material_property_input_node_output_name(mat,field)
        result=g.lerp((previous,output),source,region)
        if not c.MEL.connect_material_property(*result,field):
            raise ValueError("Bind "+str(field))
    chart,region,run,continuous=location(g,cap)
    mix=g.tex("Bed",c.ST.SAMPLERTYPE_MASKS,atlas,chart)
    relief=g.tex("Bedding",c.ST.SAMPLERTYPE_NORMAL,norm,chart)
    for sample in (mix,relief):
        c.rig.setp(sample,mip_value_mode=u.TextureMipValueMode.TMVM_DERIVATIVE)
    for name,cls in (("DDX(UVs)",u.MaterialExpressionDDX),("DDY(UVs)",u.MaterialExpressionDDY)):
        delta=g._unary(cls,continuous)
        for sample in (mix,relief):
            g.link(*delta,sample,name)
    light,hue,moss=(mix,"R"),(mix,"G"),(mix,"B")
    grit=g.tex("LimeGrain",c.ST.SAMPLERTYPE_COLOR,load(ROOT+"Textures/T_Concrete046_Color"),g.mul(run,.814))
    rock=g.tex("Mineral",c.ST.SAMPLERTYPE_COLOR,load(ROOT+"Textures/T_Rock063_Color"),g.mul(run,.723))
    micro=g.tex("Pits",c.ST.SAMPLERTYPE_NORMAL,load(ROOT+"Textures/T_Concrete046_NormalDX"),g.mul(run,1.378))
    cool=vec("Ash",(.223,.214,.188) if cap else (.128,.141,.143))
    warm=vec("Sand",(.326,.273,.208) if cap else (.274,.202,.131))
    grain=g.add(.578,g.add(g.mul((rock,"R"),.68),g.mul((grit,"G"),.65)))
    base=g.mul(g.lerp(cool,warm,hue),g.mul(grain,light))
    patch=g.mul(vec("Lichen",(.055,.068,.029)),grain)
    coat=g.lerp(base,patch,g.mul(moss,.81))
    vc=g.n(u.MaterialExpressionVertexColor)
    bind(MP.MP_BASE_COLOR,g.mul(coat,(vc,"R")))
    bind(MP.MP_NORMAL,g.lerp((relief,"RGB"),(micro,"RGB"),.318))
    bind(MP.MP_ROUGHNESS,g.sat(g.add(.69,g.add(g.mul(light,.25),g.mul(moss,-.21)))))
    c.finish(mat)
    return mat


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Private farm only")
    independent(TRIAL/DEST,TRIAL)
    plan=read(BUILD/"wall.json")
    for name,sha in plan["sources"].items():
        if digest(Path(name))!=sha:
            raise ValueError("Rebuild "+name)
    pins=plan["sources"]
    for p in (Path(__file__).resolve(),HERE/"import_court.py",HERE.parents[1]/"unreal/town_edge_surfaces.py",BUILD/"wall.json"):
        pins[str(p)]=digest(p)
    previous={}
    if (WORK/"packages.json").exists():
        if (WORK/"packages.sha256").read_text().strip().lower()!=digest(WORK/"packages.json"):
            raise ValueError("Check prior package index")
        previous=read(WORK/"packages.json")
        for k,sha in previous["files"].items():
            if digest(independent(TRIAL/k,TRIAL))!=sha:
                raise ValueError("Check previous trial "+k)
    elif any(digest(independent(TRIAL/k,TRIAL))!=digest(BASE/k) for k in SLOTS):
        raise ValueError("Check original slots")
    atlas,norm=bake("Stone"),bake("Relief")
    key=digest(Path(__file__))[:7]+digest(BUILD/"wall.json")[:7]
    parents={}
    for n in NAMES:
        inst=load(ROOT+"MI_"+n)
        label="M_Farm"+n+"_"+key
        new=parent(label,n=="Concrete",atlas,norm)
        expected=previous["parents"][ROOT+"MI_"+n] if previous else ROOT+"M_Surface"
        if inst.get_editor_property("parent").get_path_name().split(".")[0]!=expected:
            raise ValueError("Unexpected master")
        inst.set_editor_property("parent",new)
        c.MEL.update_material_instance(inst)
        inst.modify(True)
        if not c.LIB.save_loaded_asset(inst,False) or inst.get_editor_property("parent")!=new:
            raise ValueError("Resave "+n)
        parents[ROOT+"MI_"+n]=new.get_path_name().split(".")[0]
    paths=SLOTS|{p.relative_to(TRIAL).as_posix() for p in (TRIAL/DEST).rglob("*") if p.is_file()}
    files={p:digest(independent(TRIAL/p,TRIAL)) for p in sorted(paths)}
    old=set(previous.get("superseded",[]))
    for name in set(previous.get("parents",{}).values())-set(parents.values()):
        old.add("Content/"+name.removeprefix("/Game/")+".uasset")
    record=dict(roof=digest(ROOF/"packages.json"),parents=parents,files=files,sources=pins,superseded=sorted(old))
    (WORK/"packages.json").write_text(json.dumps(record,indent=1))
    u.log("Verified addressable farm stone")


if __name__=="__main__":
    main()
