"""Project one full-resolution weather texel onto an actual Battle camera."""
from math import tan,cos,sin,radians
from PIL import Image
import numpy as np
from linden_project import BUILD,WORK,read


def project(camera,point):
    if camera["fov_axis"]!="horizontal" or abs(camera["roll_deg"])>.001:
        raise ValueError("Expected a level Battle camera")
    yaw,pitch=[radians(camera[name+"_deg"]) for name in ("yaw","pitch")]
    forward=np.array([cos(yaw)*cos(pitch),sin(yaw)*cos(pitch),sin(pitch)])
    right=np.array([-sin(yaw),cos(yaw),0])
    up=np.cross(forward,right)
    # Map coordinates are east and north. World Y points south.
    ray=np.array(point)*[1.,-1.,1.]-np.array(camera["eye_world_cm"])*.01
    depth=ray@forward
    if depth<=0:
        raise ValueError("Behind eye")
    half=np.array(camera["output_size"])*.5
    focal=half[0]/tan(radians(camera["fov_h_deg"])*.5)
    return half+focal*np.array([ray@right,-ray@up])/depth


def measure(cam,doc,index,u,z,size):
    w=doc["walls"][index]
    a,b=np.array(w["uv"])
    count=np.rint((b-a)*[1.,2.]*size)
    du,dz=np.array([w["span"],w["height"]])/count
    axis=np.array(w["axis"])
    origin=np.array(doc["centroid"])+w["origin"]
    def pixel(x,h):
        return project(cam,(*list(origin+x*axis),h))
    p=pixel(u,z)
    if not np.all((p>=0)&(p<cam["output_size"])):
        raise ValueError("Patch outside frame")
    delta=[np.linalg.norm(pixel(u+du,z)-p),np.linalg.norm(pixel(u,z+dz)-p)]
    return np.rint(p).astype(int).tolist(),np.array([du,dz])*1000,np.array(delta)


def main():
    doc=read(BUILD/"plan.json")
    with Image.open(BUILD/"Coat.png") as im:
        size=im.size
    print("Texture",size)
    # Nominal base plane. These are the centres of patches defined by linden_weather.
    # The projection estimates sampling density, independent of occlusion or mip choice.
    samples=[(k,4,5.571,.853) for k in ("entry","west","game40","game90","game150")]
    for pose,i,u,z in samples+[("rail",3,3.055,2.96)]:
        pos,mm,px=measure(read(WORK/"Linden"/(pose+".json")),doc,i,u,z,size)
        print(pose,"centre",pos,"mm/texel",mm.round(2),"px/texel",px.round(2))


if __name__=="__main__":
    main()
