"""Rounded exterior fittings for the parked transport, in millimetres."""
from math import pi,cos,sin
from collections import Counter
import numpy as np

# Linear colour, roughness, metalness and finish id in the interior slot.
# Radiator texture and lenses are evaluated in their own local coordinates.
FINISH={
    "rubber":((.022,.025,.023),.78,.01,1),
    "edge":((.057,.061,.051),.55,.08,1),
    "lip":((.108,.108,.083),.54,.18,1),
    "fender":((.114,.107,.077),.68,.08,1),
    "rail":((.139,.132,.102),.47,.36,1),
    "recess":((.009,.012,.011),.74,.14,1),
    "mesh":((.045,.047,.045),.72,.28,2),
    "glass":((.31,.319,.29),.122,.28,3),
    "signal":((.43,.112,.013),.23,.12,4),
    "alloy":((.282,.278,.231),.38,.62,1),
    "mirror":((.16,.18,.209),.075,.72,5),
    "stud":((.095,.094,.082),.33,.45,1),
}


def unit(x):
    return x/np.linalg.norm(x)


def rounded(x,y,z,w,h,r,n,slope=0.):
    if not (0<r<min(w,h)*.5):
        raise ValueError((w,h,r))
    points=[]
    for i,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for j in range(n+1):
            a=(i+j/n)*pi*.5
            dy=u*(w*.5-r)+r*cos(a)
            dz=v*(h*.5-r)+r*sin(a)
            points.append((x+dy*slope,y+dy,z+dz))
    return np.array(points)


class Trim:
    def __init__(self,level):
        self.level=level
        self.points=[]
        self.tris=[]
        self.tags=[]
        self.parts=Counter()
        self.feature=""
        self.shells=[]

    def validate(self):
        # An inward closed shell is hard to spot with two-sided materials.
        # Check each loft separately and verify that every edge is paired.
        triangles=np.asarray(self.tris)
        xyz=np.asarray(self.points)
        q=xyz[triangles]
        vectors=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
        if not np.isfinite(q).all() or np.linalg.norm(vectors,axis=1).min()<.1:
            raise ValueError("Thin triangle in trim")
        signed=np.sum(q[:,0]*vectors,axis=1)
        for start,end in self.shells:
            if signed[start:end].sum()<=0:
                raise ValueError(("Inward shell",start,self.tags[start]))
        if not set(self.tags)<=set(FINISH):
            raise ValueError("Unknown finish")
        edges=Counter((i,j) for t in self.tris for i,j in zip(t,t[1:]+t[:1]))
        if not all(n==1 and edges[(j,i)]==1 for (i,j),n in edges.items()):
            raise ValueError("Open trim")
        return self

    def profile(self,bands,coats,loop=False):
        """Join rings along the depth of a pressed sheet or turned housing."""
        first=len(self.tris)
        width=len(bands[0])
        if isinstance(coats,str):
            coats=[coats]*len(bands)
        start=len(self.points)
        rings=[]
        for q in bands:
            if len(q)!=width:raise ValueError("Ring mismatch")
            ring=list(range(len(self.points),len(self.points)+width))
            rings.append(ring)
            self.points.extend(q)
        def add(face,mat):
            self.parts[self.feature]+=1
            self.tris.append(face)
            self.tags.append(mat)
        for j in range(len(bands) if loop else len(bands)-1):
            a,b=rings[j],rings[(j+1)%len(bands)]
            for i in range(width):
                add((a[i-1],a[i],b[i]),coats[j])
                add((a[i-1],b[i],b[i-1]),coats[j])
        if not loop:
            for ring,q,mat in ((rings[0][::-1],bands[0],coats[0]),(rings[-1],bands[-1],coats[-1])):
                centre=len(self.points)
                self.points.append(np.mean(q,axis=0))
                for i in range(width):
                    add((centre,ring[i-1],ring[i]),mat)
        self.shells.append((first,len(self.tris)))
        return start

    def panel(self,y,z,rows,colors,n=None,slope=0.,loop=False):
        if n is None:n=(3,2,1)[self.level]
        return self.profile([rounded(x,y,z,w,h,r,n,slope) for x,w,h,r in rows],colors,loop)

    def turned(self,y,z,rows,colors,n=None,loop=False):
        if not n:n=(28,16,8)[self.level]
        def ring(x,r):
            return np.array([(x,y+r*cos(2*pi*i/n),z+r*sin(2*pi*i/n)) for i in range(n)])
        self.profile([ring(x,r) for x,r in rows],colors,loop)

    def pipe(self,path,r,mat,n=None):
        if not n:n=(10,6,4)[self.level]
        bands=[]
        side=np.array([1.,0.,0.])
        for j,p in enumerate(path):
            d=unit(np.subtract(path[min(j+1,len(path)-1)],path[max(0,j-1)]))
            v=unit(np.cross(d,side))
            side=np.cross(v,d)
            bands.append([p+r*(cos(2*pi*i/n)*side+sin(2*pi*i/n)*v) for i in range(n)])
        self.profile(bands,mat)


