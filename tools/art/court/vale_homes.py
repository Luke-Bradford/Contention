"""Joined house ranges, tile roofs, garden boundaries and rural services."""
import math
from math import sin,cos,pi,tau
import os
from mathutils import Vector
from vale_plan import *
from field_studio import surface
from vale_land import obj
import bpy

def finish(name,col,rough=.817):
    m,t,p=surface(name,col,rough)
    def vary(scale,detail,dark,light):
        noise=t.nodes.new('ShaderNodeTexNoise')
        t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],noise.inputs[0])
        noise.inputs['Scale'].default_value=scale
        noise.inputs['Detail'].default_value=detail
        r=t.nodes.new('ShaderNodeValToRGB')
        for e,k,f in zip(r.color_ramp.elements,(dark,light),(.274,.705)):
            e.position=f
            e.color=tuple(x*k for x in col)+(1.,)
        t.links.new(noise.outputs[0],r.inputs[0])
        return r.outputs[0]
    r=vary(.32,6,.416,1.106)
    small=vary(8.4,3,.27,1.16)
    a=t.nodes.new('ShaderNodeMixRGB')
    a.inputs[0].default_value=.37
    t.links.new(r,a.inputs[1])
    t.links.new(small,a.inputs[2])
    t.links.new(a.outputs[0],p.inputs[0])
    return m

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

def buildings(world,layout):
    # Original Brodek GLBs have the map orientation baked into their vertices.
    # Blender's glTF import converts E,U,-N back to E,N,U. The cottage and barn
    # came from the later measured Homes trial and have their own source files.
    from brodek_views import BUILD,sources,place
    root=Path(os.getenv('CONTENTION_BUILDINGS_R20','D:/Contention/work/assets-r20-map01-buildings'))
    centres={b['id']:b['centroid_map_m'] for b in read(root/'manifest.json')['buildings']}
    centres.update(village_cottage=(448.5,569.5),village_barn=(562,540))
    stock={}
    for rec in world['features']:
        if rec['type']!='building':continue
        name=rec['id']
        if name=='church' and '--clock' not in sys.argv:
            from vale_parish import parish
            parish(world)
            continue
        plan=layout['models'][name]
        source=plan['source']
        if source not in stock:
            if source in ('village_cottage','village_barn'):
                stock[source]=sources(BUILD/('SM_'+source+'.blend'))
            else:
                path=root/'glb'/(source+'_lod0.glb')
                before=set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=False)
                imported=list(set(bpy.data.objects)-before)
                if len(imported)!=1 or imported[0].type!='MESH':raise ValueError(source)
                obj=imported[0]
                for layer in list(obj.users_collection):layer.objects.unlink(obj)
                stock[source]=obj
        x,y=centres[source]
        dx,dy=plan['offset']
        z=min(height(u,v) for u,v in rec['polygon'])-.10
        placed=place(stock[source],(x+dx,y+dy),z)
        placed.name=name
    for ob in stock.values():bpy.data.objects.remove(ob,do_unlink=True)

def boundary(m,pts,gaps,wall=False):
    for (ax,ay),(bx,by) in pairs(pts):
        n=math.ceil(math.hypot(ax-bx,ay-by)/2.53)
        def point(j,h):
            x,y=ax+(bx-ax)*j/n,ay+(by-ay)*j/n
            return (x,y,height(x,y)+h)
        for j in range(n):
            x,y,_=point(j+.5,0)
            if any(math.hypot(x-u,y-v)<2.699 for u,v in gaps):continue
            if wall:
                m.rod(point(j,0),point(j,1.44),.375,13,sides=4)
                for z,r,k in [(.173,.39,13),(.646,.404,4),(1.037,.381,4),(1.337,.166,8)]:
                    m.rod(point(j,z),point(j+1,z),r,k,sides=6)
            else:
                m.rod(point(j,-.071),point(j,1.154),.088,5)
                for z in (.39,.895):m.rod(point(j,z),point(j+1,z),.055,6)

