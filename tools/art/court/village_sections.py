"""Local art inserts on Brodek's north elevation. Distances in metres."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Site:
    section:int
    x0:float
    x1:float
    z0:float=.446
    z1:float=2.762

    @property
    def rectangle(self):
        return [(self.x0,self.z0),(self.x1,self.z0),(self.x1,self.z1),(self.x0,self.z1)]

    def contains(self,p,eps=0):
        return self.x0-eps<=p[0]<=self.x1+eps and self.z0-eps<=p[1]<=self.z1+eps


PIER=Site(1,2.267,3.71)
WINDOW=Site(3,6.041,7.959)
SITES=(PIER,WINDOW)
# The component variants are alternatives at a single key, never stacked.
STATES={"Intact":("Pier","Casement"),"Chipped":("Spalled","Casement"),
        "Glass":("Pier","Shards"),"Open":("Pier","Breach"),"Both":("Spalled","Breach")}


def area(poly):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))*.5


def triangles(poly):
    for i in range(1,len(poly)-1):
        tri=[poly[0],poly[i],poly[i+1]]
        if abs(area(tri))>1e-8:
            yield tri


def split(poly,axis,limit,sign):
    """Half-plane cut. Carry every vertex channel through the same interpolation."""
    keep,drop=[],[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da,db=sign*(a[axis]-limit),sign*(b[axis]-limit)
        if da>=0:
            keep.append(a)
        if da<=0:
            drop.append(a)
        if da*db<0:
            f=da/(da-db)
            vert=tuple(x+(y-x)*f for x,y in zip(a,b))
            keep.append(vert)
            drop.append(vert)
    return keep,drop


def divide(tri,site):
    left=[]
    inside=list(tri)
    for axis,limit,sign in ((0,site.x0,1),(0,site.x1,-1),(1,site.z0,1),(1,site.z1,-1)):
        inside,out=split(inside,axis,limit,sign)
        if len(inside)<3:
            return [tri],[]
        left.extend(triangles(out))
    cut=list(triangles(inside))
    if not cut:
        return [tri],[]
    if not math.isclose(sum(area(t) for t in left+cut),area(tri),abs_tol=1e-7):
        raise ValueError("Surface lost or duplicated")
    return left,cut
