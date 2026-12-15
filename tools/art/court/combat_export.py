"""Battle art FBX records consumed by the #758 shared mesh importer."""
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from combat_bake import ROOT
from court_fbx import write_fbx

DEST = ROOT/'Import'


def export(ob, group, **metadata):
    return write_fbx(ob,DEST/group,**metadata)


def array_mesh(name, parts, slot):
    """Build a triangle mesh, with metre UVs and linear paint, from indexed parts."""
    import bpy
    vertices, faces, colours = [], [], []
    offset = 0
    for v, f, c in parts:
        vertices.append(v)
        faces.append(f+offset)
        colours.append(c)
        offset += len(v)
    xyz = np.vstack(vertices).astype('f')
    tri = np.vstack(faces).astype('i')
    colour = np.vstack(colours).astype('f')
    a,b,c = xyz[tri].transpose(1,0,2)
    normal = np.cross(b-a,c-a)
    unique = np.unique(np.sort(tri,axis=1),axis=0,return_index=True)[1]
    valid = np.zeros(len(tri),bool)
    valid[unique] = True
    valid &= np.linalg.norm(normal,axis=1) > 1e-8
    tri = tri[valid]
    axis = np.abs(normal[valid]).argmax(axis=1)
    used, ix = np.unique(tri,return_inverse=True)
    xyz, colour = xyz[used], colour[used]
    tri = ix.reshape(-1,3).astype('i')
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(xyz))
    mesh.vertices.foreach_set('co',xyz.ravel())
    mesh.loops.add(tri.size)
    mesh.loops.foreach_set('vertex_index',tri.ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set('loop_start',np.arange(0,tri.size,3,dtype='i'))
    mesh.update(calc_edges=True)
    uv = mesh.uv_layers.new(name='Surface')
    coords = np.take_along_axis(xyz[tri],((axis[:,None,None]+[1,2])%3),axis=2)
    uv.data.foreach_set('uv',coords.ravel())
    colors = mesh.color_attributes.new(name='Paint',type='FLOAT_COLOR',domain='POINT')
    colors.data.foreach_set('color',np.column_stack((colour,np.ones(len(xyz),'f'))).ravel())
    if mesh.validate(verbose=True):
        if mesh.validate() or len(mesh.polygons) != len(tri):
            raise ValueError(name+' needed topology repair')
    mat = bpy.data.materials.get(slot) or bpy.data.materials.new(slot)
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob
