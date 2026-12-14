"""Art trial commandlet. Refuse any project except the separate Saved copy."""
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import unreal as ue

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[2]/"Saved/Court/Brodek/Importer")]
from field_snapshot import FIELD,TRIAL,HOUSE,independent,digest
from field_kit import FINISH
import import_court as c
import asset_import as api

BUILD=FIELD/"Build"
DEST="/Game/Bench/Field"
PROPS="/Game/Environment/Dressing/Meshes"
api.SCRATCH=DEST+"/Checked"
c.ROOT=DEST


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


def master(slot,default,prefix="Yard"):
    source,period,tint,roughness,metal=FINISH[slot]
    name=prefix+slot
    c.block.SURFACES[name]=FINISH[slot]
    maps={}
    if source:
        for k in ("Color","Roughness","NormalDX"):
            maps[source,k]=checked(f"/Game/Bench/Court/Proof/T_{source}_{k}")
    def finish(_,maps,g,colour,rough):
        if slot in ("Wire","Gap"):
            return colour,rough
        uv=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
        chart=g.tex("Weather",c.ST.SAMPLERTYPE_MASKS,default,uv)
        occlusion=(chart,"R")
        if not c.MEL.connect_material_property(*occlusion,c.MP.MP_AMBIENT_OCCLUSION):
            raise RuntimeError("AO "+slot)
        wear=g.mul((chart,"G"),.18 if slot not in ("Felt","Glass") else .04)
        grime=g.mul((chart,"B"),.48 if slot!="Glass" else .14)
        colour=g.mul(colour,g.add(.77,g.mul(.23,occlusion)))
        colour=g.lerp(colour,g.vec("Worn",(.189,.15,.102,1)),wear)
        colour=g.lerp(colour,g.vec("Dirt",(.038,.033,.026,1)),grime)
        return colour,g.lerp(rough,g.const(.845),grime)
    mat=c.material(name,maps,finish)
    c.rig.setp(mat,used_with_instanced_static_meshes=True)
    c.finish(mat)
    return mat


def import_one(key,rec,folder,mats):
    name=rec["name"]
    dest=TRIAL/"Content"/folder.removeprefix("/Game/")/(name+".uasset")
    independent(dest)
    sm=api.import_mesh(str(BUILD/(key+".fbx")),folder,rec,name=name,nanite=True,vertex_colours=True)
    slots=list(sm.static_materials)
    for entry in slots:
        mat=mats[str(entry.material_slot_name)]
        if not isinstance(mat,ue.MaterialInterface):
            raise RuntimeError(str(mat))
        entry.set_editor_property("material_interface",mat)
    sm.set_editor_property("static_materials",slots)
    save(sm)
    actual=api.describe(sm)
    if actual["materials"]!=[mats[s].get_path_name() for s in rec["slots"]]:
        raise ValueError("Wrong material binding on "+name)
    return actual


def yards():
    props=json.loads((BUILD/"props.json").read_bytes())
    base={}
    report={}
    for key,rec in props.items():
        texture=mask(key)
        materials={}
        for slot in rec["slots"]:
            if slot not in base:
                base[slot]=master(slot,texture)
            materials[slot]=base[slot] if slot in ("Wire","Gap") else new_instance(
                "MI_"+key+"_"+slot,base[slot],{"Weather":texture})
        report[key]=import_one(key,rec,PROPS,materials)
    return report


def ceramic():
    name="PanClay"
    c.block.SURFACES[name]=(None,1,(1,1,1),.77,0)
    scan=checked("/Game/Bench/Court/Proof/T_Concrete034_Roughness")
    def finish(_,maps,g,colour,rough):
        # The darker eaves and repaired batches are baked into the pan vertices.
        vertex=g.n(ue.MaterialExpressionVertexColor),""
        uv=g.n(ue.MaterialExpressionTextureCoordinate),""
        tooth=g.tex("Ceramic",c.ST.SAMPLERTYPE_MASKS,scan,uv),"R"
        return g.mul(vertex,g.add(.8,g.mul(tooth,.3))),g.add(.48,g.mul(tooth,.38))
    return c.material(name,{},finish)


