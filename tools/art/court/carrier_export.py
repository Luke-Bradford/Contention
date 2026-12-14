"""Add body details in the existing paint section. Preserve all previous UVs including wheel masks."""
import bpy,sys,json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from carrier_form import assembly,RUBBER,FLAP,AMBER,RED,CLOTH
from carrier_project import base,PLAN,BUILD,read,digest,independent
from nose_export import load,smoothing
from fleet_cab import data
from march_export import connected,tree,occlusion


def cab(lod,source):
    ob,mesh=load(source)
    xyz,fa,tex=data(mesh)
    assert np.max(tex[4,:,0])<=18.1
    slots=np.array([p.material_index for p in mesh.polygons])
    pts,f,tags,pattern,ao=assembly(lod)
    q=pts*.001
    labels=np.full(len(q),-1)
    labels[f.ravel()]=np.repeat(tags,3)
    assert labels.min()>20
    parts=SimpleNamespace(points=pts,faces=[(tri,None,None) for tri in f],labels=labels)
    count,lost=connected(parts,xyz,fa[(slots==0)&(tex[2,::3,0]<.01)])
    wheel=tree(xyz,fa[tex[2,::3,0]>.01])
    rear=tree(q,f)
    overlap=rear.overlap(wheel)
    print("Rear",lod,len(f),count,"unattached",lost[:24],"wheel contact",len(overlap),flush=True)
    if lost or overlap or rear.overlap(tree(xyz,fa[slots==2])):raise ValueError("Check fittings")
    if "--check" in sys.argv:return
    normal,planes=smoothing(q,f)
    # Estimate contact darkening from both cab and fittings. The cloth uses a raised floor
    # on the term so the inset edge piping remains close in tone to the panels.
    combined=tree(np.vstack((xyz,q)),np.vstack((fa,f+len(xyz))))
    part=bpy.data.meshes.new("CarrierAO")
    part.from_pydata(q.tolist(),[],f.tolist())
    part.update()
    shadow=np.array([max(.32,1.-occlusion(combined,v.co,v.normal)) for v in part.vertices])
    ambient=np.maximum(.22,ao*(.16+.84*shadow[f]))
    ambient[tags>=CLOTH]=np.maximum(.51,ambient[tags>=CLOTH])
    charts=np.zeros((5,len(f),3,2))
    charts[0]=pattern
    charts[1,:,:,0]=np.select([tags==RUBBER,tags==FLAP,tags==RED,tags==AMBER,tags>=CLOTH],
                                  [.81,.8,.31,.36,.84],default=.58)[:,None]
    charts[1,:,:,1]=1.-np.where((tags==RUBBER)|(tags==FLAP)|(tags>=CLOTH),.01,.32)[:,None]
    charts[4,:,:,0]=tags[:,None]
    charts[4,:,:,1]=1.-ambient
    uv=charts.reshape(5,-1,2)
    col=np.ones((len(f)*3,4))
    normals=normal.reshape(-1,3)
    points=np.vstack((xyz,q))
    faces=np.vstack((fa,f+len(xyz)))
    paint=mesh.color_attributes["Color"]
    old=np.array([v.color[:] for v in paint.data])
    if paint.domain=="POINT":old=old[fa.ravel()]
    vertices=np.vstack((old,col))
    previous=np.array([v.vector[:] for v in mesh.corner_normals])
    shading=np.vstack((previous,normals))
    charts=np.concatenate((tex,uv),axis=1)
    name=f"Carrier_{lod}"
    model=bpy.data.meshes.new(name)
    model.from_pydata(points.tolist(),[],faces.tolist())
    assert not model.validate()
    for material in mesh.materials:model.materials.append(material)
    # The imported order must remain paint, cab, glazing on each LOD.
    idx=np.concatenate((slots,np.zeros(len(f)))).astype(np.int32)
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
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/f"Carrier.blend"),compress=True,copy=True)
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

    assert np.count_nonzero(read_uv[4,:,0]>20)==3*len(f)
    np.testing.assert_allclose(p[t[:len(fa)]],xyz[fa],atol=.00001)
    np.testing.assert_allclose(read_uv[:,:3*len(fa)],tex,atol=.00001)
    assert np.all(read_uv[2,3*len(fa):,0]==0)
    return dict(fbx=out.name,original=len(fa),triangles=len(t),added=len(f),pieces=count)


def main():
    independent(BUILD,BUILD.parent).mkdir(exist_ok=True,parents=True)
    donor=read(base.PLAN)
    inputs=[base.PLAN]+[HERE/n for n in ("carrier_form.py","carrier_export.py","fleet_cab.py","nose_form.py",
        "nose_export.py","rim_form.py","march_export.py","haul_form.py","haul_bind.py","kit_cloth.py","march_geometry.py")]
    rows=[]
    for i,row in enumerate(donor["models"]["11"]):
        path=base.BUILD/row["fbx"]
        if digest(path)!=donor["files"][str(path)]:raise ValueError("Check cab")
        result=cab(i,path)
        if result:
            rows.append(result)
            inputs.extend([path,BUILD/result["fbx"]])
    if not rows:return
    inputs.append(BUILD/"Carrier.blend")
    PLAN.write_text(json.dumps(dict(levels=rows,files={str(p):digest(p) for p in inputs}),indent=1))
    print("Checked carrier",rows,flush=True)


main()
