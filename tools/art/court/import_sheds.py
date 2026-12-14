"""Import the four Brodek shed slots into the private Battle trial."""
from pathlib import Path
import json
import sys
import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
import asset_import as api
import import_court as c
from shed_project import COPY,BUILD,WORK,MODELS,FOLDER,DEST as PACKAGES,digest,independent
import shed_kit as kit
from field_kit import FINISH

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


def new_instance(name,parent,params):
    path=DEST+"/"+name
    if c.LIB.does_asset_exist(path):
        mi=checked(path)
    else:
        mi=c.TOOLS.create_asset(name,DEST,ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew())
    c.MEL.set_material_instance_parent(mi,parent)
    for key,tex in params.items():
        c.MEL.set_material_instance_texture_parameter_value(mi,key,tex)
    c.MEL.update_material_instance(mi)
    for key,tex in params.items():
        if c.MEL.get_material_instance_texture_parameter_value(mi,key)!=tex:
            raise RuntimeError(f"Texture assignment failed on {name} {key}")
    save(mi)
    return mi


def mask(stem):
    tex=c.ingest(BUILD/(stem+".png"),"T_"+stem)
    c.rig.setp(tex,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_MASKS)
    save(tex)
    return tex



def address(g):
    # Transform the instance pivot, not a point on the wall. The result is
    # constant over every triangle and independent of component group order.
    space=ue.MaterialPositionTransformSource
    origin=g.n(ue.MaterialExpressionTransformPosition,
               transform_source_type=space.TRANSFORMPOSSOURCE_INSTANCE,
               transform_type=space.TRANSFORMPOSSOURCE_WORLD)
    g.link(g.n(ue.MaterialExpressionConstant3Vector),"",origin,"")
    p=origin,""
    a,b,c1,scale=kit.HASH
    phase=g.add(g.mul(g.mask(p,"r"),a*scale/100),g.mul(g.mask(p,"g"),b*scale/100))
    def fract(v):
        return g._unary(ue.MaterialExpressionFrac,v)
    return fract(g.mul(fract(phase),c1))


def master(slot,default):
    source,_,tint,roughness,metal=FINISH[slot]
    name="M_Court_Shed"+slot
    path=DEST+"/"+name
    if c.LIB.does_asset_exist(path):
        mat=checked(path)
        c.MEL.delete_all_material_expressions(mat)
    else:
        mat=c.TOOLS.create_asset(name,DEST,ue.Material,ue.MaterialFactoryNew())
    c.rig.setp(mat,used_with_instanced_static_meshes=True)
    g=c.G(mat)
    def put(pin,prop):
        if not c.MEL.connect_material_property(*pin,prop):
            raise RuntimeError(slot+" material pin "+str(prop))
    pigment=g.vec("Tint",(*tint,1))
    surface=g.scalar("Roughness",roughness)
    if source:
        # Move the entire PBR triplet to a different part of the surface.
        # Do not offset the second UV channel, which fits the actual joints.
        seed=address(g)
        uv=g.n(ue.MaterialExpressionTextureCoordinate),""
        uv=g.add(uv,g.append2(g.mul(seed,1.671),g.mul(seed,.971)))
        def sample(key,kind,channel):
            tex=checked(f"/Game/Bench/Court/Proof/T_{source}_{key}")
            return g.tex(key,kind,tex,uv),channel
        pigment=g.mul(pigment,sample("Color",c.ST.SAMPLERTYPE_COLOR,"RGB"))
        surface=g.mul(surface,sample("Roughness",c.ST.SAMPLERTYPE_MASKS,"R"))
        put(sample("NormalDX",c.ST.SAMPLERTYPE_NORMAL,"RGB"),MP.MP_NORMAL)
    def finish(colour,rough):
        if slot=="Gap":
            return colour,rough
        group=g.n(ue.MaterialExpressionVertexColor)
        variation=g.add(.445,g.mul((group,"R"),.773))
        if slot in ("Rack","Stack"):
            c.rig.setp(g.m,blend_mode=ue.BlendMode.BLEND_MASKED,opacity_mask_clip_value=.5)
            choose=g._unary(ue.MaterialExpressionFloor,g.add(seed,.5))
            put(choose if slot=="Rack" else g.add(1,g.mul(choose,-1)),MP.MP_OPACITY_MASK)
            stain=g.add(.79,g.mul((group,"G"),-.35))
            return g.mul(colour,g.mul(variation,stain)),rough
        uv=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
        chart=g.tex("Weather",c.ST.SAMPLERTYPE_MASKS,default,uv)
        ao=(chart,"R")
        put(ao,MP.MP_AMBIENT_OCCLUSION)
        if slot=="Pane":
            return g.mul(colour,variation),g.lerp(rough,g.const(.65),g.mul((chart,"B"),.48))
        if slot in ("Board","Sash","Tin"):
            cool=g.sat(g.mul(g.add(seed,-.314),4.36))
            a,b={
                "Board":((.96,.431,.348),(.485,1.021,1.16)),
                "Sash":((1.04,1.27,1.49),(.349,.744,.789)),
                "Tin":((.53,.58,.615),(.592,.972,1.312))
            }[slot]
            dye=g.lerp(g.vec("Warm",(*a,1)),g.vec("Cool",(*b,1)),cool)
            paint=g.mul(colour,dye)
            # Recessed grain and the base lose stain. Leave pale bare timber
            # at worn edges instead of changing the hue of the whole model.
            pores=g.sat(g.mul(g.add(g.mask(colour,"r"),-.117),10))
            loss=g.sat(g.add(g.mul((chart,"G"),.64),g.mul(pores,.326)))
            colour=g.lerp(paint,colour,loss)
        if slot in ("Board","Sash","Fir","Tin"):
            colour=g.mul(colour,variation)
            colour=g.lerp(colour,g.vec("Fade",(.225,.194,.139,1)),g.mul((group,"B"),.096))
        grime=g.sat(g.add(g.mul((chart,"B"),.38),g.mul((group,"G"),.41)))
        colour=g.mul(colour,g.add(.664,g.mul(.336,ao)))
        colour=g.lerp(colour,g.vec("Earth",(.024,.025,.013,1)),grime)
        return colour,g.lerp(rough,g.const(.879),grime)
    colour,rough=finish(pigment,surface)
    put(colour,MP.MP_BASE_COLOR)
    put(rough,MP.MP_ROUGHNESS)
    put(g.scalar("Metallic",metal),MP.MP_METALLIC)
    c.finish(mat)
    return mat


