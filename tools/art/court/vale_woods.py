"""Instanced crowns, clipped hedges, orchard rows and damp meadow margins."""
import math
from random import Random
from math import sin,cos,tau,pi
import bpy
from mathutils import Vector
from vale_plan import height,checks,pairs,WATER,WOODS,MAIN,road_x
from vale_homes import Batch,finish
from field_studio import surface

palette=[(.052,.034,.018),(.281,.245,.177),(.112,.059,.022),(.189,.091,.026),(.261,.151,.053),
         (.109,.101,.034),(.071,.084,.023),(.047,.065,.028),(.031,.052,.025),(.017,.035,.023),
         (.164,.125,.046),(.219,.181,.101),(.061,.053,.027),(.076,.089,.034)]
rng=Random(347)
def crown(m,point,size,k,n=45):
    x,y,z=point
    dx,dy,dz=size
    # A recessed woody centre and sprays reaching past the boundary.
    for i in range(n):
        a=tau*rng.random()
        t=rng.uniform(-1,1)
        f=rng.uniform(.55,1.046)
        u=math.sqrt(1-t*t)
        v=Vector((dx*cos(a)*u,dy*sin(a)*u,dz*t))
        o=Vector(point)
        tip=o+v*f
        left=Vector((-sin(a)*dx,cos(a)*dy,.127*dz))
        side=rng.uniform(.095,.222)
        c=o+v*f*.49
        col=rng.choice(k)
        m.face([c-left*side,tip,c+left*side],col)
        m.face([c+Vector((.177*dx,.084*dy,.269*dz)),tip,c-Vector((.132*dx,.192*dy,.231*dz))],rng.choice(k))
        s=Vector((.106*dx,.113*dy,.15*dz))
        m.face([tip+left*.122,tip-left*.112-s*.56,tip+s*.63],rng.choice(k))
        if n==31:
            for j in range(3):
                stem=tip+left*rng.uniform(-.21,.21)+s*rng.uniform(-.9,.9)
                m.face([stem-left*.066,stem+s*.397,stem+left*.079-s*.305],rng.choice(k))

def deciduous(m,i):
    col=([3,4,4,10],[2,2,3,5],[5,6,13,10],[5,10,10,4],[7,6,5,6],[2,5,10,12])[i%6]
    bark=1 if i==3 else 0
    bare=i>=6
    p=Vector((0,0,-.51))
    for j in range(6):
        q=Vector((rng.uniform(-.389,.389),rng.uniform(-.31,.42),1.37*(1+j)))
        m.rod(p,q,.248-.033*j,bark,.215-.033*j,7)
        p=q
    for j in range(20):
        a=tau*.382*j
        f=j/20
        base=Vector((0,0,2.12+f*5.642))
        direct=Vector((cos(a),sin(a),0))
        side=Vector((-sin(a),cos(a),0))
        end=base+direct*rng.uniform(2.75,4.386)*(1-.784*f*f)+Vector((0,0,rng.uniform(2.45,4.329)))
        fork=base.lerp(end,.433)+side*rng.uniform(-.454,.453)
        m.rod(base,fork,.101-.041*f,bark,.067)
        for k in (-1,0,1):
            tip=end+side*(k*1.22)+Vector((0,0,rng.uniform(-.851,.871)))
            mid=fork.lerp(tip,.49)+direct*rng.uniform(-.41,.34)
            m.rod(fork,mid,.054,0,.031)
            m.rod(mid,tip,.031,0,.009)
            for u in (-1,1):
                v=tip+side*.637*u+Vector((0,0,rng.uniform(-.11,.733)))
                m.rod(mid,v,.021,0,.004)
                if bare:
                    for l in (-1,0,1):
                        w=v+side*rng.uniform(-.23,.238)+direct*l*.428+Vector((0,0,rng.uniform(.27,1.1)))
                        m.rod(v,w,.009,0,.002,3)
            if not bare:
                z=rng.uniform(1.217,1.982)
                crown(m,tip,(z,z*.932,z*.986),col,31)
    return m.make('Old orchard tree' if bare else 'Autumn crown')

def fir(m,i):
    m.rod((0,0,-.79),(0,0,18),.336,0,.05,7)
    for j in range(75):
        f=j/74
        z=4.74+12.98*f+rng.uniform(-.32,.35)
        a=j*2.399
        d=Vector((cos(a),sin(a),0))
        w=Vector((-sin(a),cos(a),0))
        base=Vector((0,0,z))
        tip=base+d*(.33+3.619*(1-f)**.772)*rng.uniform(.61,1.18)
        tip.z+=1.17*f-.64
        m.rod(base,tip,.049,0,.009,4)
        for k in range(4):
            point=base.lerp(tip,.37+.19*k)+w*rng.uniform(-.41,.41)
            width=(1.41-.596*f)*(1-.135*k)
            crown(m,point,(width,width,width*.683),[9,8,9,7 if i%2 else 8],9)
    return m.make('Scots pine')

