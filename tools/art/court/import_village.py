"""Private Brodek art checks. Never replace a gameplay package."""
from pathlib import Path
import sys
import os
import json
import unreal as ue

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OUT=ROOT/"Saved/Court/Brodek"
DEST="/Game/Bench/Court/Brodek"
sys.path[:0]=[str(HERE),str(OUT/"Importer")]
import asset_import as api
from import_court import place,rig,scene_light
from village_glass import glass,instance
from variation import seed
api.SCRATCH=DEST+"/ImportCheck"


def checked(path):
    asset=ue.load_asset(path)
    if not asset:
        raise ValueError(path)
    return asset


def ingest(key,spec):
    name=spec["name"]
    rec=api.read_record(OUT/(name+".json"))
    sm=api.import_mesh(str(OUT/(name+".fbx")),DEST,rec,name=name,nanite=True,vertex_colours=True)
    slots=list(sm.static_materials)
    bound=[]
    for entry in slots:
        slot=str(entry.material_slot_name)
        path=spec["material_folder"]+"/"+spec["material_prefix"]+slot
        mat=checked(path)
        assert isinstance(mat,ue.MaterialInterface)
        entry.set_editor_property("material_interface",mat)
        bound.append(mat)
    sm.set_editor_property("static_materials",slots)
    for i,mat in enumerate(bound):
        if sm.get_material(i)!=mat:
            raise ValueError(f"Missing {key} material {i}")
    if not ue.EditorAssetLibrary.save_loaded_asset(sm,False):
        raise RuntimeError("Cannot save "+name)
    return sm


def label(actor,name):
    actor.set_actor_label("Brodek_"+name)


def yard(catalog,centre):
    # Reuse the installed neighbours with the surveyed footprint centroids, no rotations.
    for b in catalog["buildings"]:
        if b["id"]=="village_house_1" or not b["id"].startswith("village_"):
            continue
        loc=b["centroid_map_m"]
        sm=checked("/Game/Environment/Buildings/Meshes/SM_"+b["id"])
        label(place(sm,*loc,-.023),b["id"])
    data=json.loads((ROOT/"data/maps/greybox_01/map.json").read_text())
    for t in data["trees"]:
        x,y=t["at"]
        if abs(x-centre[0])>103 or abs(y-centre[1])>111:
            continue
        asset="/Game/Environment/Dressing/Meshes/SM_"+t["asset"]+"_0"
        if not ue.EditorAssetLibrary.does_asset_exist(asset):
            continue
        sm=checked(asset)
        b=sm.get_bounding_box()
        k=t["height_m"]*100/(b.max.z-b.min.z)
        label(place(sm,x,y,-.021-k*b.min.z/100,(x*17+y*7)%360,k),t["id"])


def main():
    doc=json.loads((OUT/"parts.json").read_text())
    centre=doc["source"]["centroid_map_m"]
    base=Path(os.getenv("CONTENTION_BUILDINGS_R20","D:/Contention/work/assets-r20-map01-buildings"))
    catalog=json.loads((base/"manifest.json").read_text())
    meshes={key:ingest(key,spec) for key,spec in doc["components"].items()}
    meshes["Source"]=checked("/Game/Environment/Buildings/Meshes/SM_village_house_1")
    entries={k:api.describe(v) for k,v in meshes.items()}
    (OUT/"bindings.json").write_text(json.dumps(entries,indent=1))
    for key in ("Intact","Srgb","Shell"):
        a,b=meshes[key].get_bounding_box(),meshes["Source"].get_bounding_box()
        if (a.min-b.min).length()>1 or (a.max-b.max).length()>1:
            raise ValueError(f"Bounds drift {key}: {a} {b}")
    levels={"Source":["Source"],"Srgb":["Srgb"],"Merged":["Intact"]}
    for key,pair in doc["variants"].items():
        levels[key]=["Shell",*pair]
    levels["Matched"]=levels["Intact"]
    panes=glass(DEST)
    window_mats={key:panes for key in doc["variants"]}
    for key,plan in doc["fronts"].items():
        levels[key]=[*levels["Intact"],key]
        offset=seed(plan["key"],"windows")%4096/4096
        window_mats[key]=instance(DEST,panes,key,offset)
    for state,keys in levels.items():
        path="/Game/Maps/BenchmarkCourtBrodek"+state
        rig.open_empty_level(path)
        rig.spawn_lighting(dict(rig.OVERCAST,clouds=False,film_toe=.42))
        scene_light.apply_preset("lowsun",sun=76000,sky=2.35,pitch=-33,yaw=57,angle=3.5,
                                 ev=12.1,mie=.58,mieabs=.06,mieaniso=.55,fog=.013,fogr=0,fogg=0,fogb=0)
        label(place(meshes["Yard"],*centre),"Yard")
        yard(catalog,centre)
        # Closed interior proxy receives a little bounced daylight. Keep the
        # light and its position identical in the control and every comparison.
        bounce=rig.spawn(ue.PointLight,(49108,-46812,183))
        label(bounce,"Daylight")
        rig.setp(bounce.light_component,mobility=ue.ComponentMobility.MOVABLE,
                 intensity_units=ue.LightUnits.CANDELAS,intensity=4500,source_radius=36,
                 attenuation_radius=260,cast_shadows=True)
        overrides=[]
        for key in keys:
            actor=place(meshes[key],*centre)
            label(actor,key)
            if state in window_mats:
                for i,mat in enumerate(meshes[key].static_materials):
                    if str(mat.material_slot_name)=="OpaqueGlazing":
                        comp=actor.static_mesh_component
                        comp.set_material(i,window_mats[state])
                        if comp.get_material(i)!=window_mats[state]:
                            raise ValueError("Glass override missing "+key)
                        overrides.append(key)
        if state in window_mats and "Shell" not in overrides:
            raise ValueError("Unassigned opening material")
        ue.log(f"Brodek windows {state} {overrides}")
        rig.save_level(path)
        ue.log(f"Brodek test saved {state} {keys} at {centre}")
    ue.log("Brodek art import complete")


main()
