"""Check opening addresses against real transforms. Work on the reopened copy in memory."""
from dataclasses import asdict
from pathlib import Path
import json,sys
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bank_plots import WORK,row
from bank_readback import tree
from rose_row import digest,read,SURVEY,indexed


def snapshot(group):
    return {o.name:dict(mesh=o.data.name,matrix=[list(v) for v in o.matrix_world],
                        slots=[s.material.name if s.material else None for s in o.material_slots],
                        visible=not o.hide_render)
            for o in group.objects}


def inspect(group,source):
    # Derive the address from the surveyed position of the part, independently
    # of Blender's numeric suffixes and the order of objects in the collection.
    available={o for o in group.objects if o.data.name in ("Shared_box","Shared_leaves")}
    result={}
    by_id={}
    shell=tree(group.objects["Bank Mixed 31 main"],Vector())
    for lot in row():
        p=lot.house
        base=group.objects[f"Bank Mixed {lot.no} main"]
        fittings=[]
        for kind,openings,root in (("box",p.planters,50),("leaves",p.shutters,53)):
            start=source.panes[root]
            for n in openings:
                target=source.panes[n]
                shift=Vector((0.,start["x"]-target["x"],target["sill"]-start["sill"]))
                ob,=[o for o in available if o.data.name=="Shared_"+kind and
                      (o.location-base.location-shift).length<.00005]
                available.remove(ob)
                bounds=[ob.matrix_world@Vector(v)-Vector(lot.position) for v in ob.bound_box]
                centre=(min(v.y for v in bounds)+max(v.y for v in bounds))*.5
                if abs(centre-(8.-target["x"]))>.11:
                    raise ValueError("Check fitting centre "+ob.name)
                slot=f"{p.address}/W/{n}/{kind}"
                if slot in by_id:
                    raise ValueError("Duplicate "+slot)
                by_id[slot]=ob
                touch=bool(tree(ob,shift).overlap(shell))
                fittings.append(dict(id=slot,opening=n,object=ob.name,local=list(shift),
                                     intersects_shell=touch))
        result[p.address]=dict(plot=asdict(lot),origin=list(base.location),fittings=fittings)
    if available or not by_id:
        raise ValueError("Unmatched parts")
    return result,by_id


def main():
    path=WORK/"Bank.blend"
    scene=WORK/"scene.json"
    if digest(path)!=read(scene)["inputs"][str(path)]:
        raise ValueError("Wrong scene")
    source=indexed(read(SURVEY/"walls.json"))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    group=bpy.data.collections["Bank Mixed"]
    original=snapshot(group)
    manifest,by_id=inspect(group,source)
    # Unlink the selected instance only. The source mesh remains shared.
    def check(missing):
        bpy.context.view_layer.update()
        gone={by_id[key].name for key in missing}
        if snapshot(group)!={k:v for k,v in original.items() if k not in gone}:
            raise ValueError("Neighbour changed "+str(missing))
    for slot,ob in by_id.items():
        group.objects.unlink(ob)
        check([slot])
        group.objects.link(ob)
        check([])
    order=sorted(by_id,reverse=True)
    for i,key in enumerate(order):
        group.objects.unlink(by_id[key])
        check(order[:i+1])
    for key in reversed(order):
        group.objects.link(by_id[key])
    check([])
    if inspect(group,source)[0]!=manifest:
        raise ValueError("Changed after reordering")
    bpy.ops.wm.open_mainfile(filepath=str(path))
    fresh=bpy.data.collections["Bank Mixed"]
    if snapshot(fresh)!=original or inspect(fresh,source)[0]!=manifest:
        raise ValueError("Changed on reopening")
    if digest(path)!=read(scene)["inputs"][str(path)]:
        raise ValueError("Source changed")
    out=dict(scene=digest(scene),script=digest(Path(__file__)),addresses=manifest,
             individual=len(by_id),cumulative=len(order))
    (WORK/"openings.json").write_text(json.dumps(out,indent=1))
    print("Checked",len(by_id),"opening attachments on",len(manifest),"lots")
    print("No direct triangle contact",[f["id"] for p in manifest.values() for f in p["fittings"]
                                        if not f["intersects_shell"]])


if __name__=="__main__":
    main()
