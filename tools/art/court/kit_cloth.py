"""ADC clothing study. Swept panels and woven tapes in the character's rest space, mm."""
from math import cos,sin,pi,copysign,exp
from collections import Counter

# Keep the existing shared cloth and trims atlas. UV1 is a separate baked finish.
CELLS={"print":(0,0,2),"cover":(2,0,1),"carrier":(3,0,1),"canvas":(2,1,1),
       "web":(3,1,1),"rubber":(1,2,1),"metal":(2,2,1),"paint":(3,2,1),
       "dark":(2,3,1),"thread":(3,3,1)}
# Complete detached pieces in the source file. Check all cut edges before export.
CUTS=(((1745,1897),(2009,2161),(3530,4735)),
      ((339,371),(387,419),(626,816)),((89,137),(145,153)))
BASE=(13968,3003,915)
SPINE="spine_03"


def cloth_uv(cell,u,v):
    a,b,span=CELLS[cell]
    return (a+span*(.059+.882*u))/4,1-(b+span*(.941-.882*v))/4


def power(x,p):
    return copysign(abs(x)**p,x)


def add(a,b):
    return tuple(x+y for x,y in zip(a,b))


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def scaled(a,s):
    return tuple(x*s for x in a)


def cross(a,b):
    x,y,z=a
    i,j,k=b
    return y*k-z*j,z*i-x*k,x*j-y*i


def unit(a):
    return scaled(a,sum(x*x for x in a)**-.5)


class Cloth:
    def __init__(self,level):
        self.level=level
        self.points=[]
        self.faces=[]
        self.bones=[]
        self.labels=[]
        self.bone=SPINE
        self.triangles=Counter()

    def vertex(self,point,label):
        self.points.append(point)
        self.bones.append(self.bone)
        self.labels.append(label)
        return len(self.points)-1

    def face(self,indices,uv,material,label,smooth=True):
        for i in range(1,len(indices)-1):
            t=(0,i,i+1)
            self.faces.append((tuple(indices[j] for j in t),tuple(cloth_uv(material,*uv[j]) for j in t),smooth))
            self.triangles[label]+=1

    def connect(self,rings,material,label,smooth=True):
        n=len(rings[0])
        for j,(low,high) in enumerate(zip(rings,rings[1:])):
            v,w=j/(len(rings)-1),(j+1)/(len(rings)-1)
            for i in range(n):
                a,b=i/n,(i+1)/n
                k=(i+1)%n
                self.face((low[i],low[k],high[k],high[i]),((a,v),(b,v),(b,w),(a,w)),material,label,smooth)
        end=[(.5+.45*cos(t*2*pi/n),.5+.45*sin(t*2*pi/n)) for t in range(n)]
        for row,order in [(rings[0][::-1],end[::-1]),(rings[-1],end)]:
            # Fan to a separate centre on the soft pieces. The perimeter is
            # sometimes nonplanar. A fan from one corner can turn inside out.
            center=self.vertex(tuple(sum(self.points[v][a] for v in row)/n for a in range(3)),label)
            for i in range(n):
                k=(i+1)%n
                self.face((row[i],row[k],center),(order[i],order[k],(.5,.5)),material,label,smooth)

    def pillow(self,label,sections,mat,n,warp=None,exponent=.59):
        rings=[]
        for r,(z,x,y,w,d) in enumerate(sections):
            ring=[]
            for i in range(n):
                angle=(i+.5)*2*pi/n
                a,b=power(cos(angle),exponent),power(sin(angle),exponent)
                p=x+a*w,y+b*d,z
                if warp:
                    p=warp(*p,a,b,r)
                ring.append(self.vertex(p,label))
            rings.append(ring)
        self.connect(rings,mat,label)
        return rings

    def tape(self,label,path,width,height,mat="web",side=(1,0,0),n=6):
        # Parallel transport the width axis. A retaining strap should follow
        # the cloth as it goes over a shoulder or around the base of a pocket.
        rings=[]
        for j,p in enumerate(path):
            tangent=unit(sub(path[min(j+1,len(path)-1)],path[max(j-1,0)]))
            out=unit(cross(tangent,side))
            side=unit(cross(out,tangent))
            loop=[]
            for i in range(n):
                theta=(i+.5)*2*pi/n
                factor=.27 if width>height*1.28 else 1
                dx=width*.5*power(cos(theta),factor)
                dy=height*.5*power(sin(theta),factor)
                loop.append(self.vertex(add(add(p,scaled(side,dx)),scaled(out,dy)),label))
            rings.append(loop)
        self.connect(rings,mat,label,width<=height*1.28 or n>4)

    def rail(self,label,path,d,mat="dark",n=5):
        direction=unit(sub(path[1],path[0]))
        axis=(1,0,0) if abs(direction[0])<.81 else (0,0,1)
        self.tape(label,path,d,d,mat,axis,n)


