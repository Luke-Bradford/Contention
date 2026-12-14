"""Fit static travel kit to each UE spine frame. Validate attachment and motion with the existing clips."""
import json,sys
from pathlib import Path
from collections import defaultdict
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from march_cast import cast,KITS,JOINT
from march_project import SOURCE,BUILD,TEAMS,read,digest
from march_geometry import build,SWATCH
from sleeve_export import motion,influences
from export_kit import union_groups,occlusion
from fabric_skin import pose


def tree(points,tri):
    return BVHTree.FromPolygons(points.tolist(),tri.tolist(),all_triangles=True,epsilon=.00002)


def connected(m,base,tri):
    groups=defaultdict(list)
    adjacent=defaultdict(set)
    for face,_,_ in m.faces:
        for j in face:
            adjacent[j].update(face)
    roots={}
    for j in range(len(m.points)):
        if j not in adjacent:
            continue
        pending=[j]
        while pending:
            p=pending.pop()
            if p in adjacent:
                roots[p]=j
                pending.extend(adjacent.pop(p))
    for face,_,_ in m.faces:
        groups[roots[face[0]]].append(face)
    trees={-1:tree(base,tri)}
    xyz=np.array(m.points)*.001
    for k,f in groups.items():
        ids,faces=np.unique(np.asarray(f),return_inverse=True)
        trees[k]=tree(xyz[ids],faces.reshape(-1,3))
    reached={-1}
    while len(reached)<len(trees):
        hits={j for j in trees if j not in reached and any(trees[j].overlap(trees[k]) for k in reached)}
        if not hits:
            break
        reached.update(hits)
    lost=[(j,m.labels[j]) for j in trees if j not in reached]
    return len(trees)-1,lost


def character(team,lod,doc):
    man=bpy.data.objects[f"soldier_{team}_0_lod{lod}"]
    rig=man.find_armature()
    M=man.matrix_world.inverted()@rig.matrix_world
    heads={b.name:tuple(100*(M@b.head_local)) for b in rig.data.bones}
    names,rot,offset,residual,clips=motion(doc,heads)
    from fabric_skin import matrix
    ref=matrix(list(doc["skeleton"].values()))[names.index(JOINT)]
    def local(mm):
        return ((np.asarray(mm)*.1@rot+offset-ref[:3,3])@ref[:3,:3])*.01
    mesh=man.data
    points=np.array([tuple(v.co) for v in mesh.vertices])
    faces=np.array([tuple(f.vertices) for f in mesh.polygons])
    w=influences(man,list(range(len(points))),names)
    spine=w[:,names.index(JOINT)]>.999
    # Only an attachment to the pack and straps counts. Do not use the
    # helmet, hands, or sleeves as possible anchors.
    back=spine&(points[:,1]>.105)&(points[:,2]>.935)&(points[:,2]<1.51)
    support=faces[back[faces].all(axis=1)]
    moving=faces[~spine[faces].all(axis=1)]
    use,idx=np.unique(moving,return_inverse=True)
    ids=np.argsort(-w[use],axis=1)[:,:4]
    weights=np.take_along_axis(w[use],ids,axis=1)
    rest=points[use]*100@rot+offset
    return local,points,support,rest,ids,weights,idx.reshape(-1,3),clips,names,ref


