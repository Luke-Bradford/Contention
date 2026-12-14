"""Local preview maps. No dependencies on the engine worktree or shared importer."""
import json
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0,str(Path(__file__).resolve().parent))
import architecture
import street
import utility
import import_court as c
from import_court import G, ST, MP, MEL, rig, place

c.ROOT += "/Proof"
c.OUT /= "Proof"
c.block.SURFACES.update({**architecture.SURFACES,**street.SURFACES,**utility.SURFACES})
c.block.SURFACES.update({
    "Pane": (None,1,(.018,.036,.051),.119,.62),
    "Smoke": (None,1,(.021,.033,.041),.162,.52),
    "Linen": ("Concrete048",1.48,(.235,.249,.232),.32,.15),
    "Road": ("Asphalt031",4,(.395,.405,.414),.93,0),
    "Pitch": ("Concrete042A",2.54,(.62,.66,.68),.95,0),
    "Render": ("PaintedPlaster017",2.7,(.48,.498,.421),.99,0),
    "Paving": ("PavingStones151",2.7,(.74,.73,.74),.97,0),
    "Zinc": ("Concrete042A",3.1,(.89,.92,.95),.79,.16)
})
KIT = Path(r"D:\Contention\work\assets-r15-soldiers-b")
A = "SM_Court12_R2"
B = A+"_Structural"
C = "SM_Court14"


def auxiliary(file, label, kind):
    tex = c.ingest(file,label)
    if kind=="normal":
        rig.setp(tex,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_NORMALMAP,flip_green_channel=True)
    elif kind=="mask":
        rig.setp(tex,srgb=False,compression_settings=ue.TextureCompressionSettings.TC_MASKS)
    else:
        rig.setp(tex,srgb=True)
    c.LIB.save_loaded_asset(tex)
    return tex


def surface(name, maps, g, colour, rough):
    if name in ("Brick","Render"):
        uv = g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
        runoff = g.tex("Drainage",ST.SAMPLERTYPE_MASKS,maps["Runoff"],uv)
        wear = g.add(g.mul((runoff,"R"),-.87),1)
        colour = g.mul(colour,wear)
        salt = g.vec("Bloom",(.34,.292,.23,1))
        colour = g.lerp(colour,salt,g.mul((runoff,"G"),.52))
        damaged = g.sat(g.mul(g.add(g.mask2(uv,"r"),-1),4))
        scorch = g.mul((runoff,"B"),damaged)
        colour = g.mul(colour,g.add(1,g.mul(scorch,-.89)))
    if name in ("Khaki","Flax","Tarp","Tyre","Zinc","Tin","Pitch"):
        uv = g.n(ue.MaterialExpressionTextureCoordinate),""
        dirt = g.tex("Patina",ST.SAMPLERTYPE_COLOR,maps["Ground108","Color"],g.mul(uv,.43))
        dust = g.sat(g.mul((dirt,"R"),4.5))
        colour = g.mul(colour,g.add(.67,g.mul(dust,.64)))
        rough = g.lerp(rough,g.const(.92),g.mul(dust,.52))
    if name in ("Road","Paving"):
        uv = g.n(ue.MaterialExpressionTextureCoordinate),""
        scale = c.block.SURFACES[name][1]
        coords = g.append2(g.mul(g.mask2(uv,"r"),scale/64),g.mul(g.mask2(uv,"g"),scale/32))
        detail = g.tex("WearMap",ST.SAMPLERTYPE_MASKS,maps["Gutter"],coords)
        colour = g.mul(colour,g.add(1,g.mul((detail,"G"),-.63)))
        colour = g.mul(colour,g.add(1,g.mul((detail,"R"),-.48)))
        rough = g.lerp(rough,g.const(.19),(detail,"R"))
    if name in ("Pane","Cab","Glint","Smoke"):
        uv = g.n(ue.MaterialExpressionTextureCoordinate),""
        signal = g.tex("Dust",ST.SAMPLERTYPE_COLOR,maps["Concrete042A","Color"],g.mul(uv,.71))
        patch = g.sat(g.mul(g.add((signal,"R"),-.07),7))
        rough = g.add(rough,g.mul(patch,.077))
        colour = g.mul(colour,1.85)
        if name=="Pane":
            metadata = g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
            seed = g.mask2(metadata,"g")
            colour = g.mul(colour,g.add(.38,g.mul(seed,1.44)))
            rough = g.add(rough,g.mul(seed,.07))
        # Soft sky tint at glancing angles, retain Lumen reflections.
        edge = g.n(ue.MaterialExpressionFresnel,exponent=3.0,base_reflect_fraction=0.028),""
        colour = g.lerp(colour,g.vec("Sky",(.198,.245,.29,1)),edge)
    return colour,rough


