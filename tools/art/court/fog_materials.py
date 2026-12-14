"""Surface response for the fog level. All fields use the mesh axes in metres."""
import unreal as ue
import import_court as c
from import_court import ST


def finish(name,maps,g,colour,rough):
    uv=g.n(ue.MaterialExpressionTextureCoordinate),""
    source,scale,*_=c.block.SURFACES[name]
    x=g.mul(g.mask2(uv,"r"),scale)
    y=g.mul(g.add(g.mask2(uv,"g"),-1),scale)
    wall={"Precast":"Panel","Board":"Panel","Gable":"Ochre","BurntBrick":"Brick",
          "Firebrick":"Brick","Steps":"Panel","Coping":"Panel","Rust":"Panel"}
    if name in wall:
        width=16 if name=="Gable" else 64
        st=g.append2(g.add(.5,g.mul(x,1/width)),g.mul(y,1/32))
        field=g.tex("Runoff",ST.SAMPLERTYPE_MASKS,maps[wall[name]],st)
        damp,chalk,detail=[(field,k) for k in "RGB"]
        if name in ("BurntBrick","Firebrick"):
            depth=g.tex("Depth",ST.SAMPLERTYPE_MASKS,maps[source,"Displacement"],uv)
            mortar=g.sat(g.mul(g.add(.392,g.mul((depth,"R"),-1)),5))
            colour=g.lerp(colour,g.vec("Grout",(.286,.251,.223,1)),g.mul(mortar,.69))
        if name=="Gable":
            exposed=g.tex("Substrate",ST.SAMPLERTYPE_COLOR,maps["Concrete034","Color"],g.mul(uv,1.03))
            colour=g.lerp(colour,g.mul((exposed,"RGB"),.66),chalk)
            colour=g.lerp(colour,g.mul((exposed,"RGB"),.122),detail)
        else:
            colour=g.mul(colour,g.add(.677,g.mul(detail,.65)))
            colour=g.lerp(colour,g.vec("Chalk",(.352,.307,.264,1)),g.mul(chalk,.58))
        colour=g.mul(colour,g.add(1,g.mul(damp,-.727)))
        rough=g.lerp(rough,g.const(.7),damp)
    if name in ("Tar","Flag","Turf","Slate","Grey"):
        st=g.append2(g.mul(y,1/54),g.mul(g.add(x,4),1/24))
        wet=g.tex("Weather",ST.SAMPLERTYPE_MASKS,maps["Street"],st)
        colour=g.mul(colour,g.add(.448,g.mul((wet,"B"),1.141)))
        if name in ("Tar","Flag"):
            colour=g.mul(colour,g.add(1,g.mul((wet,"G"),-.597)))
            water=g.mul((wet,"R"),1 if name=="Tar" else .28)
            colour=g.lerp(colour,g.vec("StandingWater",(.093,.099,.11,1)),water)
            rough=g.lerp(rough,g.const(.082),water)
            scan=g.tex("DryNormal",ST.SAMPLERTYPE_NORMAL,maps[source,"NormalDX"],uv)
            normal=g.lerp((scan,"RGB"),g.vec("Flat",(0,0,1,1)),water)
            if not c.MEL.connect_material_property(*normal,c.MP.MP_NORMAL):
                raise ValueError("Puddle normal")
    if name in ("Glass","Clear","Cloud"):
        sheen=g.n(ue.MaterialExpressionFresnel,exponent=3.6,base_reflect_fraction=.017),""
        colour=g.lerp(colour,g.vec("Sky",(.13,.155,.196,1)),sheen)
    return colour,rough


def make():
    maps={}
    for source in sorted({v[0] for v in c.block.SURFACES.values() if v[0]}):
        for channel in ("Color","Roughness","NormalDX","AmbientOcclusion","Displacement"):
            if channel=="Displacement" and source!="Bricks105":
                continue
            if not (c.CC0/source/f"{source}_2K-JPG_{channel}.jpg").exists():
                continue
            for area in ("Works","Proof"):
                path=f"/Game/Bench/Court/{area}/T_{source}_{channel}"
                if c.LIB.does_asset_exist(path):
                    maps[source,channel]=ue.load_asset(path)
                    break
            else:
                maps[source,channel]=c.texture(source,channel)
    for key in ("Panel","Brick","Ochre","Street"):
        name="T_"+key
        t=c.ingest(c.OUT/(name+".tga"),name)
        c.rig.setp(t,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_MASKS)
        c.LIB.save_loaded_asset(t)
        maps[key]=t
    return {k:c.material(k,maps,finish) for k in c.block.SURFACES}
