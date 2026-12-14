"""Pocket forms in rest-space millimetres on the two signed role-zero bodies."""
from math import sin,cos,exp
from kit_cloth import Cloth

# Whole components on the signed Glove models. The third level has no row
# of separate pockets, so its simplified front stays as supplied.
CUT={"adc":((1969,3042),(371,503)), "edp":((2005,3102),(410,519))}
BACK={"adc":(1493,240), "edp":(1021,167)}
# One narrow, previously empty interval in the existing second UV set.
TAGS={"shell":.540,"lid":.548,"loop":.556,"purse":.564,"fold":.572,
      "edge":.580,"button":.588,"bib":.534}
ANCHOR={"adc":(1613,288),"edp":(1141,211)}


def backing(m,wide,front,lod):
    bottom,top,width=(995,1323,192) if wide else (1058,1343,166)
    # The collar end tapers between the shoulder tapes. A slight outward
    # return around the side sits over the wide belt sewn underneath.
    sections=((0.,.77,17),(.028,.87,24),(.062,.95,28),(.19,.96,29),(.30,.99,28),
              (.47,1.,29),(.53,.985,26),(.71,.975,29),(.81,.956,28),
              (.925,.86,26),(.98,.75,23),(1.,.70,19))
    def shape(x,y,z,a,b,i):
        t=(z-bottom)/(top-bottom)
        twist=2.3*sin(6.*a+.035*z)+1.7*cos(.044*x+.025*z)
        curve=9.*a*a+a*3.+6.*a**4
        return x+1.8*twist*a,y+curve+twist*abs(b),z+twist+6.*a*a-4.*a*t
    bands=[(bottom+(top-bottom)*t,0.,front+23.,width*w,d) for t,w,d in sections]
    m.pillow("bib",[bands[k] for k in ((0,3,6,9,11) if lod else range(len(bands)))],
             "carrier",8 if lod else 18,shape,.45)


