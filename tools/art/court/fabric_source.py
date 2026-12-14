"""Save just the authored bag, pockets and straps. Check the reopened source."""
from collections import defaultdict
from pathlib import Path
import sys
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fabric_pack import fitted
from fabric_motion import BUILD,WORK,LOD,union_groups,read,build


def attachment(level,m):
    # Read-only contact test in metres. The reference contributes just a BVH.
    source=bpy.data.objects[LOD[level]].data
    n=read(BUILD/"kit.json")["lods"][level]["base_vertices"]
    np.testing.assert_allclose([tuple(v.co) for v in list(source.vertices)[n:]],
                               np.asarray(build(level).points)*.001,atol=1e-6,rtol=0)
    points=np.asarray([tuple(v.co) for v in source.vertices],float)
    points[n:]=np.asarray(m.points)*.001
    parts=union_groups(source)
    groups=defaultdict(list)
    for f in source.polygons:
        i=f.vertices[0]
        groups[parts[i] if i>=n else -1].append(tuple(f.vertices))
    trees={}
    for k,tri in groups.items():
        used,local=np.unique(np.asarray(tri),return_inverse=True)
        trees[k]=BVHTree.FromPolygons(points[used].tolist(),local.reshape(-1,3).tolist(),
                                     all_triangles=True,epsilon=.00007)
    found={-1}
    while len(found)<len(trees):
        links={k for k in trees if k not in found and any(trees[k].overlap(trees[i]) for i in found)}
        if not links:
            raise ValueError(("Loose parts",level,[(k-n,m.labels[k-n]) for k in trees if k not in found]))
        if len(found)==1:
            direct=[m.labels[k-n] for k in links]
            if "bag" not in direct or direct.count("yoke")!=2:
                raise ValueError(("Check shoulder",direct))
        found.update(links)
    return len(found)-1


def save_source(rise):
    path=WORK/"FittedLoad.blend"
    models=[fitted(i,rise) for i in range(3)]
    connections=[attachment(i,m) for i,m in enumerate(models)]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    for i,m in enumerate(models):
        name="Load_LOD"+str(i)
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata((np.asarray(m.points)*.001).tolist(),[],[ids for ids,_,_ in m.faces])
        if mesh.validate():
            raise ValueError("Invalid geometry "+name)
        mesh.polygons.foreach_set("use_smooth",[soft for _,_,soft in m.faces])
        uv=np.asarray([coords for _,coords,_ in m.faces],dtype=np.float32)
        mesh.uv_layers.new(name="UVMap").data.foreach_set("uv",uv.ravel())
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj["lift_cm"]=rise
        for bone in sorted(set(m.bones)):
            obj.vertex_groups.new(name=bone).add([j for j,b in enumerate(m.bones) if b==bone],1.,"REPLACE")
        obj.hide_viewport=obj.hide_render=bool(i)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    if len(bpy.data.objects)!=3 or len(bpy.data.meshes)!=3 or bpy.data.armatures:
        raise ValueError("Expected clothing only")
    for i,m in enumerate(models):
        ob=bpy.data.objects["Load_LOD"+str(i)]
        mesh=ob.data
        np.testing.assert_allclose([tuple(v.co) for v in mesh.vertices],np.asarray(m.points)*.001,
                                   atol=1e-6,rtol=0)
        np.testing.assert_array_equal([tuple(f.vertices) for f in mesh.polygons],[t for t,_,_ in m.faces])
        np.testing.assert_allclose([tuple(u.uv) for u in mesh.uv_layers[0].data],
                                   [v for _,uv,_ in m.faces for v in uv],atol=1e-6,rtol=0)
        for v,bone in zip(mesh.vertices,m.bones):
            g,=v.groups
            if g.weight!=1. or ob.vertex_groups[g.group].name!=bone:
                raise ValueError((i,v.index,bone))
    print("Verified authored clothing",connections,flush=True)
    return connections
