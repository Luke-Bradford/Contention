"""Build winter hedges as separate stools and canes, and bent, tapered field grass."""
import json
from math import cos,sin,tau
from random import Random
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field_mesh import OUT,lib,export
from field_readback import check
from verge_project import MODELS,digest

UP=V((0,0,1))
QUAD=((0,0),(1,0),(1,1),(0,1))


def polar(a):
    return V((cos(a),sin(a),0))


class Plant:
    def __init__(self,seed,slots):
        self.rng=Random(seed)
        self.slots=slots
        self.points=[]
        self.faces=[]
        self.colors=[]
        self.charts=[]
        self.indices=[]

    def poly(self,points,slot,colors,uv=QUAD):
        n=len(self.points)
        self.points.extend(points)
        self.faces.append(tuple(range(n,n+len(points))))
        self.indices.append(self.slots.index(slot))
        self.colors.extend([(*c,1.) for c in colors])
        self.charts.extend(uv)

    def cane(self,base,tip,wide,narrow,shade,sides=4):
        axis=(tip-base).normalized()
        d=axis.orthogonal().normalized()
        h=axis.cross(d)
        ring=[d*cos(i*tau/sides)+h*sin(i*tau/sides) for i in range(sides)]
        for i,a in enumerate(ring):
            b=ring[(i+1)%sides]
            k=self.rng.uniform(.74,1.19)*shade
            t=(.118*k,.086*k,.057*k)
            self.poly((base+a*wide,base+b*wide,tip+b*narrow,tip+a*narrow),"Cane",[t]*4)

    def spray(self,base,tip,length,kind,shade):
        # Bend the sheet through the central vein. Cards grow along actual branches.
        rng=self.rng
        r=rng.uniform
        axis=(tip-base).normalized()
        right=axis.cross(polar(r(0,tau))+UP*r(-.2,.2)).normalized()
        normal=right.cross(axis)
        shade*=r(.61,1.19)
        c=(shade*r(.91,1.07),shade*r(.94,1.06),shade*r(.86,1.14))
        low=tuple(k*.54 for k in c)
        high=tuple(k*1.14 for k in c)
        crown=base+axis*length
        u,v=kind%2,1-kind//2
        for sign in (-1,1):
            shift=length*r(.47,.56)*(right*sign+normal*r(.19,.49))
            u0,u1=(u+.5)*.5,(u+.5+.497*sign)*.5
            v0,v1=(v+.001)*.5,(v+.999)*.5
            self.poly([base,base+shift,crown+shift,crown],"Spray",[low,low,high,high],
                      [(u0,v0),(u1,v0),(u1,v1),(u0,v1)])

    def save(self,name,extra):
        lib.reset_scene()
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.points,[],self.faces)
        if mesh.validate():
            raise ValueError("Invalid faces "+name)
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        for slot in self.slots:
            mesh.materials.append(bpy.data.materials.new(slot))
        mesh.polygons.foreach_set("material_index",self.indices)
        mesh.uv_layers.new(name="Growth",do_init=False).data.foreach_set("uv",np.asarray(self.charts,np.float32).ravel())
        mesh.color_attributes.new(name="Finish",type="FLOAT_COLOR",domain="CORNER").data.foreach_set(
            "color",np.asarray(self.colors,np.float32).ravel())
        mesh.update()
        bpy.context.view_layer.update()
        return export(obj,name,extra)


