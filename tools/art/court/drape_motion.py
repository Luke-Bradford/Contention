"""Check the original and folded pockets against the moving character in spine space."""
from pathlib import Path
from types import SimpleNamespace
import sys,json
import bpy,numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from drape_project import TEAMS,UNIFORMS,BUILD,PREVIOUS,read,digest
from march_export import character,check_clips
from drape_cloth import CUT,TAGS
from mathutils.bvhtree import BVHTree
from kit_readback import read as fbx
from export_kit import union_groups


def exported(path,team,lod):
    """Extract the outer pockets from the reopened FBX. Exclude the backing."""
    ob=fbx(path)[2]
    m=ob.data
    points=np.array([(ob.matrix_world@v.co)[:] for v in m.vertices])*1000.
    roots=union_groups(m)
    tags=m.uv_layers[1].data
    by_piece={}
    for p in m.polygons:
        tag=tags[p.loop_start].uv.y
        if .538<tag<.592:
            kind,=[k for k,v in TAGS.items() if abs(v-tag)<.003]
            tri=tuple(p.vertices)
            key=roots[tri[0]]
            by_piece.setdefault((key,kind),[]).append(tri)
    groups={}
    for (_,kind),faces in by_piece.items():
        center=points[np.unique(faces),0].mean()
        part=3 if kind in ("fold","purse","edge") else round(center/(96 if team=="edp" else 83))
        groups.setdefault(part,[]).extend(faces)
    if sorted(groups)!=[-1,0,1,3] or len(by_piece)!=(8 if lod else 14+(team=="edp")):
        raise ValueError("Check panels")
    trees={}
    for k,faces in groups.items():
        ids,tris=np.unique(faces,return_inverse=True)
        trees[k]=BVHTree.FromPolygons(points[ids].tolist(),tris.reshape(-1,3).tolist(),all_triangles=True)
        for j,t in trees.items():
            if k!=j and trees[k].overlap(t):
                raise ValueError(("Pockets cross",team,lod,k,j))
    ids,idx=np.unique([tri for faces in groups.values() for tri in faces],return_inverse=True)
    return SimpleNamespace(points=points[ids],faces=[(f,None,None) for f in idx.reshape(-1,3)])


def parts(team,lod,current):
    mesh=bpy.data.objects[f"soldier_{team}_0_lod{lod}"].data
    lo,hi=CUT[team][lod]
    original=SimpleNamespace(points=np.array([v.co[:] for v in mesh.vertices[lo:hi]])*1000.,
               faces=[(tuple(i-lo for i in f.vertices),None,None) for f in mesh.polygons if lo<=f.vertices[0]<hi])
    return dict(original=original,folded=current)


def run():
    rows={}
    manifest=[Path(__file__),BUILD/"report.json",HERE/"drape_cloth.py",HERE/"march_export.py",HERE/"fabric_skin.py"]
    for team in TEAMS:
        src=PREVIOUS/(team+".blend")
        path=UNIFORMS/(team+"_poses.json")
        revised=BUILD/(team+".blend")
        manifest.extend([src,revised,path])
        files=[BUILD/f"soldier_{team}_0_lod{lod}.fbx" for lod in (0,1)]
        manifest.extend(files)
        current=[exported(path,team,i) for i,path in enumerate(files)]
        bpy.ops.wm.open_mainfile(filepath=str(src))
        outfits=[parts(team,lod,current[lod]) for lod in (0,1)]
        sample=read(path)
        rows[team]=[check_clips(character(team,lod,sample),{"original":outfits[lod]["original"]}) for lod in (0,1)]
        bpy.ops.wm.open_mainfile(filepath=str(revised))
        for lod in (0,1):
            data=character(team,lod,sample)
            check=rows[team][lod]
            check.update(check_clips(data,{"folded":outfits[lod]["folded"]}))
            for key,clips in check.items():
                if sum(r["frames"] for r in clips.values())!=855:
                    raise ValueError(key)
                print(team,lod,key,sum(v["contact"] for v in clips.values()),flush=True)
            if any(r["contact"] for r in check["folded"].values()):
                raise ValueError("Pocket contact")
    rows["inputs"]={str(p):digest(p) for p in manifest}
    (BUILD/"contact.json").write_text(json.dumps(rows,indent=1))


if __name__=="__main__":
    run()
