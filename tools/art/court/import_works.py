"""Import the neighbourhood in its own Unreal packages. Leave Battle unchanged."""
import json
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0,str(Path(__file__).resolve().parent))
import import_court as c
from import_court import MEL, MP, ST, rig, place
import works

PROOF=c.ROOT+"/Proof"
c.ROOT+="/Works"
c.OUT/="Works"


def textures():
    result={}
    sources={k[0] for k in c.block.SURFACES.values() if k[0]}
    sources.update(("Bricks105","Ground108","Concrete042A"))
    for source in sorted(sources):
        for channel in ("Color","NormalDX","Roughness","AmbientOcclusion","Displacement"):
            if channel=="Displacement" and source!="Bricks105":
                continue
            asset=f"{PROOF}/T_{source}_{channel}"
            if c.LIB.does_asset_exist(asset):
                result[source,channel]=ue.load_asset(asset)
            elif (c.CC0/source/f"{source}_2K-JPG_{channel}.jpg").exists():
                result[source,channel]=c.texture(source,channel)
    for kind in ("Wear","Relief","Normal","Other","Wet"):
        name="T_Works"+kind
        texture=c.ingest(c.OUT/(name+".tga"),name)
        compression=ue.TextureCompressionSettings
        rig.setp(texture,srgb=False,compression_settings=compression.TC_NORMALMAP
                 if kind=="Normal" else compression.TC_MASKS)
        c.LIB.save_loaded_asset(texture)
        result[kind]=texture
    return result


def output(pin,property_name):
    if not MEL.connect_material_property(*pin,property_name):
        raise ValueError(property_name)


