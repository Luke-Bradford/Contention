"""Make the private pack and jacket variants on the original MPFB skeleton in Blender."""
from collections import defaultdict
from pathlib import Path
from math import cos,sin,exp,sqrt
import sys,json
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from kit_project import SOURCE,BUILD,NAME,digest
from kit_cloth import build,BASE,CUTS,SPINE

FILE=SOURCE/"work/adc_0.blend"
RIG="Rig_adc_0"
LOD=["soldier_adc_0_lod"+str(i) for i in range(3)]


def skeleton(rig):
    return {b.name:(b.parent.name if b.parent else "",*[list(r) for r in b.matrix_local])
            for b in rig.data.bones}


def union_groups(mesh):
    links=defaultdict(set)
    for e in mesh.edges:
        a,b=e.vertices
        links[a].add(b)
        links[b].add(a)
    parts={}
    for v in mesh.vertices:
        if v.index not in links:
            continue
        todo=[v.index]
        while todo:
            i=todo.pop()
            if i in links:
                parts[i]=v.index
                todo.extend(links.pop(i))
    return parts


def wrinkle(p,normal,jacket,trousers):
    # Soft rolls following a seam under compression, tapering away as the
    # sleeve straightens. Keep the shoulder and wrist edges of the suit.
    x,y,z=p
    a=abs(x)
    if jacket:
        t=(1.459-z)*.78+(a-.182)*.61
        fold=sin(t*111+12*y+2*sin(22*y+x*17))+.37*sin(t*167-y*28)
        strength=exp(-((a-.364)/.074)**2)+.65*exp(-((a-.485)/.032)**2)
        if a<.173:
            fold=sin(z*102+13*x+sin(x*29)*2+y*12)
            strength=exp(-((z-1.017)/.09)**2)
    elif trousers:
        fold=sin(z*104+26*y+14*a+2*sin(19*x+18*y))+.26*sin(z*224-10*y)
        strength=.97*exp(-((z-.52)/.098)**2)+.81*exp(-((z-.217)/.067)**2)
    else:
        return p
    return p+normal*(strength*.0046*fold)


def occlusion(tree,point,normal):
    if normal.length<.1:
        return 0.
    e=normal.orthogonal().normalized()
    f=normal.cross(e)
    shade=0
    origin=point+normal*.0007
    for i in range(24):
        r=sqrt((i+.5)/24)
        d=normal*sqrt(1-r*r)+(e*cos(i*2.39996)+f*sin(i*2.39996))*r
        dist=tree.ray_cast(origin,d,.058)[3]
        if dist is not None:
            shade+=1-dist/.058
    return shade/24


def finish(mesh,labels):
    # Rest-pose vertex bake. Both channels are scalar, independent of UV0.
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons],all_triangles=True)
    gains=dict(yoke=.76,bag=1.07,lid=1.25,cinch=.84,strap=1.21,tail=1.27,
               bellows=1.02,loops=.84,**{"bar tack":1.66},label=.68,mark=2.35,
               zip=.69,runner=1.72,binding=1.58,hem=.83,belt=.927,welting=.714,keeper=.69)
    values=[]
    for i,v in enumerate(mesh.vertices):
        x,y,z=v.co
        label=labels[i]
        if not label:
            values.append((.5,.5))
            continue
        ao=occlusion(tree,v.co,v.normal)
        soil=0.
        high=max(0,v.normal.z)
        if label in ("jacket","trousers","boot"):
            soil=.77*exp(-max(0,z-.057)/.163)+.31*exp(-((z-.493)/.07)**2)*max(0,-v.normal.y)
            soil+=.21*exp(-((abs(x)-.383)/.068)**2)*max(0,-v.normal.z)
        elif label in ("bag","bellows","belt"):
            # Pools of wear at a contact surface, strongest at the base.
            base={"bag":1.172,"bellows":1.185,"belt":.985}[label]
            soil=.42*max(0,min(1,(base-z)/.10))
        dirt=soil*(.81+.16*sin(y*41+x*64+z*112))
        gain=gains.get(label,1.)*(1-.66*ao)*(1-.51*dirt)
        gain*=.989+.178*high+.038*sin(x*103+y*72+z*18)
        values.append((min(.999,max(.095,gain*.5)),.5-.38*dirt))
    data=np.array(values,np.float32)
    layer=mesh.uv_layers.new(name="Wear",do_init=False)
    layer.data.foreach_set("uv",data[[l.vertex_index for l in mesh.loops]].ravel())
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    return [round(float(v),4) for v in np.percentile(data[:,0],[1,50,99])]


