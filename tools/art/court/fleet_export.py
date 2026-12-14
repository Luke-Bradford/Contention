"""Build and reopen three matching levels for each luggage arrangement."""
from pathlib import Path
import sys,json,bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fleet_project import MOTOR,BUILD,digest,independent,read
from fleet_livery import CARGO,roster
from fleet_geometry import build
import march_export as shared
import fleet_cab


def local(mm):
    # Across, up, forward to Unreal forward, right, up. FBX flips y.
    return np.asarray(mm)[:,[2,0,1]]*[.001,-.001,.001]


def run():
    independent(BUILD,BUILD.parent).mkdir(exist_ok=True,parents=True)
    shared.BUILD=BUILD
    plan=MOTOR/"Build/body.json"
    if digest(plan)!=read(MOTOR/"body.json")["build"]:
        raise ValueError("Expected signed cab")
    inputs=[HERE/name for name in ("fleet_export.py","fleet_geometry.py","fleet_livery.py","march_geometry.py",
            "march_export.py","kit_cloth.py","export_kit.py","variation.py")]+[plan]
    cabs=[]
    inputs.append(HERE/"fleet_cab.py")
    models={k:[] for k in CARGO if k!="bare"}
    for level in range(3):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        body=MOTOR/"Build"/f"body{level}.fbx"
        if digest(body)!=read(plan)["files"][str(body)]:
            raise ValueError("Cab changed")
        inputs.append(body)
        bpy.ops.wm.fbx_import(filepath=str(body))
        cab,=bpy.context.scene.objects
        cabs.append(fleet_cab.export(cab,level,BUILD))
        inputs.append(BUILD/cabs[-1]["fbx"])
        cab,=bpy.context.scene.objects
        co=np.array([tuple(cab.matrix_world@v.co) for v in cab.data.vertices])[:,[1,2,0]]
        tri=np.array([f.vertices[:] for f in cab.data.polygons])
        roof=tri[co[tri,1].min(axis=1)>2.16]
        for key,rows in models.items():
            m=build(key,level)
            count,lost=shared.connected(m,co,roof)
            print("Checking",key,level,len(m.faces),count,lost,flush=True)
            if lost:
                raise ValueError("Detached luggage")
            entry=shared.export("Fleet",key,m,local,co,roof)
            rows.append(dict(entry,parts=count))
            inputs.append(BUILD/entry["fbx"])
    for rows in models.values():
        for row in rows:
            shared.readback(row)
    out=dict(models=models,cabs=cabs,roster=roster(),files={str(p):digest(p) for p in inputs})
    (BUILD/"loads.json").write_text(json.dumps(out,indent=1))
    print("PASS",[(k,[v["triangles"] for v in r]) for k,r in models.items()])


if __name__=="__main__":
    run()
