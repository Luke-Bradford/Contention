"""Silhouette studies for the closed, decorative foreground on the game models."""
from math import cos,sin,tau
from fleet_surface import Panel

def painted_profile(row,mat,layout,pivot,start,end,z,style):
    m=Panel(row,mat,layout)
    # Distinct picture shapes, with chipped rings and a matte false end face.
    compact=style=='small'
    tall=style=='high'
    radius={'small':.032,'medium':.062,'high':.089,'low':.078,'heavy':.09}[style]
    rise=.424 if tall else .036
    taper=[(0,2.26),(.093,2.26),(.109,1.81),(.128,1.81),(.129,1.49),
           (.237,1.44),(.238,1.61),(.25,1.61),(.252,1.45),(.363,1.39),
           (.37,1.17),(.379,1.17),(.382,1.02),(.661,.953),(.665,1.045),
           (.676,1.045),(.677,.964),(.947,.881),(.95,1.026),(.98,1.026),
           (.983,1.088),(.998,1.088),(1,.962),(1,.785)]
    if compact:
        taper=[(0,3.85),(.143,3.74),(.154,2.82),(.217,2.31),(.219,1.62),
               (.402,1.28),(.41,1.04),(.883,.872),(.885,1.276),(.914,1.276),
               (.916,1.121),(.995,1.121),(1,.96),(1,.657)]
    def pt(u,r,a):
        return (start+(end-start)*u,r*radius*cos(a),z+rise*u+r*radius*sin(a))
    for i,((u,a),(v,b)) in enumerate(zip(taper,taper[1:])):
        trim=v-u<.018
        k=(6 if i%3==1 else 2) if trim else 16 if compact or u>.23 and u<.38 else 1
        for j in range(40):
            f,g=j*tau/40,(j+1)*tau/40
            m.poly([pt(u,a,f),pt(u,a,g),pt(v,b,g),pt(v,b,f)],kind=k)
    m.poly([pt(1.0001,taper[-1][1],tau*j/40) for j in range(40)],kind=3)
    # The painted fairing breaks up the straight join visible in three-quarter views.
    def loop(t,dy,dz):
        x=start+t*(end-start)
        return [(x,y*dy,z+rise*t+h*dz) for y,h in
            [(-1,-.49),(-.64,-1),(.64,-1),(1,-.49),(1,.61),(.62,1),(-.62,1),(-1,.61)]]
    y,h=(.184,.144) if compact else (.363,.253)
    rings=[loop(t,y*a,h*b) for t,a,b in [(-.087,1.13,1.15),(.032,1,.976),(.085,.69,.824),(.089,.691,.826)]]
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(8):
            m.poly([a[i-1],a[i],b[i],b[i-1]],kind=2 if j==2 else 1)
    m.poly(rings[-1],kind=16)
    for s in (-1,1):
        for f in [.038,.073]:
            u=start+f*(end-start)
            v=s*y*(1-(f-.032)*5.7)
            m.tube((u,v-s*.02,z+.022),(u,v+s*.025,z+.022),.013 if compact else .024,6,n=6)
    ob=m.finish('weapon',0)
    for face in ob.data.polygons:
        if face.index<40*(len(taper)-1) and abs(face.normal.x)<.21:face.use_smooth=True
    ob.parent=pivot
    ob['artwork']=m.src+'.png'
