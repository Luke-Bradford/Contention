"""Measure the loose chest stitching and try a flush fit in memory on each uniform."""
from collections import defaultdict
import json,sys
from pathlib import Path
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from glove_project import BUILD,TEAMS,digest,read
import export_kit as kit


def check(body):
    m=body.data
    g=kit.union_groups(m)
    groups=defaultdict(list)
    triangles=defaultdict(list)
    for i,k in g.items():
        groups[k].append(i)
    for p in m.polygons:
        triangles[g[p.vertices[0]]].append(p.vertices[:])
    points=np.array([v.co[:] for v in m.vertices])*1000.
    marked=set()
    support=set()
    for k,ids in groups.items():
        x,y,z=points[ids].mean(0)
        if abs(x)>154. or y>-170. or not 985.<z<1350.:
            continue
        if len(ids)==8 and y<-245.:
            marked.add(k)
        elif len(ids)>=30 and y<-200.:
            support.add(k)
    if len(marked)!=36:
        raise ValueError("Find both rows on each pocket")
    cloth=BVHTree.FromPolygons(points.tolist(),[t for k in support for t in triangles[k]],all_triangles=True)
    result={}
    for k in sorted(marked):
        ids=groups[k]
        if any(body.vertex_groups[w.group].name!="spine_03" for i in ids for w in m.vertices[i].groups if w.weight>.001):
            raise ValueError("Check skin")
        start=points[ids].copy()
        local={v:i for i,v in enumerate(ids)}
        faces=[[local[v] for v in tri] for tri in triangles[k]]
        def contacts(coords):
            shape=BVHTree.FromPolygons(coords.tolist(),faces,all_triangles=True)
            return len(cloth.overlap(shape))
        old=contacts(start)
        distance=min(cloth.find_nearest(p)[-1] for p in start)
        x,y,z=start.mean(0)
        y0=start[:,1].min()
        thickness=start[:,1].max()-y0
        flush=start.copy()
        for row in flush:
            hit=cloth.ray_cast((row[0],-400.,row[2]),(0.,1.,0.))[0]
            if hit is None:
                raise ValueError(("Outside cloth",k))
            row[1]=hit.y-1.2+2.*(row[1]-y0)/thickness
        new=contacts(flush)
        result[k]=dict(center_mm=start.mean(0).tolist(),nearest_mm=float(distance),before=old,after=new)
    return result


def main():
    report=read(BUILD/"report.json")
    trial={}
    for team in TEAMS:
        src=BUILD/(team+".blend")
        key=digest(src)
        if key!=report["inputs"][str(src)]:
            raise ValueError(src)
        bpy.ops.wm.open_mainfile(filepath=str(src))
        rows=check(bpy.data.objects[f"soldier_{team}_0_lod0"])
        trial[team]=dict(source=key,parts=rows)
        missing=[p["nearest_mm"] for p in rows.values() if not p["before"]]
        print(team,len(missing),min(missing),max(missing),sum(not r["after"] for r in rows.values()))
    (BUILD/"stitch_test.json").write_text(json.dumps(trial,indent=1))


if __name__=="__main__":
    main()