def main():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=COPY:
        raise RuntimeError("Independent shed study only")
    independent(COPY/PACKAGES,COPY)
    FINISH.update(kit.FINISH)
    files=[HERE/k for k in ("shed_kit.py","export_sheds.py","import_sheds.py","field_mesh.py","field_kit.py")]
    files.append(BUILD/"sheds.json")
    records=json.loads(files[-1].read_bytes())
    folder="/Game/"+FOLDER.removeprefix("Content/")
    report={}
    parents={}
    for name in MODELS:
        file=BUILD/(name+".fbx")
        meta=BUILD/(name+".json")
        png=BUILD/(name+".png")
        spec=json.loads(meta.read_bytes())
        path=independent(COPY/FOLDER/(name+".uasset"),COPY)
        if records[name]!=dict(fbx=digest(file),record=digest(meta),mask=digest(png),readback=[{},{}]):
            raise ValueError("Stale export "+name)
        weather=mask(name)
        materials={}
        for slot in spec["slots"]:
            if slot not in parents:
                parents[slot]=master(slot,weather)
            materials[slot]=parents[slot] if slot in ("Gap","Rack","Stack") else new_instance(
                "MI_"+name+"_"+slot,parents[slot],{"Weather":weather})
        model=api.import_mesh(str(file),folder,spec,name=name,nanite=False,vertex_colours=True)
        slots=list(model.static_materials)
        if [str(s.material_slot_name) for s in slots]!=spec["slots"]:
            raise ValueError("Inspect shed import "+name)
        for slot in slots:
            slot.set_editor_property("material_interface",materials[str(slot.material_slot_name)])
        model.set_editor_property("static_materials",slots)
        ue.EditorStaticMeshLibrary.remove_collisions(model)
        save(model)
        report[name]=api.describe(model)
        if report[name]["materials"]!=[materials[s].get_path_name() for s in spec["slots"]]:
            raise ValueError("Incorrect shed bindings "+name)
        files.extend([file,meta,png,path])
    bindings=WORK/"bindings.json"
    bindings.write_text(json.dumps(report,indent=1))
    files.append(bindings)
    files.extend(sorted((COPY/PACKAGES).glob("*.uasset")))
    (WORK/"sources.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))
    ue.log("Imported garden sheds")


main()
