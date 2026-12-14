"""Distinct base packs for two first roles, in character rest coordinates in mm."""
from math import cos, sin, pi, exp
from kit_cloth import Cloth, add

# Connected components of the Cuff source. Preserve load surfaces used by March.
SHELL={"adc":(12919,2763,888),"edp":(3889,646,165)}
FACE={"adc":(13285,2837,918),"edp":(4009,702,None)}
HOOD={"adc":(13449,2879,None),"edp":(3949,678,None)}
TAPES={"adc":((13559,13809),(2905,2931),()),"edp":((4069,4265),(726,739),())}
REMOVE=(set(range(4161,4265,8))|set(range(4357,4461,8))|{4461,4541,4565},{752,789,801},{173})
# These UV1 V values are unused on the previous meshes. FBX flips V.
TAGS={"panel":.025,"pocket":.040,"hood":.055,"binding":.070,
      "gusset":.085,"lid":.100,"roll":.115,"tie":.130,"cord":.145,"hardware":.160}


def old(team,lod):
    parts={SHELL[team][lod]:"panel",FACE[team][lod]:"pocket",HOOD[team][lod]:"hood"}
    parts.pop(None,None)
    for k in TAPES[team][lod]:
        parts[k]="binding"
    return parts


def upright(m):
    # A tall bellows pocket. Press in the outer faces at the two strap positions.
    i=m.level
    def sag(x,y,z,a,b,j):
        indent=exp(-((z-1185.)/14)**2)+exp(-((z-1324.)/16)**2)
        gather=sin(6*a+7*b+z*.083)+.52*cos(16*a-z*.045)+.4*sin(8*b-z*.16)
        pull=2.1*gather-4.1*indent
        return x+a*pull,y+b*pull,z+1.7*gather+.052*(x+165.)-.073*(y-223.)
    rows=[(1116,-151,227,30,32),(1122,-156,225,41,43),(1141,-159,225,51,51),
          (1165,-161,224,51,57),(1184,-161,224,50,55),(1205,-160,223,52,58),
          (1240,-158,221,50,56),(1280,-159,220,48,57),(1310,-156,215,50,54),
          (1326,-157,213,47,51),(1358,-156,211,44,49),(1371,-155,210,36,42)]
    if i==2:
        rows=[(1121,-157,223,42,46),(1195,-161,223,52,58),(1315,-158,217,52,57),(1377,-151,213,43,49)]
    elif i:
        rows=[rows[k] for k in (0,2,4,6,8,10,11)]
    m.pillow("gusset",rows,"canvas",(18,9,6)[i],sag,.66)
    if i==2:
        return
    def turn(x,y,z,a,b,j):
        if not j:return x,y,z
        d=2.5*cos(a*9-b*2+z*.105)+1.3*sin(b*9+a*3)
        return x+a*d,y+b*d,z+.08*(y-220.)+d+.09*(x+158.)
    top=[(1291,-162,262,36,9),(1296,-162,263,47,13),(1313,-161,251,53,29),
         (1340,-158,223,56,56),(1368,-155,214,49,55),(1380,-153,213,44,47),
         (1387,-153,213,33,31)]
    m.pillow("lid",top if i==0 else [top[k] for k in (0,3,5,6)],"web",(17,8)[i],turn,.53)
    if i:return
    # Each return disappears into the original pack wall.
    for z in (1185,1324):
        r=0 if z==1185 else 1
        path=[(-112,184,z+6),(-152,167,z),(-189,170,z-3),(-207,184,z-6),
              (-213,214,z-5),(-213,242,z-1),(-208,258,z),(-192,273+4*r,z+1),
              (-164,280+3*r,z-1),(-133,272+3*r,z),(-109,246,z+4)]
        m.tape("tie",path,22 if not r else 17,6,"web",side=(0,0,1),n=6)
    m.tape("binding",[(-155,185,1354),(-155,192,1387),(-156,212,1391),
           (-159,247,1381),(-167,265,1364),(-173,282,1333),(-173,286,1316),
           (-169,286,1276),(-172,283,1254),(-169,290,1222)],25,6,n=6)
    for z in (1269,1280,1291):
        m.tape("hardware",[(-186,286,z),(-154,286,z)],6,7,"metal",side=(0,0,1),n=5)
    for x in (-186,-154):
        m.tape("hardware",[(x,286,1267),(x,286,1293)],5,7,"metal",n=5)
    m.rail("cord",[(-201,266,1301),(-192,273,1296),(-170,276,1293),
                   (-150,275,1295),(-124,270,1301)],4.6,"web",5)


def blanket(m):
    # Tied crosswise, overhanging each side of the EDP pack. Keep below
    # the paired pouches and outside the belt at the extremities.
    level=m.level
    def centre(x):
        return x,274.+6.*sin(.018*x)+.00017*x*x,1042.+.028*x-.00021*x*x
    def radius(x):
        return 56.-6.*exp(-((abs(x)-119.)/15.)**2)+1.7*cos(.076*x)
    def wool(u,v,x,a,b,j):
        rumple=2.*sin(.058*x+7*a)+1.1*cos(13*b-.14*x)+.75*sin(13*a+11*b)
        return add(centre(x),(2.3*sin(5*a+4*b),u+a*rumple,.94*(v+b*rumple)))
    if level==0:
        xs=(-219,-214,-189,-158,-139,-126,-119,-111,-95,-46,0,
             49,93,111,119,128,143,164,187,205,213)
    elif level==1:
        xs=(-218,-184,-120,-82,0,84,120,174,213)
    else:
        xs=(-216,-95,92,212)
    m.pillow("roll",[(x,0.,0.,radius(x),radius(x)) for x in xs],"canvas",(15,9,7)[level],wool,.92)
    if level==2:return
    for s in (-1,1):
        x=119*s
        r=radius(x)+4.5
        n=12 if not level else 6
        path=[add(centre(x),(0,-r*cos(j*pi/n),-.94*r*sin(j*pi/n))) for j in range(n+1)]
        path=[(x,232,1094),*path,(x,319,1062),(x,292,1081)]
        m.tape("tie",path,25,7,"web",n=6 if not level else 4)
        if level:continue
        # A narrow return winds inward from the outer roll at each end.
        coil=[]
        for j in range(33):
            a=.389*j
            radius_at_turn=6.+3.72*a
            coil.append(add(centre(215*s-2),(s*(1.+1.7*sin(3*a)),radius_at_turn*cos(a),.95*radius_at_turn*sin(a))))
        m.rail("cord",coil,6.5,"web",4)
    m.rail("cord",[add(centre(x),(0,radius(x)*.83,-radius(x)*.5)) for x in xs],4.6,"web",5)


def build(team,lod):
    if lod not in range(3) or team not in SHELL:raise ValueError((team,lod))
    result=Cloth(lod)
    (blanket if team=="edp" else upright)(result)
    return result
