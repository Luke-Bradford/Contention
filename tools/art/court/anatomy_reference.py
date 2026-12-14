"""Set up an empty character sculpt workspace with separate, non-rendering photo references."""
from pathlib import Path
from hashlib import sha256
import json
from math import pi
import bpy
from mathutils import Quaternion

FIELD=Path(__file__).resolve().parents[3]/"Saved/Court/Field"
SOURCE=FIELD/"Targets"
OUT=FIELD/"Anatomy/Reference.blend"

# Position by landmarks in the photograph. The scales are display scales only.
STUDIES=(
    ("01 Shoulder and waist","field20243.jpg",343,585,-1.47,2.12,
     "Follow the shoulder slope and compare the two elbows. Where does the waist turn?"),
    ("02 Weight shift","field20240.jpg",684,322,1.49,2.12,
     "Compare the upper thigh under tension with the bunching above the opposite knee."),
    ("03 Climb","field20246.jpg",622,365,.1,-.47,
     "Compare the two forward leans and the support under the nearer boot."),
)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name="Body study"
    scene.unit_settings.system='METRIC'
    board_name="References · viewport only"
    board=bpy.data.collections.new(board_name)
    sculpt=bpy.data.collections.new("Original sculpt")
    scene.collection.children.link(board)
    scene.collection.children.link(sculpt)
    board.hide_render=True
    sources={r["file"]:r for r in json.loads((SOURCE/"sources.json").read_text())}
    for label,name,cx,cy,x,z,question in STUDIES:
        path=SOURCE/"Study"/name
        entry=sources[name]
        if sha256(path.read_bytes()).hexdigest()!=entry["sha256"]:
            raise ValueError("Unrecognised reference "+name)
        pic=bpy.data.images.load(str(path))
        w,h=pic.size
        # Place each focal point on the board without altering the source photograph.
        scale={"field20243.jpg":.00148,"field20240.jpg":.00236,"field20246.jpg":.00335}[name]
        obj=bpy.data.objects.new(label,None)
        board.objects.link(obj)
        obj.empty_display_type="IMAGE"
        obj.data=pic
        obj.empty_display_size=max(w,h)*scale
        obj.rotation_euler.x=pi/2
        obj.location=(x+(.5*w-cx)*scale,1.,z+(cy-.5*h)*scale)
        obj.empty_image_depth='BACK'
        obj.hide_render=True
        obj["study"]=question
        obj["credit"]=entry["source"]
        obj["source_sha256"]=entry["sha256"]
    bpy.context.view_layer.active_layer_collection=bpy.context.view_layer.layer_collection.children[sculpt.name]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.overlay.show_floor=False
                space.overlay.show_axis_x=False
                space.overlay.show_axis_y=False
                space.overlay.show_cursor=False
                region=space.region_3d
                region.view_perspective='ORTHO'
                region.view_rotation=Quaternion((1,0,0),pi/2)
                region.view_location=(0.,0.,.9)
                region.view_distance=6.2
    OUT.parent.mkdir(exist_ok=True,parents=True)
    if OUT.exists():
        raise FileExistsError("Preserve the working sculpt. Use a fresh filename.")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT),relative_remap=False)
    bpy.ops.wm.open_mainfile(filepath=str(OUT))
    refs=bpy.data.collections[board_name]
    assert len(refs.objects)==3 and refs.hide_render
    assert all(o.type=="EMPTY" and o.hide_render and o.data.size[0]>0 for o in refs.objects)
    assert not bpy.data.meshes and not bpy.data.collections["Original sculpt"].objects
    print("Verified three local photographs and a clean sculpt collection")


if __name__=="__main__":
    build()
