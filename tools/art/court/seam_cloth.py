"""Folded neck cloth and soft hip pockets. Geometry in the character bind frame, mm."""
from math import pi,sin,cos,exp
from kit_cloth import Cloth
from sleeve_skin import smooth

# Vertex ranges refer only to the signed private Sleeve bodies. Replace whole
# connected pieces and check all of their seams before removing any geometry.
HIP={"adc":((14685,15061),(3039,3091)), "edp":((3286,3889),(578,646))}
INNER={"adc":((7666,7902,9211),(1265,1349,1841)),
       "edp":((9146,9382,10691),(1509,1592,2065))}
GUARD={"adc":(None,None),"edp":(1801,358)}
OLD_COUNTS=(416,84)
TEETH=(44,24)


def tuck(x,y,z,z0):
    # Taper the high back of the undershirt into the neck opening. Preserve
    # the front and release gradually across the shoulder line.
    nape=smooth((y+7)/38)*smooth((z-z0+105)/75)*(1.-smooth((abs(x)-76)/55))
    return x*(1.-.062*nape), y-(.48*y+3.)*nape, z-17.5*nape


def cowl(team,lod,z0):
    """Return a closed folded tube and graded neck weights.

    The back stands high, with a bias fold pulled under the chin. The turned
    edge and lining return inside the opening. The two cuts share the rig.
    """
    wide=team=="edp"
    n=TEETH[lod]
    # height, width radius, rear projection, relative dye strength
    rings=[(-65,100,69,.66),(-48,118,86,.83),(-37,126,95,.98),
           (-28,121,87,.72),(-20,124,92,.95),(-14,119,89,.93),
           (-10,117,81,.58),(-4,116,86,1.),(5,111,81,.88),
           (9,106,74,.63),(14,109,77,.99),(22,106,74,.97),
           (29,98,65,.78),(35,96,62,.89),(39,96,64,1.02),
           (43,94,61,.95),(45,87,55,.81),(40,76,44,.48),
           (24,73,41,.5),(-15,80,49,.56),(-60,79,41,.47)]
    order=[0,1,2,4,7,11,15,17,20] if lod else list(range(len(rings)))
    points=[]
    for j in order:
        h,rx,back,tone=rings[j]
        f=(h+65)/110.
        for i in range(n):
            t=(i+.5)*2*pi/n
            a,b=cos(t),sin(t)
            sag=max(0.,-b)**2
            bias=1. if wide else -1.
            crease=sin(4*t+.037*h)+.43*sin(8*t-.061*h)+.22*cos(t*13-.1*h)
            tension=exp(-((abs(a)-.82)/.16)**2)
            pull=sin(2*t+bias*.048*h)+.7*sin(6*t+.031*h)
            x=a*(rx+4.*wide+2.4*crease-4.*tension)+bias*f*2
            depth=back+lod*5 if b>0. else (rx*.88-5)
            y=b*(depth+16+3.2*crease-1.8*tension+4.*wide)-16
            z=z0+h+(7 if wide else -3)*f-sag*(29+36*f)
            z+=bias*6*a+3.25*pull+1.65*crease
            w=.16+.69*f
            shade=tone*(.94+.085*crease+.05*pull)
            points.append(((x,y,z),w,shade,j))
    return points,len(order),n


def pockets(team,lod):
    pouch=Cloth(lod)
    pouch.bone="pelvis"
    for side in (-1,1):
        slim=(side>0)==(team=="adc")
        edp=team=="edp"
        centre=side*((130 if side<0 else 139) if edp else (139 if side<0 else 149))
        top=(990-5*side if edp else 1031-7*side)
        depth=(27 if slim else 36)
        y0=(99 if edp else 108)-4*side
        height=116 if slim else 104
        w=47 if slim else 53
        def warp(x,y,z,a,b,i):
            sag=(top-z)/height
            folds=3.4*sin(.13*x-.041*z)+2.6*cos(.093*x+.087*z)
            dent=6*exp(-((a+.13)/.25)**2)
            rim=1.-.7*exp(-((z-top+15)/11)**2)
            return (x+side*sag*5+a*folds*.48,
                    y-side*.165*(x-centre)+b*(rim*folds-dent),
                    z+4.*a+2.1*b-2*cos(3.32*a)+.5*folds)
        pattern=[(1.,.61,.58),(.96,.83,.82),(.87,.94,.94),(.66,1.,1.04),(.48,.97,1.),
                 (.29,.98,.98),(.12,.89,.90),(.05,.80,.76)]
        form=[(top-height*t,centre,y0,w*r,depth*d) for t,r,d in pattern]
        pouch.pillow("pocket",form if not lod else [form[i] for i in (0,2,4,7)],
                     "web" if slim else "canvas",18 if not lod else 7,warp,.68)
        flap=[(top-height*.43,centre,y0+depth,42,8),
              (top-height*.38,centre+1,y0+depth,51,10),(top-23,centre,y0+8,w+1,depth+5),
              (top-9,centre-2,y0+1,w,depth+4),(top,centre-2,y0-6,w-6,depth-3)]
        pouch.pillow("flap",flap if not lod else flap[::2],"carrier" if edp else "canvas",
                     16 if not lod else 6,warp,.52)
        if lod:
            continue
        # A rolled seam, leather tongue and a return under the pocket.
        edge=[]
        for j in range(-6,7):
            a=j/6.
            edge.append(warp(centre+46*a,y0+depth+10-8*a*a,top-height*.38+5*a*a,a,1,0))
        pouch.rail("welt",edge,4.4,"web",5)
        z=top-height*.33
        path=[(centre-6,y0+depth+off,z+dz)
              for off,dz in ((4,18),(10,9),(12,0),(9,-15),(7,-24),(3,-39))]
        pouch.tape("tab",path,19,4,"paint",n=6)
        pouch.tape("snap",[(centre-6,y0+depth+9,z-12),(centre-6,y0+depth+13,z-11)],
                   9,9,"metal",n=9)
    return pouch
