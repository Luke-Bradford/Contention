"""Read the supplied EDP body FBXs without exporting or changing geometry."""
import bpy,json,hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]/"Saved/Court/Field/Twill"
ART=Path("D:/Contention/work/assets-r15-soldiers-b")


def boxes(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False)
    groups=[]
    for ob in bpy.context.scene.objects:
        if ob.type!="MESH":continue
        m=ob.data
        cell=m.uv_layers.active.data
        charts={}
        mixed=0
        for face in m.polygons:
            if m.materials[face.material_index].name.split(".")[0]!="Kit":continue
            coords=[tuple(cell[k].uv) for k in face.loop_indices]
            matches=[.6875<u<.75 and .5<v<.75 for u,v in coords]
            if any(matches) and not all(matches):mixed+=1
            if all(matches):charts[face.index]=(set(face.vertices),coords)
        if mixed:raise ValueError(("Straddles the pack cell",mixed))
        while charts:
            i=next(iter(charts))
            points,uv=charts.pop(i)
            count=1
            while True:
                next_faces=[f for f,(p,_) in charts.items() if points & p]
                if not next_faces:break
                for f in next_faces:
                    p,coords=charts.pop(f)
                    points.update(p)
                    uv.extend(coords)
                    count+=1
            pos=[100*(ob.matrix_world@m.vertices[j].co) for j in points]
            def bounds(values):
                return [[round(f(items),6) for f in (min,max)] for items in zip(*values)]
            groups.append(dict(faces=count,vertices=len(pos),cm=bounds(pos),uv=bounds(uv)))
    if not groups:raise ValueError(path)
    print("PACK",path.name,groups,flush=True)
    return dict(file=str(path),digest=hashlib.sha256(path.read_bytes()).hexdigest(),groups=groups)


if __name__=="__main__":
    report=[boxes(ART/f"soldier_edp_1{suffix}.fbx") for suffix in ("","_lod1","_lod2")]
    (ROOT/"survey.json").write_text(json.dumps(report,indent=1))
