"""Rear body trim and luggage. Distances in millimetres on the source cab, +Y to the left."""
from math import cos,sin,pi
import numpy as np
from nose_form import Trim
from march_geometry import Bundle,SWATCH
from haul_form import case
from rim_form import Wheel,TRACK,HEIGHT,ROLL
from haul_bind import strap

OFFSET=230
HUB=1122
CENTRE=-2993
RUBBER,PAINT,STEEL,BLACK=21,22,23,24
STEELWORK,STRIP,RED,AMBER,FLAP,BOLT,EDGE=range(26,33)
MARK=33
CLOTH=40
LAMP=(822,936)
BAG=-537


class BodyTrim(Trim):
    def profile(self,bands,coats,loop=False):
        return super().profile(bands,str(coats),loop)


def spare(lod):
    # Keep the running tyre's profile and tread chart, rotating its axis into the rear panel.
    p,f,t=Wheel(lod,0,1).build().arrays()
    a=p*1000.
    q=np.stack((CENTRE-(a[:,1]-TRACK),OFFSET+a[:,0],a[:,2]-HEIGHT+HUB),axis=1)
    kinds=np.rint(t[4,::3,0]).astype(int)+20
    return q,f,kinds,t[0].reshape(-1,3,2),1.-t[4,:,1].reshape(-1,3)


def bolt(m,y,z,x,r=12,length=25):
    m.turned(y,z,[(x,r*.72),(x+3,r),(x+length,r)],BOLT,n=6)


def frame(m):
    l=m.level
    m.feature="Carrier"
    # Upright, latch, swing bar, knuckle and a short sleeve under the centre of the rim.
    m.panel(OFFSET,1065,[(-2806,99,320,14),(-2752,99,320,14),(-2712,82,310,10)],STEELWORK,n=1)
    m.panel(155,972,[(-2816,1280,77,11),(-2780,1280,77,11),(-2711,1273,70,9)],STEELWORK,n=1)
    m.turned(OFFSET,HUB,[(-3133,74),(-3091,80),(-2892,83),(-2781,85)],BLACK,n=(16,10,6)[l])
    for y in (778,-461):
        m.panel(y,950,[(-2827,115,153,18),(-2790,124,157,21),(-2678,123,157,19)],STEELWORK,n=1)
        if l<2:
            m.pipe([(-2818,y,895),(-2818,y,1042)],33,STRIP)
            if not l:
                for z in (902,1028):m.pipe([(-2818,y,z-9),(-2818,y,z+9)],39,EDGE)
    # Chipped enamel fleet number, recessed into the lip above the bumper.
    m.panel(-707,972,[(-2745,286,153,14),(-2701,297,163,16)],STRIP,n=1)
    m.panel(-707,972,[(-2756,263,131,9),(-2741,270,136,12)],MARK,n=1)
    if not l:
        for y in (-816,-598):bolt(m,y,972,-2764,8,14)
    if l==0:
        for y in (668,-361):
            for z in (956,988):bolt(m,y,z,-2832,11)
        # Bolt-on pulls down either side of the rear split.
        for side in (1,-1):
            y=side*104
            m.panel(y,1523,[(-2368,92,178,13),(-2280,92,178,13)],STRIP,n=1)
            m.pipe([(-2349,y,1459),(-2391,y,1467),(-2405,y,1480),
                    (-2405,y,1566),(-2391,y,1583),(-2349,y,1588)],10,EDGE,n=7)
            for z in (1458,1588):bolt(m,y+24,z,-2375,7,13)


def shelf(m):
    l=m.level
    m.feature="Basket"
    m.panel(BAG,1174,[(-2792,492,32,8),(-2775,505,47,10),(-2380,505,47,10)],STEELWORK,n=1)
    for y in (BAG-202,BAG+202):
        m.panel(y,1296,[(-2464,49,334,8),(-2320,49,334,8)],STRIP,n=1)
    if l<2:
        m.pipe([(-2441,BAG-228,1190),(-2662,BAG-239,1331),(-2747,BAG-228,1326),
                (-2786,BAG-203,1319),(-2790,BAG-173,1316),(-2792,BAG+156,1316),
                (-2789,BAG+199,1325),(-2753,BAG+229,1332),(-2670,BAG+238,1332),
                (-2444,BAG+210,1187)],11,STEELWORK)
        for y in (BAG-166,BAG+166):
            m.pipe([(-2781,y,1174),(-2793,y,1317)],10,EDGE)
            if not l:bolt(m,y,1174,-2804,12)


