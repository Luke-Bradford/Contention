"""Read vertices of the existing and separately fitted boots at three detail levels."""
from pathlib import Path
import sys,json
import bpy

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bend_project as bend
import export_kit as kit
from cuff_project import BUILD,UNIFORMS,read,digest,TEAMS
from sleeve_export import motion,influences
from field_snapshot import FIELD,independent

ROOT=FIELD/"Bracken"/"Steps"


def identify(team,source):
    doc=read(UNIFORMS/(team+"_poses.json"))
    names=list(doc["skeleton"])
    fitted=source==bend.BUILD
    rows=read(source/"report.json")[team]["lods"]
    bpy.ops.wm.open_mainfile(filepath=str(source/(team+".blend")))
    data={}
    for level,row in enumerate(rows):
        man=bpy.data.objects[f"soldier_{team}_0_lod{level}"]
        rig=man.find_armature()
        mat=man.matrix_world.inverted()@rig.matrix_world
        heads={b.name:tuple(100*(mat@b.head_local)) for b in rig.data.bones}
        order,rot,offset,_,_=motion(doc,heads)
        if order!=names:raise ValueError("Bone order")
        if fitted:
            boots=row["boots"]
        else:
            # The original shoes are multiple disconnected pieces. Use the same
            # component rule as stride_export.fit when it removes the original shoe.
            xyz=np.array([v.co[:] for v in man.data.vertices])*1000.
            groups=kit.union_groups(man.data)
            label=np.array([groups.get(i,-1) for i in range(len(xyz))])
            parts=[i for i in set(groups.values()) if xyz[label==i,2].max()<240.]
            if len(parts)!=(82,14,7 if team=="adc" else 14)[level]:
                raise ValueError(("Lower parts",team,level,len(parts)))
            active=np.isin(label,parts)
            boots={side:np.flatnonzero(active&(sign*xyz[:,0]>0)).tolist() for side,sign in (("l",1),("r",-1))}
        for side,ids in boots.items():
            w=influences(man,ids,names)
            if len(ids)<28:raise ValueError("Empty boot")
            joints=[names[i] for i in np.flatnonzero(w.max(axis=0)>.01)]
            if "foot_"+side not in joints:raise ValueError((side,joints))
            coords=np.array([tuple(man.data.vertices[k].co) for k in ids])*100
            idx=np.argsort(-w,axis=1)[:,:4]
            key=f"{level}_{side}_"
            data[key+"rest"]=coords@rot+offset
            data[key+"bones"]=idx
            data[key+"weights"]=np.take_along_axis(w,idx,axis=1)
            print(source.parent.name,team,level,side,len(ids),joints,round(float(data[key+"rest"][:,2].min()),3),flush=True)
    data["names"]=np.asarray(names)
    return data


def export():
    files=[HERE/n for n in ("step_soles.py","sleeve_export.py","bend_boot.py","stride_boot.py")]
    files.append(bend.BUILD/"report.json")
    for team in TEAMS:
        for label,source in (("Moving",BUILD),("Fitted",bend.BUILD)):
            arrays=identify(team,source)
            path=independent(ROOT/(team+"_"+label+".npz"),ROOT)
            np.savez_compressed(path,**arrays)
            files.extend([path,source/(team+".blend"),source/"report.json",UNIFORMS/(team+"_poses.json")])
    independent(ROOT/"soles.json",ROOT).write_text(json.dumps({str(p):digest(p) for p in files},indent=1))


if __name__=="__main__":export()
