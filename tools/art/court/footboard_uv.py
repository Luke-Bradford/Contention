"""Inspect retained UV charts and Blender tangents on the exact FBXs sent to Unreal."""
from pathlib import Path
import json,sys
import numpy as np
import bpy
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fleet_cab import data
from nose_export import load
from footboard_project import PLAN,WORK,BUILD,digest,independent,read,seat


def inspect(file,ledger):
    if digest(file)!=ledger[str(file)]:raise ValueError(file)
    ob,m=load(file)
    xyz,f,uv=data(m)
    a,b,c=uv[0].reshape(-1,3,2).astype(float).transpose(1,0,2)
    x,y=a-b,c-b
    area=np.abs(x[:,0]*y[:,1]-x[:,1]*y[:,0])
    tiny=area<1.e-9
    m.calc_tangents(uvmap=m.uv_layers[0].name)
    tangent=np.array([v.tangent[:] for v in m.loops])
    norm=np.array([v.vector[:] for v in m.corner_normals])
    short=np.sum(np.linalg.norm(tangent,axis=1)<1.e-4)
    if not np.isfinite(tangent).all() or short:raise ValueError("Check tangent export")
    board=uv[4,::3,0]>10
    wheel=uv[2,::3,0]>.01
    if (tiny&(board|wheel)).any():raise ValueError("Inspect wheel or board UV")
    return dict(uvPairs=int(tiny.sum()),vertices=len(xyz),triangles=len(f),short=int(short),
                worstDot=float(np.max(np.abs((norm*tangent).sum(1)))),
                board=int(board.sum()),wheel=int(wheel.sum())),xyz[f[tiny]]


def main():
    plan=read(PLAN)
    info=dict(plan=digest(PLAN),script=digest(Path(__file__)),checks={})
    for k in ("Park","11","75"):
        stats=info["checks"][k]=[]
        for i,entry in enumerate(plan["models"][k]):
            original=(seat.BODY/f"Roll{i}.fbx" if k=="Park" else seat.BUILD/f"Driver_{k}_{i}.fbx")
            prior,pts=inspect(original,plan["files"])
            later,fresh=inspect(BUILD/entry["fbx"],plan["files"])
            np.testing.assert_allclose(pts,fresh,atol=1.e-5)
            if prior["wheel"]!=later["wheel"] or later["board"]!=entry["added"]:raise ValueError("Geometry groups")
            stats.append([prior,later])
            print(k,i,prior["uvPairs"],later["uvPairs"],later["worstDot"],flush=True)
    independent(WORK/"tangents.json",WORK).write_text(json.dumps(info,indent=1))


main()
