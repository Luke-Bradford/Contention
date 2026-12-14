"""Swap only the broken sheet and one case. Preserve the rest of the saved mesh exactly."""
import json,sys
from pathlib import Path
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shop_glass import LIGHT,OPENING,additions,component,DISPLAY
from shop_plan import GRADE,local
from export_shop import BUILD,NAME,PIVOT,REPEAT,digest,export,check,weather_uv


def arrays(mesh):
    points=np.array([v.co[:] for v in mesh.vertices],np.float32)
    triangles=np.array([f.vertices[:] for f in mesh.polygons])
    slots=np.array([f.material_index for f in mesh.polygons])
    channels={}
    for name in ("Metres","Weather","Opening","Cavity","Finish"):
        color=name=="Finish"
        width=4 if color else 2
        a=np.empty((len(mesh.loops),width),np.float32)
        layer=(mesh.color_attributes if color else mesh.uv_layers)[name]
        layer.data.foreach_get("color" if color else "uv",a.ravel())
        channels[name]=a.reshape(-1,3,width)
    return points,triangles,slots,channels


def replace(mesh):
    origin=(*PIVOT,-GRADE)
    points,tri,slots,channels=arrays(mesh)
    group=np.array([component(p) for p in (points+origin)[tri]],object)
    keep=group==None
    removed={k:int(sum(group==k)) for k in ("pane","crate")}
    print("Cut",removed,flush=True)
    assert removed["pane"]==2 and removed["crate"]>150
    assert not np.intersect1d(tri[keep],tri[~keep]).size
    labels=[mat.name for mat in mesh.materials]
    assert {labels[i] for i in slots[group=="pane"]}=={"Glass"}
    assert {labels[i] for i in slots[group=="crate"]}<={"Wood","Paint"}
    assert (np.floor(channels["Opening"][group=="pane",:,0]*256)==OPENING).all()
    used,index=np.unique(tri[keep],return_inverse=True)
    m=additions()
    new=bpy.data.meshes.new(LIGHT)
    extra=[((ids[0],ids[j],ids[j+1]),labels.index(m.slots[slot]),tint,wall,code)
           for ids,slot,tint,wall,code in m.faces for j in range(1,len(ids)-1)]
    faces=np.asarray([ids for ids,*_ in extra])+len(used)
    new.from_pydata(np.vstack((points[used],np.array(m.points)-origin)).tolist(),[],
                    np.vstack((index.reshape(-1,3),faces)).tolist())
    assert not new.validate()
    for material in mesh.materials:
        new.materials.append(material)
    new.polygons.foreach_set("material_index",np.concatenate((slots[keep],
                         [r[1] for r in extra])).astype(np.int32))
    new.update()
    retained=int(keep.sum())
    data={name:[] for name in channels}
    for i,(ids,index,tint,wall,code) in enumerate(extra,retained):
        major=max(range(3),key=lambda k:abs(new.polygons[i].normal[k]))
        a,b=((1,2),(0,2),(0,1))[major]
        # Metric UVs use the same survey datum as the intact mesh. Including
        # the vertical placement shift loses half precision on thin slivers.
        pts=[np.subtract(m.points[j],(*PIVOT,0)) for j in ids]
        run=REPEAT[labels[index]]
        dx,dy=round(pts[0][a]/run),round(pts[0][b]/run)
        for j,p in zip(ids,pts):
            data["Metres"].append((p[a]/run-dx,p[b]/run-dy))
            u,v=weather_uv(m.points[j],wall)
            data["Weather"].append((u,1-v))
            data["Opening"].append(((code+.5)/256,1-(code*.4219%1)))
            data["Cavity"].append((0.,0.))
            data["Finish"].append((*tint,.21))
    for name,old in channels.items():
        color=name=="Finish"
        layer=(new.color_attributes.new(name=name,domain="CORNER",type="FLOAT_COLOR") if color else
               new.uv_layers.new(name=name,do_init=False))
        layer.data.foreach_set("color" if color else "uv",np.concatenate(
            (old[keep].ravel(),np.asarray(data[name],np.float32).ravel())))
    new.uv_layers.active_index=0
    new.uv_layers[0].active_render=True
    new.update()
    return new,dict(opening=OPENING,removed=removed,retained=retained,added=len(extra)),(
            points[tri[keep]],slots[keep],{name:a[keep] for name,a in channels.items()})


def verify_change(record,unchanged):
    assert check(LIGHT,record)==[{},{}]
    mesh=bpy.data.objects[LIGHT].data
    mesh.calc_tangents(uvmap="Metres")
    assert min(l.bitangent.length for l in mesh.loops)>.98
    vertices,tri,slots,channels=arrays(mesh)
    points,old,uv=unchanged
    n=len(old)
    np.testing.assert_array_equal(vertices[tri[:n]],points)
    np.testing.assert_array_equal(slots[:n],old)
    for name in uv:
        np.testing.assert_array_equal(channels[name][:n],uv[name])
    tree=BVHTree.FromPolygons(vertices.tolist(),tri.tolist(),all_triangles=True)
    for j in (-1,0,1):
        origin=local((-1.2,DISPLAY+j*4.6/3,1.64))
        _,_,f,d=tree.ray_cast(origin,(1,0,0),6)
        assert f is not None
        print("Display ray",j,record["slots"][slots[f]],d)
        if j:
            assert record["slots"][slots[f]]=="Glass" and f<n
        else:
            assert record["slots"][slots[f]]!="Glass" and d>1.7


def main():
    files=json.loads((BUILD/"shop.json").read_bytes())
    assert all(digest(BUILD/p)==sha for p,sha in files.items())
    source=json.loads((BUILD/(NAME+".json")).read_bytes())
    bpy.ops.wm.open_mainfile(filepath=str(BUILD/(NAME+".blend")))
    obj=bpy.data.objects[NAME]
    new,report,unchanged=replace(obj.data)
    obj.data=new
    bpy.context.view_layer.update()
    meta={k:source[k] for k in ("building_id","ground_m","centroid_map_m","polygon_map_m","openings","linen","plan")}
    record=export(obj,LIGHT,dict(meta,change=report))
    assert record["bounds"]==source["bounds"]
    verify_change(record,unchanged)
    paths=[LIGHT+ext for ext in (".blend",".fbx",".json")]+["shop.json"]
    (BUILD/"shop_glass.json").write_text(json.dumps({p:digest(BUILD/p) for p in paths},indent=1))
    print("PASS shop light state",report)


if __name__=="__main__":
    main()