def hedge(name,i):
    m=Plant(470150+i,["Cane","Spray"])
    rng=m.rng
    r=rng.uniform
    # Keep the existing seven species indices. Green-black holly, copper beech and mixed hawthorn.
    mixture=((0,0,0,3,3,1),(0,0,3,0,1),(0,3,3,3,1,0),(0,2,0,3,3),
             (1,1,1,3,3),(1,1,3,0),(2,2,2,0,3))[i]
    stools=(4,5,4,5,4,5,4)[i]
    sprouts=0
    for j in range(stools):
        x=(j+.5)*2/stools-1+r(-.111,.111)
        root=V((x,r(-.17,.17),-.12))
        joint=root+V((r(-.095,.095),r(-.12,.12),r(.13,.284)))
        m.cane(root,joint,.054,.045,.76,7)
        # Older stems laid along the fence, with shorter shoots rising from bent wood.
        # Keep the base irregular where twigs, dead grass and old leaves meet the soil.
        for sign in (-1,1):
            turn=joint+V((sign*r(.22,.48),sign*r(.19,.39),r(.064,.263)))
            far=turn+V((sign*r(.36,.62),sign*r(.084,.297),r(.08,.47)))
            m.cane(joint,turn,.029,.021,.76,5)
            m.cane(turn,far,.021,.011,.97,4)
            for n in range(6):
                base=turn.lerp(far,r(.03,.97))
                offset_angle=r(0,tau)
                direction=polar(offset_angle)*r(.18,.43)+UP*r(.26,.56)
                tip=base+direction
                m.cane(base,tip,.008,.0023,.88,3)
                m.spray(base,tip,r(.43,.624),rng.choice((0,1,3,3)),r(.62,.93))
                sprouts+=1
                seed=V((x+r(-.24,.24),sign*r(.31,.73),.028))
                lead=polar(offset_angle+1.3)*.45+UP*r(.26,.96)
                m.spray(seed,seed+lead,r(.296,.51),rng.choice((1,3)),r(.57,.79))
                sprouts+=1
        high=r(1.29,1.82)
        offset=r(0,tau)
        for k in range(5):
            a=offset+tau*k/5+r(-.31,.31)
            reach=polar(a)*r(.31,.66)
            h=high+r(-.23,.16)
            prev=joint-UP*.061
            for b in range(4):
                loc=(b+1)*.25
                end=joint+reach*loc**.78+UP*((h-joint.z)*loc)+polar(r(0,tau))*r(.026,.11)
                m.cane(prev,end,.024-b*.0049,.0188-b*.0049,.54+loc*.59,5)
                for sign in (-1,1):
                    start=prev.lerp(end,r(.12,.91))
                    rad=a+sign*r(.74,2.06)
                    d=polar(rad)*r(.15,.35)+UP*r(.06,.31)
                    fork=start+d
                    m.cane(start,fork,.009,.0038,.62+loc*.53,3)
                    # A mixture of held leaves and the exposed, thorny ends of new shoots.
                    direction=polar(rad+r(-.76,.76))*r(.25,.72)+UP*r(.49,1.08)
                    if b<2:
                        direction.z-=r(.22,.77)
                    kind=rng.choice(mixture)
                    if rng.random()<.83:
                        m.spray(start.lerp(fork,.41),fork+direction*.4,r(.44,.768),kind,.38+.56*loc)
                        sprouts+=1
                    twig=fork+direction*r(.14,.38)
                    m.cane(fork,twig,.0047,.0018,.99,3)
                    m.cane(fork.lerp(twig,.33),twig+polar(rad+1.5)*.113,.0033,.0009,1.04,3)
                prev=end
            m.spray(end-UP*.119,end+UP*.37+polar(a)*.22,r(.41,.68),rng.choice(mixture),.94)
            sprouts+=1
    return m.save(name,dict(variant=i,stools=stools,sprays=sprouts))


def grass(name,i):
    m=Plant(601947+i,["Blade"])
    r=m.rng.uniform
    count=(12,13,12,17)[i]
    # Open, wind-laid and erect patches. Hold the same cull distances and triangle budget.
    spread=(.218,.243,.19,.216)[i]
    height=(.275,.32,.396,.41)[i]
    wind=polar(r(0,tau))*(.1,.44,.17,.15)[i]
    for j in range(count):
        d=polar(r(0,tau))
        radius=r(.01,1)**.55
        p=d*spread*radius-UP*.027
        h=height*r(.56,1.31)*(1.06-radius*.29)
        lean=d*h*(.123+.61*radius)+wind*h
        side=polar(r(0,tau))*r(.0036,.0071)
        mid=p+UP*h*.442+lean*.09
        high=p+UP*h*.813+lean*.46
        tip=p+UP*h*r(.764,1.197)+lean
        tint=r(.64,1.12)
        dry=r(0,1)
        cold=(.056*tint,.054*tint,.026*tint)
        olive=((.104+.077*dry)*tint,(.115+.027*dry)*tint,(.046+.019*dry)*tint)
        straw=((.128+.139*dry)*tint,(.147+.074*dry)*tint,(.047+.061*dry)*tint)
        m.poly([p-side,p+side,mid+side*.69,mid-side*.69],"Blade",[cold,cold,olive,olive])
        m.poly([mid-side*.69,mid+side*.69,high+side*.413,high-side*.413],"Blade",[olive,olive,straw,straw])
        m.poly([high-side*.413,high+side*.413,tip],"Blade",[straw,straw,straw],[(0,0),(1,0),(.5,1)])
    # Fine, partly flattened undergrowth fills the gaps between taller stems.
    low=(90,90,90,120)[i]-count*5
    for j in range(low):
        d=polar(r(0,tau))
        p=d*spread*r(.061,1.16)-UP*.032
        tip=p+d*r(.036,.19)+UP*height*r(.35,.76)+wind*.15
        side=polar(r(0,tau))*r(.0036,.008)
        dry=r(0,1)
        base=(.039,.043,.017)
        end=(.119+.076*dry,.127+.045*dry,.042+.029*dry)
        m.poly([p-side,p+side,tip],"Blade",[base,base,end],[(0,0),(1,0),(.5,1)])
    return m.save(name,dict(blades=count+low))


def main():
    records={}
    for name in MODELS:
        i=int(name.rsplit("_",1)[1])
        spec=hedge(name,i) if "hedge" in name else grass(name,3 if "tussock" in name else i)
        qa=check(name,spec)
        if qa!=[{},{}]:
            raise ValueError(qa)
        records[name]=dict(readback=qa,fbx=digest(OUT/(name+".fbx")),record=digest(OUT/(name+".json")))
    (OUT/"verge.json").write_text(json.dumps(records,indent=1))


if __name__=="__main__":
    main()