def uniform(slot, textures):
    label = "M_Court_"+slot
    path = c.ROOT+"/"+label
    if c.LIB.does_asset_exist(path):
        mat = ue.load_asset(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = c.TOOLS.create_asset(label,c.ROOT,ue.Material,ue.MaterialFactoryNew())
    rig.setp(mat,used_with_nanite=True)
    g = G(mat)
    uv = g.n(ue.MaterialExpressionTextureCoordinate),""
    for key,file in textures.items():
        kind,st = {"BaseColor":("colour",ST.SAMPLERTYPE_COLOR),"Normal":("normal",ST.SAMPLERTYPE_NORMAL),
                   "ORM":("mask",ST.SAMPLERTYPE_MASKS)}[key]
        image = auxiliary(KIT/file,"T_Court_"+slot+"_"+key,kind)
        sample = g.tex(key,st,image,uv)
        outputs = {"BaseColor":[("RGB",MP.MP_BASE_COLOR)],"Normal":[("RGB",MP.MP_NORMAL)],
                   "ORM":[("R",MP.MP_AMBIENT_OCCLUSION),("G",MP.MP_ROUGHNESS),("B",MP.MP_METALLIC)]}
        for channel,prop in outputs[key]:
            pin = (sample,channel)
            if key=="BaseColor" and slot=="Kit":
                pin = g.mul(pin,1.37)
            if not MEL.connect_material_property(*pin,prop):
                raise ValueError((slot,key,channel))
    c.finish(mat)
    return mat


def stage(meshes, trees):
    place(meshes["SM_CourtYard"])
    place(meshes["SM_CourtWagon"],-.79,-12.42,-.148,-85)
    place(meshes["SM_CourtLeader"],2.44,-9.86,-.008,181)
    place(meshes["SM_CourtScout"],3.86,-9.51,-.008,193)
    for x in (-84,-61,-37,37,61,84):
        place(meshes[C if x in (-37,61,84) else A],x,0,0,180 if x<0 else 0)
    for j,x in enumerate((-84,-61,-37,-12,12,37,61,84)):
        place(meshes[C if j in (1,2,5,7) else A],x,-30,0,180)
        if j in (1,5):
            place(meshes[C],x,53,0,90)
        else:
            place(meshes[C if j%2 else A],x,46,0,0)
        place(meshes[C if j%3==0 else A],x,88,0,180)
        if j in (0,2,3,6,7):
            place(meshes[C if j%2 else A],x,-71,0,180)
        for i in range(5):
            trees.append((("maple","maple_young","poplar")[i%3],x-9+i*4.53,-40-(i*7+j)%12,10+(j*3+i*7)%8,j*47+i*67))
        for y in (-42, 60, 69):
            trees.append((("maple","poplar")[j%2],x+j%3,y,14+(j*3)%9,j*83))
    for i in range(35):
        x = 4.8*i-80
        if abs(x)<17 or 19<abs(x)<26:
            continue
        for y in (12,26,-20):
            trees.append((("poplar","maple","maple_young")[i%3],x,y+(i%3)*.18,9+(i*7)%11,i*47))
    return trees


def main():
    names = (A,B,C,"SM_CourtWagon","SM_CourtLeader","SM_CourtScout","SM_CourtYard","SM_CourtPaving")
    data = {k:json.loads((c.OUT/(k+".json")).read_text()) for k in names}
    maps = c.scans()
    for key in ("Runoff","Gutter"):
        maps[key] = auxiliary(c.OUT/("T_"+key+".tga"),"T_"+key,"mask")
    materials = {k:c.material(k,maps,surface) for k in c.block.SURFACES if any(k in d["slots"] for d in data.values())}
    for d in data.values():
        if "textures" in d:
            for slot in d["slots"]:
                if slot not in materials:
                    materials[slot] = uniform(slot,d["textures"]["Face" if slot.startswith("Face") else slot])
    meshes = {k:c.mesh(k,d,materials,nanite=k in (A,B,C,"SM_CourtPaving","SM_CourtYard")) for k,d in data.items()}
    for key,suffix in ((A,""),(B,"Damage")):
        c.level("BenchmarkCourtProof"+suffix,meshes["SM_CourtPaving"],meshes[key],dress=lambda trees:stage(meshes,trees))
    ue.log("Court proof saved both maps")


main()
