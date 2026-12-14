"""Private Battle trial for the two Brodek plots. Bind real scanned materials by name."""
import sys
import json
from pathlib import Path
import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
import import_court as c
import asset_import as api
import village_glass
from field_snapshot import TRIAL,FIELD,independent,digest
from home_plan import Plan,KEYS
from home_mesh import SURFACES

DEST="/Game/Bench/Field/Homes"
FOLDER="/Game/Environment/Buildings/Meshes"
BUILD=FIELD/"Build"
LOG=FIELD/"Homes"
c.ROOT=DEST
api.SCRATCH=DEST+"/Checked"


def scan(source,channel):
    label=f"T_{source}_{channel}"
    obj=ue.load_asset("/Game/Bench/Court/Proof/"+label)
    if not obj:
        raise ValueError(label)
    return obj


def weather(name):
    obj=c.ingest(BUILD/(name+".png"),"T_"+name)
    c.rig.setp(obj,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_MASKS,
               address_x=ue.TextureAddress.TA_CLAMP,address_y=ue.TextureAddress.TA_CLAMP)
    if not c.LIB.save_loaded_asset(obj,False):
        raise RuntimeError(name)
    return obj


def surface(key,slot,layers):
    if slot=="Glass" and key=="village_cottage":
        return village_glass.instance(DEST,village_glass.glass(DEST),"Cottage",.3763)
    name=key+"_"+slot
    c.block.SURFACES[name]=SURFACES[slot]
    tex=SURFACES[slot][0]
    maps={(tex,channel):scan(tex,channel) for channel in ("Color","NormalDX","Roughness")} if tex else {}

    def build(_,maps,g,colour,rough):
        def vec(label,rgb):
            return g.vec(label,(*rgb,1))
        def texture(label,asset,uv):
            return g.tex(label,c.ST.SAMPLERTYPE_COLOR,scan(asset,"Color"),uv),"RGB"
        vertex=g.n(ue.MaterialExpressionVertexColor),""
        body=g.mul(colour,vertex)
        uv=g.n(ue.MaterialExpressionTextureCoordinate),""
        if slot=="Gap":
            return colour,rough
        if slot=="Glass":
            grazing=g.n(ue.MaterialExpressionFresnel,exponent=3.1,base_reflect_fraction=.027),""
            return g.lerp(g.mul(body,1.42),vec("Haze",(.196,.218,.227)),g.add(.093,g.mul(grazing,.883))),rough
        # Wet lime at the skirting, loss of render and exposed brick follow this footprint.
        if slot in ("Render","Brick","Stone","Ash","Paint"):
            chart=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
            rain=g.tex("Rain",c.ST.SAMPLERTYPE_MASKS,layers["Rain"],chart)
            dirt=g.sat(g.mul((rain,"R"),1.267))
            moss=g.sat(g.mul((rain,"G"),.91))
            detail=texture("Grit","Concrete042A",uv)
            grain=g.sat(g.mul(g.add(g.mask(detail,"r"),-.085),13))
            if slot=="Render":
                coat=g.tex("Coat",c.ST.SAMPLERTYPE_MASKS,layers["Coat"],chart)
                binder=g.mul(texture("Lime","Plaster002",uv),vec("Wash",(.545,.551,.468)))
                body=g.lerp(body,binder,g.sat(g.add(.27,g.mul((coat,"R"),.574))))
                chip=g.sat(g.add(g.mul((coat,"G"),1.36),g.mul(grain,-.46)))
                core=g.sat(g.add(g.mul((coat,"B"),1.42),g.mul(grain,-.54)))
                body=g.lerp(body,g.mul(detail,1.1),chip)
                clay=texture("Core","Bricks105",g.mul(uv,2.146))
                body=g.lerp(body,g.mul(clay,vec("Fired",(.544,.311,.204))),core)
            if slot=="Brick":
                body=g.mul(body,g.add(.706,g.mul(.406,grain)))
                if key=="village_barn":
                    # Patches of a former lime wash remain between the exposed courses.
                    pos=g.n(ue.MaterialExpressionWorldPosition),""
                    level=g.mask(pos,"b")
                    edge=g.sat(g.add(g.mul(level,-.0057),1.167))
                    damp=g.sat(g.add(g.mul(dirt,.793),g.mul(edge,.397)))
                    bloom=g.sat(g.add(g.mul(grain,-1.58),g.mul(damp,2.016)))
                    body=g.mul(body,vec("Fire",(.84,.762,.708)))
                    body=g.lerp(body,g.mul(detail,1.363),g.mul(bloom,.696))
                    dirt=g.mul(damp,.87)
            if slot in ("Ash","Paint"):
                # Lighten the exposed fibres, especially on the painted posts.
                raw=texture("Fibres","Wood098",uv)
                age=g.sat(g.add(g.mul(g.mask(raw,"r"),3.57),-1.032))
                body=g.lerp(body,g.mul(raw,.304),g.mul(age,.503 if slot=="Paint" else .217))
                dirt=g.mul(dirt,.764)
                if key=="village_barn":
                    # Silvering follows the old boards. Leave the fresh offcuts warmer.
                    old=g.sat(g.add(g.mul(g.mask(vertex,"b"),1.57),g.mul(g.mask(vertex,"r"),-.831)))
                    sun=g.mul(old,g.add(.223,g.mul(grain,.591)))
                    body=g.lerp(body,g.mul(raw,vec("Silver",(.421,.437,.451))),sun)
            body=g.lerp(body,vec("Silt",(.043,.034,.025)),g.mul(dirt,.76))
            body=g.lerp(body,vec("Algae",(.038,.045,.019)),g.mul(moss,.76))
            rough=g.lerp(rough,g.const(.71),dirt)
        elif slot=="Sheet":
            # Oxidised margins and old sheets differ from a pair of later replacements.
            bare=g.sat(g.add(g.mul(g.mask(vertex,"b"),3.3),-1.99))
            scale=texture("Steel bloom","Plaster007",uv)
            rust=g.sat(g.add(g.mul(g.mask(scale,"r"),-5.1),2.04))
            rust=g.mul(rust,g.add(1,g.mul(bare,-.9)))
            body=g.lerp(body,vec("Oxide",(.136,.051,.024)),g.mul(rust,.791))
            rough=g.lerp(rough,g.const(.89),rust)
        elif slot=="Tile":
            pos=g.n(ue.MaterialExpressionWorldPosition),""
            grain=g.append2(g.mul(g.mask(pos,"r"),.0029),g.mul(g.mask(pos,"b"),.0017))
            runoff=texture("Lichen","Plaster007",grain)
            wet=g.sat(g.add(g.mul(g.mask(runoff,"r"),-4.8),2.274))
            body=g.lerp(body,vec("Dark",(.039,.027,.014)),g.mul(wet,.711))
        return body,rough
    return c.material(name,maps,build)


