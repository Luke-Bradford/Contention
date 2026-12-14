"""Reopen the authored street. Check attachment in house space and shared datablocks."""
from pathlib import Path
from collections import defaultdict
import sys,json
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bank_plots import WORK,row
from rose_row import digest,read
from rose_terrace import NAME
from bank_set import shift_stack
from export_kit import union_groups


def tree(obj,shift):
    return BVHTree.FromPolygons([v.co+shift for v in obj.data.vertices],
                                 [tuple(f.vertices) for f in obj.data.polygons],epsilon=.0003)


def joined(shell,obj):
    # Count the connected groups, including parts attached indirectly via a
    # frame or sill. Stock and boards are measured before the edge bevel.
    mesh=obj.data
    pieces=union_groups(mesh)
    faces=defaultdict(list)
    for f in mesh.polygons:
        faces[pieces[f.vertices[0]]].append(tuple(f.vertices))
    trees={}
    for i,loops in faces.items():
        used=sorted(set(v for loop in loops for v in loop))
        remap={v:k for k,v in enumerate(used)}
        trees[i]=BVHTree.FromPolygons([mesh.vertices[v].co for v in used],
                 [[remap[v] for v in loop] for loop in loops],epsilon=.0003)
    linked={i for i,t in trees.items() if t.overlap(shell)}
    while len(linked)<len(trees):
        more={k for k in trees if k not in linked and any(trees[k].overlap(trees[j]) for j in linked)}
        if not more:
            raise ValueError((obj.name,"Loose fittings",[(i,tuple(mesh.vertices[i].co))
                                                        for i in trees if i not in linked][:8]))
        linked.update(more)
    return len(linked)


def main():
    meta=WORK/"scene.json"
    data=read(meta)
    path=WORK/"Bank.blend"
    if data["inputs"][str(path)]!=digest(path):
        raise ValueError("Unexpected scene")
    bpy.ops.wm.open_mainfile(filepath=str(path))
    origin=bpy.data.objects[NAME].location
    master=bpy.data.objects["Bank Mixed 31 main"]
    shell=tree(master,origin)
    checked={}
    for case in ("Mixed","Cycle"):
        group=bpy.data.collections["Bank "+case]
        finishes=set()
        contacts={}
        for lot in row(case=="Cycle"):
            prefix=f"Bank {case} {lot.no} "
            main=group.objects[prefix+"main"]
            stack=group.objects[prefix+"stack"]
            if (main.data!=master.data or (main.location-origin-Vector(lot.position)).length>.00005
                or (stack.location-main.location-shift_stack(lot.stack_x)).length>.00005
                or stack.data!=bpy.data.meshes["Bank_Stack"]):
                raise ValueError(prefix)
            if not tree(stack,stack.location-Vector(lot.position)).overlap(shell):
                raise ValueError("Detached stack "+prefix)
            finishes.add(main.material_slots[0].material.name)
            if lot.boarded or lot.dormer_x:
                trim=group.objects[f"{lot.no} trim"]
                if (trim.location-Vector(lot.position)).length>.00005:
                    raise ValueError("Shifted trim "+prefix)
                contacts[lot.no]=joined(shell,trim)
        if len(finishes)!=(9 if case=="Mixed" else 3):
            raise ValueError(finishes)
        checked[case]=dict(finishes=len(finishes),contacts=contacts)
    result=dict(checks=checked,scene=digest(meta),script=digest(Path(__file__)))
    (WORK/"checked.json").write_text(json.dumps(result,indent=1))
    print("Verified",checked)


if __name__=="__main__":
    main()