def straps(m):
    # The old tapes crested at 1.436 m, below the jacket. Sweep over the
    # shoulders and broaden the load panels at the top of the pack.
    lod=m.level
    for side in (-1,1):
        path=[(side*x,y,z) for x,y,z in (
            (113,-194,1273),(113,-188,1340),(121,-157,1423),(124,-118,1464),
            (122,-72,1491),(119,-17,1506),(118,28,1509),(113,76,1495),
            (107,109,1471),(98,137,1434),(90,156,1391),(82,164,1336),(79,157,1280))]
        indices=(range(13),[0,1,3,5,7,9,11,12],[0,2,5,8,12])[lod]
        m.tape("yoke",[path[i] for i in indices],64,26,"carrier",n=8 if lod==0 else 4)
        if lod==0:
            run=[(side*x,y,z) for x,y,z in (
                (109,-203,1288),(115,-195,1361),(125,-153,1444),(124,-99,1488),
                (120,-36,1518),(118,22,1522),(113,80,1508),(105,118,1478),
                (99,146,1440),(86,173,1386))]
            m.tape("strap",run,31,6,"web",n=6)
            for s in (-1,1):
                m.rail("binding",[(x+s*26,y,z-2) for x,y,z in run[1:-1]],3.4,"thread",4)
            for x,y,z in [(121,-150,1436),(111,97,1496)]:
                m.tape("keeper",[(side*x,y-6,z+5),(side*x,y+8,z+3)],63,11,"dark",n=4)
        if lod<2:
            m.tape("flank",[(side*x,y,z) for x,y,z in
                ((107,143,1173),(146,117,1155),(164,87,1138),(170,39,1112),(168,6,1100))],
                37,8,"web",(0,0,1),4)


