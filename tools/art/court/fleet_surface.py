"""Editable geometry tools. Keep side art on the corresponding curved surface.
Other surfaces sample a small region of undisturbed paint at a consistent scale.
"""
from math import sin,cos,tau,pi,hypot
from mathutils import Vector
import bpy
from fleet_design import BOARD
from yard_data import OUT
from yard_cast import Cast,finishes
from patrol_render import surface,texture
from pool_mesh import multiply
from pool_data import MARK,FACTIONS

def materials(row):
    team=row['team']
    warm=team in ('adc','dsa')
    mats=finishes(warm)
    for name,rough,k,bump in [('Bodywork',.618,.174,.009),('Recesses',.78,.103,.012),
                              ('Dusty tyre',.896,.016,.018),('Grained trim',.48,.413,.005)]:
        m,t,p=surface(row['name']+' | '+name,rough=rough)
        tex=texture(t,OUT/(BOARD[row['id']]+'.png'))
        factor=(.877,.49,.754,1.16)[len(mats)-15]
        t.links.new(multiply(t,tex.outputs[0],(factor,factor,.98*factor)),p.inputs[0])
        p.inputs['Metallic'].default_value=k
        normal=t.nodes.new('ShaderNodeBump')
        normal.inputs['Strength'].default_value=.56
        normal.inputs['Distance'].default_value=bump
        t.links.new(tex.outputs[0],normal.inputs['Height'])
        t.links.new(normal.outputs[0],p.inputs['Normal'])
        mats.append(m)
    mats.append(surface('Faded ID',tuple(v*.76 for v in MARK[team]),.72)[0])
    for scale in (.81,.454):
        m,t,p=surface('Abraded deck',rough=.694)
        tex=texture(t,OUT/'paint.png')
        t.links.new(multiply(t,tex.outputs[0],(.879*scale,.978*scale,1.08*scale)),p.inputs[0])
        p.inputs['Metallic'].default_value=.18
        normal=t.nodes.new('ShaderNodeBump')
        normal.inputs['Distance'].default_value=.008
        normal.inputs['Strength'].default_value=.58
        t.links.new(tex.outputs[0],normal.inputs['Height'])
        t.links.new(normal.outputs[0],p.inputs['Normal'])
        mats.append(m)
    from fleet_finish import field_coat
    for i in [2,3,6,7,15,16,17,19,20,21]:field_coat(mats[i],i)
    return mats