def pockets(team,lod):
    m=Cloth(lod)
    wide=team=="edp"
    seat=1034. if wide else 1076.
    front=-198. if wide else -195.
    backing(m,wide,front,lod)
    # Shape the lower row to match the curve of the ribcage. Each set
    # has two taller gussets and a compressed pocket with a deeper return.
    style=((-1,119,74,-3,1),(0,137,84,2,-1),(1,126,64,3,1)) if wide else (
           (-1,139,78,-2,-1),(0,119,60,4,1),(1,129,83,-3,-1))
    for index,(s,height,depth,skew,direction) in enumerate(style):
        cx=(96. if wide else 83.)*s
        half=(42. if wide else 36.)+(1 if not s else 0)
        top=seat+height+(6.,8.,-1.)[index]
        y0=front+5.+s*s*4.
        face=y0-depth
        phase=index*2.31+wide*1.1
        def adjust(x,y,z,a,b,row):
            t=(top-z)/height
            outward=max(0.,-b)
            pressure=sin(phase+5.3*t+2.48*a)+.58*cos(9.*a-6.*t)
            pinch=exp(-((a-.29*direction+.25*t)/.21)**2)
            return (x+t*skew+a*pressure*1.3,
                    y+.148*s*(x-cx)+outward*(2.36*pressure+4.15*pinch),
                    z+a*skew+outward*(1.6*sin(phase+3.3*a)-2.9*(1.-a*a)))
        # Each vertical section has its own front and rear radii. Retain
        # an overlap with the chest panel even at the curved outside ends.
        shape=[(1.,.77,.77),(.968,.88,.90),(.89,.98,.98),(.72,1.,1.),
               (.63,.94,.93),(.56,1.,1.01),(.36,.98,.97),(.21,.95,.92),(.10,.86,.82)]
        def section(t,w,r):
            back=y0+6.
            depth_at_t=depth*r+6.
            return top-height*t,cx,back-.5*depth_at_t,w*half,.5*depth_at_t
        bands=[section(*shape[k]) for k in ((0,3,7) if lod else range(len(shape)))]
        m.pillow("shell",bands,"canvas",7 if lod else 18,adjust,.58)
        # Flap rolls from a wide overlapping crown to a turned-under edge.
        drop=(48,55,43)[index]+wide*3
        cap=[(top-drop,cx+skew*.4,face-3,half*.73,4.2),
             (top-drop+4,cx+skew*.4,face-3,half*.92,6.8),
             (top-drop+11,cx,face-1,half,9.5),
             (top-23,cx,(face+y0)*.5-3,half+1,depth*.5+8),
             (top-8,cx,(face+y0)*.5,half,depth*.5+5),
             (top,cx,(face+y0)*.5+3,half*.84,depth*.43)]
        m.pillow("lid",[cap[k] for k in ((0,3,5) if lod else range(len(cap)))],
                 "carrier",6 if lod else 14,adjust,.59)
        if lod:
            continue
        # A soft loop bends away from the flap and tucks into the cloth.
        off=(6.,-3.,-8.)[index]*direction
        path=[(cx+off+skew*.12*j,face+dy,top-drop+dz) for j,(dy,dz) in
              enumerate(((4,27),(-11,15),(-14,4),(-12,-4),(-4,-16),(13,-24)))]
        m.tape("loop",path,18. if index!=1 else 23.,5.,"web",n=6)
        if (s!=0)==wide:
            m.tape("button",[(cx+off,face-11,top-drop+1),(cx+off,face-17,top-drop)],
                   10.,10.,"paint",n=9)

    # The wide letter pocket has a lifted corner and a compressed bottom
    # edge. Its pleat follows the curved panel instead of levitating above it.
    top=seat+238.
    width=123 if wide else 107
    y=front-17.
    def bias(x,v,z,a,b,i):
        return (x+1.4*sin(.063*z+a),v+b*(2.7*cos(6*a+.071*z)-2.1*sin(.15*z-a))+
                5.2*a*a,z+4.6*a-3.7*(1.-a*a)+1.4*cos(a*6.8+z*.05))
    row=[(top-h,0.,y+du,width*w,d) for h,du,w,d in
         ((78,2,.78,16),(73,-1,.92,21),(64,0,1.,24),(42,2,1.,21),
          (36,3,.98,18),(18,2,.97,20),(6,3,.87,16))]
    m.pillow("purse",[row[k] for k in ((0,2,6) if lod else range(len(row)))],"canvas",
             8 if lod else 18,bias,.57)
    fold=[(top-h,-4.,y+du,width*w,d) for h,du,w,d in
          ((42,-22,.76,5.),(37,-22,.93,8.),(29,-18,.98,12.),
           (14,0,.97,26.),(5,3,.92,22.),(0,6,.8,15.))]
    m.pillow("fold",[fold[k] for k in ((0,3,5) if lod else range(len(fold)))],"web",
             6 if lod else 16,bias,.56)
    if not lod:
        for s in (-1,1):
            x=(.56 if s<0 else .69)*s*width
            path=[(x+i*1.5,y+dy,top-h+4*s) for i,(h,dy) in
                  enumerate(((18,-12),(26,-29),(36,-32),(45,-30),(52,-26),(65,-9)))]
            m.tape("edge",path,17.,5.,"carrier",n=6)
    return shorten(m,team)


def shorten(m,team):
    # Retain full width on the lower row. Lift the gussets clear of the
    # waist and leave room between the high pocket and the moving hand.
    wide=team=="edp"
    seat,front=(1034.,-198.) if wide else (1076.,-195.)
    for i,(x,y,z) in enumerate(m.points):
        label=m.labels[i]
        if label=="bib":
            continue
        if label in ("fold","purse","edge"):
            sx,sy,sz,dx,dz=(.66,.51,.50,-21.,73.) if wide else (.65,.67,.57,-32.,68.)
        else:
            sx,sy,sz,dx,dz=(.98,.654,.50,0.,79.) if wide else (1.,.9,.58,0.,72.)
            if wide and abs(x)<47.:
                sz-=.074
        m.points[i]=x*sx+dx,front+(y-front)*sy,seat+(z-seat)*sz+dz
    return m