def satchel(m):
    level=m.level
    def bend(x,y,z,a,b,j):
        # Collapsed corners and asymmetric compression at the belt lines.
        depth=3.5*sin(.053*x+.017*z)+2.7*sin(.106*z+.031*x)
        if b>0:
            depth-=5.3*exp(-((abs(x)-85)/14)**2)
        return x+1.3*sin(.05*z),y+b*depth,z+3.2*sin(x*.035+b*.74)+2.1*a
    body=[(1072,-3,199,76,42),(1084,-4,203,112,61),(1109,-3,211,134,70),
          (1156,-4,208,137,75),(1204,-1,207,130,70),(1241,1,210,134,74),
          (1267,2,206,129,69),(1285,1,208,131,72),(1344,2,205,129,70),
          (1375,4,203,122,66),(1401,3,201,104,58),(1417,6,198,74,46),(1424,5,193,46,30)]
    rows=(range(len(body)),[0,2,4,8,10,12],[1,3,8,11])[level]
    m.pillow("bag",[body[j] for j in rows],"canvas",(28,12,7)[level],bend)
    pocket=[(1101,-7,276,62,15),(1109,-6,279,88,23),(1125,-6,281,103,29),
            (1157,-5,283,105,32),(1186,-4,284,101,29),(1207,-4,283,105,31),
            (1236,-2,281,100,26),(1254,-3,279,89,23),(1263,-2,277,69,17)]
    ids=(range(9),[0,2,6,8],[1,3,7])[level]
    m.pillow("bellows",[pocket[j] for j in ids],"cover",(18,10,5)[level],bend)
    if level==2:
        return
    collar=[(1271,0,259,82,17),(1281,-1,260,105,28),(1295,0,261,111,32),
            (1342,2,255,102,32),(1360,3,251,92,30),(1376,3,241,60,21)]
    m.pillow("lid",collar if level==0 else collar[::2],"carrier",18 if level==0 else 8,bend)
    for s in (-1,1):
        # The top edges are at different heights. Take the tension line over
        # the loaded pocket rather than cutting the tapes through its corners.
        if not level:
            high=s>0
            wrap=[(163,1418),(187,1425),(220,1424),(239,1418),(255,1405),
                  (281,1361),(286,1344),(295,1295),(301,1256),(306,1230),
                  (308,1188),(306,1142),(304,1126),(294,1110),(251,1082),
                  (228,1075),(209,1076)] if high else [
                  (162,1405),(187,1413),(215,1412),(237,1408),(254,1399),
                  (281,1350),(285,1338),(294,1287),(300,1256),(309,1203),
                  (314,1154),(307,1120),(302,1102),(259,1077),(231,1066),
                  (207,1066)]
            m.tape("cinch",[(s*85,y,z) for y,z in wrap],21,6.5,"web",n=6)
        else:
            m.tape("cinch",[(s*x,y,z) for x,y,z in ((77,163,1391),(81,209,1409),
            (84,253,1380),(86,276,1341),(88,286,1293),(89,292,1250),
            (86,303,1206),(84,309,1169),(80,305,1128),(74,277,1098),(67,223,1082))][::2],
            21,6.5,"web",n=4)
        if level==0:
            clasp(m,s*85,304,1256)
            low=[(93,148),(122,152),(134,168),(137,187),(137,230),(133,251),
                 (123,266),(110,273),(82,275)] if high else [
                 (93,141),(116,144),(130,156),(138,170),(142,188),
                 (142,228),(138,248),(128,263),(115,274),(83,279)]
            top=[(94,144),(110,144),(123,155),(131,172),(134,190),(134,226),
                 (131,246),(121,260),(107,271),(83,275)] if high else [
                 (94,149),(117,154),(127,168),(131,186),(131,226),
                 (126,247),(117,259),(105,267),(83,271)]
            for z,path in [(1163,low),(1328,top)]:
                m.tape("lash",[(s*x,y,z+.10*(y-200)) for x,y in path],21,6,"web",(0,0,1),4)
            # Dangling tail of the webbing, only on the loose side.
            if s<0:
                m.tape("tail",[(-88,295,1245),(-91,321,1224),(-93,326,1191),
                              (-105,329,1168),(-110,326,1165)],16,3.3,"web",n=4)
    if level:
        return
    for y,offset,diameter,mat in [(280,0,7,"dark"),(283,4,3,"thread"),(281,-5,3,"canvas")]:
        m.rail("zip",[(x,y+dy,1350-.0038*x*x+offset+2*sin(.039*x))
                for x,dy in [(-110,-28),(-101,-14),(-82,-6),(-55,0),(-29,5),
                             (0,7),(30,6),(53,3),(81,-4),(104,-18),(113,-33)]],diameter,mat)
    for x in (-59,-34):
        z=1350-.0038*x*x
        m.tape("runner",[(x,286,z-7),(x,290,z+9)],12,7,"metal",n=4)
        m.rail("pull",[(x,291,z),(x-5,298,z-13),(x-7,303,z-26),
                      (x-3,302,z-31),(x+1,299,z-20),(x+2,291,z-3)],3.1,"dark")
    m.tape("loop",[(-65,168,1394),(-55,179,1434),(-30,185,1444),
            (29,185,1447),(53,179,1438),(65,168,1396)],22,8,"web",(0,1,0),6)
    # Rolled perimeter of the forward pocket and a shallow seam at the lid.
    seam=[(-96,283,1121),(-98,290,1154),(-102,287,1207),(-97,289,1234),
          (-75,297,1248),(-35,303,1252),(0,302,1256),(39,303,1251),(69,297,1248),
          (87,292,1238),(95,286,1211),(96,289,1165),(95,283,1124)]
    m.rail("welting",seam,6,"web")
    for z in (1146,1184,1221):
        run=[(x,y,z+.019*x+1.7*sin(x*.061+z*.031)) for x,y in
             [(-88,298),(-68,307),(-45,313),(-21,318),(0,318),(24,318),(44,315),(69,307),(86,300)]]
        m.tape("loops",run,17,4,"web",(0,0,1),4)
        for i in (2,4,6):
            x,y,t=run[i]
            m.tape("bar tack",[(x,y+2,t-7),(x+1,y+2,t+7)],3,2.1,"thread",n=4)
    m.tape("label",[(-36,292,1304),(-10,296,1306),(16,295,1305),(36,292,1304)],
           27,5,"paint",(0,0,1),4)
    for x in (-22,-16,-9,0,9,15):
        m.tape("mark",[(x,297-.003*x*x,1299),(x+1,298-.003*x*x,1311)],3,3.2,"thread",n=4)