def lamps(m):
    l=m.level
    for s in (-1,1):
        m.feature="Lamps"
        for center,colour in zip(LAMP,(AMBER,RED)):
            y=s*center
            if l<2:
                m.turned(y,1224,[(-2700,47),(-2691,54),(-2678,56),(-2644,53)],BLACK)
                m.turned(y,1224,[(-2712,16),(-2711,32),(-2704,43),(-2690,46)],colour)
                if not l:
                    for dz in (44,-44):
                        bolt(m,y,1224+dz,-2708,5,15)
            else:m.turned(y,1224,[(-2705,48),(-2654,48)],colour)
        m.feature="Flaps"
        # Soft lower edge, rigid clamping strip and pressed fasteners.
        y=s*1013
        strips=[]
        curve=[(155,-2232,129),(169,-2236,158),(191,-2238,177),(268,-2224,183),
               (353,-2202,183),(495,-2184,184),(687,-2181,184)]
        for z,x,width in curve[::2] if l else curve:
            a=[]
            for u,v in [(1,-1),(1,1),(-1,1),(-1,-1)]:
                curl=max(0,(410-z)/255)
                a.append((x+u*9+s*v*(z-690)*.049-(s+v)*curl*13,
                          y+v*width+s*curl*9,z+v*7*s+curl*(12*s+v*6)))
            strips.append(np.asarray(a))
        m.profile(strips,FLAP)
        if l==0:
            for v in (-.71,-.46,-.21,.04,.29,.54,.79):
                rib=[]
                for z,x,width in curve[2:6]:
                    curl=max(0,(410-z)/255)
                    rib.append((x-10+s*v*(z-690)*.049-(s+v)*curl*13,
                                y+v*width+s*curl*9,z+v*7*s+curl*(12*s+v*6)))
                m.pipe(rib,5.5,FLAP,n=6)
        if l<2:
            m.panel(y,556,[(-2214,355,53,7),(-2146,357,56,8)],STEELWORK,n=1)
            if not l:
                for k in (-146,-47,47,146):bolt(m,y+k,556,-2226,10,15)


def cloth(lod):
    b=Bundle(lod)
    case(b,0,0,212,137,340,"drill",1.62)
    # Fit the reduced webbing on the same surface as the coarse cloth.
    p=np.asarray(b.points)
    f=np.asarray([t for t,_,_ in b.faces])
    if lod:
        labels=np.asarray(b.labels)
        body=p[f[labels[f[:,0]]=="holdall"]]
        for ids in np.split(np.flatnonzero(labels=="webbing"),2):
            p[ids]=strap(body,p[ids],lod)
    q=np.stack((-2599-p[:,2],BAG-p[:,0],p[:,1]-2404+1187),axis=1)
    tag=np.array([CLOTH+list(SWATCH).index(s) for s in b.swatches])
    chart=np.asarray([uv for _,uv,_ in b.faces])
    return q,f,tag,chart,np.ones((len(f),3))


def assembly(lod):
    m=BodyTrim(lod)
    frame(m)
    shelf(m)
    lamps(m)
    p=np.asarray(m.points)
    f=np.array(m.tris)
    tx=np.zeros((len(f),3,2))
    for i,tri in enumerate(p[f]):
        n=np.cross(tri[1]-tri[0],tri[2]-tri[0])
        a=abs(n).argmax()
        tx[i]=np.delete(tri,a,axis=1)*.001
        tx[i,:,0]*=np.sign(n[a])*(-1 if a==1 else 1)
    pieces=[(p,f,np.asarray(m.tags,int),tx,np.ones((len(f),3))),spare(lod),cloth(lod)]
    start=0
    triangles=[]
    for vertices,t,*_ in pieces:
        triangles.append(t+start)
        start+=len(vertices)
    return (np.concatenate([g[0] for g in pieces]),np.concatenate(triangles),
            *[np.concatenate([g[i] for g in pieces]) for i in (2,3,4)])