def finish(name,maps,g,colour,rough):
    uv=g.n(ue.MaterialExpressionTextureCoordinate),""
    source,scale,*_=c.block.SURFACES[name]
    if name in works.WALL:
        chart=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=2),""
        other=g.sat(g.add(g.mask2(chart,"r"),-.999))
        detail=g.tex("Scuff",ST.SAMPLERTYPE_MASKS,maps["Wear"],chart)
        depth=g.tex("Relief",ST.SAMPLERTYPE_MASKS,maps["Relief"],chart)
        flank=g.tex("Side",ST.SAMPLERTYPE_MASKS,maps["Other"],chart)
        def field(key):
            return g.lerp((detail,key),(flank,key),other)
        ink=field("R")
        light=g.lerp((depth,"B"),g.const(.51),other)
        ao=g.lerp((depth,"R"),g.const(1),other)
        shade=g.add(.644,g.mul(light,.686))
        colour=g.mul(colour,shade)
        if name!="Kiln":
            cement=g.vec("Skim",(.115,.107,.095,1))
            colour=g.lerp(colour,g.mul(cement,shade),field("G"))
            brick=g.tex("Backing",ST.SAMPLERTYPE_COLOR,maps["Bricks105","Color"],g.mul(uv,scale/2.04))
            colour=g.lerp(colour,g.mul((brick,"RGB"),g.vec("Kiln",(.39,.252,.217,1))),field("B"))
            scan=g.tex("DetailNormal",ST.SAMPLERTYPE_NORMAL,maps[source,"NormalDX"],uv)
            baked=g.tex("WornEdges",ST.SAMPLERTYPE_NORMAL,maps["Normal"],chart)
            layer=g.add((baked,"RGB"),g.vec("TangentBias",(0,0,-1,0)))
            amount=g.lerp(g.const(.79),g.const(0),other)
            normal=g.add((scan,"RGB"),g.mul(layer,amount))
            output(g._unary(ue.MaterialExpressionNormalize,normal),MP.MP_NORMAL)
        # Only apply the front projection on the matching wall, never on a side.
        colour=g.mul(colour,g.add(1,g.mul(ink,-.787)))
        colour=g.mul(colour,g.lerp(g.const(.43),g.const(1),ao))
        rough=g.lerp(rough,g.const(.81),ink)
        if (source,"AmbientOcclusion") in maps:
            scan=g.tex("LocalOcclusion",ST.SAMPLERTYPE_MASKS,maps[source,"AmbientOcclusion"],uv)
            ao=g.mul(ao,(scan,"R"))
        output(ao,MP.MP_AMBIENT_OCCLUSION)
    if name in ("WetRoad","Paving","Slab","Marking"):
        y=g.add(g.mul(g.mask2(uv,"g"),scale/32),.5)
        chart=g.append2(g.mul(g.mask2(uv,"r"),scale/58),y)
        wet=g.tex("StreetWater",ST.SAMPLERTYPE_MASKS,maps["Wet"],chart)
        colour=g.mul(colour,g.add(.605,g.mul((wet,"B"),.83)))
        colour=g.mul(colour,g.add(1,g.mul((wet,"R"),-.51)))
        colour=g.mul(colour,g.add(1,g.mul((wet,"G"),-.22)))
        rough=g.lerp(rough,g.const(.147),(wet,"R"))
    if name in works.GLASS:
        code=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=1),""
        seed=g.mask2(code,"g")
        height=g.n(ue.MaterialExpressionTextureCoordinate,coordinate_index=2),""
        pane=g.mask2(height,"r")
        floor=g.mask2(height,"g")
        # Catch more of the cold sky above the opposite roof line. Darken the
        # reveal and break up the reflection with a faint film on the glass.
        sky=g.sat(g.add(g.add(g.mul(floor,1.9),g.mul(pane,.56)),-.71))
        film=g.tex("GlassGrime",ST.SAMPLERTYPE_MASKS,maps["Other"],g.mul(uv,.093))
        tone=g.add(.112,g.mul(seed,.454))
        colour=g.mul(colour,g.mul(tone,g.add(.54,g.mul(pane,.81))))
        colour=g.lerp(colour,g.vec("ReflectedSky",(.076,.087,.103,1)),g.mul(sky,.511))
        colour=g.mul(colour,g.add(1,g.mul((film,"R"),-.71)))
        sheen=g.n(ue.MaterialExpressionFresnel,exponent=3.6,base_reflect_fraction=.017),""
        colour=g.lerp(colour,g.vec("GreySky",(.169,.219,.238,1)),sheen)
        rough=g.add(rough,g.mul(seed,.054))
    if name in ("Blind","Curtain"):
        colour=g.mul(colour,.398)
    if name=="Bulb":
        output(g.vec("WarmLight",(18700,9930,3430,1)),MP.MP_EMISSIVE_COLOR)
    return colour,rough