def house(key):
    from wall_material import plaster,joinery,old_clay
    ctx=SimpleNamespace(new_instance=new_instance,checked=checked)
    rec=json.loads((BUILD/(key+".json")).read_bytes())
    if rec["name"]!="SM_village_house_1" or rec["variant"] not in ("Sage","Ochre"):
        raise ValueError(rec["name"])
    texture=mask("Cap"+key)
    manifest=json.loads((BUILD/"weather.json").read_bytes())
    if manifest["source"]!=rec["source_sha256"] or manifest["survey"]!=digest(BUILD/"walls.json"):
        raise RuntimeError("Recheck wall profiles")
    weather={}
    for tag in ("Rain","Coat"):
        path=BUILD/(tag+key+".png")
        if digest(path)!=manifest["masks"][path.name]:
            raise RuntimeError("Unexpected weather mask "+path.name)
        w=mask(path.stem)
        c.rig.setp(w,address_x=ue.TextureAddress.TA_CLAMP,address_y=ue.TextureAddress.TA_CLAMP)
        save(w)
        weather[tag]=w
    materials={}
    for slot in rec["slots"]:
        if slot in ("LimeRender","CastMineral"):
            mat=plaster(ctx,key,slot,weather)
        elif slot=="PaintedJoinery":
            mat=joinery(ctx,key,weather["Rain"])
        elif slot=="Pantile":
            mat=old_clay(ctx) if key=="Loft" else ceramic()
        elif slot.startswith("Cap"):
            base=master(slot[3:],texture,"Cap")
            mat=base if slot=="CapGap" else new_instance("MI_"+key+"_"+slot,base,{"Weather":texture})
        elif slot=="OpaqueGlazing":
            mat=checked("/Game/Bench/Court/Brodek/MI_Court_"+rec["variant"])
        else:
            mat=checked("/Game/Environment/Buildings/Materials/MI_B_village_house_1_"+slot)
        materials[slot]=mat
    return {key:import_one(key,rec,"/Game/Environment/Buildings/Meshes",materials)}


def damage():
    base=json.loads((FIELD/"Granary/bindings.json").read_bytes())["Granary"]
    mesh=checked("/Game/Environment/Buildings/Meshes/SM_village_house_1")
    if api.describe(mesh)["materials"]!=base["materials"]:
        raise ValueError("Expected the current workshop")
    materials={slot:checked(path.split(".")[0]) for slot,path in zip(base["slots"],base["materials"])}
    report={}
    specs=json.loads((BUILD/"states.json").read_bytes())["models"]
    for n in (1,2):
        key=f"Granary_s{n}"
        rec=specs[key]
        if (rec["parent"]!=digest(BUILD/"Granary.fbx") or rec["name"]!=f"SM_village_house_1_s{n}"
                or rec["slots"]!=base["slots"] or rec["state"]!=n):
            raise ValueError("Wrong geometry for "+key)
        report[key]=import_one(key,rec,"/Game/Environment/Buildings/Meshes",materials)
    return report


def main():
    absolute=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if absolute!=TRIAL or absolute.resolve()!=absolute:
        raise RuntimeError("Incorrect project "+str(absolute))
    independent(TRIAL/HOUSE)
    key=os.environ["CONTENTION_FIELD_VARIANT"]
    if key=="Yards":
        report=yards()
    elif key=="Damage":
        report=damage()
    elif key in ("Loft","Granary"):
        report=house(key)
        # The mesh hash alone does not change when an artist revises a shared shader.
        files=[HERE/"wall_material.py",HERE/"import_field.py",BUILD/(key+".fbx")]
        folder=TRIAL/"Content/Bench/Field"
        files.extend(sorted(folder.glob("*"+key+"*.uasset")))
        if key=="Granary":
            files.append(folder/"M_Court_PanClay.uasset")
        (FIELD/key/"finish.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))
    else:
        raise ValueError(key)
    (FIELD/key/"bindings.json").write_text(json.dumps(report,indent=1))
    ue.log("Field trial imported "+key)


main()
