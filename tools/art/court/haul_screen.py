"""Screen footprint of the rack and load. These projections do not simulate visibility or shading."""
from math import radians,tan,cos,sin
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw
from fleet_geometry import build as previous
from haul_project import prior,KINDS,read
from haul_bind import build
from haul_check import PARK,centres,VIEWS
from fleet_check import camera


@lru_cache(maxsize=12)
def form(name,lod):
    return previous("rolls",lod) if name=="Rolls" else build(name,lod)


def pixels(points,pose,view):
    # Model axes in mm are across, up, forward. The FBX and Unreal Y conventions differ.
    x,y,z,rot=pose
    across,up,along=np.asarray(points).T*.1
    a=radians(rot)
    ex,ey,ez=view["eye_world_cm"]
    dx=x-ex+along*cos(a)+across*sin(a)
    dy=y-ey+along*sin(a)-across*cos(a)
    dz=z-ez+up
    theta=radians(view["yaw_deg"])
    p=radians(view["pitch_deg"])
    d=dx*cos(theta)+dy*sin(theta)
    factor=960/tan(radians(view["fov_h_deg"]*.5))/(cos(p)*d+sin(p)*dz)
    return np.stack((960+factor*(dy*cos(theta)-dx*sin(theta)),540-factor*(dz*cos(p)-d*sin(p))),axis=1)


def mask(mesh,pose,cam,factor=8):
    # Supersample a common local square for both silhouettes. No textures or depth buffer.
    mid=pixels([(0,2600,-370)],pose,cam)
    points=pixels(mesh.points,pose,cam)
    verts=((points-mid+64)*factor).round().astype(int)
    tile=Image.new("1",(128*factor,128*factor))
    if verts.min()<0 or verts.max()>=tile.width:raise ValueError("Projected outside tile")
    draw=ImageDraw.Draw(tile)
    for face,_,_ in mesh.faces:draw.polygon([tuple(verts[i]) for i in face],fill=1)
    return np.asarray(tile),np.ptp(points,axis=0)


def audit(cam,lod,factor=8):
    values=[]
    for name,pose,centre in zip(KINDS.values(),PARK,centres(cam),strict=True):
        mid=pixels([(0,2600,-370)],pose,cam)
        np.testing.assert_allclose(mid[0],centre[:2],atol=.5)
        before,_=mask(form("Rolls",lod),pose,cam,factor)
        current,size=mask(form(name,lod),pose,cam,factor)
        values.append([*size,current.sum()/factor**2,(current^before).sum()/factor**2])
    return np.array(values)


if __name__=="__main__":
    for height in (40,90,150):
        key=f"game{height}"
        cam=read(prior.WORK/"Shots"/"Ochre"/(key+".json"))
        camera(key,cam,VIEWS)
        for level in (0,2):
            print(key,level,audit(cam,level,16).round(2).tolist())
