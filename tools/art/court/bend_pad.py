"""Bound fabric knee pads with separate face profiles. Rest dimensions in millimetres."""
from math import cos,sin,pi
from kit_cloth import Cloth,power

TAGS={"back":.171,"tape":.175,"canvas":.179,"welt":.183,"rim":.187,"cap":.191}
# Width, height, forward reach at the centre, surface from previous ring.
RINGS=((51,63,59,"back"),(61,74,96,"back"),(60,73,111,"tape"),
       (56,69,114,"tape"),(45,57,121,"canvas"),(43,55,125,"welt"),
       (38,49,130,"rim"),(23,27,134,"cap"))
SAMPLES=((0,1,2,3,4,5,6,7),(0,2,4,6),(0,4,6))


def build(team,side,lod):
    if team not in ("adc","edp") or side not in (-1,1) or lod not in (0,1,2):
        raise ValueError("Unsupported knee")
    m=Cloth(lod)
    m.materials=[]
    m.influences=[]
    adc=team=="adc"
    n=(18,9,6)[lod]
    cx=side*(151 if adc else 154)
    cz=481 if adc else 485
    bias=0 if adc else 1.5*side+2

    def vertex(x,h,depth,label):
        calf=.56-.0025*h
        m.influences.append((1.-calf,calf))
        return m.vertex((cx+x-.074*side*h,-depth-.096*h-bias+.071*side*x,cz+h),label)

    def patch(ids,coords,tag):
        m.face(ids,coords,"canvas",tag)
        m.materials.extend([tag]*(len(ids)-2))

    previous=None
    for j,k in enumerate(SAMPLES[lod]):
        width,height,reach,tag=RINGS[k]
        ring=[]
        for i in range(n):
            theta=2*pi*i/n
            a=power(cos(theta),.86 if adc else .75)
            b=power(sin(theta),.89 if adc else .82)
            flare=1.+(.14 if adc else .08)*b
            if not adc and k>=5:flare*=1.-.14*(1.-abs(b))**3
            x=a*width*flare
            h=b*height*(1. if adc else .96)
            depth=reach-.0052*x*x-.0013*h*h
            ring.append(vertex(x,h,depth,tag))
        if previous:
            for i in range(n):
                z=(i+1)%n
                patch((previous[i],previous[z],ring[z],ring[i]),
                      ((i/n,(j-1)/8),((i+1)/n,(j-1)/8),((i+1)/n,j/8),(i/n,j/8)),tag)
        else:
            back=ring
        previous=ring
    for row,direction,tag,depth in ((back,-1,"back",56.),(ring,1,"cap",137. if adc else 136.)):
        centre=vertex(0.,0.,depth,tag)
        def uv(i):
            return .5+.46*cos(2*pi*i/n),.5+.46*sin(2*pi*i/n)
        for i in range(n):
            z=(i+direction)%n
            patch((row[i],row[z],centre),(uv(i),uv(z),(.5,.5)),tag)
    return m
