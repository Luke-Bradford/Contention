"""Reuse the hand-built winter plants and seat around the new entrances."""
from random import Random
import bpy
import numpy as np
from home_mesh import Mesh
from frontage_form import border,bench,blades
from lane_views import surface
from rose_terrace import make_object


def upload(m,title,shaders,scans,offset=(0,0,.2)):
    data=bpy.data.meshes.new(title)
    data.from_pydata(m.points,[],[record[0] for record in m.faces])
    for name in m.slots:
        if name not in shaders:shaders[name]=surface(name,scans)
        data.materials.append(shaders[name])
    colours=[]
    for face,record in zip(data.polygons,m.faces,strict=True):
        face.material_index=record[1]
        rgb=record[2]
        if m.slots[record[1]]=="Soil":
            # The engine's soil material multiplies the vertex tint by the earth texture.
            rgb=tuple(v*f for v,f in zip(rgb,(.102,.084,.068)))
        colours.extend([(*rgb,1.)]*face.loop_total)
    data.color_attributes.new("Tint","FLOAT_COLOR","CORNER").data.foreach_set("color",np.asarray(colours,np.float32).ravel())
    if data.validate():raise ValueError(title)
    return make_object(title,data,bpy.context.scene.collection,offset)


def fit(p,settings,shaders,scans):
    address=settings.address
    rng=Random(address+"/grounds")
    x,y=p.start
    lo,hi=p.limits
    side=1 if hi-y>y-lo else -1
    width=settings.width/2
    m=Mesh(None)
    def bed(name,a,b,angle,length,plants,edge=None):
        border(m,dict(address=address),name,(a,b,length,.52,angle),plants,edge)
    if p.number==36:
        bed("winter",-5.19,25.54,1.39,1.97,
            [(-1.24,.04,.85,"privet"),(-.54,.06,.89,"seed"),(-.13,-.12,.59,"tuft"),
             (.38,-.04,1.34,"beech"),(1.19,.11,.81,"privet")],"old")
        bed("outside",-1.35,27.34,.12,1.05,
            [(-.59,.02,.61,"privet"),(.064,-.12,.73,"seed"),(.52,.11,.56,"beech")],"stone")
        sitting=Mesh(None)
        bench(sitting,rng)
        # Rotate the original east-west slats so the seat faces the street.
        ob=upload(sitting,"Painted seat",shaders,scans,(-4.51+5.63,21.41-6.72,.201))
        ob.rotation_euler.z=1.57079632679
    elif p.number in (31,33,35,37,39):
        bx=(p.fence+x)*.5
        bed("lawn",bx,y+side*(width+1.21),rng.uniform(-.15,.15),1.74,
            [(-1.04,.09,.98,"seed"),(-.25,0,rng.uniform(.74,1.41),"privet"),
             (.58,-.04,.62,"tuft"),(1.09,.12,.73,"beech")],"old" if p.number in (35,37) else None)
    for _ in range(94):
        a=rng.choice((-1,1))
        u=rng.uniform(-9.34,min(x,p.bounds()[0][0])-.22)
        v=y+a*(width+rng.uniform(.048,.54))
        if lo+.13<v<hi-.13:
            blades(m,rng,u,v,rng.uniform(.21,.89),rng.choice(((.063,.068,.027),(.14,.107,.061),(.187,.146,.081))))
    if p.number in (32,33,35,36,38):
        for a in (-1,1):
            for i in range(36):
                u=p.fence-.14-rng.uniform(0,.21)
                v=rng.uniform(y+a*(width+.43),lo+.17 if a<0 else hi-.17)
                blades(m,rng,u,v,rng.uniform(.35,1.21),(.16,.119,.062))
    upload(m,"Plants "+str(p.number),shaders,scans)
