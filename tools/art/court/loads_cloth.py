"""Resample the authored cover and roll around the ADC shoulders. Rest dimensions in mm."""
from math import cos,sin,pi
from kit_cloth import Cloth,add,power,straps,satchel,belt
from pack_choices import roll,rain,KEYS,choose

CHOICES={v["load"]:v for v in choose(KEYS).values()}
NAMES=("roll","cover")
# LOD -> ring count, sides. Last row is the dense source for the cloth bake.
RES={"blanket":((20,18),(9,9),(4,5),(136,168)),
     "shroud":((25,29),(10,14),(5,7),(200,288))}
MAIN={"cover":"shroud","roll":"blanket"}


class Garment(Cloth):
    def __init__(self,kind,level):
        super().__init__(level)
        self.kind=kind
        self.surface=None
        self.start=None

    def pillow(self,label,sections,mat,n,warp=None,exponent=.59):
        if label not in RES:
            if self.level==2 or self.level==3:
                if label=="repair":
                    return
            if self.level==1 and label=="repair":
                sections=sections[::2]
                n=7
            return super().pillow(label,sections,mat,n,warp,exponent)
        count,sides=RES[label][self.level]
        self.start=len(self.faces)
        rings=[]
        # Keep the original UV seam angle through changes of detail level.
        for j in range(count):
            f=j*(len(sections)-1)/(count-1)
            k=min(int(f),len(sections)-2)
            z,x,y,w,d=[a+(b-a)*(f-k) for a,b in zip(sections[k],sections[k+1])]
            ring=[]
            for i in range(sides):
                angle=pi/n+i*2*pi/sides
                a,b=power(cos(angle),exponent),power(sin(angle),exponent)
                p=warp(x+w*a,y+d*b,z,a,b,j)
                if self.level==3:
                    # Wrinkle field at the elastic edges and the rolled cloth binding.
                    t=j/(count-1)
                    q=(sin(67*t+9*a+5*b)+.51*sin(142*t-7*a+b*13))*(.47+.79*(2*t-1)**4)
                    q+=.32*sin(31*angle+t*21)*sin(35*t+a*3)
                    p=add(p,(q*a,q*b,.2*q))
                ring.append(self.vertex(p,label))
            rings.append(ring)
        self.surface=rings
        self.connect(rings,mat,label)
        return rings

    def rail(self,label,path,d,mat="dark",n=5):
        if self.level==3 or self.level and label in ("selvage","cord","repair edge"):
            return
        if label=="selvage":
            path=path[::2]+path[-1:]
            n=4
        return super().rail(label,path,d,mat,n)

    def tape(self,label,path,width,height,mat="web",side=(1,0,0),n=6):
        if self.level==3 or self.level==2 and label in ("tie","slider","tag"):
            return
        if label in ("slider","tag") and self.level:
            return
        if label=="tie":
            path=path[::3 if self.level else 2]+path[-1:]
            if self.level:
                n=4
        return super().tape(label,path,width,height,mat,side,n)

    def bake_uv(self,index):
        ids,coords,_=self.faces[index]
        key=self.labels[ids[0]]
        # Main shell is wrapped horizontally. Avoid the end cap fans and the
        # other atlas islands. Give the straps and pouch their own dye weights.
        if self.start<=index<self.start+2*(len(self.surface)-1)*len(self.surface[0]):
            return [(.0625+.90625*(u*4-3-.059)/.882,.03125+.9375*(v*4-3-.059)/.882)
                    for u,v in coords]
        tag=.039 if key in ("shroud","blanket") else .019 if key in (
            "bag","lid","loops","cinch","lash","bellows","zip","tie","repair") else 0.
        return [(tag,.5)]*3


def make(kind,level):
    if level not in range(4) or kind not in NAMES:
        raise ValueError((kind,level))
    m=Garment(kind,level)
    if level!=3:
        straps(m)
    if kind=="roll":
        if level!=3:
            satchel(m)
        roll(m)
        # In the simplified bag the handle disappears. Set the roll into
        # the load and keep the attachment even in the last silhouette.
        dz=(5,19,43,5)[level]
        for i,label in enumerate(m.labels):
            if label in ("blanket","selvage","tie","slider"):
                m.points[i]=add(m.points[i],(0,0,-dz))
    else:
        rain(m)
    if level!=3:
        belt(m)
    return m
