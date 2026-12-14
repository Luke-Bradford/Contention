"""Bind only the two civil fleet names in the isolated Battle vehicle project."""
from pathlib import Path
import json
import sys
import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
import asset_import as api
import import_court as c
from saloon_project import COPY,BUILD,WORK,STATES,asset,DEST as PACKAGES,digest,independent
from shed_kit import HASH
from saloon_kit import channels,LOAD_THRESHOLD

DEST="/Game/"+PACKAGES.removeprefix("Content/")
api.SCRATCH=DEST+"/Checked"
c.ROOT=DEST
MP=ue.MaterialProperty

def checked(path):
    value=ue.load_asset(path)
    if not value:
        raise RuntimeError(path)
    return value


def save(obj):
    if not c.LIB.save_loaded_asset(obj,False):
        raise RuntimeError("Cannot save "+obj.get_path_name())



def address(g,channel):
    # Hash the component pivot once per parked position across every panel.
    space=ue.MaterialPositionTransformSource
    origin=g.n(ue.MaterialExpressionTransformPosition,
               transform_source_type=space.TRANSFORMPOSSOURCE_LOCAL,
               transform_type=space.TRANSFORMPOSSOURCE_WORLD)
    g.link(g.n(ue.MaterialExpressionConstant3Vector),"",origin,"")
    p=origin,""
    a,b,c1,scale=HASH
    a,b=channels(a,b)[channel]
    phase=g.add(g.mul(g.mask(p,"r"),a*scale/100),g.mul(g.mask(p,"g"),b*scale/100))
    def fract(v):
        return g._unary(ue.MaterialExpressionFrac,v)
    return fract(g.mul(fract(phase),c1))



