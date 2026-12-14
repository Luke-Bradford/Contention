"""Isolated look-development level, registered to the accepted street target."""
import json
import sys
from pathlib import Path
import unreal as ue

sys.path.insert(0,str(Path(__file__).resolve().parent))
import import_court as c
from import_court import rig,place
import fog

c.OUT=fog.OUT
c.ROOT+="/Fog"
LEVEL="/Game/Maps/BenchmarkCourtFog"
HDRI=Path("D:/Contention/tools/cc0/polyhaven/hdri/overcast_soil_puresky/overcast_soil_puresky_2k.hdr")


def asset(path):
    a=ue.load_asset(path)
    if not a:
        raise RuntimeError(path)
    return a


def lighting():
    rig.spawn_lighting(dict(rig.OVERCAST,clouds=False,sun_lux=0,sky_light_intensity=2240,
                            fog_start_cm=2000,volumetric_fog_extinction=.24,
                            gain=(1,1,1),saturation=1,contrast=1,vignette=0,bloom=0))
    name=HDRI.stem
    hdri=asset(c.ROOT+"/"+name) if c.LIB.does_asset_exist(c.ROOT+"/"+name) else c.ingest(HDRI,name)
    c.LIB.save_loaded_asset(hdri)
    for actor in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors():
        if isinstance(actor,ue.SkyLight):
            comp=actor.get_component_by_class(ue.SkyLightComponent)
            rig.setp(comp,real_time_capture=False,source_type=ue.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP,
                     cubemap=hdri,cubemap_resolution=256)
        if isinstance(actor,ue.ExponentialHeightFog):
            rig.setp(actor.get_component_by_class(ue.ExponentialHeightFogComponent),enable_volumetric_fog=False)
        if isinstance(actor,ue.PostProcessVolume):
            pp=actor.get_editor_property("settings")
            rig.setp(pp,override_motion_blur_amount=True,motion_blur_amount=0,
                     override_lens_flare_intensity=True,lens_flare_intensity=0,
                     override_auto_exposure_method=True,auto_exposure_method=ue.AutoExposureMethod.AEM_BASIC)
            rig.setp(actor,settings=pp)
    c.scene_light.apply_preset("overcast",sun=8100,pitch=-58,yaw=-83,angle=51,shadow=.54,sky=2240,skylum=1,
                        tintg=1,tintb=1,ev=11.75,fog=.061,fogr=2190,fogg=2280,fogb=2470,fogfalloff=.15,
                        aerial=2,mie=.1,mieabs=.01,mieaniso=.52)


def street_asset(key,x,y,height,yaw,tree):
    root="/Game/Environment/Street/Assets/"+key
    sm=asset(f"{root}/{key}/StaticMeshes/SM_{key}")
    bounds=sm.get_bounding_box()
    size=bounds.max-bounds.min
    scale=height*100/(size.z if tree else max(size.x,size.y))
    angle=yaw if tree or size.y>size.x else yaw+90
    ground=.096 if x>10 or not tree else 0
    a=place(sm,x,y,ground-scale*bounds.min.z/100,angle,scale)
    mat="/Game/Environment/Street/M_StreetOverride_"+key if tree else root+"/M_StreetAsset_"+key
    a.static_mesh_component.set_material(0,asset(mat))
    return a


def stage(meshes):
    rig.open_empty_level(LEVEL)
    lighting()
    seen={}
    def identify(key,a):
        count=seen.get(key,0)+1
        seen[key]=count
        a.set_actor_label(f"{key}_{count}")
        a.set_editor_property("tags",[ue.Name("reg:"+key)])
    for key,sm in meshes.items():
        if key in fog.fog_back.LOTS:
            continue
        row=fog.PLAN[key]
        if "front" in row:
            x,y=fog.origin(row)
            identify(key,place(sm,x,y,0,row["yaw"]))
        else:
            identify(key,place(sm))
    for key,row in fog.PLAN.items():
        for kind,x,y,yaw in row.get("plots",[]):
            identify(key,place(meshes[kind],x,y,-.14,yaw))
    for key,kind,x,y,h,yaw in fog.trees():
        identify(key,street_asset("winter_"+kind,x,y,h,yaw,True))
    van=fog.PLAN["van"]
    identify("van",street_asset("minibus_burnt",*van["xy"],van["length"],van["yaw"],False))
    car=fog.PLAN["wagon"]
    identify("wagon",place(asset("/Game/Bench/Court/Proof/SM_CourtWagon"),*car["xy"],0,car["yaw"]))
    if set(seen)!=set(fog.PLAN):
        raise ValueError(seen)
    rig.save_level(LEVEL)
    ue.log(f"Fog street saved {len(seen)} groups and {sum(seen.values())} actors")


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
    doc=json.loads((c.OUT/"study.json").read_text())
    c.block.SURFACES=doc["surfaces"]
    if doc["blockout"]:
        materials={name:c.material(name,{},lambda n,m,g,col,r:(col,r)) for name in doc["surfaces"]}
    else:
        from fog_materials import make
        materials=make()
    meshes={k:c.mesh(d["name"],d,materials,nanite=True,bind=bind) for k,d in doc["assets"].items()}
    stage(meshes)


main()
