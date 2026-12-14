"""Linear channels authored in metres on the facade, carriageway and roof."""
import numpy as np
from wear import noise,field
from fog import OUT


def generate(folder):
    rng=np.random.default_rng(4819)
    u=(np.arange(2048,dtype=np.float32)[None,:]+.5)/2048
    v=1-(np.arange(1024,dtype=np.float32)[:,None]+.5)/1024
    def fall(x):
        return np.exp(-x*x)
    fine=noise(rng,1230,716)
    medium=noise(rng,543,265)
    small=noise(rng,157,79)
    broad=noise(rng,32,14)
    runs=noise(rng,760,13)
    grain=fine*.29+medium*.33+small*.23+broad*.15
    for name,span,dy,n in (("Panel",55.4,2.91,18),("Brick",59,2.94,21)):
        x=(u-.5)*64
        z=32*v
        side=np.abs((x+span/2)%(span/n)-span/n/2)
        under=(.683+.836-z)%dy
        apron=fall((z-.57)*1.49)
        sill=fall((side-.719)/.205)*np.exp(-under*1.51)
        seams=fall((side-span/n/2)/.069)
        rain=(runs*.45+medium*.26+broad*.29)
        stain=(.44*apron+.74*sill+.23*seams+.33*fall((z%dy-.687)*7.02))
        dirt=stain*(.22+rain*1.18)+.54*(rain-.37)+.38*(broad-.37)
        salts=((grain-.628)*9).clip(0,1)*(sill+apron+.28)
        field(folder/("T_"+name+".tga"),dirt,salts,grain)
    # The west end faces -X. Its horizontal UV coordinate is local Y.
    x=16*(u-.5)
    z=32*v
    chips=.36*noise(rng,84,166)+.31*noise(rng,167,474)+.33*noise(rng,449,869)
    tracks=.46*noise(rng,93,6)+.27*noise(rng,116,79)+.27*noise(rng,42,53)
    stain=.66*fall((z-.864)*.95)+.46*fall((abs(x)-3.84)*4)+.42*(tracks-.37)
    ring=fall((x+2.94)/.93)*fall((z-8.081)/.979)
    ring+=.56*fall((x+1.74)/.53)*fall((z-10.43)/.497)
    edge=fall((abs(x)-3.879)/.232)
    crust=(.36*tracks+.27*broad+.37*small)
    holes=(chips+.53*ring+.19*edge)
    flaking=(chips+.26*crust+.22*edge+.41*ring+.17*stain-.821)*16
    field(folder/"T_Ochre.tga",stain+.24*crust,flaking,(holes-.879)*21)
    # Each half is 54 m along Y, occupying the long axis of the texture.
    # Give the left side a shallow rut, darker aggregate and intermittently open water.
    x=(1-v)*24-4
    y=(1-u)*54
    side=np.abs(x-6.08)
    rut=fall((x-3.66)/.497)
    tyre=fall((side-1.08)/.332)+fall((side-2.883)/.418)
    gutter=fall((side-3.886)/.254)
    low=noise(rng,72,49)*.55+small*.15+broad*.1+medium*.11+fine*.09
    pools=((low+.258*rut+.109*gutter+.057*tyre-.839)*31).clip(0,1)
    cuts=np.abs(np.sin(.69*y+medium*.26+small*.43+.56*np.cos(5*x))-np.cos(x*4+small*.791))
    scour=.31*tyre+.52*gutter+.38*fall(cuts*26)
    field(folder/"T_Street.tga",pools,scour,low)


if __name__=="__main__":
    generate(OUT)
