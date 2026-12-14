"""The north-west room fails first. Heights follow masonry courses at each face."""
from math import ceil,sin
from random import Random
from home_mesh import mul
from rose_house import House,PEACH,IVORY,openings,reveal
from rose_roof import porch
from variation import seed
from fall_render import fracture

# u follows each surveyed face. Upper and lower returns fail at different
# lengths. Only the last state cuts through the single-storey rear wing.
LIMITS={
  1:{2:((0,10),(10.9,6.2),(11.44,5.72),(12,5.63)),
     3:((0,5.63),(.53,5.41),(1.62,5.36),(2.52,8.42),(3,10))},
  2:{2:((0,10),(7,6.25),(7.7,5.67),(8.58,4.44),(9.27,3.87),(10.43,3.14),(12,2.65)),
     3:((0,2.65),(.87,2.74),(2.04,3.42),(2.73,4.18),(3.27,6.02),(4.35,7.52),(5.39,9.5))},
  3:{0:((0,3.39),(1.13,3.13),(2.75,4.54),(4.4,5.12),(5.97,6.47),(12,9.)),
     2:((0,6.9),(2.5,6.28),(3.65,5.32),(4.43,3.11),(6.8,2.67),(7.87,1.96),
        (8.49,1.31),(9.4,.73),(10.4,1.06),(12,.62)),
     3:((0,.62),(2.31,1.32),(3.05,2.45),(3.7,2.93),(5.42,3.19),(6.7,3.72),(8,3.39))},
  4:{0:((0,1.35),(1.83,.77),(3.39,1.48),(4.3,2.8),(5.68,3.03),(7.18,1.53),
        (9.49,1.26),(12,2.9)),
     1:((0,2.9),(1.64,3.67),(3.04,4.21),(5.1,2.38),(7.15,1.77),(8,1.23)),
     2:((0,1.23),(1.54,.81),(2.84,1.56),(4.38,.64),(5.74,1.73),(7.38,1.13),(9.39,.46),(12,.52)),
     3:((0,.52),(1.65,.98),(2.95,1.49),(4.22,1.04),(4.81,.32),(6.14,.98),(7.23,.83),(8,1.35)),
     4:((0,3.11),(1.73,2.41),(2.7,1.06),(4.46,.73),(6.3,1.34),(8,2.34)),
     5:((0,2.34),(1.91,2.75),(3.06,3.19),(4.86,1.35),(6,1.1)),
     6:((0,1.1),(1.48,1.08),(3.24,.49),(5.78,1.19),(8,1.23))}}
BROKEN=((),(52,40),(52,40,39,36,50,53,55),(52,40,39,36,50,53,55,51,54,38,33,2,5,6),
        tuple(range(112)))


def line(points,x):
    for (a,b),(c,d) in zip(points,points[1:]):
        if x<=c:
            return b+(d-b)*(x-a)/(c-a)
    return points[-1][1]


def remains(stage,i,u):
    # Damage can only remove material. The same address, wall and column
    # supply the uneven bond at every stage.
    value=min([line(S[i],u) for k,S in LIMITS.items() if k<=stage and i in S]+[15.])
    if value>10.:
        return value
    rng=Random(seed(f"greybox_01/village_house_4/{i}",f"joint/{int(u/.217)}"))
    return max(.24,round((value+rng.uniform(-.127,.131))/.077)*.077)


class Loss(House):
    def __init__(self,doc,stage):
        if stage not in range(5):
            raise ValueError(stage)
        super().__init__(doc)
        self.stage=stage
        self.loss={}
        self.profiles={}
        self.glass_out=False
        self.keys=[]
        self.skin=0
        self.areas={}
        self.exposed=dict(Lime=0.,Mineral=0.,Brick=0.)

    def face(self,ids,mat,tint):
        # Keep a surviving window's number even when its neighbours are gone.
        if "/box/" in self.tag or (self.glass_out and "/glass/" in self.tag):
            return
        self.keys.append(self.tag)
        super().face(ids,mat,tint)

    def stream(self,group):
        return Random(seed(self.doc["address"],group))


def profile(m,i):
    w=m.rows[i]
    span=w["span"]
    depth=.38 if i<4 else .25
    left=depth if i in (0,2) else 0.
    right=span-depth if i in (0,2,4,6) else span
    stops={left,right,span*.5}
    for op in openings(w):
        stops.update(op.rect()[:2])
    # Preserve long wall planes away from a break. Shorter columns form the
    # broken edge and their tops follow the actual rake on undamaged sections.
    if i in LIMITS.get(m.stage,{}):
        for j in range(1,ceil(span/.217)):
            x=.217*j
            if left<x<right and min(abs(x-k) for k in stops)>.043:
                stops.add(x)
    xs=sorted(stops)
    result=[]
    for a,b in zip(xs,xs[1:]):
        natural=[line(w["top"],v) for v in (a,b)]
        cap=remains(m.stage,i,(a+b)*.5)
        result.append((a,b,min(natural[0],cap),min(natural[1],cap),cap<max(natural)))
    return result