def check_clips(data,products):
    local,points,support,rest,ids,weights,tri,clips,names,ref=data
    groups={}
    results={}
    for k,m in products.items():
        xyz=local(m.points)
        t=tree(xyz,np.array([face for face,_,_ in m.faces]))
        groups[k]=t,xyz.min(0)-.005,xyz.max(0)+.005
        results[k]={}
    for clip,frames in clips.items():
        count=defaultdict(int)
        joints=defaultdict(set)
        for frame in frames:
            # Convert into moving spine space. Body triangles all of whose
            # corners are on this bone were checked once in the bind pose.
            basis=frame[names.index(JOINT)]@ref
            result=pose(rest,ids,weights,np.linalg.inv(basis)@frame)*.01
            for k,(t,lo,hi) in groups.items():
                # Bit masks for the six outside half-spaces. Cull only
                # when all three corners fall outside the same plane.
                side=(result[:,0]<lo[0]).astype(np.uint8)
                for axis,test in ((0,True),(1,False),(1,True),(2,False),(2,True)):
                    side=(side<<1)|(result[:,axis]>hi[axis] if test else result[:,axis]<lo[axis])
                a,b,c=tri.T
                cand=tri[(side[a]&side[b]&side[c])==0]
                if not len(cand):
                    continue
                used,faces=np.unique(cand,return_inverse=True)
                hits=t.overlap(tree(result[used],faces.reshape(-1,3)))
                if hits:
                    count[k]+=1
                    joints[k].update(names[ids[i,0]] for _,j in hits for i in cand[j])
        for k in products:
            results[k][clip]=dict(frames=len(frames),contact=count[k],joints=sorted(joints[k]))
    return results


def export(team,key,m,local,points,support):
    lod=m.level
    name=f"SM_{team}_{key}"
    label=name+(f"_lod{lod}" if lod else "")
    file=BUILD/(label+".fbx")
    coords=local(m.points)
    # Static FBX follows the Unreal importer convention (Y changes sign).
    # Convert once here. The component then attaches to spine_03 at identity.
    verts=coords*np.asarray([1,-1,1])
    model=bpy.data.meshes.new(label)
    tris=[v for v,uv,s in m.faces]
    model.from_pydata(verts.tolist(),[],tris)
    assert not model.validate()
    model.materials.append(bpy.data.materials.get("Travel") or bpy.data.materials.new("Travel"))
    model.polygons.foreach_set("use_smooth",[s for v,uv,s in m.faces])
    model.update()
    if min(f.area for f in model.polygons)<1e-11:
        raise ValueError("Thin triangle "+key)
    uv0=np.array([uv for tri,uv,s in m.faces],np.float32)
    half=uv0.astype(np.float16).astype(np.float32)
    if np.min(np.abs(np.linalg.det(half[:,1:]-half[:,0:1])))<1.e-9:
        raise ValueError("Pinched UV")
    under=local(points*1000.)*np.array([1,-1,1])
    bvh=tree(np.concatenate((verts,under)),np.vstack((tris,support+len(verts))))
    baked=np.array([min(1.,max(.14,1.-1.24*occlusion(bvh,v.co,v.normal))) for v in model.vertices])
    uv1=np.zeros_like(uv0)
    uv1[:,:,0]=np.array([list(SWATCH).index(k)+.5 for k in m.swatches])[:,None]/16.
    uv1[:,:,1]=baked[np.array(tris)]
    model.uv_layers.new(name="Pattern",do_init=False).data.foreach_set("uv",uv0.ravel())
    model.uv_layers.new(name="Finish",do_init=False).data.foreach_set("uv",uv1.ravel())
    model.uv_layers.active_index=0
    model.uv_layers[0].active_render=True
    item=bpy.data.objects.new(label,model)
    bpy.context.collection.objects.link(item)
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    bpy.context.view_layer.objects.active=item
    item.select_set(True)
    bpy.context.scene.unit_settings.scale_length=1.
    bpy.ops.export_scene.fbx(filepath=str(file),use_selection=True,mesh_smooth_type="FACE",
        axis_forward="-Y",axis_up="Z",apply_scale_options="FBX_SCALE_NONE",bake_anim=False,
        embed_textures=False,path_mode="STRIP",colors_type="LINEAR")
    bpy.data.objects.remove(item,do_unlink=True)
    return dict(name=name,fbx=file.name,triangles=len(tris),vertices=len(verts),
                low=(coords.min(0)*100).tolist(),high=(coords.max(0)*100).tolist(),
                shade=np.percentile(baked,[5,50,95]).tolist())


