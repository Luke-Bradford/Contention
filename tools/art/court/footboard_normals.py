"""Reload the imported mesh and inspect the actual Unreal render sections, without saving."""
import sys,json,math
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from footboard_project import WORK,ASSET,CAB,digest,read,independent

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in ("Current","Plain","Tyre","Other") or TRIAL!=WORK/MODE/"Trial":raise ValueError("Check private project")


def section(api,model,lod,part):
    xyz,tri,norm,uv,tangent=api.get_section_from_static_mesh(model,lod,part)
    if not len(xyz)==len(norm)==len(tangent) or not len(xyz):raise ValueError("No vertex buffers")
    bad=0
    low=2.
    angle=0.
    worst=[]
    small=0
    bounds=[[],[],[]]
    for p,n,t in zip(xyz,norm,tangent):
        vec=t.get_editor_property("tangent_x")
        length=min(math.sqrt(v.x*v.x+v.y*v.y+v.z*v.z) for v in (n,vec))
        dot=abs(n.x*vec.x+n.y*vec.y+n.z*vec.z)
        low=min(low,length)
        angle=max(angle,dot)
        if length<.8 or dot>.2:
            bad+=1
            small+=int(length<.8)
            for axis,value in zip(bounds,[p.x,p.y,p.z]):axis.append(value)
            if len(worst)<8:worst.append([round(v,3) for v in (p.x,p.y,p.z,length,dot)])
    return dict(vertices=len(xyz),triangles=len(tri)//3,shortest=low,maxDot=angle,bad=bad,short=small,
                bounds=[[min(a),max(a)] for a in bounds] if bad else [],sample=worst)


def inspect():
    path=CAB if MODE=="Tyre" else ASSET
    original=digest(TRIAL/path)
    model=u.load_asset("/Game/"+path[8:-7])
    api=next((getattr(u,k) for k in ("ProceduralMeshLibrary","KismetProceduralMeshLibrary")
              if hasattr(u,k) and hasattr(getattr(u,k),"get_section_from_static_mesh")),None)
    if not api:raise ValueError([name for name in dir(u) if "ProceduralMesh" in name])
    record=dict(model=original,imported=digest(TRIAL.parent/"model.json"),script=digest(Path(__file__)),levels=[])
    for i in range(3):
        parts=[section(api,model,i,s) for s in range(3)]
        if sum(p["triangles"] for p in parts)!=model.get_num_triangles(i):raise ValueError("Missing section")
        u.log("Buffer check "+str(i)+" "+str([(p["vertices"],p["bad"]) for p in parts]))
        record["levels"].append(parts)
    if original!=digest(TRIAL/path):raise ValueError("Mesh changed")
    independent(TRIAL.parent/"normals.json",TRIAL.parent).write_text(json.dumps(record,indent=1))
    u.log("Verified render buffer inventory")


inspect()