def grille(m):
    l=m.level
    m.feature="grille"
    # A black return between the curved bezel and the recessed radiator.
    edge=[(2644,1272,391,77),(2730,1272,391,77),(2757,1249,374,72),
          (2765,1228,352,61),(2764,1158,299,43),(2751,1138,283,37),(2736,1121,270,36)]
    if l==2:
        m.panel(0,1108,[edge[0],edge[2],edge[4],edge[-1]],["edge","lip","rubber","mesh"])
    else:
        m.panel(0,1108,edge,["rubber","edge","lip","rail","edge","rubber","mesh"],n=5 if not l else 2)
    # The original chassis ends at x=2730. Keep the radiator in front of it.
    for i in (-2,-1,0,1,2):
        span=1076 if abs(i)==2 else 1126
        rows=[(2734,span,13,5),(2762,span,16,6),(2769,span-8,9,4)]
        if l==2 and abs(i)==1:continue
        m.panel(0,1108+52*i,rows[:2] if l else rows,["edge","rail","lip"],n=1)
    if l<2:
        for y in (-364,364):
            m.panel(y,1108,[(2734,20,272,7),(2754,17,267,6)],"rubber",n=1)
    if not l:
        for y in (-545,-315,317,545):
            for z in (944,1272):
                m.turned(y,z,[(2762,6),(2767,6),(2768,4)],"stud",n=6)


def lamps(m,s):
    l=m.level
    m.feature="lamp"
    y,z=810*s,1104
    back=[(2516,394,278,67),(2640,399,281,67),(2687,391,267,58),(2699,369,240,51)]
    m.panel(837*s,z,back if l<2 else [back[0],back[2]],["edge","lip","edge","rubber"],slope=-.117*s)
    # Nested rings follow the bowl into a narrow seal and a crowned lens.
    rows=[(2659,114),(2706,114),(2717,109),(2721,101),(2720,93),(2713,90),
          (2716,86),(2724,81),(2727,55),(2729,21)]
    if l==0:
        m.turned(y,z,rows,["edge","lip","lip","edge","rubber","alloy","glass","glass","glass","glass"],n=36)
    elif l==1:
        m.turned(y,z,[rows[i] for i in (0,1,3,4,6,8)],["edge","lip","edge","alloy","glass","glass"])
    else:
        m.turned(y,z,[rows[i] for i in (0,2,6,8)],["edge","lip","glass","glass"])
    side=[(2634,78,199,28),(2689,78,199,28),(2697,65,186,22),(2701,53,170,20),(2705,41,150,15)]
    m.panel(966*s,z,side if l<2 else [side[0],side[2],side[-1]],"signal" if l==2 else
            ["edge","rubber","signal","signal","signal"],n=(3,2,1)[l],slope=-.161*s)
    if l==0:
        for dy in (-107,104):
            for dz in (-93,93):
                m.turned(y+s*dy,z+dz,[(2673,6.2),(2718-.117*dy,6.2),(2720-.117*dy,5)],"stud",n=7)


