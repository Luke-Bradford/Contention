"""Keep the clay silhouette and individual breaks. Bake the uninterrupted runs of tile."""
from math import sin,ceil
import numpy as np
from PIL import Image
from pantile_kit import (HALF,WIDTH,GAUGE,COLS,ROWS,NORTH,SOUTH,cover,ridge,course,
                         CONTENTS,SITES,RUN,assess,tint,DARK,LATH)
from pantile_weather import SIZE,W,H,LEFT,TOP
from pantile_export import Surface

# From the pressed profile in pantile_kit.cover, measured across one tile.
ROLL=(0.,.166,.46,.689,.836,.935,1.)
RISE=(.004,0.,-.002,.004,.021,.026,.019)
SHADE=(.74,.98,1.,.91,.97,1.,.72)
FIELD=(1.,1.,1.)


def detailed(p,lod,state):
    # Unbroken areas have the same construction everywhere. Only a displaced
    # or fractured tile needs to leave the strip. A lost tile leaves a gap.
    if p.condition(state)!="set":
        return True
    return lod<2 and (p.row==ROWS-1 or (lod==0 and p.i in (0,COLS-1)))


def bands(items,lod,state):
    """Maximal uninterrupted intervals on each slope, merged across rows for the far mesh."""
    for side in (NORTH,SOUTH):
        pending={}
        for row in range(ROWS+1):
            intervals=[]
            start=None
            if row<ROWS:
                for i in range(COLS+1):
                    if i==COLS or detailed(items[side,row,i],lod,state):
                        if start is not None:
                            intervals.append((start,i))
                            start=None
                    elif start is None:
                        start=i
            for interval in tuple(pending):
                if interval not in intervals or lod<2:
                    yield side,*interval,pending.pop(interval),row
            for interval in intervals:
                pending.setdefault(interval,row)


def strip(mesh,side,i,j,start,stop,lod):
    # Exposed clay courses have a real leading lip at close range.
    a,b=i*WIDTH-HALF,j*WIDTH-HALF
    div=ceil((j-i)/(9,20,COLS)[lod])
    s0=start*GAUGE-(.004 if lod==0 else 0.)
    s1=stop*GAUGE+(.008 if lod==0 else 0.)
    if start==0:
        s0=.065
    h0,h1=(-.007,.012) if lod==0 else (.003,.003)
    for k in range(div):
        x,y=(a+(b-a)*n/div for n in (k,k+1))
        l,r=(x,s1,h1,1.),(y,s1,h1,1.)
        mesh.face(side,[(x,s0,h0,1.),(y,s0,h0,1.),r,l],FIELD)
        if lod==0 or stop==ROWS:
            # Darker firing at the lip. A vertical side gets its own UV chart.
            mesh.face(side,[l,r,(y,s1,h1-.022,.49),(x,s1,h1-.022,.49)],(.132,.04,.018))
    if lod==0:
        for x,reverse in ((a,False),(b,True)):
            f=[(x,s0,h0,.58),(x,s1,h1,.65),(x,s1,h1-.022,.34),(x,s0,h0-.022,.31)]
            mesh.face(side,f[::-1] if reverse else f,(.141,.049,.025))


def chart_fix(a):
    """Give thin vertical returns enough chart area to survive half precision."""
    total=0
    for name,scale in (("TEXCOORD_0",1.),("TEXCOORD_1",22.)):
        q=a[name].reshape(-1,4,2)
        def areas(uv):
            s,t,v=(uv[:,n]-uv[:,0] for n in (1,2,3))
            return np.stack([s[:,0]*t[:,1]-t[:,0]*s[:,1],t[:,0]*v[:,1]-v[:,0]*t[:,1]],axis=1)
        half=lambda f:f.astype("<f2").astype("<f4")
        thin=(np.min(np.abs(areas(half(q))),axis=1)==0)
        total+=int(thin.sum())
        inset=np.array([[-.0016,-.00085],[.0016,-.00085],[.0016,.00085],[-.0016,.00085]],np.float32)
        q[thin]=q[thin].mean(axis=1,keepdims=True)+scale*inset
        if np.any(areas(q)==0) or np.any(areas(half(q))==0):
            raise ValueError("Collapsed course chart")
    return total


def ends(x,row):
    # Work in strips across the grain. Stagger the break for each batten.
    gap=.186+.048*sin(row*12.138)
    off=.076*sin(x*15.1+row*7.121)
    return x+off-gap,x+off+gap


