"""Texture-mapped metalwork for the private Motorpool models. +X front, +Z up."""
from math import sin,cos,pi,tau,radians
import bpy
from mathutils import Vector,Euler
from patrol_render import surface,texture
from pool_data import TINT,MARK,OUT


def multiply(tree,src,rgb,strength=1):
    mix=tree.nodes.new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=strength
    mix.inputs[2].default_value=(*rgb,1.)
    tree.links.new(src,mix.inputs[1])
    return mix.outputs[0]


def material(team,kind):
    name=team+' · '+kind
    if name in bpy.data.materials:return bpy.data.materials[name]
    m,t,b=surface(name,rough={'glass':.21,'metal':.59,'cloth':.83}.get(kind,.69))
    tex=texture(t,OUT/'panels.png')
    rgb=tex.outputs[0]
    if kind=='id':
        rgb=multiply(t,rgb,[v*4.2 for v in MARK[team]])
    if kind in ('paint','cloth'):
        rgb=multiply(t,rgb,TINT[team])
    if kind=='glass':
        b.inputs['Coat Weight'].default_value=.44
        rgb=multiply(t,rgb,(.46,.54,.61))
    else:
        bump=t.nodes.new('ShaderNodeBump')
        t.links.new(tex.outputs[0],bump.inputs['Height'])
        bump.inputs['Strength'].default_value=.48
        bump.inputs['Distance'].default_value=.006
        t.links.new(bump.outputs[0],b.inputs['Normal'])
    b.inputs['Metallic'].default_value={'paint':.18,'metal':.45}.get(kind,.02)
    t.links.new(rgb,b.inputs[0])
    return m


class Panels:
    def __init__(self,team):
        self.team=team
        self.pts=[]
        self.faces=[]
        self.uv=[]
        self.slots=[]
        self.kinds=[]

    def poly(self,pts,tile=0,uv=None):
        kind={3:'metal',4:'glass',7:'cloth',8:'metal',9:'dark',10:'glass',
              11:'metal',15:'dark',16:'id'}.get(tile,'paint')
        if kind not in self.kinds:self.kinds.append(kind)
        self.slots.append(self.kinds.index(kind))
        self.faces.append(list(range(len(self.pts),len(self.pts)+len(pts))))
        self.pts.extend(pts)
        tile=tile%16
        if uv is None:
            if len(pts)==4:uv=((0,0),(1,0),(1,1),(0,1))
            else:uv=[(.5+.49*cos(tau*j/len(pts)),.5+.49*sin(tau*j/len(pts))) for j in range(len(pts))]
        self.uv.extend([((tile%4+.012+.976*u)/4,1-(tile//4+.988-.976*v)/4) for u,v in uv])

    def box(self,p,d,tile=0,rot=(0,0,0),edge=0):
        # Map the selected tile to the broad pair of faces.
        mat=Euler(tuple(map(radians,rot))).to_matrix()
        def pt(i,j,k):return Vector(p)+mat@Vector([v*w*.5 for v,w in zip((i,j,k),d)])
        axis=d.index(min(d))
        for s in (-1,1):
            corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
            self.poly([pt(s,s*a,b) for a,b in corners],tile if axis==0 else edge)
            self.poly([pt(-s*a,s,b) for a,b in corners],tile if axis==1 else edge)
            self.poly([pt(a,b,s) for a,b in corners][::s],tile if axis==2 else edge)

    def tube(self,start,end,r,tile=11,count=10,cap=None):
        a,b=Vector(start),Vector(end)
        w=(b-a).normalized()
        u=w.orthogonal().normalized()
        v=w.cross(u)
        rad=[(cos(j*tau/count)*u+sin(j*tau/count)*v)*r for j in range(count)]
        for j,d in enumerate(rad):
            c=rad[j-1]
            self.poly([a+c,a+d,b+d,b+c],tile)
        self.poly([a+d for d in reversed(rad)],tile if cap is None else cap)
        self.poly([b+d for d in rad],tile if cap is None else cap)

    def face(self,pts,tile=0,thick=.025):
        n=(Vector(pts[1])-Vector(pts[0])).cross(Vector(pts[2])-Vector(pts[0])).normalized()
        back=[Vector(p)-n*thick for p in pts]
        self.poly(pts,tile)
        self.poly(back[::-1],0)
        for j in range(len(pts)):
            self.poly([pts[j],pts[j-1],back[j-1],back[j]],0)

    def finish(self,name,bevel=.004):
        import bmesh
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.pts,[],self.faces)
        for kind in self.kinds:mesh.materials.append(material(self.team,kind))
        for face,k in zip(mesh.polygons,self.slots):face.material_index=k
        uv=mesh.uv_layers.new(name='Panels')
        for dst,src in zip(uv.data,self.uv):dst.uv=src
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00005)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(ob)
        if bevel:
            mod=ob.modifiers.new('Edge highlights','BEVEL')
            mod.width=bevel
            mod.segments=2
            mod.use_clamp_overlap=False
            mod.angle_limit=.73
            mod.harden_normals=True
        return ob


def badge(m,x,y,z,w=.4):
    team=m.team
    s=1 if y>0 else -1
    if team in ('dsa','scu'):
        for k in (-1,1):
            m.box((x+k*w*.216,y,z),(w*.62,.009,.076),16,(0,41*k,0))
        if team=='scu':m.box((x,y,z-w*.19),(w,.01,.063),16)
    elif team=='iof':
        for k in (-1,1):m.box((x+k*.09,y,z),(.116,.009,w*.84),16,(0,-13,0))
    else:
        h=w*.58 if team=='adc' else w*.23
        m.box((x,y,z),(w*.6 if team=='adc' else w,.01,h),16)


def locker(m,x,y,z,w,h):
    s=1 if y>0 else -1
    m.box((x,y,z),(w,.115,h),13,edge=11)
    m.box((x,y,z+h*.51),(w+.025,.14,.023),0)
    for k in (-1,1):
        m.box((x+w*.37*k,y+s*.064,z+.20*h),(.048,.024,.12),11)


def wheels(team,axles,centre,r):
    from column_fleet import materials,Panel,wheel,R,K
    source='edp' if team in ('edp','psa','iof') else 'adc'
    mats=materials(source)
    scale=r/R
    for i,x in enumerate(axles):
        panel=Panel(source,mats)
        for s in (-1,1):wheel(panel,680,s)
        ob=panel.finish('Axle '+str(i+1))
        for v in ob.data.vertices:
            sign=1 if v.co.y>0 else -1
            v.co.y+=sign*(centre/scale-244*K)
        ob.scale=(scale,scale,scale)
        ob.location=(x,0,r)
        ob.name='Axle '+str(i+1)
