"""Original soft roof luggage in millimetres. Coordinates are across, up, forward."""
from math import sin,cos,exp,pi
from march_geometry import Bundle


def rack(m):
    n=(8,6,4)[m.level]
    for z in (-658,-83):
        for x in (-566,566):
            m.tape("foot",[(x,2334,z),(x,2402,z)],92,72,"metal",n=n)
            if not m.level:
                m.tape("pad",[(x,2339,z),(x,2352,z)],129,90,"welt",n=n)
        m.tape("crossbar",[(-712,2390,z),(712,2390,z)],47,38,"metal",(0,0,1),n)
    for x in (-551,0,551):
        m.tape("slat",[(x,2408,-737),(x,2408,-6)],64,24,"liner",n=n)
    for x in (-665,665):
        m.rail("lip",[(x,2381,-666),(x,2452,-666),(x,2476,-634),
                      (x,2476,-108),(x,2452,-80),(x,2381,-80)],26,"welt",n)


def secure(m,centre):
    # Include the exact bottom, front and back support planes even at
    # distance. An oblique envelope on the low rack can reach into the cab.
    n=(28,16,12)[m.level]
    q=[(z,y) for x,y,z in m.points if abs(x-centre)<=54]
    planes=[]
    for i in range(n):
        angle=i*2*pi/n
        a,b=sin(angle),-cos(angle)
        planes.append((a,b,2.+max(a*z+b*y for z,y in q)))
    loop=[]
    for (a,b,d),(s,t,f) in zip(planes[-1:]+planes[:-1],planes):
        det=a*t-b*s
        loop.append((centre,(a*f-s*d)/det,(t*d-b*f)/det))
    m.ribbon("webbing",loop+loop[:2],54,"tie",thick=8)


def cover(m):
    # Filled waxed sheet. Asymmetric shoulders, folds compressed under webbing.
    lod=m.level
    count=(47,25,13)[lod]
    def draw(x,y,t,a,b,j):
        cap=abs(t/636.)**11
        tuck=sum(exp(-((t-p)/34)**2) for p in (-427,-38,393))
        seam=sin(8*a+6*b+t*.023)
        sag=21*sin(t*.0068)+11*sin(t*.014+1.1)+15*a
        folds=(7*sin(18*a+9*b+t*.013)+5*cos(23*b-t*.021)+3*seam)*(1.-.6*tuck)
        lateral=x+a*(folds-25*tuck-63*cap)
        h=y+abs(b)*(folds-24*tuck-53*cap+sag)
        return (t+9*sin(3*a+4*b)*cap,2603+h*.5*(1+b)+y*.5*(1-b)+cap*58*(1-b),-366-lateral)
    m.pillow("oiled canvas",[(-636+1272*j/(count-1),0,0,361,201) for j in range(count)],
             "reed",(32,18,10)[lod],draw,.48)
    for x in (-427,-38,393):
        secure(m,x)
    if lod==0:
        for z in (-640,-125):
            path=[]
            for i in range(39):
                t=-567+i*29
                tuck=sum(exp(-((t-p)/34.)**2) for p in (-427,-38,393))
                path.append((t,2400-7*cos(i*.74),z+6*cos(i*.72)+10*tuck))
            m.rail("lower hem",path,15,"canvas",6)


def rolls(m):
    lod=m.level
    for index,(z,w,r,dx,mat) in enumerate(((-554,578,177,-56,"oat"),(-179,514,162,69,"slate"))):
        start=len(m.faces)
        count=(36,19,10)[lod]
        def size(t):
            return r-20*sum(exp(-((t-p)/45.)**2) for p in (-.58*w,.58*w))-24*(t/w)**14
        def centre(t):
            return 2390+r+11*sin(.009*t+index),z+11*sin(.01*t)+t*.024
        def shape(a,b,t,u,v,j):
            y0,z0=centre(t)
            ridge=4.8*sin(.024*t+11*v-6*u)+3.7*sin(16*u+9*v+t*.014)
            return (dx+t+(t/w)**9*(5*cos(4*u+5*v)),y0+(b+v*ridge)*.96,z0-a-u*ridge)
        xx=[w*(2*i/(count-1)-1) for i in range(count)]
        m.pillow("rolled canvas",[(t,0,0,size(t),size(t)) for t in xx],mat,(26,16,9)[lod],shape,.84)
        for side in (-1,1):
            m.cinch("tape",start,0,dx+side*.58*w,51,"liner" if index else "welt")
            if lod==0:
                # An exposed wrapped edge on the circular end.
                y0,z0=centre(side*w)
                edge=[]
                for j in range(53):
                    angle=j*pi/12
                    d=(.16+.012*j)*r
                    edge.append((dx+side*(w+2+sin(angle)*2),y0+d*.86*sin(angle),z0+d*cos(angle)))
                m.rail("turn",edge,12,"canvas" if not index else "welt",6)
        if not lod:
            # A strap under the two bars and up each side of the roll.
            x=dx+18
            m.cinch("tie down",start,0,x,35,"drill")


def build(name,lod):
    m=Bundle(lod)
    rack(m)
    {"tarpaulin":cover,"rolls":rolls}[name](m)
    return m
