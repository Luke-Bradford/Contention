"""Replace complete exterior shells and preserve all original wheel corners and channels."""
import json,sys
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from nose_project import SOURCE,BUILD,read,digest,independent
from nose_form import FINISH,make
from fleet_cab import data
from march_export import connected


def retained(xyz,fa,tex):
    _,idx=np.unique(np.rint(xyz*100000),axis=0,return_inverse=True)
    merged=idx.reshape(-1)[fa]
    users={}
    for i,face in enumerate(merged):
        for v in face:
            users.setdefault(v,[]).append(i)
    keep=np.ones(len(fa),bool)
    seen=set()
    cuts={}
    for i in range(len(fa)):
        if i in seen:continue
        todo=[i]
        group=[]
        while todo:
            j=todo.pop()
            if j in seen:continue
            seen.add(j)
            group.append(j)
            for v in merged[j]:
                todo.extend(users.pop(v,()))
        p=xyz[fa[group]]
        lo,hi=p.min((0,1)),p.max((0,1))
        if (tex[2,np.array(group)*3,0]>.001).any():continue
        if lo[0]>2.50 and lo[2]>.866:
            key="grille" if abs(hi[1]+lo[1])<1.28 else "lamp"
        elif lo[0]>2.79 and hi[2]<.86 or lo[0]>2.65 and lo[2]>.655 and hi[2]<.87 and hi[1]-lo[1]>2.:
            key="bumper"
        elif lo[0]>.58 and hi[0]<.84 and lo[2]>1.71 and np.abs(p[:,:,1]).min()>.93:
            key="mirror"
        elif .69<np.abs(p[:,:,1]).min()<.75 and 1.21<np.abs(p[:,:,1]).max()<1.24 and .55<lo[2]<.6 and 1.22<hi[2]<1.24:
            key="arch"
        else:continue
        keep[group]=False
        cuts.setdefault(key,[]).append(len(group))
    if len(cuts["arch"])!=4 or len(cuts["mirror"])<4 or set(cuts)!={"arch","mirror","lamp","grille","bumper"}:
        raise ValueError(cuts)
    return keep,{k:sum(v) for k,v in cuts.items()}


def smoothing(q,faces):
    # Blend weighted corner normals along curves. Leave angled returns sharp.
    v=q[faces]
    raw=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    area=np.linalg.norm(raw,axis=1)
    if area.min()<.0000001:
        raise ValueError(("Sliver",v[area.argmin()]))
    normals=raw/area[:,None]
    adj=[[] for p in q]
    for i,tri in enumerate(faces):
        for j in tri:adj[j].append(i)
    # Angle weights prevent long, thin quads pulling the corners sideways.
    a=np.roll(v,1,axis=1)-v
    b=np.roll(v,2,axis=1)-v
    weights=np.arctan2(np.linalg.norm(np.cross(a,b),axis=2),(a*b).sum(2))
    result=np.zeros_like(v)
    for j,indices in enumerate(adj):
        block=normals[indices]
        row,col=np.where(faces[indices]==j)
        blended=((block@block.T)>.67)@(block*weights[np.asarray(indices),col,None])
        result[np.asarray(indices),col]=blended/np.linalg.norm(blended,axis=1)[:,None]
    return result,normals


