"""Rebuild the cab on the project's three body meshes. Preserve the painted surface and rolling UVs."""
import sys,json
from pathlib import Path
import numpy as np
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import motor_form as form
from motor_project import HERE,FBX,BUILD,independent,digest

SLOTS=("ltv_vehicle","Interior","Glazing")


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(path))
    ob,=bpy.context.scene.objects
    return ob,ob.data


def values(me):
    co=np.empty((len(me.vertices),3),np.float32)
    me.vertices.foreach_get("co",co.ravel())
    indices=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get("vertex_index",indices)
    assert len(indices)==3*len(me.polygons)
    return co,indices.reshape(-1,3)


def capture(me):
    n=len(me.loops)
    uv=np.zeros((n,len(me.uv_layers),2),np.float32)
    for i,layer in enumerate(me.uv_layers):
        buf=np.empty((n,2),np.float32)
        layer.data.foreach_get("uv",buf.ravel())
        uv[:,i,:]=buf
    layer=me.color_attributes["Color"]
    count=len(me.vertices) if layer.domain=="POINT" else n
    col=np.empty((count,4),np.float32)
    layer.data.foreach_get("color",col.ravel())
    if count!=n:
        col=col[values(me)[1].ravel()]
    normals=np.array([v.vector[:] for v in me.corner_normals],dtype=np.float32)
    return uv,col,normals


def wheel_points(co,indices,uv):
    moving=uv[:,2,0]>.01
    a=np.column_stack([co[indices.ravel()[moving]],uv[moving,1:3,:].reshape(-1,4)])
    return a[np.lexsort(np.round(a,4).T)]


def body(lod,source,out):
    ob,me=load(source)
    assert len(me.polygons)==(37404,16428,3980)[lod]
    assert np.allclose(np.array(ob.matrix_world),np.eye(4),atol=1e-5)
    slots=[m.name for m in me.materials]
    assert slots==[SLOTS[0]]
    co,indices=values(me)
    uv,col,normal=capture(me)
    wheel=wheel_points(co,indices,uv)
    keep=np.ones(len(indices),dtype=bool)
    panes={}
    tri=co[indices]
    for i in np.where((tri[:,:,2].min(axis=1)>1.7)&(tri[:,:,2].max(axis=1)<2.14))[0]:
        mark=form.aperture(tri[i])
        if mark:
            name,is_glass=mark
            keep[i]=False
            if is_glass:
                panes.setdefault(name,set()).update(map(tuple,tri[i]))
    print("lod",lod,"glazing",[(k,len(v)) for k,v in panes.items()],int(sum(~keep)))
    assert len(panes)==8 and sum(~keep)==(32,16,16)[lod]
    faces=form.build(panes,lod)
    saved=np.repeat(keep,3)
    old=indices[keep]
    # Remap only the vertices referenced by the retained triangles.
    used,mapped=np.unique(old.ravel(),return_inverse=True)
    points=co[used].tolist()
    polys=mapped.reshape(-1,3).tolist()
    more_uv,more_col,more_norm,slots=[],[],[],[0]*len(polys)
    for mat,q in faces:
        count=len(q)
        n=form.unit(np.cross(q[1]-q[0],q[2]-q[0]))
        c=form.PAINT[mat]
        coords=np.delete(q,np.argmax(abs(n)),axis=1)
        more_uv.extend([[p,(c[3],0),(0,0)] for p in coords])
        more_col.extend([(*c[:3],1)]*count)
        more_norm.extend([n]*count)
        polys.append(list(range(len(points),len(points)+count)))
        points.extend(q.tolist())
        slots.append(2 if mat=="glass" else 1)
    new=bpy.data.meshes.new("Transport")
    new.from_pydata(points,[],polys)
    assert not new.validate()
    new.materials.append(me.materials[0])
    for slot in SLOTS[1:]:
        new.materials.append(bpy.data.materials.new(slot))
    new.polygons.foreach_set("material_index",np.array(slots,np.int32))
    for i,label in enumerate(("UVMap","Pivot","Anim")):
        layer=new.uv_layers.new(name=label)
        layer.data.foreach_set("uv",np.concatenate((uv[saved,i,:],np.asarray(more_uv)[:,i,:])).astype(np.float32).ravel())
    # Surface coordinates in metres, locked to the mesh even as the wheels rotate.
    # World-space noise would slide on a moving vehicle.
    xyz=np.array(points)[np.concatenate([np.array(row) for row in polys])]
    axes=np.argmax(abs(np.array([v.normal[:] for v in new.polygons])),axis=1)
    axis=np.repeat(axes,[len(p) for p in polys])
    metric=np.column_stack([np.where(axis==0,xyz[:,1],xyz[:,0]),np.where(axis==2,xyz[:,1],xyz[:,2])])
    grime=np.clip((1.67-xyz[:,2])*.86,0,1)
    tyres=np.flatnonzero(uv[saved,2,0]>.01)
    grime[tyres]=.54
    masks=np.column_stack([grime,np.clip((xyz[:,2]-1.705)/.435,0,1)])
    for label,chart in (("Dust",metric),("Exposure",masks)):
        layer=new.uv_layers.new(name=label)
        layer.data.foreach_set("uv",chart.astype(np.float32).ravel())
    colors=new.color_attributes.new(name="Color",type="BYTE_COLOR",domain="CORNER")
    colors.data.foreach_set("color",np.concatenate((col[saved],more_col)).astype(np.float32).ravel())
    new.polygons.foreach_set("use_smooth",np.ones(len(polys),dtype=bool))
    new.normals_split_custom_set(np.concatenate((normal[saved],more_norm)).tolist())
    new.update()
    ob.data=new
    bpy.context.view_layer.update()
    tris=len(new.loop_triangles)
    print("Body",lod,tris,"wheels",len(wheel),"triangles")
    if lod==0:
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/"Transport.blend"),compress=True)
    bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,apply_scale_options="FBX_SCALE_UNITS",
                             colors_type="SRGB",mesh_smooth_type="FACE",bake_anim=False,use_triangles=True)
    ob,me=load(out)
    co2,ind2=values(me)
    uv2,col2,n2=capture(me)
    actual=wheel_points(co2,ind2,uv2)
    np.testing.assert_allclose(actual,wheel,rtol=0,atol=1e-5)
    assert [m.name for m in me.materials]==list(SLOTS)
    assert len(ind2)==tris
    assert list(me.uv_layers.keys())==["UVMap","Pivot","Anim","Dust","Exposure"]
    groups=np.array([p.material_index for p in me.polygons])
    assert sum(groups==0)==sum(keep) and sum(groups==2)==16
    assert np.ptp(col2[np.repeat(groups==1,3),0])>.34
    assert np.ptp(uv2[np.repeat(groups==1,3),1,0])>.56
    return dict(tris=tris,shell=int(sum(keep)),rolling=len(actual)//3,slots=list(SLOTS),
                panes={k:form.order(v).tolist() for k,v in sorted(panes.items())},
                bounds=[np.min(co2,axis=0).tolist(),np.max(co2,axis=0).tolist()])


def main():
    independent(BUILD,BUILD.parent).mkdir(parents=True,exist_ok=True)
    rows=[]
    files=[HERE/x for x in ("motor_form.py","motor_export.py")]+[BUILD/"Transport.blend"]
    for i in range(3):
        original=FBX/f"adc_ltv_intact_hull_lod{i}.fbx"
        dst=BUILD/f"body{i}.fbx"
        rows.append(body(i,original,dst))
        files.extend([original,dst])
    (BUILD/"body.json").write_text(json.dumps(dict(lods=rows,files={str(f):digest(f) for f in files}),indent=1))
    print("PASS all three transport meshes")


main()
