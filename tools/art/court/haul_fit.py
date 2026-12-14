"""Measure webbing fit over the crowns, from source triangles in millimetres."""
from itertools import groupby
import numpy as np
from haul_form import build
from haul_project import KINDS


def sample(tris,x,z):
    # Vertical rays hit all levels of a closed bag and the folded strap.
    a,b,c=tris.transpose((1,0,2))
    b,c=b-a,c-a
    det=b[:,0]*c[:,2]-c[:,0]*b[:,2]
    use=abs(det)>1.e-8
    a,b,c,det=a[use],b[use],c[use],det[use]
    dx=x[:,None]-a[:,0]
    dz=z[:,None]-a[:,2]
    u=(dx*c[:,2]-dz*c[:,0])/det
    v=(dz*b[:,0]-dx*b[:,2])/det
    keep=(u>=-1.e-8)&(v>=-1.e-8)&(u+v<=1.00000001)
    return np.where(keep,a[:,1]+u*b[:,1]+v*c[:,1],np.nan)


def gaps(key,lod,make=build):
    obj=make(key,lod)
    p=np.asarray(obj.points)
    f=np.array([tri for tri,_,_ in obj.faces])
    groups=[]
    start=0
    for part,points in groupby(obj.labels):
        end=start+sum(1 for _ in points)
        if part in ("holdall","wool roll","waxed cover"):
            shell=p[f[(f[:,0]>=start)&(f[:,0]<end)]]
            count={"holdall":2,"wool roll":2,"waxed cover":3}[part]
        if part=="webbing":
            for ids in np.split(np.arange(start,end),count if lod else 1):
                loop=p[f[(f[:,0]>=ids[0])&(f[:,0]<=ids[-1])]]
                low,high=p[ids].min(0),p[ids].max(0)
                # Stay within the upper central half, away from the curved end returns.
                x,y,z=((low+high)/2)[:,None]
                w,h,d=high-low
                u,v=np.meshgrid(x+w*np.array([-.35,0,.35]),z+d*np.linspace(-.25,.25,31))
                vertices=shell[:,:,0]
                near=shell[(vertices.max(1)>=u.min())&(vertices.min(1)<=u.max())]
                bag=np.nanmax(sample(near,u.ravel(),v.ravel()),axis=1)
                band=sample(loop,u.ravel(),v.ravel())
                top=np.nanmax(band,axis=1)
                inner=np.nanmin(np.where(band>y,band,np.nan),axis=1)
                result=np.stack((inner-bag,top-bag),axis=1)
                if not np.isfinite(result).all():raise ValueError("Missing intersection")
                groups.append(result)
        start=end
    return np.asarray(groups)


def summary(samples):
    inner=samples[:,:,0]
    return [*np.round(np.percentile(inner,[0,50,95,100]),2),round(samples[:,:,1].min(),2)]


if __name__=="__main__":
    for name in KINDS.values():
        for i in range(3):
            data=gaps(name,i)
            print(name,i,len(data),*[float(v) for v in summary(data)])
