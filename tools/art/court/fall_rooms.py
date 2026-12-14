"""A stair landing, back room and front room visible across the missing corner."""
from math import sin,cos,ceil
from home_mesh import mul

BLUE=(.285,.374,.365)
WARM=(.615,.488,.346)
TRIM=(.153,.084,.042)


def partition(m,start,end,axis,top,cross):
    # Leave an upstairs doorway into the rear bedroom. Keep one side
    # of the casing when the adjacent plaster has peeled away.
    m.begin(None,"inside")
    opening=cross and axis>8 and end<4.1 and m.stage<4
    lo,hi=1.257,2.166
    cuts=[start,end]
    if opening:
        cuts.extend([lo,hi])
    rng=m.stream(f"rooms/{axis:.3f}/{start:.3f}")
    paint=mul(BLUE if (cross and start<3) or axis==3.944 and start>3 else WARM,
              rng.uniform(.806,1.081))
    def box(a,b,z,h,depth,w,mat,col):
        mid=.5*(a+b)
        c=(depth,mid,z) if cross else (mid,depth,z)
        size=(w,b-a,h) if cross else (b-a,w,h)
        m.box(c,size,mat,col)
    broken=m.stage>=3
    for left,right in zip(sorted(cuts),sorted(cuts)[1:]):
        door=opening and left==lo
        n=ceil((right-left)/.171) if broken else 1
        for k in range(n):
            a=left+(right-left)*k/n
            b=left+(right-left)*(k+1)/n
            crest=top
            if broken:
                slope=(.62+.37*cos(2.19*a)+.144*sin(7.108*a))
                crest=max(.249,top-slope*rng.uniform(.451,1.12))
                if opening and lo-.096<b and a<hi+.096:
                    crest=max(5.319,crest)
            def solid(z,h,col):
                box(a,b,(z+h)/2,h-z,axis,.189,"Mineral",col)
            # A dull washable lower band survives the broken partition.
            for z,h in ((0.,min(crest,2.986)),(5.109 if door else 2.986,crest)):
                if h-z<.01:
                    continue
                dado=(1.074 if z==0 else 3.843)
                split=dado if z+.01<dado<h-.01 else h
                solid(z,split,mul(paint,.594 if z<dado else 1.))
                if h>split:
                    solid(split,h,paint)
                if z in (0.,2.986) and h-z>.132:
                    box(a,b,z+.065,.124,axis,.222,"Oak",TRIM)
                if z<dado and h>dado+.064:
                    box(a,b,dado+.016,.041,axis,.207,"Oak",mul(TRIM,1.61))
            if broken:
                # Low rough fragments bound the damaged wall at two depths.
                for lane in (-1,1):
                    h=rng.uniform(.037,.16)
                    box(a,b-.008,crest+h*.5,h,axis+lane*.045,.096,"Brick",
                        mul((.289,.158,.092),rng.uniform(.64,1.28)))
    if opening:
        ivory=(.753,.616,.464)
        for y in (lo-.031,hi+.031):
            box(y-.043,y+.043,4.063,2.11,axis,.254,"Enamel",ivory)
        box(lo-.101,hi+.101,5.141,.103,axis,.266,"Enamel",ivory)
        # Door opens away from the landing, against the far side jamb.
        angle=1.122
        def at(u,h,w):
            return (axis+.077+u*sin(angle)+w*cos(angle),hi-u*cos(angle)+w*sin(angle),3.041+h)
        def panel(l,r,b,t,d,f,col):
            m.prism([at(u,z,d) for u,z in ((l,b),(r,b),(r,t),(l,t))],
                    (f*cos(angle),f*sin(angle),0.),"Oak",col)
        panel(.012,.865,0.,2.038,-.029,.061,TRIM)
        for low,high in ((.132,.779),(.927,1.888)):
            panel(.131,.746,low,high,-.043,.017,mul(TRIM,1.47))
        m.beam(at(.81,1.012,-.03),at(.81,1.012,-.098),.026,.058,"Zinc",(.559,.407,.235))


def radiator(m):
    # Fixed to the rear cross wall. The floor and the installation go
    # together. The short return disappears into the skirting.
    if m.stage==4:
        return
    m.begin(None,"radiator")
    enamel=(.735,.672,.547)
    for start in (2.416,5.622):
        length=1.17
        for z in (3.238,3.783):
            m.tube((8.475,start-.065,z),(8.475,start+length+.048,z),.044,"Mineral",enamel,8)
        for j in range(15):
            y=start+.079*j
            col=mul(enamel,.79+.121*sin(6.997*j))
            m.box((8.495,y,3.515),(.158,.058,.628),"Mineral",col)
            m.box((8.418,y,3.513),(.042,.032,.481),"Mineral",mul(col,.877))
        for y in (start-.061,start+length+.048):
            m.tube((8.475,y,2.956),(8.475,y,3.241),.019,"Zinc",(.344,.213,.113),8)
            m.box((8.479,y,3.161),(.073,.068,.072),"Zinc",(.324,.225,.117))
        for y in (start+.21,start+.916):
            m.box((8.589,y,3.391),(.123,.048,.351),"Oak",TRIM)
