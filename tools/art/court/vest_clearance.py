"""Check the lower vest against the inner strap. Only the two layers on the same bone."""
from pathlib import Path
import sys,json
import bpy,numpy as np
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from drape_project import BUILD,TEAMS,digest,read
from drape_cloth import ANCHOR
from export_kit import union_groups


def measure(body,team,lod,apply=False):
    mesh=body.data
    roots=union_groups(mesh)
    g=ANCHOR[team][lod]
    channel=mesh.uv_layers[1].data
    panel,={roots[f.vertices[0]] for f in mesh.polygons if .532<channel[f.loop_start].uv.y<.538}
    xyz=np.asarray([v.co[:] for v in mesh.vertices])*1000.
    def surface(k,pos):
        faces=[f.vertices[:] for f in mesh.polygons if roots[f.vertices[0]]==k]
        return BVHTree.FromPolygons(pos.tolist(),faces,all_triangles=True)
    vest=surface(panel,xyz)
    def depth(m,x,z):
        point=m.ray_cast((x,-360.,z),(0.,1.,0.))[0]
        return point.y if point is not None else 0.
    center=1109 if team=="adc" else 1054
    tests=[(x,z) for z in range(center-46,center+48,2) for x in range(-114,115,2)]
    original=surface(g,xyz)
    samples=[(x,z,depth(vest,x,z),depth(original,x,z)) for x,z in tests]
    common=[(x,z,outer,strap) for x,z,outer,strap in samples if outer<-100 and strap<-100]
    if len(common)<1000:
        raise ValueError("No matching bands")
    def report(gaps):
        return dict(points=len(gaps),visible=sum(d>.05 for d in gaps),worst_mm=max(gaps))
    before=report([outer-strap for x,z,outer,strap in common])
    test=xyz.copy()
    for i,k in roots.items():
        if k!=g:
            continue
        x,y,z=test[i]
        if y<-130.:
            test[i,1]+=(9. if not lod else 19.)*max(0.,min(1.,(169.-abs(x))/44.))
    after=surface(g,test)
    adjusted=[depth(after,x,z) for x,z,_,_ in common]
    if max(adjusted)>-100. or not after.overlap(vest):
        raise ValueError("Lost contact with vest")
    trial=report([row[2]-d for row,d in zip(common,adjusted)])
    if apply:
        for i,k in roots.items():
            if k==g:
                mesh.vertices[i].co=test[i]*.001
        mesh.update()
    return dict(original=before,tucked=trial)


def run():
    files=read(BUILD/"report.json")["inputs"]
    report={}
    for team in TEAMS:
        source=BUILD/(team+".blend")
        if files[str(source)]!=digest(source):
            raise ValueError("Check source")
        bpy.ops.wm.open_mainfile(filepath=str(source))
        # Report the saved fit. Do not push the strap through a second time.
        result=read(BUILD/"report.json")[team]["lods"][:2]
        result=[r["underlay"] for r in result]
        report[team]=dict(mesh=digest(source),levels=result)
        print(team,result)
    (BUILD/"underlay.json").write_text(json.dumps(report,indent=1))


if __name__=="__main__":
    run()