def pigment(source,record):
    name="MI_Works"+str(record["address"])
    path=c.ROOT+"/"+name
    if c.LIB.does_asset_exist(path):
        instance=ue.load_asset(path)
    else:
        instance=c.TOOLS.create_asset(name,c.ROOT,ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(instance,source)
    tint=ue.LinearColor(*record["appearance"]["tint"],1)
    # The 5.8 setter returns false even when it applies the change. Check RGB itself.
    MEL.set_material_instance_vector_parameter_value(instance,"Tint",tint)
    MEL.update_material_instance(instance)
    actual=MEL.get_material_instance_vector_parameter_value(instance,"Tint")
    if max(abs(getattr(actual,k)-getattr(tint,k)) for k in "rgb")>1.e-4:
        raise RuntimeError("Paint readback differs for "+name)
    c.LIB.save_loaded_asset(instance)
    return instance


def plant(tree,x,y,h,yaw):
    name="winter_"+tree
    sm=ue.load_asset(f"/Game/Environment/Street/Assets/{name}/{name}/StaticMeshes/SM_{name}")
    bounds=sm.get_bounding_box()
    scale=h*100/(bounds.max.z-bounds.min.z)
    actor=place(sm,x,y,-.126-bounds.min.z*scale/100,yaw,scale)
    mat=ue.load_asset(f"/Game/Environment/Street/M_StreetOverride_{name}")
    actor.static_mesh_component.set_material(0,mat)


def parked(name,x,y,base,yaw,length):
    path="/Game/Environment/Street/Assets/"+name
    sm=ue.load_asset(f"{path}/{name}/StaticMeshes/SM_{name}")
    bounds=sm.get_bounding_box()
    size=bounds.max-bounds.min
    scale=length*100/max(size.x,size.y)
    actor=place(sm,x,y,base-bounds.min.z*scale/100,yaw+(90 if size.y>size.x else 0),scale)
    actor.static_mesh_component.set_material(0,ue.load_asset(f"{path}/M_StreetAsset_{name}"))


def surroundings(meshes):
    for key,x,y,yaw in works.PLOTS:
        actor=place(meshes["SM_"+key],x,y,works.grade(x,y),yaw)
        if key not in ("Exchange","Estate"):
            continue
        mesh=meshes["SM_"+key]
        # Distinct washes for the distant slabs, stable at each fixed parcel.
        finishes=("Silt","Limestone","Sand","Dust","Base","OldPatch")
        wash=finishes[(x//3+y//4)%len(finishes)]
        for i,s in enumerate(mesh.static_materials):
            if str(s.material_slot_name)=="Sand":
                actor.static_mesh_component.set_material(i,ue.load_asset(c.ROOT+"/M_Court_"+wash))
    for car,x,y,base,yaw,length in (
            ("panel_van_parked_slate",-28.35,-4.966,-.137,2,5.15),
            ("saloon_parked_ivory",22.41,-4.86,-.137,182,4.53),
            ("hatch_parked",41.52,-10.24,-.137,-3,3.95),
            ("estate_parked_silver",-8.42,-10.21,-.137,1,4.65),
            ("mpv_parked_blue",-25.9,-24.61,-.118,176,4.32),
            ("pickup_parked_oxblood",-17.87,22.88,-.126,181,4.66),
            ("box_lorry_parked_ivory",48,20.72,-.126,-2,6.4)):
        parked(car,x,y,base,yaw,length)
    for x,y,h in ((-12,-13.1,9.72),(27.3,-13,12.6),(48,-14,16),(-38,-13,11.74),
                  (-43.8,-34,14.4),(-18,-34,9.7),(18,-34,8.4),(52,-34,10.8)):
        plant("maple_young" if h<10 else "poplar",x,y,h,x*37)
    for j in range(29):
        x=-84+j*6.28
        for i,y in enumerate((12.7,26.34,56,68,94)):
            if (i==0 and (abs(x)>39 or abs(x-7)<10 or abs(x-35)<11) or
                i==1 and abs(x+31)<10 or i==2 and abs(x-7)<10):
                continue
            plant(("maple_young","poplar","maple")[(i+j)%3],x,y+(i*j*3)%4,9+(j*7+i*2)%11,j*77+i*131)
    for j in range(17):
        plant(("poplar","maple","maple_young")[j%3],58+j*7,-13 if j%2 else -2,
              9+(j*7)%9,37*j)


def stage(meshes,data,damage):
    name="BenchmarkCourtWorks"+("Loss" if damage else "")
    path="/Game/Maps/"+name
    rig.open_empty_level(path)
    rig.spawn_lighting(dict(rig.OVERCAST,clouds=False,film_toe=.42))
    c.scene_light.apply_preset("lowsun",sun=90000,sky=2.23,pitch=-34,yaw=-47,angle=3.2,ev=12.15,
                               mie=.57,mieabs=.06,mieaniso=.55,fog=.022,fogr=0,fogg=0,fogb=0)
    place(meshes["SM_TramPaving"])
    for key,row in data.items():
        if "centre" not in row or ("broken" in row and row["broken"]!=damage):
            continue
        actor=place(meshes[key],*row["centre"])
        actor.set_actor_label(key)
    place(meshes["SM_RepairShop"],-44.66,4.34)
    place(meshes["SM_Foundry"],48.27,9.14)
    surroundings(meshes)
    for x,y,yaw in ((-19.56,-2.67,54),(19.394,-2.75,179),(-39.53,6,119),
                     (38.75,-2.68,63),(-59,0,76),(0,13,189)):
        plant("maple",x,y,12.8,yaw)
    rig.save_level(path)
    ue.log(f"Works saved {name}")


def readback(damage,data):
    """Compare the saved levels after loading them again, including actor material overrides."""
    path="/Game/Maps/BenchmarkCourtWorks"+("Loss" if damage else "")
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(path):
        raise RuntimeError(path)
    actors=ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    fixed=[]
    pieces={}
    colours={}
    expected={f"SM_Flat30_{i}_"+("Lost" if damage else "Whole") for i in works.SITES}
    for a in actors:
        if not isinstance(a,ue.StaticMeshActor):
            continue
        comp=a.static_mesh_component
        sm=comp.static_mesh
        key=sm.get_name()
        pos=a.get_actor_location()
        rot=a.get_actor_rotation()
        scale=a.get_actor_scale3d()
        transform=tuple(round(v,4) for v in (pos.x,pos.y,pos.z,rot.roll,rot.pitch,rot.yaw,
                                              scale.x,scale.y,scale.z))
        if key.startswith("SM_Flat30_"):
            if key not in expected or key in pieces:
                raise RuntimeError("Unexpected insert "+key)
            pieces[key]=transform
            continue
        materials=tuple(comp.get_material(i).get_path_name() for i in range(comp.get_num_materials()))
        fixed.append((sm.get_path_name(),transform,materials))
        if key in data and "appearance" in data[key]:
            n=data[key]["address"]
            paint="MI_Works"+str(n)
            if not any(p.endswith("."+paint) for p in materials):
                raise RuntimeError("Missing paint on "+key)
            colours[key]=transform
    if len(colours)!=4 or set(pieces)!=expected or any(t!=colours["SM_Works30"] for t in pieces.values()):
        raise RuntimeError(f"Missing address or misplaced insert {colours}, {pieces}")
    ue.log(f"Read back {path} with {len(fixed)} fixed actors, four address paints and two inserts")
    return sorted(fixed)


def bind(sm,record,materials):
    # UE preserves unused slot indices on reimport. Only accept an extra slot
    # when no rendered section uses it. Never renumber existing sections.
    entries=list(sm.static_materials)
    names=[str(s.material_slot_name) for s in entries]
    if sorted(names)!=sorted(record["slots"]):
        # Commandlets do not instantiate this subsystem. The query reads only
        # the mesh section table, so the default object can answer it.
        editor=ue.get_default_object(ue.StaticMeshEditorSubsystem)
        used={editor.get_lod_material_slot(sm,0,i) for i in range(sm.get_num_sections(0))}
        if -1 in used or sorted(names[i] for i in used)!=sorted(record["slots"]):
            raise RuntimeError(f"Active slot mismatch on {sm.get_name()} {names} {used}")
        ue.log(f"Unused slots on {sm.get_name()} {set(names)-set(record['slots'])}")
    # Apply the complete table in one edit to avoid a rebuild per material.
    for entry,name in zip(entries,names):
        if name in record["slots"]:
            entry.set_editor_property("material_interface",materials[name])
    sm.set_editor_property("static_materials",entries)
    for i,name in enumerate(names):
        if name in record["slots"] and sm.get_material(i)!=materials[name]:
            raise RuntimeError(f"Binding failed {sm.get_name()} {name}")


def main():
    doc=json.loads((c.OUT/"works.json").read_text())
    data=doc["assets"]
    c.block.SURFACES.update(doc["surfaces"])
    maps=textures()
    mats={key:c.material(key,maps,finish) for key in doc["surfaces"]}
    meshes={}
    for k,d in data.items():
        bindings=mats.copy()
        if "appearance" in d:
            bindings["OchreWash"]=pigment(mats["OchreWash"],d)
        meshes[k]=c.mesh(k,d,bindings,nanite="opening" not in d,bind=bind)
    for damage in (False,True):
        stage(meshes,data,damage)
    if readback(False,data)!=readback(True,data):
        raise RuntimeError("Static meshes, transforms or bindings outside the two inserts changed")
    ue.log("Tram works import complete")


main()