def replace(ob,lod):
    src=ob.data
    assert len(src.vertices)==BASE[lod] and len(src.uv_layers)==1
    assert [s.name for s in src.materials]==["Kit","Face"]
    parts=union_groups(src)
    skip=set(i for a,b in CUTS[lod] for i in range(a,b))
    for e in src.edges:
        a,b=e.vertices
        assert (a in skip)==(b in skip),(lod,a,b)
    assert {ob.vertex_groups[g.group].name for i in skip for g in src.vertices[i].groups if g.weight>.02}<={SPINE,"pelvis"}
    m=build(lod)
    j=(9507,1619,393)[lod]
    t=(11189,2248,629)[lod]
    points=[]
    labels=[]
    weights=[]
    idx={}
    for v in src.vertices:
        if v.index in skip:
            continue
        group=parts.get(v.index)
        jacket=group==j
        trousers=group==t
        idx[v.index]=len(points)
        co=wrinkle(v.co,v.normal,jacket,trousers) if not lod else v.co
        points.append(tuple(co))
        labels.append("jacket" if jacket else "trousers" if trousers else "boot" if co.z<.139 else None)
        weights.append([(ob.vertex_groups[g.group].name,g.weight) for g in v.groups if g.weight>0])
    count=len(points)
    points.extend(tuple(v*.001 for v in p) for p in m.points)
    labels.extend(m.labels)
    weights.extend([(name,1.)] for name in m.bones)
    faces=[]
    mats=[]
    smooth=[]
    uv=[]
    for p in src.polygons:
        if p.vertices[0] in skip:
            continue
        faces.append(tuple(idx[i] for i in p.vertices))
        mats.append(p.material_index)
        smooth.append(p.use_smooth)
        uv.extend(tuple(src.uv_layers[0].data[l].uv) for l in p.loop_indices)
    n=len(faces)
    for ids,coords,soft in m.faces:
        faces.append(tuple(count+i for i in ids))
        uv.extend(coords)
        smooth.append(soft)
        mats.append(0)
    mesh=bpy.data.meshes.new(LOD[lod]+"_cloth")
    mesh.from_pydata(points,[],faces)
    assert not mesh.validate()
    for mat in src.materials:
        mesh.materials.append(mat)
    group_names=ob.vertex_groups.keys()
    ob.data=mesh
    for name in group_names:
        if name not in ob.vertex_groups:
            ob.vertex_groups.new(name=name)
    for i,values in enumerate(weights):
        assert values and abs(sum(w for k,w in values)-1)<.001 and len(values)<=4
        for k,w in values:
            ob.vertex_groups[k].add([i],w,"REPLACE")
    mesh.polygons.foreach_set("material_index",mats)
    mesh.polygons.foreach_set("use_smooth",smooth)
    mesh.uv_layers.new(name="UVMap",do_init=False).data.foreach_set("uv",np.array(uv,np.float32).ravel())
    mesh.update()
    bpy.context.view_layer.update()
    assert min(f.area for f in list(mesh.polygons)[n:])>1e-10
    bake=finish(mesh,labels)
    mesh.update()
    dims=[list(ob.bound_box[i]) for i in (0,6)]
    return dict(lod=lod,vertices=len(points),triangles=len(faces),retained=n,base_vertices=count,
                added=dict(m.triangles),bounds=dims,wear=bake)


def export(rig,man,path):
    # The imported root is unit scale. Match the existing centimetre reference
    # pose and order of bones so the original motion clips remain bound.
    clone=rig.copy()
    clone.data=rig.data.copy()
    bpy.context.collection.objects.link(clone)
    rig.name="Source"
    clone.name="Human.rig"
    model=man.copy()
    model.data=man.data.copy()
    model.name="soldier_adc"
    model.parent=clone
    model.modifiers[0].object=clone
    bpy.context.collection.objects.link(model)
    for ob in list(bpy.context.selected_objects):
        ob.select_set(False)
    for ob in (clone,model):
        ob.hide_set(False)
        ob.hide_viewport=False
        ob.select_set(True)
    bpy.context.view_layer.objects.active=clone
    bpy.context.scene.unit_settings.scale_length=.01
    clone.scale=(100,100,100)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,add_leaf_bones=False,bake_anim=False,
        apply_unit_scale=True,apply_scale_options="FBX_SCALE_NONE",use_mesh_modifiers=False,
        colors_type="SRGB",mesh_smooth_type="FACE",primary_bone_axis="Y",secondary_bone_axis="X",path_mode="RELATIVE")
    bpy.context.scene.unit_settings.scale_length=1.
    bpy.data.objects.remove(model,do_unlink=True)
    bpy.data.objects.remove(clone,do_unlink=True)
    rig.name=RIG


def main():
    BUILD.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(FILE))
    rig=bpy.data.objects[RIG]
    bones=skeleton(rig)
    assert len(bones)==53
    for ob in list(bpy.context.scene.objects):
        if ob.name not in [RIG,*LOD]:
            bpy.data.objects.remove(ob,do_unlink=True)
    records=[]
    for i,name in enumerate(LOD):
        ob=bpy.data.objects[name]
        record=replace(ob,i)
        record["fbx"]=name+".fbx"
        records.append(record)
        export(rig,ob,BUILD/record["fbx"])
        assert bones==skeleton(rig)
        print("EXPORTED",i,record["triangles"],record["wear"],flush=True)
    for i,name in enumerate(LOD):
        ob=bpy.data.objects[name]
        ob.hide_render=i!=0
        ob.hide_set(i!=0)
    bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/(NAME+".blend")),compress=True,relative_remap=False)
    doc=dict(mesh=NAME,source=digest(FILE),bones=len(bones),lods=records)
    (BUILD/"kit.json").write_text(json.dumps(doc,indent=1))
    print("PASS",NAME,[r["triangles"] for r in records])


if __name__=="__main__":
    main()
