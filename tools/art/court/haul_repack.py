"""Fit and validate six new distance FBXs. Preserve the close meshes and the previous export."""
from pathlib import Path
import sys,json
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from haul_project import BUILD,WORK,PLAN,KINDS,prior,digest,read,independent,DEST
from haul_bind import build
from haul_fit import gaps
import march_export as shared


def local(mm):
    return np.asarray(mm)[:,[2,0,1]]*[.001,-.001,.001]


def ready():
    for mode in ("Packed","Mixed"):
        home=WORK/mode
        log=home/"Import.log"
        if (home/"model.json").exists() or (home/"Trial"/DEST).exists():
            raise ValueError("Keep imported roofs")
        if log.exists() and "LogPython:" in log.read_text(encoding="utf-8-sig"):
            raise ValueError("Editor has reached Python")


def main():
    ready()
    source=digest(PLAN)
    base=read(PLAN)
    if any(digest(Path(f))!=v for f,v in base["files"].items()):raise ValueError("Changed base")
    if any("/" in row["fbx"] for rows in base["models"].values() for row in rows):
        raise ValueError("Already refitted")
    dest=independent(BUILD/"Bound",BUILD)
    dest.mkdir(exist_ok=True)
    shared.BUILD=dest
    assets=read(prior.PLAN)
    update=dict(base["files"])
    for p in (HERE/"haul_bind.py",HERE/"haul_fit.py",HERE/"haul_repack.py"):update[str(p)]=digest(p)
    for lod in (1,2):
        cab=prior.BUILD/assets["models"]["Park"][lod]["fbx"]
        if digest(cab)!=assets["files"][str(cab)]:raise ValueError("Unexpected cab")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=str(cab))
        actor,=bpy.context.scene.objects
        points=np.array([tuple(actor.matrix_world@v.co) for v in actor.data.vertices])[:,[1,2,0]]
        faces=np.array([p.vertices[:] for p in actor.data.polygons])
        roof=faces[points[faces,1].min(axis=1)>2.16]
        for part in KINDS.values():
            sample=gaps(part,lod,build)
            if sample[:,:,0].max()>19 or sample[:,:,1].min()<4:raise ValueError("Inspect webbing")
            obj=build(part,lod)
            count,lost=shared.connected(obj,points,roof)
            print(part,lod,count,lost,flush=True)
            if lost:raise ValueError("Loose parts")
            signed=shared.export("Haul",part,obj,local,points,roof)
            shared.readback(signed)
            old=base["models"][part][lod]
            if any(signed[k]!=old[k] for k in ("name","triangles","vertices","fbx")):
                raise ValueError("Unexpected topology")
            f=dest/signed["fbx"]
            update[str(f)]=digest(f)
            signed.update(parts=count,fbx=f.relative_to(BUILD).as_posix())
            base["models"][part][lod]=signed
    base["files"]=update
    pending=dest/"bound.json"
    pending.write_text(json.dumps(base,indent=1))
    if "--publish" in sys.argv:
        ready()
        if digest(PLAN)!=source:raise ValueError("Newer export")
        if not (dest/"original.json").exists():(dest/"original.json").write_bytes(PLAN.read_bytes())
        pending.replace(PLAN)
    print("PASS six fitted levels",flush=True)


main()
