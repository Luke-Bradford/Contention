"""Check the actual Blender geometry, not the builder's input dimensions."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from saloon_project import BUILD,STATES
from saloon_kit import AXLES,TRACK,SIDES,RIM,TYRE


def inspect(state):
    key="SM_saloon_"+state
    spec=json.loads((BUILD/(key+".json")).read_bytes())
    bpy.ops.wm.open_mainfile(filepath=str(BUILD/(key+".blend")))
    obj=bpy.data.objects[key]
    mesh=obj.data
    mesh.calc_loop_triangles()
    mesh.calc_tangents(uvmap="Metres")
    tangent=np.array([tuple(loop.tangent) for loop in mesh.loops])
    normal=np.array([tuple(loop.normal) for loop in mesh.loops])
    length=np.linalg.norm(np.cross(tangent,normal),axis=1)
    assert np.all(length>.99),(key,"degenerate tangent frame",np.where(length<=.99))
    # Identify sections by the names that will be checked again at import.
    coord=np.array([tuple(v.co) for v in mesh.vertices])
    faces=np.array([t.vertices[:] for t in mesh.loop_triangles])
    sections=np.array([mesh.materials[t.material_index].name for t in mesh.loop_triangles])
    by_material={str(name):int(sum(sections==name)) for name in np.unique(sections)}
    assert len(faces)==spec["triangles"] and max(by_material.values())<20000
    assert min(t.area for t in mesh.loop_triangles)>1e-9
    assert len(set(tuple(sorted(tuple(coord[i]) for i in t)) for t in faces))==len(faces)
    details=coord[faces[sections=="Details"]]
    centres=details.mean(axis=1)
    normal=np.array([tuple(t.normal) for t in mesh.loop_triangles])[sections=="Details"]
    wheel_bottom=[]
    for s in SIDES:
        for x in AXLES:
            # Outer face of each perforated steel rim must face the camera.
            height=TYRE if state=="parked" else RIM
            distance=np.hypot(centres[:,0]-x,centres[:,2]-height)
            annulus=(centres[:,1]*s>.801)&(centres[:,1]*s<.826)&(distance>.098)&(distance<.134)
            face=normal[annulus,1]*s
            # Include the rolled returns around each opening. Those steep faces
            # also need to point outwards, though their axial component is small.
            assert (face>.8).sum()>45 and min(face)>0,(key,x,s,len(face),np.min(face))
            tyres=(np.abs(coord[:,0]-x)<.322)&(np.abs(coord[:,1]-s*TRACK/2)<.117)
            bottom=float(coord[tyres,2].min())
            assert abs(bottom)<.003
            wheel_bottom.append(round(bottom,4))
    assert np.ptp(wheel_bottom)<.0005
    body=coord[faces[sections=="Coachwork"].ravel()]
    assert 4.10<np.ptp(body[:,0])<4.34
    assert 1.69<np.ptp(body[:,1])<1.79
    if state=="parked":
        windows=coord[faces[sections=="Windows"].ravel()]
        assert .87<windows[:,2].min()<.94 and 1.32<windows[:,2].max()<1.38
        assert set(by_material)=={"Coachwork","Details","Windows","Rack"}
        # No roof-rack vertex below the window header and no floating rack.
        carrier=coord[faces[sections=="Rack"].ravel()]
        assert 1.30<carrier[:,2].min()<body[:,2].max()
        assert 1.42<body[:,2].max()<1.46
    else:
        assert set(by_material)=={"Coachwork","Details"}
        assert body[:,2].max()<1.29
    print("PASS",key,by_material,"shell size",np.ptp(body,axis=0),"contact",wheel_bottom,flush=True)


for state in STATES:
    inspect(state)