def mirror(m,s):
    m.feature="mirror"
    l=m.level
    # A tapered polymer back. Both rear-facing panes sit within the lip.
    centre=1172*s
    k=s*.235
    rows=[(683,188,248,36),(688,203,266,41),(715,208,272,43),
          (757,203,262,45),(793,176,230,46),(810,127,178,40),(817,59,117,26)]
    m.panel(centre,1988,rows if not l else [rows[i] for i in ((0,2,4,5) if l==1 else (0,2,4))],
            ["rubber","edge","edge","edge","edge","edge","edge"],slope=k)
    if l<2:
        for z,h in ((2020,170),(1896,61)):
            m.panel(centre,z,[(673,165,h,18),(676,174,h+6,20),(692,177,h+11,22)],
                    ["mirror","rubber","rubber"],n=2,slope=k)
        m.panel(s*1010,1773,[(555,74,107,17),(657,75,108,18),(675,59,91,17)],"edge",n=2)
    mount=(592,s*949,1765) if l==2 else (613,s*949,1781)
    m.pipe([mount,(654,s*1083,1769),(686,s*1161,1788),
            (714,s*1177,1811),(738,s*1173,1883)],23 if not l else 27,"rubber")
    if l<2:
        m.pipe([(614,s*960,1941),(641,s*1044,1946),(748,s*1129,1993)],16,"edge")
    if l==0:
        m.panel(centre,1988,[(691,209,272,41),(697,211,274,42),(701,209,272,42)],"rubber",n=3,slope=k)


def fenders(m,s,axle):
    m.feature="fender"
    # Same centre as the retained wheel. Arc includes an inner return,
    # a rolled outer lip and the flat undersurface above the tread.
    profile=[(971,604),(1015,635),(1136,646),(1193,641),(1215,630),
             (1228,611),(1225,591),(1216,582),(1183,580),(976,583)]
    l=m.level
    idx=[list(range(10)),[0,1,3,5,7,9],[0,2,5,8,9]][l]
    cross=[profile[i] for i in idx]
    rows=[]
    for a in np.linspace(.137,pi-.137,(35,21,13)[l]):
        q=np.array([(axle+r*cos(a),s*y,524+r*sin(a)) for y,r in cross])
        rows.append(q if s>0 else q[::-1])
    m.profile(rows,"fender")
    if l==0:
        for angle in np.linspace(.36,pi-.36,7):
            x=axle+612*cos(angle)
            z=524+612*sin(angle)
            m.pipe([(x,1218*s,z),(x,1231*s,z)],7.5,"stud",6)


def bumper(m):
    m.feature="bumper"
    l=m.level
    shell=[(2620,2056,183,35),(2720,2116,208,46),(2784,2080,202,36),
           (2806,2012,176,25),(2812,1970,149,23)]
    m.panel(0,761,shell if l<2 else [shell[0],shell[2],shell[-1]],"fender",n=(4,2,1)[l])
    # Narrow recessed step with a dark inner wall and a bright rolled edge.
    inset=[(2802,883,126,26),(2822,876,124,25),(2825,850,110,23),(2822,812,83,20),
           (2816,800,74,17)]
    if l==2:
        m.panel(0,757,[inset[0],inset[-1]],"rubber",n=1)
    else:
        m.panel(0,757,inset,["edge","rail","edge","rubber","recess"],n=2)
        m.panel(0,752,[(2812,629,28,10),(2824,602,19,7)],"edge",n=1)
    for s in (-1,1):
        # Two raised rubber pads and a curved corner cap.
        pad=[(2720,149,216,24),(2806,147,225,26),(2826,128,220,24),(2837,95,208,19)]
        m.panel(s*562,771,pad if l<2 else [pad[0],pad[-1]],"rubber",n=2 if l==0 else 1)
        cap=[(2679,185,177,37),(2739,184,216,41),(2799,168,194,40),(2817,134,156,32)]
        m.panel(s*990,758,cap if l<2 else [cap[0],cap[2]],"edge",n=2 if l==0 else 1,slope=-.135*s)
        if l<2:
            for y in (689,856):
                for z in (719,805):
                    m.turned(y*s,z,[(2806,13),(2819,13),(2822,10)],["edge","stud","stud"],n=6)
        if not l:
            for z in (734,761,788,815):
                m.panel(s*562,z,[(2833,92,14,6),(2839,83,10,4)],"edge",n=1)


def make(level):
    m=Trim(level)
    grille(m)
    bumper(m)
    for s in (-1,1):
        lamps(m,s)
        mirror(m,s)
        for axle in (1690,-1530):
            fenders(m,s,axle)
    return m.validate()
