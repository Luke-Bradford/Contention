"""Measure saved Blender wheel and leg heights against the two yard surfaces."""
import json,sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from trailer_project import WORK,TRIAL,BUILD,BASE,MAP,DRESSING,GARDENS,NAMES,PLOTS,digest,read,placement
from trailer_kit import SHOP,FARM
from allotment_survey import survey


def mesh(name,path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(path),link=False) as (available,loaded):
        if name not in available.objects:
            raise ValueError("No "+name)
        loaded.objects=[name]
    obj=loaded.objects[0]
    if any(abs(obj.location[i])>.00001 for i in range(3)):
        raise ValueError("Not at pivot")
    return obj.data


def gravel():
    name="SM_Court_WinterGreens"
    file=GARDENS/"Build"/(name+".blend")
    data=mesh(name,file)
    parts=read(file.with_suffix(".json"))["parts"]
    first=parts["ridges"]
    apron=[f.vertices[:] for f in data.polygons[first:first+parts["apron"]]]
    if any(len(p)!=3 for p in apron):
        raise ValueError("Check apron triangles")
    tree=BVHTree.FromPolygons([tuple(v.co) for v in data.vertices],apron,all_triangles=True)
    gx,gy=survey()[1]["gate"]
    def ground(x,y):
        p=tree.ray_cast(Vector((x-gx,y-gy,1)),Vector((0,0,-1)),2)[0]
        if p is None:
            raise ValueError("Off the apron")
        return .10+max(0.,p.z)
    return ground


def inspect(name,t,site,ground):
    data=mesh(name,BUILD/(name+".blend"))
    direction=1 if site["angle"]==0 else -1
    points=[tuple(v.co) for v in data.vertices if v.co[2]<.115]
    contacts={}
    for part,px,py in [(f"axle{i}_{s}",x,t.track*s) for i,x in enumerate(t.axles) for s in (-1,1)]+[
            ("leg",t.tip-.358,.089)]:
        samples=[z+.06-ground(site["x"]+direction*x,site["y"]+direction*y)
                 for x,y,z in points if abs(x-px)<.196 and abs(y-py)<.185]
        if not samples or not -.031<min(samples)<.006:
            raise ValueError((name,part,min(samples,default=None)))
        contacts[part]=round(1000*min(samples),2)
    return contacts


game=read(BASE/MAP)
sites=placement(game,read(BASE/DRESSING))
yard,=[f for f in game["terrain"] if f.get("id")=="farmyard"]
if yard["class"]!="urban" or yard["polygon"]!=[[166,350],[246,350],[246,420],[166,420]]:
    raise ValueError("Check terrain")
for k in ("farm","farmDraw","tandem","rails"):
    c=read(WORK/"Control"/(k+".json"))
    if abs(c["eye_z_m"]-c["height_above_ground_m"]-.1)>.001:
        raise ValueError("Check yard trace "+k)
record={}
for name,t,key in zip(NAMES,(SHOP,FARM),PLOTS):
    ground=(lambda x,y:.1) if t.farm else gravel()
    record[key]=inspect(name,t,sites[key],ground)
    print(name,record[key])
result=dict(contact_mm=record,geometry=digest(BUILD/"checked.json"),
            ground=digest(GARDENS/"Build"/"checked.json"),script=digest(Path(__file__).resolve()))
(WORK/"contact.json").write_text(json.dumps(result,indent=1))
print("PASS six wheels and two supports against private yard surfaces")
