"""Pane-local visual variants. Coordinates span each individual pane, not the facade."""
from dataclasses import dataclass
from math import hypot,dist,isfinite
from random import Random
from variation import seed


@dataclass(frozen=True)
class Pane:
    opening:int
    light:int
    vertices:tuple
    index:int

    def at(self,u,v,d=0.):
        origin,right,_,top=self.vertices
        # Pane corners wind towards the exterior on all four surveyed walls.
        across=tuple(b-a for a,b in zip(origin,right))
        up=tuple(b-a for a,b in zip(origin,top))
        side=hypot(across[0],across[1])
        offset=(across[1]/side,-across[0]/side,0.)
        return tuple(a+u*b+v*c+d*e for a,b,c,e in zip(origin,across,up,offset))


def register(model):
    result={}
    for j,(idx,s,_,_,opening) in enumerate(model.faces):
        if model.slots[s]!="Glass":
            continue
        if not opening or len(idx)!=4:
            raise ValueError("Expected a labelled intact sheet")
        n=len(result.setdefault(opening,[]))
        result[opening].append(Pane(opening,n,tuple(model.points[i] for i in idx),j))
    if {k:len(v) for k,v in result.items()}!={k:v["lights"] for k,v in model.panes.items()}:
        raise ValueError("Incomplete sheet register")
    return result


def silhouette(address,pane,u,v,stage):
    """Spoke fan clipped to the actual frame. Later losses contain earlier ones."""
    if stage not in (1,2,3) or not (.015<u<.985 and .015<v<.985):
        raise ValueError("Use an interior point and damage stage 1 to 3")
    rng=Random(seed(address,f"pane/{pane.opening}/{pane.light}/{u:.5f}/{v:.5f}"))
    order=((0,0),(1,0),(1,1),(0,1))
    sides=[]
    for i,(x,y) in enumerate(order):
        end=order[(i+1)%4]
        n=rng.randint(6,10)
        for k in range(n):
            t=(k+(rng.uniform(-.33,.33) if k else 0))/n
            sides.append((x+(end[0]-x)*t,y+(end[1]-y)*t))
    ring=[]
    for i,(x,y) in enumerate(sides):
        short=rng.random()<.22
        amplitude=rng.uniform(.44,.82) if short else rng.uniform(.845,1.)
        # First loss is roughly circular even on the tall panes. Later stages
        # follow the same cracks out towards the putty at the frame.
        w=dist(pane.vertices[0],pane.vertices[1])
        h=dist(pane.vertices[0],pane.vertices[3])
        reach=hypot((x-u)*w,(y-v)*h)
        small=min(rng.uniform(.061,.091)/reach,.421)
        r=(small,rng.uniform(.594,.899),.991)[stage-1]*amplitude
        ring.append(((x,y),(u+(x-u)*r,v+(y-v)*r)))
    return ring


def area(points):
    return sum(a*d-b*c for (a,b),(c,d) in zip(points,points[1:]+points[:1]))*.5


def pieces(ring):
    for (a,b),(c,d) in zip(ring,ring[1:]+ring[:1]):
        # The spoke seam stays inside a convex radial wedge. Split the
        # tapered side, so it never depends on an n-gon triangulator.
        for tri in ((a,c,d),(a,d,b)):
            if area(tri)<=0:
                raise ValueError("Invalid shard winding")
            yield tri


def locate(panes,point):
    """Pick a sheet by a local 3D visual contact on the glass. Reject frames and walls."""
    if len(point)!=3 or not all(isfinite(c) for c in point):
        raise ValueError("Expected a finite local point")
    found=[]
    for family in panes.values():
        for pane in family:
            a,b,_,c=pane.vertices
            u=sum((point[j]-a[j])*(b[j]-a[j]) for j in (0,1))/(dist(a,b)**2)
            v=(point[2]-a[2])/(c[2]-a[2])
            if .015<u<.985 and .015<v<.985 and dist(pane.at(u,v),point)<.006:
                found.append((pane,round(u,5),round(v,5)))
    if len(found)>1:
        raise ValueError("Ambiguous point")
    return found[0] if found else None


def map_contact(panes,origin,point):
    """East/north in map metres, height above the house pivot."""
    return locate(panes,(point[0]-origin[0],point[1]-origin[1],point[2]))


def update(state,panes,origin,point,stage):
    match=map_contact(panes,origin,point)
    if not match:
        return dict(state)
    if stage not in (1,2,3):
        raise ValueError("Unsupported visual stage")
    pane,u,v=match
    key=f"{pane.opening}.{pane.light}"
    prior=state.get(key)
    # Preserve the first contact on this pane when damage increases. A
    # different light in the same opening receives an independent contour.
    if prior:
        u,v=prior["uv"]
        stage=max(prior["stage"],stage)
    return {**state,key:dict(uv=[u,v],stage=stage)}