def material(key,slot,mask,burn):
    name="M_"+key+"_"+slot
    if c.LIB.does_asset_exist(DEST+"/"+name):
        mat=checked(DEST+"/"+name)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,DEST,ue.Material,ue.MaterialFactoryNew())
    g=c.G(mat)
    def put(pin,prop):
        if not c.MEL.connect_material_property(*pin,prop):
            raise ValueError(str(prop))
    def vec(name,colour):
        return g.vec(name,(*colour,1))
    def scan(label,source,channel,coord,style=c.ST.SAMPLERTYPE_COLOR):
        return g.tex(label,style,checked("/Game/Bench/Court/Proof/T_"+source+"_"+channel),coord)
    uv=g.n(ue.MaterialExpressionTextureCoordinate),""
    vertex=g.n(ue.MaterialExpressionVertexColor)
    seed=address(g,"paint")
    shifted=g.add(uv,g.append2(g.mul(seed,.808),g.mul(seed,1.622)))
    if slot=="Windows":
        c.rig.setp(mat,blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,
                   translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        rim=g.n(ue.MaterialExpressionFresnel,exponent=3.332,base_reflect_fraction=.026),""
        dirt=scan("Glass grime","Concrete034","Color",shifted),"R"
        edge=g.mul(rim,.609)
        colour=g.lerp(vec("Glass",(.041,.071,.08)),vec("Sky",(.293,.381,.432)),rim)
        rough=g.add(.128,g.mul(dirt,.18))
        opacity=g.sat(g.add(g.add(.231,edge),g.mul(dirt,.326)))
        put(opacity,MP.MP_OPACITY)
        put(g.const(.647),MP.MP_SPECULAR)
        metal=g.const(.146)
    elif slot=="Rack":
        c.rig.setp(mat,blend_mode=ue.BlendMode.BLEND_MASKED,opacity_mask_clip_value=.5)
        put(g._unary(ue.MaterialExpressionFloor,g.add(address(g,"load"),1.-LOAD_THRESHOLD)),MP.MP_OPACITY_MASK)
        grain=scan("Grain","Wood099","Color",g.mul(uv,1.633)),"R"
        colour=g.mul((vertex,""),g.add(.328,g.mul(grain,1.45)))
        metal=g._unary(ue.MaterialExpressionFloor,g.mul((vertex,"A"),2))
        rough=g.const(.709)
    elif slot=="Details":
        alpha=vertex,"A"
        metal=g._unary(ue.MaterialExpressionFloor,g.mul(alpha,2))
        rough=g.add(g.mul(alpha,2),g.mul(metal,-1))
        albedo=scan("Grain","Concrete034","Color",g.mul(shifted,1.769)),"R"
        colour=g.mul((vertex,""),g.add(.776,g.mul(albedo,1.331)))
        if burn:
            soot=scan("Soot","Asphalt031","Color",g.mul(shifted,.924)),"RGB"
            colour=g.mul(colour,g.add(.393,g.mul(soot,2.37)))
        else:
            wheel=g.sat(g.mul(g.add(alpha,-.873),16))
            rim=g.sat(g.mul(g.add(alpha,-.954),39))
            oxide=scan("Pitting","Metal064","Color",g.mul(shifted,3.24))
            service=g.sat(g.mul(g.add(.34,g.mul(address(g,"care"),-1)),3.42))
            h=g.sat(g.mul(g.add(g.add((oxide,"R"),g.mul((oxide,"B"),-1)),-.075),9.3))
            stained=g.mul(colour,g.add(.492,g.mul((oxide,"R"),1.178)))
            neglect=g.add(.19,g.mul(service,.604))
            stained=g.lerp(stained,g.mul((oxide,"RGB"),.53),g.mul(g.mul(h,rim),neglect))
            stained=g.add(stained,g.mul(vec("Road dust",(.094,.069,.047)),g.mul(albedo,.693)))
            colour=g.lerp(colour,stained,wheel)
            metal=g.lerp(metal,g.mul(rim,.412),wheel)
            rough=g.lerp(rough,g.add(.832,g.mul(rim,-.322)),wheel)
        put(g.const(.302),MP.MP_SPECULAR)
    elif slot=="Coachwork":
        chart=g.tex("Weather",c.ST.SAMPLERTYPE_MASKS,mask,
                    (g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""))
        ao=chart,"R"
        put(ao,MP.MP_AMBIENT_OCCLUSION)
        oxidation=scan("Oxide","Metal064","Color",g.mul(shifted,1.293))
        dirt=scan("Road film","Concrete034","Color",g.mul(shifted,1.815)),"R"
        coarse=scan("Ash","Asphalt031","Color",g.mul(shifted,.507)),"R"
        patina=g.sat(g.mul(g.add(g.add((oxidation,"R"),g.mul((oxidation,"B"),-1)),-.027),8.15))
        if burn:
            # Large dark hot zones with blistered oxide and powdery ash.
            black=g.mul(vec("Carbon",(.039,.039,.037)),g.add(.22,g.mul(dirt,1.293)))
            flake=g.mul((oxidation,"RGB"),vec("Oxidation",(1.28,.72,.368)))
            ash=scan("Patch","Metal064","Color",g.mul(shifted,.336)),"B"
            patches=g.sat(g.mul(g.add(g.add((vertex,"B"),g.mul(ash,1.86)),-.862),3.74))
            haze=g.sat(g.mul(g.add(g.add(ash,g.mul(dirt,.453)),-.193),4.53))
            colour=g.lerp(black,flake,g.mul(patches,g.add(.366,g.mul(patina,.637))))
            colour=g.lerp(colour,vec("Powder",(.264,.238,.199)),g.mul(haze,.338))
            wear=g.const(.816)
            rough=g.add(.666,g.mul(coarse,.84))
            metal=g.const(.218)
        else:
            # Three muted paint families. Each surface keeps the same colour
            # throughout a shot and across views of the same parked address.
            new=g.sat(g.mul(g.add(seed,-.447),4.02))
            blue=g.sat(g.mul(g.add(seed,-.829),11.98))
            body=g.lerp(vec("Ivory",(.533,.475,.344)),vec("Garnet",(.323,.048,.032)),new)
            body=g.lerp(body,vec("Petrol",(.044,.134,.152)),blue)
            body=g.mul(body,g.mul((vertex,"R"),1.119))
            body=g.mul(body,g.add(.913,g.mul(coarse,.677)))
            edge=g.add(g.mul((chart,"G"),.488),g.mul((vertex,"B"),.256))
            rust=g.sat(g.mul(g.add(g.add(edge,g.mul(patina,.48)),-.662),3.65))
            spray=g.sat(g.mul(g.add(g.add(g.mul((vertex,"G"),.67),g.mul(dirt,1.6)),-.51),1.386))
            kept=g.sat(g.mul(g.add(address(g,"care"),-.326),2.18))
            wear=g.sat(g.add(g.mul((chart,"B"),.194),g.mul(spray,.775)))
            wear=g.mul(wear,g.add(1,g.mul(kept,-.607)))
            rust=g.mul(rust,g.add(1,g.mul(kept,-.74)))
            colour=g.lerp(body,g.mul((oxidation,"RGB"),.673),rust)
            colour=g.lerp(colour,vec("Dust",(.144,.119,.078)),wear)
            rough=g.sat(g.add(g.add(g.add(.315,g.mul(kept,-.114)),g.mul(rust,.413)),g.mul(wear,.549)))
            metal=g.const(.096)
        normal=scan("Blister","Metal064","NormalDX",g.mul(shifted,1.293),c.ST.SAMPLERTYPE_NORMAL)
        put(g.lerp(vec("Flat",(0,0,1)),(normal,"RGB"),g.add(.036,g.mul(wear,.712))),MP.MP_NORMAL)
        colour=g.mul(colour,g.add(.686,g.mul(ao,.314)))
    else:
        raise ValueError(slot)
    put(colour,MP.MP_BASE_COLOR)
    put(rough,MP.MP_ROUGHNESS)
    put(metal,MP.MP_METALLIC)
    c.finish(mat)
    return mat


def vehicle(file,folder,record,materials):
    # Fleet vehicles use the game's +X longitudinal axis. The generic building
    # record reader only accepts -Y. Keep the shared FBX import, axis conversion
    # and bounding-box checks and validate the vehicle contract separately.
    key=record["name"]
    if record["front"]!="+X" or record["units"]!="metres" or record["pivot_m"]!=[0,0,0]:
        raise ValueError("Vehicle pivot "+key)
    ui=ue.FbxImportUI()
    c.rig.setp(ui,import_mesh=True,import_as_skeletal=False,import_materials=False,import_textures=False,
               import_animations=False,mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH)
    c.rig.setp(ui.static_mesh_import_data,combine_meshes=True,generate_lightmap_u_vs=False,
               auto_generate_collision=False,vertex_color_import_option=ue.VertexColorImportOption.REPLACE,
               normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    model=api._import_once(str(file),folder,key,ui)
    api.check_against_record(model,record)
    settings=model.get_editor_property("nanite_settings")
    settings.enabled=False
    model.set_editor_property("nanite_settings",settings)
    slots=list(model.static_materials)
    for slot in slots:
        slot.set_editor_property("material_interface",materials[str(slot.material_slot_name)])
    model.set_editor_property("static_materials",slots)
    return model


def main():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=COPY:
        raise RuntimeError("Isolated vehicle study only")
    independent(COPY/PACKAGES,COPY)
    sources=[HERE/k for k in ("saloon_kit.py","export_saloons.py","import_saloons.py","shed_kit.py","field_mesh.py")]
    sources.append(BUILD/"saloons.json")
    records=json.loads(sources[-1].read_bytes())
    models={}
    for state in STATES:
        key="SM_saloon_"+state
        file=BUILD/(key+".fbx")
        path=BUILD/(key+".json")
        png=BUILD/(key+".png")
        spec=json.loads(path.read_bytes())
        if (key!=spec["name"] or spec["state"]!=state or
            records[key]!=dict(fbx=digest(file),meta=digest(path),mask=digest(png),readback=[{},{}])):
            raise ValueError("Stale car export "+key)
        package=independent(COPY/asset(state),COPY)
        folder="/Game/"+asset(state).removeprefix("Content/").rsplit("/",1)[0]
        mask=c.ingest(png,"T_"+key)
        c.rig.setp(mask,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_MASKS)
        save(mask)
        materials={slot:material(key,slot,mask,state=="husk") for slot in spec["slots"]}
        models[key]=vehicle(file,folder,spec,materials)
        sources.extend([file,path,png,package])
    report={}
    for key,model in models.items():
        save(model)
        report[key]=api.describe(model)
    bindings=WORK/"bindings.json"
    bindings.write_text(json.dumps(report,indent=1))
    sources.append(bindings)
    sources.extend(sorted((COPY/PACKAGES).glob("*.uasset")))
    (WORK/"sources.json").write_text(json.dumps({str(p):digest(p) for p in sources},indent=1))
    ue.log("Imported civilian saloons")


main()
