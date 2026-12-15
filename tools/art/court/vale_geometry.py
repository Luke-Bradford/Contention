"""Minimal Blender mesh helpers shared by the Vale layout and the street FBX exporter."""
from math import sin, cos, tau
import bpy
from mathutils import Vector
import numpy as np

def obj(name,v,f,materials,indices=None,uv=None):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(v,[],f)
    for m in materials:mesh.materials.append(m)
    if indices is not None:mesh.polygons.foreach_set('material_index',np.asarray(indices,dtype='i').reshape(-1))
    if uv is not None:
        layer=mesh.uv_layers.new(name='Parcel')
        layer.data.foreach_set('uv',np.asarray(uv,dtype='f').reshape(-1))
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob

class Batch:
    def __init__(self,mats):
        self.mats=mats
        self.v,self.f,self.k=[],[],[]
    def face(self,pts,c):
        i=len(self.v)
        self.v.extend(pts)
        self.f.append(tuple(range(i,len(self.v))))
        self.k.append(c)
    def box(self,x,y,z,w,d,h,k):
        a,b,c=w/2,d/2,h/2
        self.prism([(x-a,y-b,z-c),(x+a,y-b,z-c),(x+a,y+b,z-c),(x-a,y+b,z-c)],(0,0,h),k)
    def prism(self,pts,offset,k):
        dx,dy,dz=offset
        p=[(x+dx,y+dy,z+dz) for x,y,z in pts]
        self.face(pts[::-1],k)
        self.face(p,k)
        for i in range(len(p)):self.face([pts[i-1],pts[i],p[i],p[i-1]],k)
    def rod(self,p,q,r,c,end=None,sides=5):
        a,b=Vector(p),Vector(q)
        v=(b-a).normalized()
        u=v.orthogonal().normalized()
        w=v.cross(u)
        vec=[u*cos(i*tau/sides)+w*sin(i*tau/sides) for i in range(sides)]
        lo=[a+r*x for x in vec]
        hi=[b+(r if end is None else end)*x for x in vec]
        for j in range(sides):self.face([lo[j-1],lo[j],hi[j],hi[j-1]],c)
        self.face(hi,c)
    def make(self,name):
        ob=obj(name,self.v,self.f,self.mats,self.k)
        self.v,self.f,self.k=[],[],[]
        return ob
