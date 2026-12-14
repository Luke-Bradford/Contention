"""Replace the old steering assembly and fit the driver in the original material section."""
import json,sys
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from driver_project import BODY,BUILD,PLAN,CREW,read,digest,independent
from fleet_cab import data
from nose_export import load,smoothing
from driver_form import build,LOOK

# Exact shell signatures from both source cabs, in mm. Reject changed inputs.
REMOVE={
    (0,36,(505,-555,1491),(765,-505,1709)),
    (0,176,(442,-689,1542),(603,-371,1829)),
    (1,12,(-324,-899,1680),(-192,-617,1716)),
    (1,20,(468,-676,1674),(537,-526,1709)),
    (1,20,(468,-534,1674),(537,-384,1709)),
    (1,28,(456,-583,1653),(524,-477,1727)),
}


def retained(xyz,faces,s,lod):
    keep=np.ones(len(faces),bool)
    found=set()
    seams={}
    _,index=np.unique(np.round(xyz,5),axis=0,return_inverse=True)
    vv=index.reshape(-1)[faces]
    for j,tri in enumerate(vv):
        for k in tri:seams.setdefault(k,[]).append(j)
    seen=set()
    for j in range(len(faces)):
        if j in seen:continue
        stack=[j]
        g=[]
        while stack:
            t=stack.pop()
            if t in seen:continue
            seen.add(t)
            g.append(t)
            for v in vv[t]:stack.extend(seams.pop(v,[]))
        p=xyz[faces[g]]
        low,high=p.min((0,1)),p.max((0,1))
        key=(s[j],len(g),tuple(np.rint(low*1000)),tuple(np.rint(high*1000)))
        if key in REMOVE:
            assert key not in found and (s[g]==s[j]).all()
            found.add(key)
            keep[g]=False
    assert found==(REMOVE if lod<2 else set())
    return keep


def driver(lod,key):
    m=build(lod,key)
    p,f=m.finish()
    q=.001*p
    normal,planes=smoothing(q,f)
    uv=np.zeros((5,len(f),3,2))
    colour=np.asarray(m.colours)
    assert colour.min()>=0 and colour.max()<=1
    # Five existing channels. Encode the tint separately from the FBX
    # colour attribute which the editor can replace on reimport.
    uv[3,:,:,0]=colour[:,:,0]
    uv[3,:,:,1]=1.-colour[:,:,1]
    uv[4,:,:,0]=8.+colour[:,:,2]
    uv[4,:,:,1]=1.
    for i,(tag,tri,plane) in enumerate(zip(m.tags,q[f],planes)):
        uv[0,i]=np.delete(tri,np.argmax(abs(plane)),axis=1)
        uv[1,i,:,0]=LOOK[tag][1]
    rgba=np.ones((len(f)*3,4))
    rgba[:,:3]=np.sqrt(colour.reshape(-1,3))
    return q,f,uv.reshape(5,-1,2),rgba,normal.reshape(-1,3)


def cab(lod,source,key):
    ob,mesh=load(source)
    xyz,fa,tex=data(mesh)
    slots=np.array([p.material_index for p in mesh.polygons])
    keep=retained(xyz,fa,slots,lod)
    mask=np.repeat(keep,3)
    assert not (tex[2,~mask,0]>.01).any() and tex[4,:,0].max()<7.
    q,f,uv,col,normals=driver(lod,key)
    used,index=np.unique(fa[keep],return_inverse=True)
    points=np.vstack((xyz[used],q))
    faces=np.vstack((index.reshape(-1,3),f+len(used)))
    paint=mesh.color_attributes["Color"]
    old=np.array([v.color[:] for v in paint.data])
    if paint.domain=="POINT":old=old[fa.ravel()]
    vertices=np.vstack((old[mask],col))
    previous=np.array([v.vector[:] for v in mesh.corner_normals])
    shading=np.vstack((previous[mask],normals))
    charts=np.concatenate((tex[:,mask],uv),axis=1)
    name=f"Driver_{key}_{lod}"
    model=bpy.data.meshes.new(name)
    model.from_pydata(points.tolist(),[],faces.tolist())
    assert not model.validate()
    for material in mesh.materials:model.materials.append(material)
    # The imported order must remain paint, cab, glazing on each LOD.
    idx=np.concatenate((slots[keep],np.ones(len(f)))).astype(np.int32)
    model.polygons.foreach_set("material_index",idx)
    for i,channel in enumerate(mesh.uv_layers):
        layer=model.uv_layers.new(name=channel.name)
        layer.data.foreach_set("uv",charts[i].astype(np.float32).ravel())
    color=model.color_attributes.new(name="Color",type="BYTE_COLOR",domain="CORNER")
    color.data.foreach_set("color",vertices.astype(np.float32).ravel())
    model.polygons.foreach_set("use_smooth",np.ones(len(faces),bool))
    model.normals_split_custom_set(shading.tolist())
    model.update()
    ob.data=model
    ob.name=name
    bpy.context.view_layer.update()
    if lod==0:
        bpy.context.preferences.filepaths.file_preview_type="NONE"
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/f"Driver_{key}.blend"),compress=True,copy=True)
    out=BUILD/(name+".fbx")
    bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,apply_scale_options="FBX_SCALE_UNITS",
                             colors_type="SRGB",mesh_smooth_type="FACE",bake_anim=False,use_triangles=True)
    check,new=load(out)
    p,t,read_uv=data(new)
    np.testing.assert_allclose(np.array(check.matrix_world),np.eye(4),atol=.00001)
    np.testing.assert_allclose(p[t],points[faces],atol=.00001)
    np.testing.assert_allclose(read_uv,charts,atol=.00001)
    assert [mat.name for mat in new.materials]==["ltv_vehicle","Interior","Glazing"]
    assert np.array_equal(np.array([p.material_index for p in new.polygons]),idx)
    new_seat=read_uv[4,:,0]>7.99
    assert sum(new_seat)==3*len(f)
    for original,exported in [(mask,~new_seat),(tex[2,:,0]>.01,read_uv[2,:,0]>.01)]:
        np.testing.assert_allclose(read_uv[:,exported],tex[:,original],atol=.00001)
        np.testing.assert_allclose(p[t.ravel()[exported]],xyz[fa.ravel()[original]],atol=.00001)
    return dict(fbx=out.name,original=len(fa),triangles=len(t),removed=int(sum(~keep)),added=len(f))


def main():
    independent(BUILD,BUILD.parent).mkdir(exist_ok=True,parents=True)
    plan=BODY/"wheels.json"
    files=[HERE/n for n in ("driver_export.py","driver_form.py","variation.py","fleet_cab.py","nose_export.py")]
    files.append(plan)
    inp=read(plan)
    models={}
    for key in CREW.values():
        files.append(BUILD/f"Driver_{key}.blend")
        rows=[]
        for i,entry in enumerate(inp["models"]):
            source=BODY/entry["fbx"]
            if digest(source)!=inp["files"][str(source)]:raise ValueError(source)
            row=cab(i,source,key)
            rows.append(row)
            files.extend([source,BUILD/row["fbx"]])
            print(row,flush=True)
        bpy.ops.wm.open_mainfile(filepath=str(BUILD/f"Driver_{key}.blend"),load_ui=False,use_scripts=False)
        ob,=bpy.context.scene.objects
        if len(ob.data.polygons)!=rows[0]["triangles"]:raise ValueError("Driver")
        models[key]=rows
    PLAN.write_text(json.dumps(dict(models=models,files={str(p):digest(p) for p in files}),indent=1))


main()