def timber(mesh,side,s,x,row,left,right,broken,lod):
    # Frayed ends form one continuous split profile, with a lighter raw end
    # face. The closest mesh keeps actual thickness where the felt shows.
    col=tint(LATH,.956+.21*sin(x+4*s))
    n=(9,4,1)[lod] if broken else (2 if lod==0 else 1)
    a,b=ends(x,row)
    def section(i):
        f=i/n
        t=s+.058*(f-.5)
        if not broken:
            return t,[(left,right)]
        splinter=.057*sin(i*33+row*3.41)+.024*sin(i*2.74+7*x)
        opposite=.041*sin(22*i-14*x)+.029*sin(row*3.27+i)
        return t,[(left,a+splinter),(b+opposite,right)]
    for i in range(n):
        t0,p0=section(i)
        t1,p1=section(i+1)
        for j,((x0,x1),(x3,x2)) in enumerate(zip(p0,p1)):
            h=-.037
            edge=[(x0,t0,h,.69),(x1,t0,h,.79),(x2,t1,h,.94),(x3,t1,h,.87)]
            grain=.93+.107*sin(i*23.8+x+7.38*row)
            mesh.face(side,edge,tint(col,grain),sheltered=True)
            if lod==2:
                continue
            def cheek(p,q,c):
                low=lambda v:(v[0],v[1],-.063,.47)
                mesh.face(side,[p,q,low(q),low(p)],c,sheltered=True)
            if i==n-1:
                cheek(edge[3],edge[2],tint(col,.73))
            if i==0:
                cheek(edge[1],edge[0],tint(col,.58))
            if broken:
                k=2 if j==0 else 0
                cheek(edge[k],edge[k-1],tint((.225,.124,.063),grain))


def lining(mesh,side,state,lod):
    for k in range(19):
        x0,x1=(HALF*(2*n/19-1) for n in (k,k+1))
        col=tint(DARK,1+.096*sin(k*41))
        mesh.face(side,[(x0,0,-.063,.7),(x1,0,-.063,.7),(x1,RUN,-.063,1),(x0,RUN,-.063,1)],col,sheltered=True)
    if side!=NORTH:
        return
    for row in range(ROWS):
        s=(row+.38)*GAUGE
        for i in range(0,COLS,5):
            x=(i+2.5)*WIDTH-HALF
            site,d=assess(side,x,s)
            if site not in CONTENTS[state] or d>2.37:
                continue
            broken=site=="Tear" and abs(s-SITES[site][1])<.26 and d<.91
            timber(mesh,side,s,x,row,x-2.5*WIDTH+.002,x+2.5*WIDTH-.002,broken,lod)


def roof(items,lod,state):
    mesh=Surface()
    for side in (NORTH,SOUTH):
        lining(mesh,side,state,lod)
    for p in items.values():
        if detailed(p,lod,state):
            cover(mesh,p,lod,state)
        elif p.condition(state)!="set":
            raise ValueError("Missing physical break")
    for interval in bands(items,lod,state):
        strip(mesh,*interval,lod)
    ridge(mesh,lod)
    data=mesh.arrays()
    return data,chart_fix(data)


def pigment(side,x,s,address=0):
    """Use the individual clay colour, grade, wear and repair of the source address."""
    table=[[course(side,i,r,address) for i in range(COLS)] for r in range(ROWS)]
    colours=np.array([[p.colour for p in row] for row in table],np.float32)
    shifts=np.array([[p.shift for p in row] for row in table],np.float32)
    wear=np.array([[p.wear for p in row] for row in table],np.float32)
    a=(x+HALF)/WIDTH
    i=np.clip(np.floor(a).astype(int),0,COLS-1)
    u=np.mod(a,1.)
    along=(s-.008)/GAUGE
    raw=np.clip(np.floor(along).astype(int),0,ROWS-1)
    jitter=shifts[raw,i]*(u+.5)
    nick=.006*(2*u-1)**6+.016*np.maximum(0,1-4*u)*(wear[raw,i]>.875)
    pos=along-(jitter-nick)/GAUGE
    row=np.clip(np.floor(pos).astype(int),0,ROWS-1)
    v=np.mod(pos,1.)
    # Shade of the exposed clay gets darker under the previous lip.
    shape=np.interp(u,ROLL,SHADE)
    seam=1.-.34*np.exp(-np.square(np.minimum(u,1-u)/.042))
    edge=1.-.41*np.exp(-np.square((v-.019)/.043))
    strength=(.611+.389*v)*shape*seam*edge
    return colours[row,i]*strength[:,:,None]


def profile(n=128):
    """Tangent normal of the raised roll, including the rounded return at the joint."""
    u=(np.arange(n)+.5)/n
    h=np.interp(u,ROLL,RISE)
    slope=(np.roll(h,-2)-np.roll(h,2))*n/(4*WIDTH)
    v=u[:,None]
    down=.26*np.exp(-np.square((v-.023)/.033))-.064
    a,b=np.broadcast_arrays(-np.clip(slope,-.56,.56),down)
    normals=np.stack((a,b,np.ones_like(a)),axis=2)
    return normals/np.linalg.norm(normals,axis=2,keepdims=True)


def bake(build):
    build.mkdir(exist_ok=True,parents=True)
    out=np.empty((SIZE,SIZE,3),np.uint8)
    x=LEFT+W*(np.arange(SIZE,dtype=np.float32)[None,:]+.5)/SIZE
    s=TOP+H*(np.arange(SIZE//2,dtype=np.float32)[:,None]+.5)/(SIZE//2)
    for side,k in ((NORTH,0),(SOUTH,SIZE//2)):
        lin=pigment(side,x,s)
        srgb=np.where(lin<=.0031308,12.92*lin,1.055*lin**(1/2.4)-.055)
        out[k:k+SIZE//2]=np.rint(np.clip(srgb,0,1)*255)
    maps=[build/"Fired.png",build/"Roll.png"]
    Image.fromarray(out).save(maps[0],compress_level=3)
    Image.fromarray(np.rint((profile()+1)*127.5).astype(np.uint8)).save(maps[1])
    return maps