class Panel(Cast):
    def __init__(self,row,mat,layout):
        super().__init__(mat,row['team'] in ('adc','dsa'))
        self.team=row['team']
        self.key=row['id']
        self.src=BOARD[self.key]
        a,b,f,d,l,width,h=layout[:7]
        self.l,self.w,self.h=l/2,width/2,h
        self.scale=((b-a)/l,(f-d)/h)
        self.origin=((a+b)/2,f)
        self.swatch=(a+.43*(b-a),d+.201*(f-d))
        self.shift=(0,0,0)
        self.res=mat[15].node_tree.nodes.get('Image Texture').image.size[:]

    def uv_at(self,pos):
        x,y,z=(u+v for u,v in zip(pos,self.shift))
        u=self.origin[0]+x*self.scale[0]
        return (768-u if self.key=='dsa_logistics' else u, self.origin[1]-z*self.scale[1])

    def art(self,pts,k=15,uv=None):
        if uv is None:uv=[self.uv_at(p) for p in pts]
        w,h=(1536,1024) if k in (20,21) else self.res
        super().poly(pts,kind=k,coords=[(x*1254/w,y*1254/h) for x,y in uv])

    def poly(self,pts,mode='metal',kind=1,coords=None):
        if coords is not None or kind not in (1,4,15,16,17,18):
            return super().poly(pts,mode,kind,coords)
        a,b,c=map(Vector,pts[:3])
        n=(b-a).cross(c-a)
        i,j=[i for i in range(3) if i!=max(range(3),key=lambda d:abs(n[d]))]
        if kind in (1,4,16,18):
            idx=FACTIONS.index(self.team)
            x,y=384+768*(idx%2),171+341*(idx//2)
            def tex(p):
                return (x+max(-378,min(378,p[i]*min(92,348/self.l))),
                        y+max(-166,min(166,(p[j]-(1.58 if j==2 else 0))*65)))
            return self.art(pts,21 if kind in (4,16) else 20,[tex(p) for p in pts])
        ox,oy=self.swatch
        u,v=[(min(p[d] for p in pts)+max(p[d] for p in pts))*.5 for d in (i,j)]
        scale=min(162,48/max(.001,max(abs(p[i]-u) for p in pts)),20/max(.001,max(abs(p[j]-v) for p in pts)))
        self.art(pts,15 if kind==1 else kind,[(ox+scale*(p[i]-u),oy+scale*(p[j]-v)) for p in pts])

    def line(self,path,r=.012,k=2):
        for a,b in zip(path,path[1:]):self.tube(a,b,r,k,n=7)

    def sheet(self,pts,delta,k=15,draw=True):
        inner=[Vector(p)+Vector(delta) for p in pts]
        if draw:self.art(pts,k)
        else:self.poly(pts,kind=k)
        self.poly(inner[::-1],kind=2)
        for j in range(len(pts)):self.poly([pts[j-1],inner[j-1],inner[j],pts[j]],kind=16)

    def handle(self,x,y,z,t=.135):
        self.line([(x-t,y,z),(x-t+.02,y,z+.065),(x+t-.02,y,z+.065),(x+t,y,z)],.013,2)
        for u in [-1,1]:self.box((x+t*u,y,z),(.065,.047,.019),18)

    def bag(self,x,y,z,dx,dy,dz,seed):
        # Soft roll pinched under the two woven straps.
        def pt(t,a):
            rad=1-.14*sum(max(0,1-abs(u-t)*24) for u in (.19,.81))-.282*(2*t-1)**8
            rad+=.046*sin(14*t+5*a+seed)+.032*sin(11*a-7*t)
            return (x+dx*(t-.5),y+dy*.5*cos(a)*rad,z+dz*.5*sin(a)*rad+.022*cos(12*t+seed))
        for j in range(16):
            a,b=tau*j/16,tau*(j+1)/16
            for i in range(16):
                u,v=i/16,(i+1)/16
                self.poly([pt(u,a),pt(v,a),pt(v,b),pt(u,b)],kind=4 if i not in (3,12) else 2)
        for t in (0,1):self.poly([pt(t,tau*j/16) for j in range(16)],kind=4)

    def basket(self,x,y,z,dx,dy,dz):
        self.box((x,y,z), (dx,dy,.036),16)
        for j in range(5):
            path=[(x+dx*u/2,y+dy*v/2,z+j*dz/4) for u,v in ((1,1),(-1,1),(-1,-1),(1,-1),(1,1))]
            self.line(path,.013 if j<4 else .021)
        for s in (-1,1):
            for u in (-.5,0,.5):
                self.line([(x+dx*u,y+s*dy/2,z),(x+dx*u,y+s*dy/2,z+dz)],.018)
        for j in (0,1):self.bag(x,y+(j-.5)*dy*.47,z+.21,dx*.97,dy*.49,dz*.85,j+1)

    def vent(self,x,y,z,dx,dy):
        self.box((x,y,z),(dx,dy,.04),3)
        for j in range(12):
            self.box((x+(j-5.5)*dx/12,y,z+.031),(dx*.036,dy,.036),16)
        for s in (-1,1):self.box((x,y+s*dy*.5,z+.035),(dx,.029,.046),18)

    def cloth(self,x,y,z,dx,drop,s):
        def pt(u,v):
            return (x+dx*u+.023*sin(19*u+3*v),s*(y-.65*(1-min(1,v*2.4))**2+.034*sin(32*u+2*v)),
                    z+.031*cos(17*u+14*v)-drop*max(0,v-.34)*1.49*(.83+.16*cos(14*u)+.065*sin(79*u)))
        for j in range(31):
            for i in range(14):
                a,b,c,d=[Vector(pt((j+l)/31,(i+k)/14)) for l,k in ((0,0),(1,0),(1,1),(0,1))]
                self.poly([a,b,c,d],kind=4)
                r=a.lerp(b,.59)+Vector((.021,.053*s,-.085+.044*sin(j*37+i)))
                if (i+j*19)%5:self.poly([a,b,r+Vector((.032,0,0)),r],kind=11+(j*i+2*i)%4)