def corners(m):
    xyz=np.asarray(m.points,dtype=float)*.001
    fa=np.asarray(m.tris)
    normals,planes=smoothing(xyz,fa)
    uv=np.zeros((5,len(fa),3,2))
    colours=np.zeros((len(fa),3,4))
    for j,(tag,p,n) in enumerate(zip(m.tags,xyz[fa],planes)):
        tone,rough,metal,kind=FINISH[tag]
        # Keep the trim in the same cab section. Codes start above all
        # existing exposure values. FBX reverses the second UV coordinate.
        colours[j,:,:3]=np.sqrt(tone)
        colours[j,:,3]=1.
        chart=np.delete(p,np.argmax(abs(n)),axis=1)
        uv[0,j]=chart
        uv[1,j]=[rough,0.]
        uv[3,j]=chart
        if kind==3:
            uv[3,j,:,0]=(abs(p[:,1])-.810)/.086
            uv[3,j,:,1]=1.-(p[:,2]-1.104)/.086
        elif kind==4:
            uv[3,j,:,0]=(abs(p[:,1])-.966)/.031
            uv[3,j,:,1]=1.-(p[:,2]-1.104)/.093
        code=kind+1+list(FINISH).index(tag)/32.
        uv[4,j]=[code,1.-metal]
    return xyz,fa,uv.reshape(5,-1,2),colours.reshape(-1,4),normals.reshape(-1,3)


class Parts:
    def __init__(self,m):
        self.points=m.points
        self.faces=[(t,None,True) for t in m.tris]
        self.labels=[""]*len(m.points)
        for t,name in zip(m.tris,m.tags):
            for j in t:self.labels[j]=name


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(path))
    ob,=bpy.context.scene.objects
    return ob,ob.data


def cab(lod,source):
    ob,mesh=load(source)
    xyz,fa,tex=data(mesh)
    keep,cuts=retained(xyz,fa,tex)
    mask=np.repeat(keep,3)
    print(lod,"removed",cuts,flush=True)
    assert not (tex[2,~mask,0]>.001).any()
    trim=make(lod)
    q,f,uv,col,normals=corners(trim)
    support=fa[keep&~(tex[2,::3,0]>.001)]
    groups,lost=connected(Parts(trim),xyz,support)
    print("Added",len(f),"components",groups,"lost",lost,flush=True)
    if lost:raise ValueError("Detached trim")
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
    name="CabFront"+str(lod)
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
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/"Front.blend"),compress=True,copy=True)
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
    wheels=tex[2,:,0]>.001
    after=read_uv[2,:,0]>.001
    np.testing.assert_allclose(p[t.ravel()[after]],xyz[fa.ravel()[wheels]],atol=.00001)
    np.testing.assert_allclose(read_uv[:,after],tex[:,wheels],atol=.00001)
    # The material resolves the lower five bits to a swatch. Verify every
    # corner separately so an import cannot blend paint across the rim.
    ids=read_uv[4,-len(f)*3:,0]
    keys=np.rint((ids-np.rint(ids))*32).astype(np.int32)
    assert np.array_equal(keys,np.repeat([list(FINISH).index(t) for t in trim.tags],3))
    return dict(fbx=out.name,original=len(fa),triangles=len(t),removed=cuts,added=dict(trim.parts),
                parts=groups,wheels=int(after.sum())//3)


def main():
    independent(BUILD,BUILD.parent).mkdir(exist_ok=True,parents=True)
    plan=SOURCE/"loads.json"
    inp=read(plan)
    paths=[plan,HERE/"nose_form.py",HERE/"nose_export.py",HERE/"fleet_cab.py",HERE/"march_export.py"]
    rows=[]
    for i,entry in enumerate(inp["cabs"]):
        source=SOURCE/entry["fbx"]
        if digest(source)!=inp["files"][str(source)]:
            raise ValueError(source)
        r=cab(i,source)
        rows.append(r)
        paths.extend([source,BUILD/r["fbx"]])
    scene=BUILD/"Front.blend"
    paths.append(scene)
    bpy.ops.wm.open_mainfile(filepath=str(scene),load_ui=False,use_scripts=False)
    close,=bpy.context.scene.objects
    assert len(close.data.polygons)==rows[0]["triangles"]
    (BUILD/"trim.json").write_text(json.dumps(dict(models=rows,palette=list(FINISH.values()),files={str(p):digest(p) for p in paths}),indent=1))
    print("Checked cab exports",[(r["triangles"],r["wheels"]) for r in rows])


if __name__=="__main__":main()
