"""Replay each reopened base load and both optional loads in upper spine space."""
import sys,json
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from carry_project import BUILD,TEAMS,UNIFORMS,digest,read
from carry_shapes import build
from kit_readback import read as fbx
from march_geometry import build as extra
from march_export import check_clips,character


def replay():
    files=[Path(__file__).resolve(),BUILD/"report.json",BUILD/"readback.json",HERE/"march_export.py",
           HERE/"march_geometry.py",HERE/"fabric_skin.py",HERE/"sleeve_export.py"]
    info=read(BUILD/"report.json")
    doc={}
    for team in TEAMS:
        source=BUILD/(team+".blend")
        poses=UNIFORMS/(team+"_poses.json")
        files.extend([source,poses])
        samples=read(poses)
        loads=[]
        for level,row in enumerate(info[team]["lods"]):
            path=BUILD/row["fbx"]
            files.append(path)
            body=fbx(path)[2]
            current=build(team,level)
            verts=body.data.vertices
            current.points=np.array([(body.matrix_world@verts[i].co)[:] for i in row["joined_indices"]])*1000.
            loads.append(current)
        bpy.ops.wm.open_mainfile(filepath=str(source))
        results=[]
        for level,model in enumerate(loads):
            option=("bedroll","drybag") if team=="adc" else ("wrap","pannier")
            models={k:extra(k,level) for k in option}
            result=check_clips(character(team,level,samples),dict(models,base=model))
            for key,clips in result.items():
                count=sum(c["frames"] for c in clips.values())
                hits=sum(c["contact"] for c in clips.values())
                print(team,level,key,count,hits,flush=True)
                if count!=855 or hits:raise ValueError(clips)
            results.append(result)
        doc[team]=results
    doc["inputs"]={str(p):digest(p) for p in files}
    (BUILD/"motion.json").write_text(json.dumps(doc,indent=1))


if __name__=="__main__":
    replay()
