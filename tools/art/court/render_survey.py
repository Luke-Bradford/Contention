"""Export wall profiles and openings, and verify them against both finished meshes."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_mesh import OUT
from roof_kit import CENTRE,SELECTION
from village_source import load,kit
from model import ATLAS_TILE,atlas


def survey():
    building,_,doc=load()
    walls=[]
    for unit in building.ranges:
        for w in unit.walls:
            cuts=kit.profile_cuts(unit,w)
            top=[[s,unit.roof_profile(w.a+w.along*s)] for s in sorted(set(cuts))]
            openings=[dict(kind=o.kind,x=o.mid,width=o.width,sill=o.bottom,head=o.top)
                      for o in w.openings]
            walls.append(dict(index=w.index,span=w.length,height=w.height,top=top,part=unit.index,
                              origin=list(unit.survey.map_delta(w.point(0,0,0)))[:2],
                              axis=list(w.along),normal=list(w.outward),pipes=w.outlets,
                              uv=[atlas(w.index,0,0),atlas(w.index,1,1)],windows=openings))
    return dict(centroid=CENTRE,source=doc["source_sha256"],tile=ATLAS_TILE,walls=walls)


def verify(doc,key):
    bpy.ops.wm.open_mainfile(filepath=str(OUT/(key+".blend")))
    mesh=bpy.data.objects[key].data
    coords=np.empty(len(mesh.vertices)*3,np.float32)
    mesh.vertices.foreach_get("co",coords)
    idx=np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get("vertex_index",idx)
    points=coords.reshape(-1,3)[idx]
    uv=np.empty(len(mesh.loops)*2,np.float32)
    mesh.uv_layers["Ageing"].data.foreach_get("uv",uv)
    uv=uv.reshape(-1,2)
    uv[:,1]=1-uv[:,1]
    outer=np.zeros(len(idx),bool)
    for face in mesh.polygons:
        if mesh.materials[face.material_index].name not in ("LimeRender","CastMineral"):
            continue
        outer[list(face.loop_indices)]=True
    for wall in doc["walls"]:
        lo,hi=np.array(wall["uv"])
        relevant=outer & np.all((lo-1e-6<=uv)&(uv<=hi+1e-6),axis=1)
        p=points[relevant]
        if not len(p):
            print(key,"no exterior",wall["index"])
            continue
        planar=np.abs((p[:,:2]-wall["origin"])@wall["normal"])<.001
        station=(p[:,:2]-wall["origin"])@wall["axis"]
        sampled=(uv[relevant]-lo)/(hi-lo)
        error=np.abs(np.array([station,p[:,2]]).T-np.array([wall["span"],wall["height"]])*
                     np.array([sampled[:,0],1-sampled[:,1]]).T)
        if planar.any():
            np.testing.assert_allclose(error[planar],0,atol=.0001)
            print(key,wall["index"],int(planar.sum()),"corners",round(float(error[planar].max()),6),flush=True)


if __name__=="__main__":
    result=survey()
    for name in SELECTION:
        verify(result,name)
    (OUT/"walls.json").write_text(json.dumps(result,indent=1))
    print("PASS",len(result["walls"]),"wall profiles")