def growth(world,layout):
    m=Batch([finish('Leaf '+str(i),c) for i,c in enumerate(palette)])
    trees=[deciduous(m,i) for i in range(8)]
    pines=[fir(m,i) for i in range(3)]
    hedges=[]
    for i in range(7):
        for t in range(8):
            p=(rng.uniform(-1.53,1.52),rng.uniform(-.476,.494),rng.uniform(.64,1.479))
            m.rod((p[0],p[1],-.31),p,.042,0,.012,4)
            crown(m,p,(1.29,1.246,1.034),[5,6,7,13,10] if i%3 else [3,5,10,12],51)
        hedges.append(m.make('Thorn and hazel'))
    reeds=[]
    for k in range(4):
        for i in range(127):
            u,v=rng.uniform(-1.27,1.228),rng.uniform(-.66,.66)
            z=rng.uniform(.294,1.076)
            m.face([(u-.046,v,-.049),(u+.039,v+.065,-.052),(u+.42,v+.072,z)],rng.choice([10,11,6,5]))
        reeds.append(m.make('Sedge'))
    # Linked data, keeping the edit file small even with a complete tree line.
    def plant(src,x,y,s,angle=None):
        ob=bpy.data.objects.new(src.name,src.data)
        ob.location=(x,y,height(x,y)-.032)
        ob.scale=(s,s,s*rng.uniform(.867,1.121))
        ob.rotation_euler.z=rng.random()*tau if angle is None else angle
        layer.objects.link(ob)
        return ob
    def group(name):
        layer=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(layer)
        return layer
    layer=group('Orchards and avenue')
    for t in world['trees']:
        x,y=t['at']
        kind=t['asset']
        ix={'tree_lime_avenue':[2,4,5,6],'tree_oak':[0,1,5],'tree_alder':[4,2,7],
            'tree_birch':[3,3,6],'tree_fruit':[1,3,5,6,7],'tree_yard':[0,2,6,7]}[kind]
        plant(trees[rng.choice(ix)],x,y,t['height_m']/12.9)
    layer=group('Shelter belts')
    # Reject hedging over a drive and give the road a full verge.
    strips=[seg for row in world['terrain'] if 'line' in row for seg in pairs(row['line'])]
    def distance(x,y,seg):
        (a,b),(c,d)=seg
        t=max(0,min(1,((x-a)*(c-a)+(y-b)*(d-b))/((c-a)**2+(d-b)**2)))
        return math.hypot(x-a-t*(c-a),y-b-t*(d-b))
    for row in world['features']:
        if row['type']!='hedge':continue
        small=row['line'][0][0] in range(386,607) and row['line'][0][1] in range(300,680)
        for (a,b),(c,d) in pairs(row['line']):
            angle=math.atan2(d-b,c-a)
            count=math.ceil(math.hypot(c-a,d-b)/(1.899 if small else 2.717))
            for j in range(count):
                t=(j+.5)/count
                x=a+t*(c-a)+rng.uniform(-.36,.36)
                y=b+t*(d-b)+rng.uniform(-.31,.31)
                if abs(x-road_x(y))<6.1 or any(distance(x,y,seg)<3.16 for seg in strips):continue
                plant(rng.choice(hedges),x,y,rng.uniform(.632,.811) if small else rng.uniform(.839,1.485),angle)
                if not small and rng.random()<.069:plant(rng.choice(trees),x,y,rng.uniform(.526,1.12))
    for plot in layout['plots']:
        x,y,s=plot['x'],plot['y'],plot['side']
        w=plot['width']//2
        for u,v in ((10,-5),(11,4),(plot['depth']-7,w-3),(plot['depth']-16,-w+3)):
            for j in range(rng.randint(2,5)):
                xx=x+s*(u+j*1.34)
                yy=y+v+rng.uniform(-.87,.91)
                if abs(yy-plot['drive'])>2.4 and (u!=10 and u!=11 or j<2):
                    plant(rng.choice(hedges),xx,yy,rng.uniform(.43,.973))
    for y in range(326,679,2):
        for s in (-1,1):
            x=road_x(y)+s*rng.uniform(4.184,5.26)
            if s==1:continue
            if any(distance(x,y,seg)<2.1 for seg in strips[16:]):continue
            plant(rng.choice(reeds),x,y,rng.uniform(.424,.867),1.61)
    layer=group('Marsh edge')
    for (a,b),(c,d) in pairs(WATER+[WATER[0]]):
        for i in range(int(math.hypot(c-a,d-b)*1.18)):
            t=rng.random()
            plant(rng.choice(reeds),a+t*(c-a)+rng.uniform(-1.4,1.4),b+t*(d-b)+rng.uniform(-1.41,1.42),rng.uniform(.727,1.916),math.atan2(d-b,c-a))
            if i%9==3:plant(rng.choice(hedges),a+t*(c-a),b+t*(d-b),rng.uniform(.825,1.527))
    for index,poly in enumerate(WOODS):
        layer=group('Woods '+str(index+1))
        xx,yy=zip(*poly)
        for j in range(min(yy),max(yy)+1,8):
            for i in range(min(xx),max(xx)+1,8):
                x,y=i+rng.uniform(-4,4),j+rng.uniform(-4,4)
                if not checks.inside((x,y),poly):continue
                density=.5+.23*sin(x*.036+y*.059)+.207*cos(y*.064-x*.021)
                if rng.random()<.066:continue
                if rng.random()<density:plant(rng.choice(pines),x,y,rng.uniform(.744,1.389))
                else:plant(rng.choice(trees[:6]),x,y,rng.uniform(.87,1.67))
        for (a,b),(c,d) in pairs(poly+poly[:1]):
            for i in range(int(math.hypot(c-a,d-b)/3.8)):
                t=rng.random()
                x,y=a+t*(c-a)+rng.gauss(0,5.6),b+t*(d-b)+rng.gauss(0,5.62)
                plant(rng.choice(hedges if rng.random()<.707 else trees),x,y,rng.uniform(.6,1.49))
    layer=group('Beyond the map')
    for edge in range(4):
        for j in range(470):
            x,y=rng.uniform(-89,1125),rng.uniform(-89,-11)
            if edge%2==1:y=1024-y
            if edge>1:x,y=y,x
            if abs(x-504)<16 and edge<2:continue
            plant(rng.choice(pines if rng.random()<.538 else trees[:6]),x,y,rng.uniform(.837,1.36))
    for ob in trees+pines+hedges+reeds:bpy.data.objects.remove(ob,do_unlink=True)