def main():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=TRIAL:
        raise RuntimeError("Use only the private Battle copy")
    independent(TRIAL/"Content/Bench/Field/Homes")
    records=json.loads((BUILD/"homes.json").read_bytes())
    masks=json.loads((BUILD/"small_weather.json").read_bytes())
    report={}
    for key in KEYS:
        name="SM_"+key
        meta=records[name]
        rec=json.loads((BUILD/(name+".json")).read_bytes())
        plan=json.loads(json.dumps(Plan(key).describe()))
        if (rec["name"]!=name or rec["plan"]!=plan or masks[key]["plan"]!=plan
            or digest(BUILD/(name+".fbx"))!=meta["fbx"] or meta["readback"]!=[{},{}]
            or digest(BUILD/(name+".json"))!=meta["record"]):
            raise RuntimeError("Rebuild geometry and weather "+key)
        independent(TRIAL/"Content/Environment/Buildings/Meshes"/(name+".uasset"))
        for path,sha in masks[key]["masks"].items():
            if digest(BUILD/path)!=sha:
                raise ValueError(path)
        layers={k:weather(key+"_"+k) for k in ("Rain","Coat")}
        materials={slot:surface(key,slot,layers) for slot in rec["slots"]}
        model=api.import_mesh(str(BUILD/(name+".fbx")),FOLDER,rec,name=name,nanite=True,vertex_colours=True)
        slots=list(model.static_materials)
        for entry in slots:
            entry.set_editor_property("material_interface",materials[str(entry.material_slot_name)])
        model.set_editor_property("static_materials",slots)
        if not c.LIB.save_loaded_asset(model,False):
            raise RuntimeError("Save "+name)
        actual=api.describe(model)
        if actual["materials"]!=[materials[s].get_path_name() for s in rec["slots"]]:
            raise RuntimeError("Check materials "+name)
        report[name]=actual
    (LOG/"bindings.json").write_text(json.dumps(report,indent=1))
    paths=[HERE/n for n in ("home_plan.py","home_mesh.py","home_walls.py","home_roofs.py",
           "export_homes.py","home_weather.py","import_homes.py","village_glass.py","wall_weather.py")]
    paths.extend([BUILD/"homes.json",BUILD/"small_weather.json"])
    paths.extend(sorted((TRIAL/"Content/Bench/Field/Homes").glob("*.uasset")))
    (LOG/"sources.json").write_text(json.dumps({str(p):digest(p) for p in paths},indent=1))
    ue.log("Imported Brodek homes")


main()
