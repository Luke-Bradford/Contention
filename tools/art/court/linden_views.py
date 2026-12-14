"""Replace just the middle plot on the private studio street, with two unchanged cameras."""
import sys,json
from pathlib import Path
import bpy
from mathutils import Vector
from math import atan2
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from linden_survey import BUILD,NAME,STUDIO
from rose_project import read,digest
from rose_row import OUT as ROW
from rose_terrace import VIEWS
import rose_render

SHOTS={k:VIEWS[k] for k in ("Lane","Along")}
SHOTS.update({
    "House":((-13.987,10.016,2.037),(1.368,5.922,4.174),32),
    "Corner":((-5.163,-.376,1.582),(-.628,3.145,1.745),38),
    "Roof":((-12.751,18.817,15.683),(5.45,4.953,4.793),34),
    "Landing":((.363,10.182,4.91),(6.083,8.845,3.677),30),
})


def scene():
    for path,sha in read(BUILD/"checked.json").items():
        if digest(Path(path))!=sha:
            raise ValueError("Changed house input "+path)
    row=read(ROW/"scene.json")
    if row["scene"]!=digest(ROW/"MillLane.blend"):
        raise ValueError("Check the original street")
    bpy.ops.wm.open_mainfile(filepath=str(ROW/"MillLane.blend"))
    sc=bpy.context.scene
    for ob in bpy.data.collections["Mixed"].objects:
        if ob.name.startswith("18 ") or ob.name=="Chalk fittings":
            ob.hide_render=True
    with bpy.data.libraries.load(str(BUILD/(NAME+".blend")),link=False) as (_,lib):
        lib.objects=[NAME]
    house=lib.objects[0]
    sc.collection.objects.link(house)
    original=rose_render.BUILD
    try:
        rose_render.BUILD=BUILD
        rec=read(BUILD/(NAME+".json"))
        for k,mat in zip(rec["slots"],house.data.materials):
            rose_render.coat(k,mat)
    finally:
        rose_render.BUILD=original
    # This plot is a demonstration only. The FBX keeps the surveyed map rotation.
    house.rotation_euler.z=atan2(5,11)
    plan=read(BUILD/"plan.json")
    xy=plan["walls"][0]["origin"]
    house.location=Vector((-.637,1.218,0))-house.rotation_euler.to_matrix()@Vector((*xy,0))
    bpy.context.view_layer.update()
    # Meet the corner entrance with a slight bend in the original path.
    west=next(e for e in plan["entries"] if e["side"]=="W")
    door=house.matrix_world@Vector((*(x-y for x,y in zip(west["opening_center_map_m"],plan["centroid"])),0))
    walk=bpy.data.objects["Paving"]
    for v in walk.data.vertices:
        if v.co.x>-1:
            v.co.y+=door.y-3.016
            v.co.x+=door.x
    walk.data.update()
    # A few tufts on the old verge sit in the new footpath.
    for ob in sc.objects:
        x,y,z=ob.location
        if ob.name.startswith("Winter") and -22<x<door.x and abs(y-(3.016+(x+22)/(door.x+22)*(door.y-3.016)))<.865:
            ob.hide_render=True
    return sc,house,door


def main(args):
    STUDIO.mkdir(exist_ok=True,parents=True)
    sc,obj,entry=scene()
    draft="draft" in args
    sc.render.resolution_percentage=50 if draft else 100
    sc.cycles.samples=5 if draft else 20
    sc.render.use_persistent_data=True
    for key in args:
        if key=="draft":
            continue
        eye,target,f=SHOTS[key]
        cam=sc.camera
        cam.location=eye
        cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=f
        bpy.context.view_layer.update()
        dest=STUDIO/(key+("_draft" if draft else "")+".png")
        sc.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True)
        if not draft:
            row=dict(eye=eye,target=target,focal=f,seed=sc.cycles.seed,samples=sc.cycles.samples,
                     model=digest(BUILD/"checked.json"),studio=digest(Path(__file__)),frame=digest(dest),
                     street=digest(ROW/"scene.json"),door=list(entry),placement=list(obj.location),yaw=obj.rotation_euler.z)
            dest.with_suffix(".json").write_text(json.dumps(row,indent=1))
        print("SAVED",key,flush=True)


if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:])
