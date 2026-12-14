"""Original four-wheel set for the parked cab. Metres at export, millimetres here."""
import math
from collections import Counter
import numpy as np

AXLES=(-1530,1690)
HEIGHT=523
ROLL=525
TRACK=1028
# Each row is a fraction around the tyre section, axial offset from its
# centreline and radius. Start inside the rim, end on the inner bead.
CASING=np.array([
    (0,118,296),(.033,171,335),(.06,178,351),(.093,187,382),(.132,191,412),
    (.172,188,449),(.205,180,473),(.243,166,496),(.268,153,510),
    (.298,133,519),(.366,90,523),(.5,0,525),(.634,-90,523),
    (.702,-133,519),(.732,-153,510),(.757,-166,496),(.795,-180,473),
    (.868,-191,412),(.94,-178,351),(1,-118,296)
])
# Radius, outer face coordinate relative to centreline, occlusion factor.
# A separate recessed dark surface shows through the pierced steel.
DISH=[
    (72,137,.54),(92,146,.84),(107,151,.98),(152,151,.97),
    (166,146,.81),(183,120,.69),(198,106,.64),(209,103,.69),
    (259,109,.79),(274,124,.75),(285,145,.73),(293,163,.89),
    (305,169,1.),(319,167,.95),(326,157,.93),(323,143,.67),
    (301,131,.54),(286,103,.42),(266,87,.37),(209,81,.3),
    (177,94,.39),(141,102,.42),(72,97,.34)
]
CAP=[(0,198,.85),(59,198,.94),(71,194,1.),(76,184,.97),
     (78,158,.84),(91,156,.79),(96,149,.68),(97,123,.55),(0,123,.4)]
BOLT=[(0,178,.88),(13,178,.92),(17,174,1.),(17,157,.85),
      (23,156,.92),(24,151,.74),(22,146,.52),(0,146,.47)]
BACK=[(0,45,.41),(278,45,.3),(296,40,.35),(312,-126,.42),
      (302,-158,.6),(90,-149,.45),(0,-156,.46)]
RUBBER,PAINT,STEEL,SHADOW=1,2,3,4


def selected(profile,rows):
    return [profile[k] for k in rows]


