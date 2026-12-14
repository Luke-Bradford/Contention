"""Replace only the obsolete boards and verify retained cab corners after export."""
import json,sys
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from driver_project import BODY,BUILD as CREW,PLAN as PEOPLE,read,digest,independent
from fleet_cab import data
from nose_export import load,smoothing
from footboard_form import Form,old_parts,BOLT,EDGE,AMBER,DARK

BUILD=CREW.parent.parent/"Footboard/Build"
PLAN=BUILD/"boards.json"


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
        if old_parts(s[j],len(g),low,high,lod):
            assert (s[g]==s[j]).all()
            keep[g]=False
            found.add(j)
    assert (len(found),int((~keep).sum()))==[(74,344),(10,216),(6,72)][lod],(len(found),int((~keep).sum()))
    return keep


def board(lod):
    q,f,tags=Form(lod).geometry()
    normal,planes=smoothing(q,f)
    uv=np.zeros((5,len(f),3,2))
    for i,(tag,tri,plane) in enumerate(zip(tags,q[f],planes)):
        axis=np.argmax(abs(plane))
        uv[0,i]=np.delete(tri,axis,axis=1)
        uv[0,i,:,0]*=np.sign(plane[axis])*(-1 if axis==1 else 1)
        uv[0,i]+=np.array([4*axis,4*np.sign(plane[axis])])
        uv[1,i,:,0]=.48 if tag in (BOLT,EDGE,AMBER) else .74
        uv[4,i,:,0]=tag
        uv[4,i,:,1]=.4 if tag==DARK else .85
    return q,f,uv.reshape(5,-1,2),np.ones((len(f)*3,4)),normal.reshape(-1,3)


def cab(lod,source,key):
    ob,mesh=load(source)
    xyz,fa,tex=data(mesh)
    slots=np.array([p.material_index for p in mesh.polygons])
    keep=retained(xyz,fa,slots,lod)
    mask=np.repeat(keep,3)
    assert not (tex[2,~mask,0]>.01).any() and tex[4,:,0].max()<10.
    q,f,uv,col,normals=board(lod)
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
    name=f"Board_{key}_{lod}"
    model=bpy.data.meshes.new(name)
    model.from_pydata(points.tolist(),[],faces.tolist())
    assert not model.validate()
    for material in mesh.materials:model.materials.append(material)
    # The imported order must remain paint, cab, glazing on each LOD.
    idx=np.concatenate((slots[keep],np.zeros(len(f)))).astype(np.int32)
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
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/f"Board_{key}.blend"),compress=True,copy=True)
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
    board_mask=read_uv[4,:,0]>10.
    assert sum(board_mask)==3*len(f)
    for original,exported in [(mask,~board_mask),(tex[2,:,0]>.01,read_uv[2,:,0]>.01)]:
        np.testing.assert_allclose(read_uv[:,exported],tex[:,original],atol=.00001)
        np.testing.assert_allclose(p[t.ravel()[exported]],xyz[fa.ravel()[original]],atol=.00001)
    return dict(fbx=out.name,original=len(fa),triangles=len(t),removed=int(sum(~keep)),added=len(f))



def main():
    independent(BUILD,BUILD.parent).mkdir(exist_ok=True,parents=True)
    wheels=BODY/"wheels.json"
    inputs=[HERE/s for s in ("footboard_form.py","footboard_export.py","fleet_cab.py","nose_export.py")]
    inputs.extend([wheels,PEOPLE])
    models={}
    for key in ("Park","11","75"):
        plan=read(wheels if key=="Park" else PEOPLE)
        records=plan["models"] if key=="Park" else plan["models"][key]
        rows=models[key]=[]
        for i,record in enumerate(records):
            source=(BODY if key=="Park" else CREW)/record["fbx"]
            if digest(source)!=plan["files"][str(source)]:raise ValueError(source)
            r=cab(i,source,key)
            print(r,flush=True)
            inputs.extend([source,BUILD/r["fbx"]])
            rows.append(r)
        src=BUILD/f"Board_{key}.blend"
        inputs.append(src)
        bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
        ob,=bpy.context.scene.objects
        if len(ob.data.polygons)!=rows[0]["triangles"]:raise ValueError("Cab")
    PLAN.write_text(json.dumps(dict(models=models,files={str(p):digest(p) for p in inputs}),indent=1))


main()
