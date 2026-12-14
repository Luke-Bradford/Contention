"""Read-only clothing contact checks against frames from the existing Unreal clips."""
import sys,json
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fabric_project import WORK,digest,read
from kit_project import BUILD,NAME
from kit_cloth import CUTS,build
from export_kit import LOD,RIG,union_groups
from fabric_skin import alignment,matrix,pose


def geometry():
    doc=read(BUILD/"readback.json")
    source=BUILD/(NAME+".blend")
    for f in (source,BUILD/"kit.json",HERE/"export_kit.py",HERE/"kit_cloth.py"):
        if doc["inputs"][str(f)]!=digest(f):
            raise ValueError("Check "+str(f))
    bpy.ops.wm.open_mainfile(filepath=str(source))
    obj=bpy.data.objects[LOD[0]]
    rig=bpy.data.objects[RIG]
    model=obj.data
    rest=np.asarray([tuple(v.co) for v in model.vertices],float)*100.
    rig_to_mesh=obj.matrix_world.inverted()@rig.matrix_world
    heads={b.name:tuple(100*(rig_to_mesh@b.head_local)) for b in rig.data.bones}
    pieces=union_groups(model)
    index=9507-sum(b-a for a,b in CUTS[0] if b<=9507)
    if pieces[index]!=index or len(heads)!=53:
        raise ValueError("Wrong jacket")
    detail=read(BUILD/"kit.json")["lods"][0]
    count=detail["base_vertices"]
    added=build(0)
    np.testing.assert_allclose(rest[count:],np.asarray(added.points)*.1,atol=.0001,rtol=0)
    groups={k:[] for k in ("sleeves","torso","bag","shoulder","pockets","lid","upper","tabs","back")}
    for f in model.polygons:
        ids=tuple(f.vertices)
        i=ids[0]
        if i<count:
            if pieces[i]!=index:
                continue
            outside=abs(float(f.center.x))>.212
            groups["sleeves" if outside else "torso"].append(ids)
            if f.center.z>1.28:
                groups["upper"].append(ids)
        else:
            label=added.labels[i-count]
            if label in ("bag","bellows","lid"):
                groups["bag"].append(ids)
                if label=="bag" and f.center.y>.21:
                    groups["back"].append(ids)
            if label in ("yoke","strap","binding","keeper"):
                groups["shoulder"].append(ids)
            if label in ("belt","hem","pocket tab"):
                groups["pockets"].append(ids)
            if label in ("lid","loop"):
                groups["lid"].append(ids)
            if label in ("pocket tab","hem"):
                groups["tabs"].append(ids)
    if not all(groups.values()):
        raise ValueError({k:len(v) for k,v in groups.items()})
    # Compact the BVH inputs once so the per-frame checks use only selected vertices.
    panels={}
    for name,tri in groups.items():
        subset,idx=np.unique(np.asarray(tri),return_inverse=True)
        panels[name]=subset,idx.reshape((-1,3)).tolist()
    return obj,heads,rest,panels


def collisions(points,panels):
    trees={k:BVHTree.FromPolygons(points[use].tolist(),f,all_triangles=True)
           for k,(use,f) in panels.items()}
    # An intersection at a fastening or the inside face is expected.
    # Check the outer lid, back panel and tabs separately.
    tests=(("sleeves","bag"),("sleeves","pockets"),("sleeves","shoulder"),
           ("torso","pockets"),("torso","tabs"),("torso","bag"),("torso","back"),
           ("upper","lid"),("upper","shoulder"),("pockets","bag"))
    return {a+"_"+b:len(trees[a].overlap(trees[b])) for a,b in tests}


def recordings():
    path=WORK/"poses.json"
    if digest(path)!=(WORK/"poses.sha256").read_text(encoding="utf-8-sig").lower().strip():
        raise ValueError("Check private pose file")
    doc=read(path)
    for p,sha in doc["inputs"].items():
        if digest(Path(p))!=sha:
            raise ValueError("Changed "+p)
    return doc


def measure(rise=None):
    obj,heads,rest,panels=geometry()
    inputs=[HERE/"fabric_skin.py",Path(__file__).resolve(),WORK/"poses.json",BUILD/"readback.json"]
    output=WORK/"contact.json"
    if rise is not None:
        from fabric_pack import fitted
        points=fitted(0,rise).points
        rest[-len(points):]=np.asarray(points)*.1
        inputs.append(HERE/"fabric_pack.py")
        output=WORK/"fitted_contact.json"
    neutral=collisions(rest,panels)
    print("Bind intersections",neutral,flush=True)
    if "--rest" in sys.argv:
        print("Checked existing surfaces",len(heads),len(rest),{k:len(v[1]) for k,v in panels.items()})
        return
    doc=recordings()
    names=list(doc["skeleton"])
    bones=[n for n in names if n in heads]
    if len(bones)!=len(heads):
        raise ValueError("Missing bones "+str(set(heads)-set(bones))+" in "+str(names))
    ref=matrix(list(doc["skeleton"].values()))
    rot,offset,residual=alignment([heads[k] for k in bones],ref[[names.index(k) for k in bones],:3,3])
    print("Max bone origin error cm",residual,flush=True)
    bind=rest@rot+offset
    inv=np.linalg.inv(ref)
    indices=np.zeros((len(bind),4),dtype=int)
    weights=np.zeros((len(bind),4),float)
    for i,v in enumerate(obj.data.vertices):
        for j,g in enumerate(v.groups):
            indices[i,j]=names.index(obj.vertex_groups[g.group].name)
            weights[i,j]=g.weight
    np.testing.assert_allclose(pose(bind,indices,weights,ref@inv),bind,atol=1.e-5,rtol=0)
    results={}
    for clip,run in doc["clips"].items():
        frames=[]
        for frame in run["frames"]:
            sample=pose(bind,indices,weights,matrix(frame)@inv)
            frames.append(collisions(sample,panels))
        stats={}
        for k in neutral:
            values=[row[k] for row in frames]
            stats[k]=dict(touch=sum(v>0 for v in values),min=min(values),max=max(values),
                          peak=values.index(max(values)))
        results[clip]=dict(samples=len(frames),stats=stats,frames=frames)
        print(clip,len(frames),{k:r["touch"] for k,r in stats.items()},flush=True)
    output.write_text(json.dumps(dict(bind=neutral,fit_cm=residual,rise_cm=rise,clips=results,
        inputs={str(p):digest(p) for p in inputs}),indent=1))
    return results


if __name__=="__main__":
    measure()