def village(world,layout):
    colors=[('Lime',(.477,.416,.309)),('Ivory',(.619,.58,.477)),('Yellow wash',(.511,.342,.208)),
            ('Ash',(.34,.353,.332)),('Brick',(.258,.112,.055)),('Dark oak',(.069,.044,.025)),
            ('Drab',(.143,.153,.109)),('Fired clay',(.249,.062,.029)),('Rose',(.336,.104,.045)),
            ('Zinc',(.183,.203,.191)),('Slate',(.074,.088,.094)),('Old tile',(.164,.073,.049)),
            ('Verdigris',(.051,.102,.092)),('Footings',(.139,.128,.11)),('Trim',(.577,.53,.427)),
            ('Iron',(.048,.044,.037)),('Window',(.026,.037,.046))]
    mats=[finish(*spec) for spec in colors]
    mats[-1].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.19
    m=Batch(mats)
    buildings(world,layout)
    for p in layout['plots']:
        x,y,s=p['x'],p['y'],p['side']
        w,d=p['width']//2,p['depth']
        f=next(t for t in world['terrain'] if t['id']==p['key']+'_plot')
        if p['style']!='church':boundary(m,f['polygon'][1:3],[])
        if p['style']=='church':
            boundary(m,f['polygon']+[f['polygon'][0]],[(x+s*6,y)],True)
        elif p['key']+'_beds' in layout['crops']:
            for i in range(6):
                u=x+s*(d-16+i*1.513)
                for j in range(-w+9,w-8):
                    m.box(u,y+j,height(u,y+j)+.058,.739,.914,.138,5 if i%3 else 6)
    for p in layout['yards']:
        x,y=p['x'],p['y']
        boundary(m,[(x-44,y-35),(x-44,y-56),(x+28,y-56),(x+28,y-35)],[])
        for i in range(6 if p['key']=='orchard_farm' else 0):
            for j in range(2 if i not in (0,5) else 1):
                u,v=x-16+i*1.534,y-20+j*.232
                z=height(u,v)+.735+j*1.339
                m.rod((u,v-1,z),(u,v+.661,z),.732,2,sides=16)
        # Reuse farm shapes only where a yard has a reason for them.
        if p['key']=='dairy':
            for u in (-10,-1):
                a,b=x+u,y-23
                z=height(a,b)
                m.rod((a,b,z-.532),(a,b,z+9.5),3.743,9,sides=38)
                for i in range(10):
                    t=z+i*.998
                    m.rod((a,b,t),(a,b,t+.051),3.817,13,sides=38)
                m.rod((a,b,z+9.453),(a,b,z+11.426),3.963,10,.332,38)
                m.rod((a,b,z+11.37),(a,b,z+11.849),.498,9,sides=18)
        if p['key']=='mill':
            for u in range(4):
                for h in range(3-u%2):
                    a,b=x+17+u*1.53,y-23
                    z=height(a,b)+h*.873
                    m.box(a,b,z+.437,1.472,4.163,.837,6)
                    for v in (b-1.262,b+1.262):m.box(a,v,z+.44,1.506,.138,.899,5)
    m.make('Churchyard and gardens')
    from vale_street import build as street
    street(world,layout)
    from brodek_views import BUILD,sources,place
    props={}
    for item in world['features']:
        key=item.get('asset')
        if key not in ('car_parked','garage','hen_house','garden_shed'):continue
        file=BUILD/('SM_saloon_parked.blend' if key=='car_parked' else 'SM_prop_'+key+'_0.blend')
        if key not in props:props[key]=sources(file)
        xs,ys=zip(*item['polygon'])
        x,y=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2
        angle=pi/2 if max(xs)-min(xs)<max(ys)-min(ys) else 0
        place(props[key],(x,y),height(x,y)+.048,angle)
