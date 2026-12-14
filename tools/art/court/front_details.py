"""Individual fittings and stock on the row. Dimensions in metres."""
from math import sin,cos
from shop_front import SIGN


def lettering(f):
    x0=6.598
    letters=dict(SIGN,F=[[(0,0),(0,1),(.64,1)],[(0,.54),(.527,.54)]])
    for j,ch in enumerate("FOTO"):
        for stroke in letters[ch]:
            def pt(p):
                return (x0+1.334*j+p[0]*.461,-.176,3.381+p[1]*.427)
            for a,b in zip(stroke,stroke[1:]):
                f.rod("Linen",pt(a),pt(b),.028)
    for x in (4.611,13.15):
        for j in range(3):
            f.rod(("Faded","Oxide","Sill")[j],(x+.17*j,-.174,3.423),(x+.17*j+.159,-.174,3.768),.042)


PRINTS=("Grove/Grove_33_cottageSun","Grove/Grove_37_overWoodSun",
        "Saloon/Saloon_02_drive","Grove/Grove_34_barnSun")


def prints(f,r,x,width,bottom):
    # Finished prints on wire, two albums and a group of loose mounts.
    # Use four separate, unchanged landscape captures from our own village.
    def framed(i,u,t,span,y,mat):
        u+=x
        t+=bottom
        w=span*.5
        h=w*9/16
        f.box(mat,u-w-.089,y,t-h-.089,u+w+.089,y+.041,t+h+.089)
        f.box("Linen",u-w-.064,y-.009,t-h-.064,u+w+.064,y+.021,t+h+.064)
        f.box("Photo"+str(i),u-w,y-.018,t-h,u+w,y-.011,t+h)
        for dx in (-.75*w,.75*w):
            f.rod("Iron",(u+dx,y+.016,t+h),(u+dx,y+.016,2.614),.004,5)
    if x<9:
        framed(0,-.727,1.253,1.013,.625,"Iron")
        framed(3,.724,.877,.806,.478,"OldWood")
        for i in range(7):
            u=x-1.248+.125*i
            f.box(r.choice(("OldWood","Linen","Petrol")),u,.452,.573,u+.109,.754,r.uniform(.82,.95))
    else:
        framed(2,-.882,.849,1.286,.717,"Lath")
        framed(1,.763,1.373,.83,.583,"Faded")
        for i in range(4):
            u=x+.484+i*.241
            v=.715-i*.068
            f.box("Sill",u,v,.569,u+.448,v+.046,.974)
            f.box(r.choice(("OldWood","Faded","Petrol")),u+.019,v-.011,.617,u+.423,v+.011,.955)
        for i in range(4):
            z=.591+i*.067
            f.box("Linen" if i%2==0 else "Faded",x-.512,.37,z,x-.02,.716,z+.063)


def drying(f,z):
    for x in (10.21,14.763):
        f.rod("Iron",(x,-.47,z+1.974),(x,-.311,z+.955),.022)
    f.rod("Iron",(10.21,-.462,z+1.944),(14.763,-.462,z+1.944),.007)
    for a,span,h,mat in ((10.334,.59,.697,"Petrol"),(11.04,.711,.972,"Linen"),(12.024,1.742,1.24,"Sheer")):
        def pt(i,end):
            k=i/21
            x=a+span*k
            y=-.467-.062*end+.017*sin(45*k)+.011*cos(26*k+end)
            return f.point((x,y,z+1.949-end*(h+.044*sin(6*k))))
        for i in range(21):
            ring=[pt(i,1),pt(i+1,1),pt(i+1,0),pt(i,0)]
            f.m.prism(mat,[(x,y+.005,t) for x,y,t in ring],ring)
        for u in (a+.062,a+span-.062):
            f.box("OldWood",u,-.515,z+1.908,u+.032,-.431,z+1.98)


def coolers(f):
    for x,i in ((1.544,2),(5.164,4),(5.346,1)):
        z=f.p.floors[i]+.129
        for a in (x-.308,x+.333):
            f.rod("Iron",(a,.049,z-.04),(a,-.512,z-.04),.028)
            f.rod("Iron",(a,.049,z-.222),(a,-.351,z-.016),.017)
        f.box("DirtyWhite" if i!=4 else "Base",x-.437,-.48,z-.027,x+.469,-.039,z+.49,.02)
        f.rod("Iron",(x-.116,-.484,z+.234),(x-.116,-.495,z+.234),.215,18)
        for k in range(-4,5):
            t=x-.116+k*.048
            f.rod("Zinc",(t,-.511,z+.012),(t,-.511,z+.443),.009,6)
        f.box("Sage",x+.193,-.491,z+.282,x+.42,-.474,z+.384)
        for k in range(2):
            y=z+.101+.056*k
            f.rod("Lime",(x+.423,-.18,y),(x+.582,-.18,y-.162),.021)
            f.rod("Lime",(x+.582,-.18,y-.162),(x+.633,.09,y+.291),.021)
    # A repaired panel joint, set into the strip beside the stair glazing.
    for j in (0,3,4):
        z=f.p.floors[j]
        f.box("OldPatch",5.973,-.021,z+.117,6.407,.026,z+2.779)
    for x in (.69,4.67):
        f.box("Base",x,-.052,.065,x+.938,.033,.417)
        for j in range(10):
            f.rod("Iron",(x+.035+j*.094,-.076,.074),(x+.035+j*.094,-.076,.403),.016)
