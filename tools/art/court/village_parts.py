"""Build separate replaceable wall inserts in the original house's local frame."""
from collections import Counter
from dataclasses import replace
import math
import random
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from village_source import load,kit,glb
from village_sections import PIER,WINDOW,SITES,divide,STATES
from model import Mesh,UP,triangulate
from mathutils import Vector


def wall_coords(w,p):
    d=p.xy-w.a
    return d.dot(w.along),p.z,d.dot(w.inside)


def partition(base,w):
    body=Mesh(base.survey,0)
    panels={site:Mesh(base.survey,0) for site in SITES}
    for face in base.faces:
        if face.part.startswith(("opening/2/0/","interior/room/2/0")):
            # Only the scheduled casement, never opening 01 or 02.
            panels[WINDOW].faces.append(face)
            continue
        if face.part!="wall/0/2":
            body.faces.append(face)
            continue
        coords=[wall_coords(w,p) for p in face.points]
        if not any(all(abs(t[2]-side)<1e-5 for t in coords) for side in (0,kit.MASONRY)):
            # Include the reveal from front render through to internal plaster.
            if all(WINDOW.contains(t) for t in coords):
                panels[WINDOW].faces.append(face)
            else:
                body.faces.append(face)
            continue
        tri=[(*t[:2],*p,*uv,*wear) for t,p,uv,wear in zip(coords,face.points,face.uv0,face.uv1)]
        def piece(points):
            return replace(face,points=tuple(Vector(t[2:5]) for t in points),
                           uv0=tuple(t[5:7] for t in points),uv1=tuple(t[7:9] for t in points))
        leftover=[tri]
        for site in SITES:
            next_set=[]
            for t in leftover:
                outside,cut=divide(t,site)
                next_set+=outside
                panels[site].faces.extend(piece(p) for p in cut)
            leftover=next_set
        if len(leftover)==1 and leftover[0] is tri:
            body.faces.append(face)
        else:
            body.faces.extend(piece(p) for p in leftover)
    return body,panels[PIER],panels[WINDOW]


