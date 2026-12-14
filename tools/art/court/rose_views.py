"""Named glass studies under the house sky. Switch only the separately exported glazing."""
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_project import NAME,BUILD,WORK,digest,read
from rose_render import scene_setup

OUT=WORK/"Lights"
POSES={
    "Low":((4.629,10.375,1.641),(4.969,7.772,1.624),39),
    "Top":((6.371,10.512,4.033),(7.555,7.784,4.392),47),
    "Both":((3.371,16.72,2.362),(6.016,7.84,2.991),39),
    "West":((-2.627,6.083,1.75),(.216,6.672,1.52),46)
}


def main(args):
    signed=read(OUT/"parts.json")
    for key,value in signed["files"].items():
        if digest(OUT/key)!=value:
            raise ValueError("Rebuild "+key)
    scene=scene_setup()
    master=bpy.data.objects[NAME]
    master.hide_render=True
    trial="draft" in args
    scene.render.resolution_percentage=50 if trial else 100
    scene.cycles.samples=5 if trial else 20
    scene.render.use_persistent_data=True
    scene.cycles.seed=413
    cached={}
    mats={m.name:m for m in master.data.materials}
    def part(key):
        if key in cached:
            return cached[key]
        name="SM_Rose_"+key
        with bpy.data.libraries.load(str(OUT/(name+".blend")),link=False) as (_,dst):
            dst.objects=[name]
        ob=dst.objects[0]
        rec=read(OUT/(name+".json"))
        ob.location=master.location
        for i,tag in enumerate(rec["slots"]):
            ob.data.materials[i]=mats[tag]
        bpy.context.collection.objects.link(ob)
        cached[key]=ob
        return ob
    fixed=part("Fixed")
    for entry in args:
        if entry=="draft":
            continue
        key,state=entry.split("_")
        for ob in cached.values():
            ob.hide_render=True
        master.hide_render=state!="Original"
        fixed.hide_render=not master.hide_render
        if master.hide_render:
            part("Clear" if state=="Reset" else state).hide_render=False
        eye,target,f=POSES[key]
        cam=scene.camera
        cam.location=eye
        cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=f
        bpy.context.view_layer.update()
        dest=OUT/(entry+("_draft" if trial else "")+".png")
        scene.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True)
        if not trial:
            row=dict(eye=eye,target=target,focal=f,seed=scene.cycles.seed,samples=scene.cycles.samples,
                     state=state,parts=digest(OUT/"parts.json"),view=digest(Path(__file__)),
                     sky=digest(HERE/"rose_render.py"),frame=digest(dest))
            dest.with_suffix(".json").write_text(json.dumps(row,indent=1))
        print("VIEW",entry,flush=True)


if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:])
