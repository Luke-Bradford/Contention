"""Reduce the actual planted gardens for the three game cameras, keeping plots and plant positions fixed."""
from math import dist
from home_mesh import Mesh,add,sub,mul,unit,cross
from frontage_form import garden
from sill_form import face


def compact(rec):
    src=garden(rec)
    out=Mesh(None)
    out.slots=src.slots.copy()
    def pts(i):
        return [src.points[j] for j in src.faces[i][0]]
    def average(points):
        return mul(tuple(map(sum,zip(*points))),1./len(points))
    def keep(i):
        indices,slot,c,*_=src.faces[i]
        face(out,[src.points[j] for j in indices],src.slots[slot],c)
    start=0
    for name,triangles in src.tags.items():
        out.section(name)
        # The construction order is the order of the named beds in the source.
        end=start
        remaining=triangles
        while remaining>0:
            remaining-=len(src.faces[end][0])-2
            end+=1
        if remaining:
            raise ValueError("Check section boundary "+name)
        i=start
        leaves=0
        blades=0
        heads=0
        while i<end:
            indices,slot,c,*_=src.faces[i]
            mat=src.slots[slot]
            a=pts(i)
            if name=="seat":
                if max(dist(a[0],v) for v in a[1:])>.118:
                    keep(i)
            elif len(a)==8 and mat in ("Mineral","Clay"):
                # Retain the top and four principal sides so sun still catches a slim
                # edge. Drop the narrow corner facets and inset bevel at game scale.
                if i+17>end or any(len(src.faces[j][0])!=4 for j in range(i+1,i+17)):
                    raise ValueError("Expected an edged stone")
                keep(i)
                for j in range(8):
                    k=(j+1)%8
                    if dist(a[j],a[k])>.083:
                        foot=pts(i+1+j)
                        face(out,[foot[0],foot[1],a[k],a[j]],mat,mul(c,.61))
                i+=17
                continue
            elif mat!="SillTint":
                keep(i)
            elif len(a)==5:
                # Thin stems become a two-sided ribbon across the diagonal of the map camera.
                b=pts(i+1)
                p,q=average(a),average(b)
                n=mul(unit(cross(sub(q,p),(.809,.588,0))),dist(p,a[0])*1.28)
                if dist(p,q)>.13:
                    face(out,[add(p,n),sub(p,n),sub(q,n),add(q,n)],mat,c)
                i+=7
                continue
            elif len(a)==4:
                blades+=1
                b=pts(i+1)
                if len(b)!=3 or b[2][2]<0:
                    raise ValueError("Expected grass blade")
                if blades%5==0 and b[2][2]>.09:
                    mid=average(a[:2])
                    n=mul(sub(a[1],mid),2.7)
                    face(out,[sub(mid,n),add(mid,n),b[2]],mat,c)
                i+=2
                continue
            elif len(a)==3 and i+3<end and a[0]==pts(i+2)[0] and a[2]==pts(i+1)[0]:
                # Four triangles on a folded leaf. Keep alternate sprays, widening their
                # outermost leaves to retain crown cover at subpixel scale.
                if a[0][2]>.131:
                    leaves+=1
                    if leaves%5 in (0,2):
                        tip=pts(i+1)[2]
                        side=pts(i+2)[1]
                        middle=average([a[0],tip])
                        def enlarged(p):
                            return add(middle,mul(sub(p,middle),1.415))
                        face(out,[enlarged(p) for p in [a[0],a[1],tip,side]],mat,mul(c,1.13))
                i+=4
                continue
            elif len(a)==3:
                # Dried flower heads. Four spokes share a point on the stalk.
                if i+3>=end or any(pts(k)[0]!=a[0] for k in range(i+1,i+4)):
                    raise ValueError("Missing seed head")
                # A change to a different bed must never move the surviving heads.
                heads+=1
                if heads%3==1:
                    face(out,[a[0],a[1],pts(i+2)[1]],mat,c)
                i+=4
                continue
            else:
                raise ValueError((i,mat,len(a)))
            i+=1
        start=end
    if start!=len(src.faces) or set(src.tags)!=set(out.tags) or set(range(len(src.slots)))!={f[1] for f in out.faces}:
        raise ValueError("Lost garden section")
    return out
