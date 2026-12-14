"""Bake the sculpt, then replace only the vertices selected by the old rolling mask."""
import json,sys
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rim_project import SOURCE,BUILD,read,digest,independent
from fleet_cab import data
from nose_export import load,smoothing
from rim_form import Wheel,AXLES,ROLL
import rim_bake


def rolling(lod):
    points,faces,tex=[],[],[]
    start=0
    for x in AXLES:
        for side in (-1,1):
            q,f,t=Wheel(lod,x,side).build().arrays()
            points.extend(q)
            faces.extend(f+start)
            tex.append(t)
            start+=len(q)
    q=np.asarray(points)
    f=np.asarray(faces)
    normal,_=smoothing(q,f)
    return q,f,np.concatenate(tex,axis=1),np.ones((3*len(f),4)),normal.reshape(-1,3)


def cab(lod,source):
    ob,mesh=load(source)
    xyz,fa,tex=data(mesh)
    keep=tex[2,::3,0]<=.01
    mask=np.repeat(keep,3)
    assert np.array_equal(mask,tex[2,:,0]<=.01)
    assert np.sum(~keep)==[24824,9160,1200][lod]
    q,f,uv,col,normals=rolling(lod)
    np.testing.assert_allclose(np.unique(uv[1],axis=0),np.unique(tex[1,~mask],axis=0),atol=1.e-6)
    used,index=np.unique(fa[keep],return_inverse=True)
    points=np.vstack((xyz[used],q))
    faces=np.vstack((index.reshape(-1,3),f+len(used)))
    slots=np.array([p.material_index for p in mesh.polygons])
    paint=mesh.color_attributes["Color"]
    old=np.array([v.color[:] for v in paint.data])
    if paint.domain=="POINT":old=old[fa.ravel()]
    vertices=np.vstack((old[mask],col))
    previous=np.array([v.vector[:] for v in mesh.corner_normals])
    shading=np.vstack((previous[mask],normals))
    charts=np.concatenate((tex[:,mask],uv),axis=1)
    name="Roll"+str(lod)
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
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/"WheelCab.blend"),compress=True,copy=True)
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
    after=read_uv[2,:,0]>.01
    assert sum(after)==3*len(f)
    np.testing.assert_allclose(read_uv[2,after,0],ROLL*.001,atol=1.e-6)
    np.testing.assert_allclose(read_uv[:,~after],tex[:,mask],atol=.00001)
    np.testing.assert_allclose(p[t.ravel()[~after]],xyz[fa.ravel()[mask]],atol=.00001)
    return dict(fbx=out.name,original=len(fa),triangles=len(t),oldWheels=int(sum(~keep)),
                wheels=len(f),radius=ROLL*.001)


def main():
    independent(BUILD,BUILD.parent).mkdir(exist_ok=True,parents=True)
    rim_bake.bake(BUILD)
    files=[HERE/n for n in ("rim_export.py","rim_form.py","rim_bake.py","fleet_cab.py","nose_export.py")]
    files.extend(BUILD/n for n in ("Sculpt.blend","T_Rim_Normal.tga","T_Rim_Finish.tga","WheelCab.blend"))
    plan=SOURCE/"trim.json"
    files.append(plan)
    inp=read(plan)
    rows=[]
    for i,entry in enumerate(inp["models"]):
        source=SOURCE/entry["fbx"]
        if digest(source)!=inp["files"][str(source)]:raise ValueError(source)
        row=cab(i,source)
        rows.append(row)
        files.extend([source,BUILD/row["fbx"]])
        print(row,flush=True)
    for file,n in (("Sculpt.blend",2048*511),("WheelCab.blend",rows[0]["triangles"])):
        bpy.ops.wm.open_mainfile(filepath=str(BUILD/file),load_ui=False,use_scripts=False)
        ob,=bpy.context.scene.objects
        if len(ob.data.polygons)!=n:raise ValueError(file)
    (BUILD/"wheels.json").write_text(json.dumps(dict(models=rows,files={str(p):digest(p) for p in files}),indent=1))


if __name__=="__main__":main()