def self_test(body):
    # Use an intentional control in the moving neck. Translating the whole
    # bag here must break both the fixed support and moving clearance.
    from march_geometry import Bundle
    bad=Bundle(2)
    bad.pillow("test",[(z,0,-45,92,130) for z in (1552,1700)],"liner",12)
    _,lost=connected(bad,body[1],body[2])
    if not lost:
        raise ValueError("Disconnected example passed")
    subset=list(body)
    subset[-3]={k:r[:2] for k,r in body[-3].items()}
    hits=check_clips(subset,{"sample":bad})["sample"]
    if sum(v["contact"] for v in hits.values())<2:
        raise ValueError("Missed intentional head interference")
    return sum(v["contact"] for v in hits.values())


def readback(entry):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(BUILD/entry["fbx"]),use_image_search=False)
    item,=bpy.context.scene.objects
    mesh=item.data
    assert len(mesh.polygons)==entry["triangles"] and len(mesh.vertices)==entry["vertices"]
    assert len(mesh.uv_layers)==2 and [m.name for m in mesh.materials]==["Travel"]
    pts=np.array([tuple(item.matrix_world@v.co) for v in mesh.vertices])*[100,-100,100]
    np.testing.assert_allclose(pts.min(0),entry["low"],atol=.0001)
    np.testing.assert_allclose(pts.max(0),entry["high"],atol=.0001)
    values=np.empty((len(mesh.loops),2),np.float32)
    mesh.uv_layers[1].data.foreach_get("uv",values.ravel())
    assert np.isfinite(values).all() and (values>=0).all() and (values<=1).all()
    assert len(np.unique(values[:,0]))>=2
    assert np.ptp(values[:,1])>.18


def run():
    BUILD.mkdir(exist_ok=True,parents=True)
    data={}
    inputs=[HERE/p for p in ("march_export.py","march_geometry.py","march_project.py","march_cast.py",
                            "sleeve_roles.json","sleeve_export.py","fabric_skin.py","fabric_cut.py","variation.py",
                            "export_kit.py","kit_cloth.py")]
    for team in TEAMS:
        source=SOURCE/"Build"/(team+".blend")
        samples=SOURCE/(team+"_poses.json")
        previous=read(SOURCE/"Build"/"report.json")
        for p in (source,samples):
            if digest(p)!=previous["inputs"][str(p)]:
                raise ValueError("Check original "+str(p))
            inputs.append(p)
        doc=read(samples)
        bpy.ops.wm.open_mainfile(filepath=str(source))
        for lod in range(3):
            body=character(team,lod,doc)
            local,points,support=body[:3]
            if not lod:
                print(team,"deliberate intersections",self_test(body),flush=True)
            products={key:build(key,lod) for key in KITS[team] if key!="plain"}
            contacts={} if "--quick" in sys.argv else check_clips(body,products)
            for key,m in products.items():
                parts,lost=connected(m,points,support)
                result=contacts.get(key,{})
                print(key,lod,len(m.faces),parts,"loose",lost,"contact",
                      [(k,r["contact"],r["joints"]) for k,r in result.items() if r["contact"]],flush=True)
                if "--quick" not in sys.argv and "--audit" not in sys.argv:
                    if lost or any(r["contact"] for r in result.values()):
                        raise ValueError("Refit "+key)
                    entry=export(team,key,m,local,points,support)
                    entry.update(parts=parts,contact=result)
                    inputs.append(BUILD/entry["fbx"])
                    data.setdefault(key,[]).append(entry)
    if data:
        for group in data.values():
            for entry in group:
                readback(entry)
        record=dict(files={str(p):digest(p) for p in inputs},roster=cast(),assets=data)
        (BUILD/"outfits.json").write_text(json.dumps(record,indent=1))
        print("PASS",len(data),"accessories and two rigs")


if __name__=="__main__":
    run()
