"""Two authored rear gardens. Placement in metres, normalised to the plot pivot on export."""
from math import cos,sin,pi,hypot,exp
from random import Random
from home_mesh import Mesh,mul,add
from variation import seed
from sill_form import face
from allotment_crop import plants,litter,TAU
from allotment_survey import cells,surface,noise,inside


class Plot(Mesh):
    def __init__(self,rec):
        super().__init__(None)
        self.paint={}
        self.charts={}
        self.rec=rec
        self.cells=cells(rec["bed"])
        self.greens=rec["crop"]=="veg_brassica"
        self.sites=[]
        self.tree=rec["trees"][0]

    def rng(self,key):
        return Random(seed(self.rec["address"],key))

    def soil(self,x,y):
        if self.greens:
            along=x-567.11+.045*sin(1.38*y)
            ridge=(.5+.5*cos(TAU*along/.86))**1.6
            path=fade(abs(y-497.5)-.33,.48)
            edge=min(x-566,574-x,y-490,506-y)
            if x<568.24 and 499.7<y<502.26:
                path=0
        else:
            along=y-453.2+.095*sin(.961*x)+.036*sin(x*4.28)
            ridge=(.5+.5*cos(TAU*along/.773))**1.17
            path=fade(abs(x-566.4+.125*cos(1.7*y))-.228,.41)
            edge=min(x-560,574-x,y-452,466-y)
        broken=noise(x,y,.41,65)
        pocket=fade(hypot(x-self.tree[0],y-self.tree[1])-.54,.65)
        rim=fade(edge+.154+.49*(broken-.5),.88)
        body=path*rim*pocket
        ridge*=body
        mound=.012+.066*ridge+.026*body+(.019*broken+.016*noise(x,y,.199,13))*body
        z=surface(self.cells,x,y)+mound-(1.-rim)*.031
        value=(.37+.27*noise(x,y,2.3,44)+.32*broken)*(.61+.17*body+.18*ridge)
        return z,(*mul((.617,.494,.416),value),rim)

    def yard(self,x,y):
        # A hard-worn path bends toward the shed. The grocer's larger apron
        # turns through two tracks where the trailer stands.
        patch=noise(x,y,2.9,19)
        bits=noise(x,y,.92,25)
        if self.greens:
            centre=497+.0143*(x-553)**2
            d=abs(abs(y-centre)-.853)
            wheel=exp(-((d/.27)**2))
            turn=exp(-((abs(hypot(x-549,y-500)-5.72)/.374)**2))
            wear=max(wheel,turn)
            perimeter=min(x-544,564-x,y-490,512-y)
            shape=min(7.95-hypot(x-552,y-497),5.36-abs(y-496.7))
            shape=max(shape,3.4-hypot(x-556,y-501),
                      1.63-abs(y-496.7-.073*(x-554)),
                      3.97-hypot(x-547,y-505),1.06-abs(y-501.84+.076*(x-557)))
        else:
            centre=472.6+.14*(x-553)-.038*(x-553)**2
            wear=max(exp(-((abs(y-centre)/.512)**2)),
                     exp(-((abs(x-552.71+.038*(y-471)**2)/.334)**2)))
            perimeter=min(x-546,558-x,y-464,480-y)
            shape=max(5.75-hypot(x-551.87,y-471.81),2.86-hypot(x-554.51,y-474),
                      1.-abs(y-centre),1.22-abs(x-552.71+.038*(y-471)**2))
        ragged=1.55*(patch-.53)+.95*(bits-.4)+.58*(noise(x,y,.45,8)-.5)
        rim=fade(min(shape+ragged+.74,perimeter),1.95)
        damp=clamp(.15+.36*wear+.36*patch+.35*(bits-.5))
        z=.044-.014*wear+.008*(bits-.57)-.048*(1-rim)
        shade=(.63+.37*bits-.19*wear)*(.8+.45*patch)*(.39+.61*rim)*(1-.29*damp)
        return z,(*mul((.756,.612,.47),shade),rim)


def clamp(q):
    return min(1.,max(0.,q))


def fade(d,w):
    t=clamp(d/w)
    return t*t*(3.-2*t)


def ground(m,bed):
    m.section("ridges" if bed else "apron")
    if bed:
        x0=min(i for i,j in m.cells)*2
        y0=min(j for i,j in m.cells)*2
        x1=max(i for i,j in m.cells)*2+2
        y1=max(j for i,j in m.cells)*2+2
        step=14
        material="Dug"
        height=m.soil
    else:
        x0,y0=m.rec["yard"][0]
        x1,y1=m.rec["yard"][2]
        step=7
        material="Ballast"
        height=m.yard
    r=m.rng(material)
    w=(x1-x0)*step//2
    h=(y1-y0)*step//2
    last=[]
    for j in range(h+1):
        now=[]
        for i in range(w+1):
            # Keep every 2 m terrain corner and diagonal locked to the survey.
            fixed=(not i%step or not j%step or (i-j)%step==0)
            x=x0+(i+(0 if fixed else r.uniform(-.139,.139)))*2/step
            y=y0+(j+(0 if fixed else r.uniform(-.139,.139)))*2/step
            z,paint=height(x,y)
            n=len(m.points)
            m.paint[n]=paint
            m.points.append((x,y,z))
            now.append(n)
            if i and j:
                a,b,c,d=last[i-1],last[i],now[i],now[i-1]
                for ids in ((a,b,c),(a,c,d)):
                    if bed or any(m.points[v][2]>-.001 for v in ids):
                        m.face(ids,material,1.)
        last=now


