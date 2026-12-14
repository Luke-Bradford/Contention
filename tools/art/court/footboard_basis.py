"""Rebuild the occupied cab tangents, then inspect every rendered section before saving."""
from pathlib import Path
import json,sys,math
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from footboard_project import WORK,ASSET,read,digest,independent

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
MODE=TRIAL.parent.name
if MODE not in ("Current","Other") or TRIAL!=WORK/MODE/"Trial":raise ValueError("Check occupied project")
TOOLS=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
API=next(getattr(u,k) for k in ("ProceduralMeshLibrary","KismetProceduralMeshLibrary")
         if hasattr(u,k) and hasattr(getattr(u,k),"get_section_from_static_mesh"))


def buffers(mesh):
    levels=[]
    for i in range(3):
        parts=[]
        for j in range(3):
            v,f,n,uv,t=API.get_section_from_static_mesh(mesh,i,j)
            if not len(v)==len(n)==len(t) or not len(v):raise ValueError("Missing section")
            small=[]
            short=0
            high=0.
            for pos,a,b in zip(v,n,t):
                vec=b.get_editor_property("tangent_x")
                length=min(math.sqrt(p.x*p.x+p.y*p.y+p.z*p.z) for p in (a,vec))
                dot=abs(a.x*vec.x+a.y*vec.y+a.z*vec.z)
                high=max(high,dot)
                short+=int(not .8<length<1.2)
                if not .8<length<1.2 or not 0<=dot<.2:small.append([round(q,4) for q in (pos.x,pos.y,pos.z,length,dot)])
            parts.append(dict(tris=len(f)//3,vertices=len(v),count=len(small),short=short,worst=high,sample=small[:48]))
        levels.append(parts)
    return levels


def run():
    root=TRIAL.parent
    report=read(root/"model.json")
    if report["files"][ASSET]!=digest(TRIAL/ASSET) or "basis" in report:raise ValueError("Check source")
    mesh=u.load_asset("/Game/"+ASSET[8:-7])
    before=buffers(mesh)
    attempts=[]
    names=("use_mikk_t_space","recompute_tangents","recompute_normals","use_high_precision_tangent_basis")
    def values(i):
        obj=TOOLS.get_lod_build_settings(mesh,i)
        return {n:obj.get_editor_property(n) for n in names}
    settings=[values(i) for i in range(3)]
    u.log("Original settings "+str(settings))
    fresh=before
    for mikk,recalculate in ((True,False),(False,False),(False,True),(True,True)):
        for i,level in enumerate(fresh):
            if not any(p["count"] for p in level):continue
            opts=TOOLS.get_lod_build_settings(mesh,i)
            opts.set_editor_property("recompute_tangents",True)
            opts.set_editor_property("recompute_normals",recalculate)
            opts.set_editor_property("use_mikk_t_space",mikk)
            TOOLS.set_lod_build_settings(mesh,i,opts)
        fresh=buffers(mesh)
        for i,level in enumerate(fresh):
            if [p["tris"] for p in level]!=[p["tris"] for p in before[i]]:
                raise ValueError("Section changed")
        count=sum(p["count"] for level in fresh for p in level)
        attempts.append(dict(settings=[values(i) for i in range(3)],counts=count,detail=fresh))
        u.log("Rebuilt tangent exceptions "+str(count))
        if count==0:break
    proof=independent(root/"basis.json",root)
    proof.write_text(json.dumps(dict(before=before,prior=settings,trials=attempts,
                                      script=digest(Path(__file__))),indent=1))
    stock=read(WORK/"Plain/normals.json")["levels"]
    for level,original in zip(fresh,stock,strict=True):
        for part,base in zip(level,original,strict=True):
            if (part["short"] or part["count"]>base["bad"] or
                part["worst"]>max(.02,base["maxDot"])):
                raise ValueError("Review cab tangent groups")
    if not u.EditorAssetLibrary.save_loaded_asset(mesh,False):raise ValueError("Save failed")
    report["basis"]=digest(proof)
    report["prior"]=report["files"][ASSET]
    report["files"][ASSET]=digest(TRIAL/ASSET)
    independent(root/"model.json",root).write_text(json.dumps(report,indent=1))
    u.log("Verified rebuilt cab tangents")


run()