class Wheel:
    def __init__(self,lod,axle,side):
        self.lod=lod
        self.side=side
        self.axle=axle
        self.points=[]
        self.faces=[]
        self.uv=[]
        self.kinds=[]
        self.light=[]
        self.offset=(.037 if axle>0 else .168)+(.209 if side>0 else .0)
        self.parts=Counter()

    def ring(self,r,y,n,centre=(0,0),shift=0.,tyre=None):
        ring=[]
        for j in range(n if r else 1):
            u=j/n
            t=math.tau*(u+self.offset+shift)
            py,pr=y,r
            if tyre is not None and self.lod==0:
                # The shoulder notches align with the negative spaces in the bake.
                strength=max(0.,1.-abs(abs(tyre-.5)-.218)/.069)
                cut=(j%2==0) if tyre<.5 else (j%2==1)
                if cut:
                    py-=math.copysign(5.8*strength,y)
                    pr-=6.0*strength
            pos=[self.axle+centre[0]+pr*math.cos(t),self.side*(TRACK+py),
                 HEIGHT+self.side*(centre[1]+pr*math.sin(t))]
            ring.append(len(self.points))
            self.points.append(pos)
        return ring

    def tri(self,ids,coords,kind,shade):
        if len(set(ids))!=3:return
        self.faces.append(ids)
        self.uv.extend(coords)
        self.kinds.append(kind)
        self.light.extend(shade)
        self.parts[kind]+=1

    def quad(self,ids,tex,kind,light):
        for a,b,c in ((0,1,2),(2,3,0)):
            self.tri([ids[a],ids[b],ids[c]],[tex[a],tex[b],tex[c]],kind,
                     [light[a],light[b],light[c]])

    def lathe(self,profile,n,kind,centre=(0,0),shift=0.,pierce=False):
        tyre=kind==RUBBER
        if tyre:
            rings=[self.ring(r,y,n,tyre=v) for v,y,r in profile]
            value=[(v,1.) for v,y,r in profile]
        else:
            rings=[self.ring(r,y,n,centre,shift) for r,y,a in profile]
            value=[(i/len(profile),a) for i,(_,_,a) in enumerate(profile)]
        # Connect the annulus on the hidden face, or fan to a central point.
        stop=len(profile)-int(len(rings[0])==1)
        if pierce:
            inner,outer,outer_back,inner_back,period,stop_cut=((7,8,18,19,6,4),(3,4,8,9,4,3))[self.lod]
        edges=Counter()
        for i in range(stop):
            other=(i+1)%len(profile)
            a,b=rings[i],rings[other]
            va,la=value[i]
            vb,lb=value[other]
            if other==0:vb=1.035
            for j in range(n):
                if pierce and i in (inner,outer_back) and 1<=j%period<stop_cut:
                    continue
                p=j/n
                q=(j+1)/n
                ids=[a[j%len(a)],a[(j+1)%len(a)],b[(j+1)%len(b)],b[j%len(b)]]
                if pierce:
                    for s,t in zip(ids,ids[1:]+ids[:1]):edges[s,t]+=1
                self.quad(ids,[(p,va),(q,va),(q,vb),(p,vb)],kind,[la,la,lb,lb])
        if pierce:
            # Shape the aperture corners and roll each edge into the recess.
            opposite={inner:outer,outer:inner,outer_back:inner_back,inner_back:outer_back}
            for i in opposite:
                for j in range(n):
                    if j%period not in (1,stop_cut):continue
                    index=rings[i][j]
                    near=rings[opposite[i]][j]
                    self.points[index]=(.82*np.array(self.points[index])+.18*np.array(self.points[near])).tolist()
            match={s:t for i,k in ((inner,inner_back),(outer,outer_back)) for s,t in zip(rings[i],rings[k])}
            roll={}
            if not self.lod:
                for j in range(0,n,period):
                    loop=[rings[i][k] for i in (inner,outer) for k in range(j+1,j+stop_cut+1)]
                    centre_point=np.mean([self.points[k] for k in loop],axis=0)
                    centre_point[1]-=self.side*24.
                    for k in loop:
                        roll[k]=len(self.points)
                        self.points.append((.825*np.array(self.points[k])+.175*centre_point).tolist())
            for (s,t),count in edges.items():
                if edges[t,s]==count or s not in match or t not in match:continue
                square=[(0,0),(1,0),(1,1),(0,1)]
                if roll:
                    self.quad([t,s,roll[s],roll[t]],square,PAINT,[1.,1.,.83,.83])
                self.quad([roll.get(t,t),roll.get(s,s),match[s],match[t]],square,PAINT,[.62,.62,.25,.25])

    def build(self):
        l=self.lod
        self.lathe(selected(CASING,(range(20),[0,1,4,6,8,10,11,12,14,16,17,19],[0,4,8,11,14,17,19])[l]),
                   (80,40,16)[l],RUBBER)
        if l==2:
            # The lip, centre and dark backing form a single stamped profile.
            # Retain the tyre circumference and its 16 ground contact samples.
            self.lathe([(0,189,.96),(138,154,1.),(222,119,.94),(318,166,1.),
                        (306,-149,.39),(0,-147,.32)],12,PAINT)
            return self
        self.lathe(selected(DISH,(range(23),[0,2,4,7,8,11,13,15,18,19,22])[l]),
                   (48,32)[l],PAINT,pierce=True)
        self.lathe(selected(BACK,(range(7),[0,1,3,5,6])[l]),(20,16)[l],SHADOW)
        self.lathe(selected(CAP,(range(9),[0,2,4,6,8])[l]),(24,16)[l],STEEL)
        for j in range(8):
            t=math.tau*(j/8+self.offset-.01)
            centre=(129*math.cos(t),129*math.sin(t))
            self.lathe(selected(BOLT,(range(8),[0,2,5,7])[l]),6,STEEL,centre,j*.005)
        return self

    def arrays(self):
        p=np.array(self.points)*.001
        f=np.array(self.faces)
        chart=np.array(self.uv)
        chart[:,1]=1.-chart[:,1]
        uv=np.zeros((5,len(chart),2))
        uv[0]=chart
        uv[1]=np.array([self.axle,HEIGHT])*.001
        uv[2,:,0]=ROLL*.001
        uv[3]=p[f.ravel()][:,[0,2]]
        uv[4,:,0]=np.repeat(self.kinds,3)
        if self.lod==2:
            # Reserve one code and a quarter of its range for a continuous
            # angular coordinate. Only the simplified rolled disc uses it.
            disc=uv[4,:,0]==PAINT
            uv[4,disc,0]=5.+chart[disc,0]*.25
        uv[4,:,1]=1.-np.asarray(self.light)
        return p,f,uv
