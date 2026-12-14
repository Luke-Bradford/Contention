"""The gate of cottage 36 in both street studies at pedestrian height."""
from pathlib import Path
import json,sys
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from eaves_check import WORK,OUT,read,digest

EYE=(-12.7,23.14,1.74)
TARGET=(-.7,16.55,3.62)
LENS=24.


def render(draft):
    for key,scene,record in (("Low",OUT/"Eaves.blend",OUT/"checks.json"),
                             ("Tall",WORK/"Bank.blend",WORK/"scene.json")):
        stamp=read(record)
        if digest(scene)!=(stamp["scene"] if key=="Low" else stamp["inputs"][str(scene)]):
            raise ValueError("Changed source")
        bpy.ops.wm.open_mainfile(filepath=str(scene))
        sc=bpy.context.scene
        if bpy.data.collections["Bank Mixed"].hide_render or not bpy.data.collections["Bank Cycle"].hide_render:
            raise ValueError("Need the individual finishes in both photos")
        sc.cycles.device="CPU"
        sc.cycles.samples=3 if draft else 12
        sc.render.resolution_percentage=50 if draft else 100
        cam=sc.camera
        cam.location=EYE
        cam.rotation_euler=(Vector(TARGET)-Vector(EYE)).to_track_quat("-Z","Y").to_euler()
        cam.data.lens=LENS
        bpy.context.view_layer.update()
        path=OUT/(key+("_draft" if draft else "")+".png")
        sc.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        if not draft:
            rec=dict(eye=tuple(cam.location),target=TARGET,lens=cam.data.lens,
                     seed=sc.cycles.seed,samples=sc.cycles.samples,frame=digest(path),
                     record=digest(record),script=digest(Path(__file__)))
            path.with_suffix(".json").write_text(json.dumps(rec,indent=1))


if __name__=="__main__":
    render("draft" in sys.argv)
