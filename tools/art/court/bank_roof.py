"""Removable timber gable boards and a shallow zinc dormer for the surveyed tile roof."""
from random import Random
from home_mesh import Mesh,mul
from rose_roof import level
from variation import seed


def boarding(m,p):
    m.section("gable")
    rng=Random(seed(p.address,"sawn"))
    base=mul(p.wood,.444)
    # Fit around the cased 660 mm attic window and tuck under the verge.
    for k in range(58):
        left=4+(k-29)*.137
        right=left+.133
        top=lambda y:8.697-abs(y-4)*.703
        colour=mul(base,rng.uniform(.711,1.09))
        sill=5.795+rng.uniform(-.014,.013)
        if 25<=k<33:
            m.box((-.029,left+.066,(sill+6.12)*.5),(.064,.133,6.12-sill),"Oak",colour)
            sill=7.494
        m.prism([(.003,left,sill),(.003,right,sill),(.003,right,top(right)),(.003,left,top(left))],
                (-.061-rng.random()*.01,0,0),"Oak",colour)
        if k%2:
            m.box((-.067,left,6.002),(.04,.027,.383),"Oak",mul(colour,.796))
    for sign in (-1,1):
        m.beam((-.081,4.,8.686),(-.081,4+sign*4.074,5.821),.123,.153,
               "Oak",mul(base,.91),axis=(1,0,0))
    m.box((-.091,4.,5.812),(.111,7.99,.077),"Oak",mul(base,.688))


def dormer(m,p,x,wide):
    m.section("loft")
    grey=(.183,.206,.223)
    trim=mul(p.wood,.828)
    half=1.218 if wide else .862
    front=7.132
    top=8.06
    # Closed cheeks and overlapping flashing drop into the sloped roof.
    for sign in (-1,1):
        a=x+sign*half
        m.prism([(a,y,z) for y,z in ((4.873,top+.287),(front,top),(front,6.501))],
                (-.114*sign,0,0),"Oak",trim)
        for j in range(8):
            y=5.017+j*.276
            s=level(0,a,y-4)+.091
            t=top+.139*(front-y)
            if t>s:
                m.box((a,y,(s+t)*.5),(.042,.265,t-s+.021),"Oak",mul(trim,1.-.054*(j%3)))
        m.beam((a,front+.044,6.789),(a,4.928,8.324),.148,.115,"Zinc",grey)
    m.box((x,front-.071,7.346),(2*half,.155,1.426),"Oak",mul(trim,.68))
    m.box((x,front+.025,7.361),(2*half-.274,.058,.987),"Glass",(.029,.056,.076))
    for z,h in ((6.844,.096),(7.518,.036),(7.874,.092)):
        m.box((x,front+.061,z),(2*half-.173,.064,h),"Oak",trim)
    n=3 if wide else 2
    for j in range(n+1):
        m.box((x+(half-.116)*(j*2/n-1),front+.061,7.36),(.062,.089,1.106),"Oak",trim)
    m.box((x,front,6.779),(2*half+.19,.444,.079),"Zinc",grey)
    def cap(a,b):
        return (x+a,b,top+.129*(front-b))
    a=half+.135
    m.prism([cap(l,r) for l,r in ((-a,4.69),(a,4.69),(a,7.292),(-a,7.292))],(0,0,.089),"Zinc",grey)
    for i in range(6):
        offset=(2*i/5-1)*(a-.056)
        m.beam(cap(offset,4.705),cap(offset,7.278),.029,.207,"Zinc",mul(grey,.787))


def addition(lot):
    m=Mesh(None)
    if lot.boarded:
        boarding(m,lot.house)
    if lot.dormer_x:
        dormer(m,lot.house,lot.dormer_x,lot.wide)
    return m