def pane_mesh(original,w):
    result=Mesh(original.survey,0)
    glass=[f for f in original.faces if f.material==kit.GLASS]
    assert len(glass)==2
    for face in original.faces:
        if face.material!=kit.GLASS and not face.part.endswith("/meeting_rail"):
            result.faces.append(face)
    # A partial rail remains connected at each stile. Only small, sharp pieces remain in the rebates.
    r=random.Random(1629)
    corners=[wall_coords(w,p) for face in glass for p in face.points]
    x0=min(p[0] for p in corners)
    x1=max(p[0] for p in corners)
    z0=min(p[1] for p in corners)
    z1=max(p[1] for p in corners)
    n=corners[0][2]
    original_uv=[uv for face in glass for uv in face.uv0]
    u0,v0=map(min,zip(*original_uv))
    u1,v1=map(max,zip(*original_uv))
    def pane_uv(p):
        x,z,_=wall_coords(w,p)
        return u0+(x-x0)*(u1-u0)/(x1-x0),v1-(z-z0)*(v1-v0)/(z1-z0)
    ring=[(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
    for a,b in zip(ring,ring[1:]+ring[:1]):
        dx,dz=b[0]-a[0],b[1]-a[1]
        for i in range(7):
            t=i/7
            u=(i+r.uniform(.33,.97))/7
            v=(t+u)/2
            reach=r.uniform(.043,.29)
            points=[w.point(a[0]+t*dx,n,a[1]+t*dz),w.point(a[0]+u*dx,n,a[1]+u*dz),
                    w.point(a[0]+v*dx-dz*reach,n-r.uniform(.009,.07),a[1]+v*dz+dx*reach)]
            result.prism(points,Vector((*w.inside,0))*.006,kit.GLASS,"glass/remnant",
                          uv=pane_uv,weather=w.weather,tint=glass[0].color)
    for start,end,h in ((x0,x0+.239,1.618),(x1-.147,x1,1.672)):
        result.beam(w.point(start,.231,h),w.point(end,.231,1.667),.037,.038,
                    kit.PAINT,"joinery/rail",tint=(.55,.51,.42))
    return result


def panel(mesh,w,border,interior,n,material,tint,key,reverse=False):
    points,tris=triangulate([Vector(p) for p in border],[[Vector(p) for p in hole] for hole in interior])
    for tri in tris:
        order=tri[::-1] if reverse else tri
        mesh.face([w.point(points[j].x,n,points[j].y) for j in order],material,key,
                  uv=w.surface(material),weather=w.weather,tint=tint)


def jagged(r,x,z,width,height,size,count=48):
    # Broken masonry, with irregular steps across courses and smaller chips in the render.
    loop=[]
    for i in range(count):
        t=(i+r.uniform(-.19,.19))*math.tau/count
        c,s=math.cos(t),math.sin(t)
        k=r.uniform(1-size,1+size)
        loop.append((x+width*k*math.copysign(abs(c)**.68,c),z+height*k*math.copysign(abs(s)**.68,s)))
    return loop


def rim(mesh,w,loops,key,r):
    for j,((a,n),(b,m)) in enumerate(zip(loops,loops[1:])):
        assert len(a)==len(b)
        for i in range(len(a)):
            mat=kit.LIME if j==0 or j==len(loops)-2 and m>.35 else kit.BRICK
            k=r.uniform(.57,.93)
            tint=(k,k*.96,k*.88) if mat==kit.LIME else (k,k*.8,k*.66)
            def v(pt,h):
                return w.point(pt[0],h,pt[1])
            points=[v(a[i-1],n),v(a[i],n),v(b[i],m),v(b[i-1],m)]
            mesh.polygon(points,mat,key,uv=w.surface(mat),weather=w.weather,tint=tint)


def faults(mesh,w,site,edge,r):
    for i in range(1,len(edge),5):
        x,z=edge[i]
        t=i*math.tau/len(edge)
        for j in range(6):
            step=r.uniform(.046,.138)
            turn=t+r.uniform(-.77,.77)
            u=x+step*math.cos(turn)
            v=z+step*math.sin(turn)
            if not site.contains((u,v),-.019):
                break
            a,b=.010*(1-j/7)*math.sin(turn),-.010*(1-j/7)*math.cos(turn)
            mesh.polygon([w.point(s,-.004,h) for s,h in ((x+a,z+b),(u+a,v+b),(u-a,v-b),(x-a,z-b))],
                         kit.MINERAL,"hairline",tint=(.118,.106,.09))
            x,z=u,v


def rubble(mesh,w,r,x,length,count):
    for j in range(count):
        s=x+r.uniform(-length,length)
        n=-.087-r.random()**1.71*1.22
        radius=.019+.105*r.random()**3
        h=radius*r.uniform(.39,1.17)
        pts=jagged(r,s,n,radius,radius*.7,.177,r.randint(5,8))
        base=[w.point(a,b,.004) for a,b in pts]
        lip=[w.point(s+(a-s)*.69,n+(b-n)*.69,h*r.uniform(.67,1.13)) for a,b in pts]
        mat=r.choice((kit.LIME,kit.BRICK,kit.BRICK,kit.MINERAL))
        tint=(.58,.48,.39) if mat==kit.BRICK else (.66,.63,.58)
        mesh.polygon(base[::-1],mat,"fall/base",tint=tint)
        mesh.polygon(lip,mat,"fall/top",tint=tint)
        for i,p in enumerate(base):
            mesh.polygon([base[i-1],p,lip[i],lip[i-1]],mat,"fall/edge",tint=tint)


def worn(pier,w,tint):
    mesh=Mesh(pier.survey,0)
    # Preserve the entire inner leaf. A shallow defect cannot open the room.
    mesh.faces=[f for f in pier.faces if all(wall_coords(w,p)[2]>.35 for p in f.points)]
    r=random.Random(718)
    a=jagged(r,2.984,1.64,.449,.531,.244)
    b=[(2.984+(x-2.984)*.91,1.64+(z-1.64)*.89) for x,z in a]
    panel(mesh,w,PIER.rectangle,[a],0,kit.LIME,tint,"outer")
    rim(mesh,w,[(a,0),(b,.024)],"lip",r)
    panel(mesh,w,b,[],.024,kit.BRICK,(.71,.59,.49),"exposed")
    faults(mesh,w,PIER,a,r)
    rubble(mesh,w,r,3,.57,44)
    return mesh


def opening(w,survey,tint):
    mesh=Mesh(survey,0)
    r=random.Random(17031)
    x,z=7.015,1.568
    a=jagged(r,x,z,.813,.941,.12)
    def inner(scale):
        return [(x+(s-x)*scale*r.uniform(.964,1.024),z+(h-z)*scale*r.uniform(.966,1.041)) for s,h in a]
    b,c,d,e,f=[inner(k) for k in (.936,.817,.829,.879,.932)]
    panel(mesh,w,WINDOW.rectangle,[a],0,kit.LIME,tint,"render")
    panel(mesh,w,WINDOW.rectangle,[f],.38,kit.LIME,(.56,.50,.43),"plaster",True)
    rim(mesh,w,[(a,0),(b,.019),(c,.057),(d,.317),(e,.351),(f,.38)],"broken",r)
    faults(mesh,w,WINDOW,a,r)
    # The rough opening has a full-depth reveal. Dark room and fragments sit behind it.
    for i in range(12):
        h=.724+i*.144
        s=x+(-1 if i%2 else 1)*r.uniform(.589,.662)
        w.block(mesh,"brick/header",kit.BRICK,s,r.uniform(.122,.241),h,
                (.209,.163,.119),(.51,.46,.393))
    w.block(mesh,"room/back",kit.LIME,x,3.64,1.465,(3.31,.103,2.85),(.254,.232,.193))
    for side in (-1,1):
        w.block(mesh,"room/side",kit.LIME,x+side*1.611,2.0,1.459,(.095,3.208,2.858),(.406,.392,.366))
        w.block(mesh,"room/skirting",kit.TIMBER,x+side*1.54,2,.139,(.05,3.238,.186),(.235,.177,.113))
    w.block(mesh,"room/rail",kit.TIMBER,x,3.541,.14,(3.18,.044,.198),(.258,.196,.159))
    # A boarded door and a writing table give the shadowed room a scale reference.
    # All are inside this room. Only the finish can project beyond the front plane.
    def furnishing(part,mat,s,n,h,dims,tint):
        w.block(mesh,"room/"+part,mat,x+s,n,h,dims,tint,grain=True)
    wood=(.394,.31,.207)
    trim=(.77,.729,.624)
    furnishing("door",kit.TIMBER,.36,3.555,1.028,(.884,.056,2.056),wood)
    for side in (-1,1):
        furnishing("jamb",kit.PAINT,.36+side*.483,3.481,1.046,(.082,.085,2.092),trim)
        for level in (.59,1.54):
            furnishing("inset",kit.TIMBER,.36+side*.176,3.51,level,(.295,.04,.771),(.243,.186,.141))
    furnishing("head",kit.PAINT,.36,3.49,2.104,(1.08,.086,.115),trim)
    furnishing("knob",kit.SHEET,.734,3.455,.98,(.061,.089,.049),(.459,.407,.311))
    furnishing("top",kit.TIMBER,-.79,2.29,.817,(1.368,.714,.056),wood)
    furnishing("apron",kit.PAINT,-.79,1.997,.736,(1.284,.065,.117),(.18,.225,.212))
    for sx in (-1,1):
        for sy in (-1,1):
            furnishing("leg",kit.TIMBER,-.79+sx*.595,2.29+sy*.273,.393,(.069,.069,.786),wood)
    for i in range(4):
        furnishing("book",kit.PAINT,-.802+.023*i,2.146,.858+i*.032,
                   (.31-.018*i,.209,.031),trim if i%2 else wood)
    for a,b in [((6.45,.24,.875),(7.537,.204,.741)),((7.588,.197,.76),(7.47,.27,1.369)),
                ((6.438,.25,.88),(6.914,.361,1.13)),((7.41,.23,2.288),(7.002,.276,2.408))]:
        mesh.beam(w.point(*a),w.point(*b),.063,.074,kit.PAINT,"wood/fracture",tint=(.431,.37,.289))
    rubble(mesh,w,r,x,.8,133)
    return mesh


def variants():
    building,base,record=load()
    wall=building.ranges[0].walls[2]
    assert wall.length==12 and wall.along.x==-1 and abs(wall.openings[0].mid-7)<.001
    body,pier,window=partition(base,wall)
    tint=building.ranges[0].style.facade
    meshes={"Shell":body,"Pier":pier,"Casement":window,
            "Shards":pane_mesh(window,wall),"Spalled":worn(pier,wall,tint),
            "Breach":opening(wall,base.survey,tint)}
    for name,m in meshes.items():
        print(name,len(m.faces),Counter(f.material for f in m.faces))
    return base,meshes,record


if __name__=="__main__":
    variants()