def clasp(m,x,y,z):
    # Hollow frame, retaining tongue and two outer tabs.
    for s in (-1,1):
        m.tape("buckle",[(x+s*14,y-4,z+14),(x+s*14,y,z-16)],6,12,"rubber",n=4)
        m.tape("buckle",[(x-14,y-2-s*3,z+s*16),(x+14,y-2-s*3,z+s*16)],6,13,"rubber",(0,0,1),4)
    m.tape("tongue",[(x,y,z+16),(x,y+4,z-7)],21,11,"dark",n=4)


def belt(m):
    if m.level==2:
        return
    m.bone="pelvis"
    for sign in (-1,1):
        # A folded, empty pocket opposite a heavier, filled one.
        slim=sign>0
        x=sign*(149 if slim else 139)
        top=1028 if slim else 1045
        h=147 if slim else 117
        mat="web" if slim else "canvas"
        def warp(px,py,pz,a,b,i):
            sag=((top-pz)/h)
            ripples=(3.8 if slim else 1.9)*sin(.168*px+.045*pz)*b
            return px+sign*sag*5,py-.17*sign*(px-x)+ripples,pz+a*3.7-3*cos(a*2.1)
        rows=[(top-h*t,x,116-12*slim,w,d*(.72 if slim else 1)) for t,w,d in
              [(1,37,23),(.92,52,35),(.81,55,40),(.48,52,36),(.23,54,39),(.10,52,36),(0,44,30)]]
        m.pillow("belt",rows if not m.level else rows[::2],mat,14 if not m.level else 6,warp)
        if not m.level:
            for dz,d in ((-30,8),(-15,3)):
                m.rail("hem",[(x+a,116-12*slim+b*(.72 if slim else 1)-.17*sign*a,top+dz+h0)
                         for a,b,h0 in [(-54,9,2),(-50,29,0),(-33,38,-6),(0,41,-8),
                                        (32,39,-6),(51,24,0),(54,9,4)]],d,"carrier")
            m.tape("pocket tab",[(x,151-21*slim,top-21),(x,158-21*slim,top-35),(x-4,153-21*slim,top-68)],
                   20,5,"dark",n=4)
    m.bone=SPINE


def build(level=0):
    m=Cloth(level)
    straps(m)
    satchel(m)
    belt(m)
    return m
