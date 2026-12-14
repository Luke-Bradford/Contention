"""Follow the bowed timber ridge. Weather the sheets where water and soot collect."""
from math import pi,sin,cos,ceil
from home_mesh import mul
from rose_roof import RANGES
from rose_house import WALNUT


def battens(m,i,sign,q,x0,x1,point):
    # A single straight beam between the two gables pokes through the
    # troughs by the ridge sag plus its downhill corner. Follow that sag
    # and turn the rectangular profile so its wide face bears on the sheet.
    n=ceil((x1-x0)/1.14)
    gradient=2.812/RANGES[i][3]
    for j in range(n):
        left=x0+(x1-x0)*j/n
        right=x0+(x1-x0)*(j+1)/n
        m.beam(point(left,q,-.048),point(right,q,-.048),.072,.062,"Oak",
               mul(WALNUT,.82),axis=(0,sign*gradient,1))


def weather(part,point,colour):
    i=int(part.split("/")[-2])
    a,b,y,half,_,_=RANGES[i]
    x,v=point[:2]
    q=abs(v-y)
    f=q/(half+.329)
    # The folded sheets carry six ridges per section. Darker furrows follow
    # the actual sheet pitch, including the uneven span on the extension.
    step=(b-a)/round((b-a)/1.117)
    trough=.5-.5*sin((x-a)*12*pi/step)
    drain=.805+.062*sin(7.232*x)+.043*cos(22.93*x+1.61)+.06*cos(2.315*x-q)
    wet=trough*(.114+.072*sin(4.776*x))+.29*f**4
    soot=0.
    if v>y:
        run=abs(x-(17.42 if i else 9.842)+.063*sin(q*2.11))
        soot=max(0.,1.-run/(.52+.084*q))*min(1.,q)*.548
    lichen=max(0.,.37*sin(x*3.249+f)+.23*cos(x*6.3)-.104)*(f+.17)
    scale=max(.168,drain*(1.-wet)*(1.-soot))
    return tuple(k*scale*band for k,band in zip(colour,(1.-.19*lichen,1.,1.-.47*lichen)))