def wall(m,i):
    cols=profile(m,i)
    m.profiles[i]=cols
    thick=.38 if i<4 else .25
    colour=mul(PEACH,(.948,.924,1.,1.)[i]) if i<4 else (.536,.472,.363)
    windows=openings(m.rows[i])
    windows=list(windows)
    holes=[o.rect() for o in windows]
    rng=m.stream(f"bricks/{i}")
    surface=0.
    def minimum(l,r):
        return min(min(ta,tb) for a,b,ta,tb,_ in cols if a<r and b>l)
    for a,b,ta,tb,broken in cols:
        mid=(a+b)*.5
        cut=sorted((c,d) for l,r,c,d in holes if l<mid<r)
        m.begin(i,"render")
        bottom=-.14
        for low,high in cut+[(15.,15.)]:
            left,right=min(ta,low),min(tb,low)
            if min(left,right)-bottom>.006:
                top=min(left,right)
                # Give a torn edge actual brick depth, thinning the remaining
                # outer layer by one to five courses at the top.
                exposed=broken and max(left,right)>=max(ta,tb)-.001
                drop=min(top-bottom-.006,rng.randint(1,5)*.077) if exposed else 0.
                if drop>.008:
                    left=right=top-drop
                else:
                    drop=0.
                if not fracture(m,i,a,b,bottom,left,right,thick,colour):
                    m.wall_prism([(a,bottom),(b,bottom),(b,right),(a,left)],-thick,0,"Lime",colour)
                surface+=(b-a)*((left+right)*.5-bottom)
                if drop:
                    m.begin(i,"broken bond")
                    n=max(1,round(drop/.077))
                    m.board(mid,top-drop*.5,-thick*.5,b-a,drop+.006,thick-.052,"Mineral",(.243,.178,.128))
                    for j in range(n):
                        count=max(1,round((b-a)/.229))
                        for k in range(count):
                            w=(b-a)/count
                            m.board(a+(k+.5)*w,top-drop+(j+.5)*drop/n,-thick*.5+rng.uniform(-.017,.008),
                                    w-.011,drop/n*.912,thick+rng.uniform(-.013,.019),"Brick",
                                    mul((.382,.172,.091),rng.uniform(.61,1.34)))
                    surface+=drop*(b-a)
                    m.begin(i,"render")
            if high>=min(ta,tb):
                break
            bottom=high
    m.areas[i]=round(surface,4)
    m.begin(i,"plinth")
    for z,h,d in ((.253,.636,.046),(.585,.052,.074),(3.03,.098,.04),(3.103,.033,.067),
                  (5.65,.172,.061),(5.762,.059,.093)):
        if i>=4 and z>1:
            continue
        spans=[]
        for a,b,ta,tb,_ in cols:
            if (min(ta,tb)<z+h*.5 or any(l<(a+b)*.5<r and c<z+h*.5 and t>z-h*.5 for l,r,c,t in holes)):
                continue
            if spans and spans[-1][1]==a:
                spans[-1][1]=b
            else:
                spans.append([a,b])
        for a,b in spans:
            m.board((a+b)*.5,z,d*.41,b-a,h,d,"Lime" if z>1 else "Mineral",IVORY if z>1 else (.327,.292,.26))
    if i<4:
        for u in (.116,m.rows[i]["span"]-.116):
            top=min(5.588,minimum(max(cols[0][0],u-.11),max(cols[0][0]+.001,min(cols[-1][1],u+.11)))
                    if i in (1,3) else 5.588)
            if i==3 and u<1 and m.stage:
                top=min(top,(3.472,2.351,.762,.38)[m.stage-1])
            if top>1.12 and i in (1,3) and not (i==1 and u>6):
                m.board(u,(top+.576)/2,.009,.228,top-.576,.026,"Lime",IVORY)
    for k,o in enumerate(windows):
        num=i*16+k+1
        l,r,b,t=o.rect()
        if minimum(l-.119,r+.119)<t+.213 or (m.stage==4 and o.kind=="door"):
            m.loss[num]="removed"
            continue
        m.glass_out=num in BROKEN[m.stage] and o.kind!="door"
        reveal(m,i,o,k)
        if m.glass_out:
            m.loss[num]="broken"
            del m.panes[num]
            m.begin(i,f"shards/{num}")
            for x,s in ((l+.095,1),(r-.095,-1)):
                m.wall_prism([(x,b+.051),(x+s*.174,b+.051),(x+s*.061,b+.141),(x,b+.228)],
                             -.228,-.218,"Zinc",(.079,.105,.116))
        m.glass_out=False


def facade(m):
    for i in range(7):
        wall(m,i)
    if m.stage<4 and 49 not in m.loss and min(remains(m.stage,3,v) for v in (4.02,5.,6.))>3.108:
        porch(m)
