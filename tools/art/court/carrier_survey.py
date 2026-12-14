"""Measure the rear panels and the height of the glazing on all three occupied meshes."""
import sys
from pathlib import Path
import numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from carrier_project import base,digest,read
from nose_export import load
from fleet_cab import data

for row in read(base.PLAN)["models"]["11"]:
    f=base.BUILD/row["fbx"]
    assert digest(f)==read(base.PLAN)["files"][str(f)]
    _,mesh=load(f)
    p,t,uv=data(mesh)
    p*=1000
    print(f.name,np.round(p.min(0),1),np.round(p.max(0),1))
    tree=BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
    widths=list(range(795,1186,15))
    print("z",widths)
    for z in (1180,1220,1260,1300,1370):
        pts=[tree.ray_cast((-4000,y,z),(1,0,0))[0] for y in widths]
        print(z,[(y,round(v.x)) for y,v in zip(widths,pts) if v and v.x<-2620])
    print("Glass",np.round(p[t[np.array([f.material_index==2 for f in mesh.polygons])]].min((0,1)),1))
    for z in (800,980,1160,1450,1700):
        hits=[tree.ray_cast((-4000,y,z),(1,0,0))[0] for y in (-900,-500,-100,100,500,900)]
        print("Panel",z,[round(v.x) if v else None for v in hits])