def clod(m,r,x,y,z,scale,stone):
    # Irregular low clumps and embedded chips. Keep each foot below grade.
    t=r.random()*TAU
    u,v=scale,r.uniform(.42,.91)*scale
    h=r.uniform(.12,.35)*u
    base=(.66,.596,.482) if stone else (.245,.17,.118)
    colour=mul(base,r.uniform(.69,1.36))
    material="Ballast" if stone else "Dug"
    def vertex(dx,dy,dz,gain):
        k=len(m.points)
        m.points.append((x+dx*cos(t)-dy*sin(t),y+dx*sin(t)+dy*cos(t),z+dz))
        m.paint[k]=(*mul(colour,gain),1.)
        return k
    lower,upper=[],[]
    for j in range(5):
        a=(j+r.uniform(-.19,.19))*TAU/5
        dx,dy=u*cos(a),v*sin(a)
        lower.append(vertex(dx,dy,-.033,.42))
        upper.append(vertex(dx*.63,dy*.64,h*r.uniform(.3,.87),r.uniform(.73,1.19)))
    peak=vertex(u*r.uniform(-.25,.24),v*r.uniform(-.29,.29),h,1.03)
    for j in range(5):
        for ids in ((lower[j-1],lower[j],upper[j]),(lower[j-1],upper[j],upper[j-1]),
                    (upper[j-1],upper[j],peak)):
            m.face(ids,material,1.)


def tufts(m,r,x,y,z):
    for _ in range(r.randrange(5,10)):
        a=r.random()*TAU
        dx,dy=cos(a),sin(a)
        h=r.uniform(.049,.202)
        rad=r.uniform(.022,.142)
        w=r.uniform(.003,.0067)
        start=(x+dx*.027,y+dy*.027,z-.041)
        mid=(x+.44*dx*rad,y+.44*dy*rad,z+.69*h)
        tip=(x+dx*rad,y+dy*rad,z+h*(1.26-4*rad))
        c=mul(r.choice(((.121,.113,.036),(.17,.138,.061),(.082,.093,.039))),r.uniform(.57,1.34))
        left=(-w*dy,w*dx,0)
        face(m,(start,mid,add(mid,left),add(start,left)),"SillTint",mul(c,.57))
        face(m,(mid,tip,add(mid,left)),"SillTint",c)


def scatter(m):
    r=m.rng("surface")
    m.section("crumbs")
    cx=min(i for i,j in m.cells)*2
    cy=min(j for i,j in m.cells)*2
    dx=574-cx
    dy=16 if m.greens else 14
    for i in range(443 if m.greens else 834):
        x,y=cx+r.uniform(.14,dx-.14),cy+r.uniform(.12,dy-.12)
        z=m.soil(x,y)[0]
        clod(m,r,x,y,z,r.uniform(.028,.111),r.random()<.067)
    m.section("margins")
    for i in range(196):
        x,y=r.uniform(.02,dx-.02),r.uniform(.02,dy-.02)
        if i%2:
            x=r.choice((r.uniform(.04,.53),dx-r.uniform(.04,.51)))
        else:
            y=r.choice((r.uniform(.04,.58),dy-r.uniform(.04,.46)))
        x+=cx
        y+=cy
        tufts(m,r,x,y,m.soil(x,y)[0])
    m.section("windfall")
    for i in range(316):
        x0,y0=m.tree
        a=r.random()*TAU
        d=r.uniform(.11,2.81)
        x,y=x0+d*cos(a),y0+d*sin(a)
        if not(cx+.06<x<574-.06 and cy+.06<y<cy+dy-.06):
            continue
        colour=r.choice(((.214,.101,.021),(.12,.083,.025),(.094,.061,.023),(.233,.167,.044)))
        litter(m,f"{m.rec['address']}/{i}",x,y,m.soil(x,y)[0]+.008,1,colour)
    m.section("shingle")
    x0,y0=m.rec["yard"][0]
    x1,y1=m.rec["yard"][2]
    for i in range(1632):
        x,y=r.uniform(x0,x1),r.uniform(y0,y1)
        z=m.yard(x,y)[0]
        if z<0:
            continue
        if z<.023 and r.random()<.67:
            tufts(m,r,x,y,z)
        else:
            clod(m,r,x,y,z,r.uniform(.017,.048),True)


def build(rec):
    m=Plot(rec)
    ground(m,True)
    ground(m,False)
    scatter(m)
    if m.greens:
        m.sites=plants(m,rec,lambda x,y:m.soil(x,y)[0])
    else:
        m.section("old canes")
        r=m.rng("sticks")
        for i in range(23):
            x=561.33+(i%11)*1.117+r.uniform(-.17,.17)
            y=453.96+(i//11)*4.54+r.uniform(-.12,.12)
            z=m.soil(x,y)[0]
            if r.random()<.26 or hypot(x-m.tree[0],y-m.tree[1])<1.:
                continue
            stick=mul((.171,.098,.053),r.uniform(.54,1.135))
            tip=(x+r.uniform(-.131,.131),y+r.uniform(-.085,.066),z+r.uniform(.154,.412))
            m.tube((x,y,z-.093),tip,r.uniform(.012,.023),"Oak",stick,7)
            m.tube(tip,add(tip,(.007,.003,.019)),.011,"Oak",(.292,.239,.152),6)
    gx,gy=rec["gate"]
    # The apron falls below the turf at its ragged margins. Omit loose
    # samples there so the exported bounds match the rendered triangles.
    used=sorted({i for ids,*_ in m.faces for i in ids})
    lookup={i:k for k,i in enumerate(used)}
    m.points=[add(m.points[i],(-gx,-gy,0.)) for i in used]
    m.paint={lookup[i]:v for i,v in m.paint.items() if i in lookup}
    m.charts={lookup[i]:v for i,v in m.charts.items()}
    m.faces=[(tuple(lookup[i] for i in ids),*attr) for ids,*attr in m.faces]
    return m
