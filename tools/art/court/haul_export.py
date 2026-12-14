"""Fit the luggage on the actual FBX used for the parked Footboard model."""
from pathlib import Path
import sys,json,bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from haul_project import prior,PLAN,BUILD,KINDS,read,digest,independent
from haul_form import build
import march_export as shared


def local(mm):
    return np.asarray(mm)[:,[2,0,1]]*[.001,-.001,.001]


def main():
    independent(BUILD,BUILD.parent).mkdir(exist_ok=True,parents=True)
    shared.BUILD=BUILD
    src=read(prior.PLAN)
    inputs=[HERE/n for n in ("haul_form.py","haul_export.py","fleet_geometry.py","kit_cloth.py","march_geometry.py",
                                "march_export.py","export_kit.py")]+[prior.PLAN]
    result={k:[] for k in KINDS.values()}
    for i,record in enumerate(src["models"]["Park"]):
        file=prior.BUILD/record["fbx"]
        if digest(file)!=src["files"][str(file)]:raise ValueError("Changed cab")
        inputs.append(file)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=str(file))
        cab,=bpy.context.scene.objects
        co=np.array([tuple(cab.matrix_world@v.co) for v in cab.data.vertices])[:,[1,2,0]]
        tri=np.array([f.vertices[:] for f in cab.data.polygons])
        roof=tri[co[tri,1].min(axis=1)>2.16]
        if len(tri)!=record["triangles"] or len(roof)<20:raise ValueError("Check roof")
        for key,rows in result.items():
            m=build(key,i)
            count,lost=shared.connected(m,co,roof)
            print("Load",key,i,len(m.faces),count,lost,flush=True)
            if lost:continue
            if "--check" in sys.argv:continue
            entry=shared.export("Haul",key,m,local,co,roof)
            rows.append(dict(entry,parts=count))
            inputs.append(BUILD/entry["fbx"])
    if "--check" in sys.argv:return
    for rows in result.values():
        if len(rows)!=3:raise ValueError("Unattached parts")
        for row in rows:shared.readback(row)
    PLAN.write_text(json.dumps(dict(models=result,files={str(p):digest(p) for p in inputs}),indent=1))
    print("PASS nine modules",flush=True)


main()
