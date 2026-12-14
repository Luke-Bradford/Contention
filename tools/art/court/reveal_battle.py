"""Check a camera sweep that changes only two material slots on two registered meshes."""
import json
from math import radians,sin,cos,tan
import numpy as np
from PIL import Image
from field_check import signature
from linden_battle import TARGETS as CORNER
from linden_survey import BUILD,NAME
from rose_battle import check_run,match,frame
from reveal_project import BASE,TRIAL,WORK,HERE,HIP,GABLE,read,digest,verify

POSES=("game40","game90","game150","west","entry","rail","lime","north","face","south","sills",
       "gable","grocer","repeat","frontSun","railSun","faceSun","sillsSun","limeSun","game40Sun")
TARGETS={**CORNER,"gable":(534.,473.,4.),"lime":(528.805,532.88,.853)}
TARGETS["limeSun"]=TARGETS["lime"]
for key in ("north","face","south","repeat","faceSun"):
    TARGETS[key]=(529.66,534.3,1.63)


def points(doc,building):
    # Stay inside the three fixed casements, below the transom and above the planter.
    wall=doc["walls"][4]
    opening=next(o for o in building["openings"].values() if o["wall"]==4 and o["width"]>1.7 and o["sill"]<2)
    if opening["lights"]!=4:
        raise ValueError("Recheck the centre window")
    width=opening["width"]-.132
    mid=opening["x"]
    start=np.array(doc["centroid"])+wall["origin"]-.231*np.array(wall["normal"])
    offsets=np.concatenate([np.linspace(mid+width*(k/3-.5)+.126,mid+width*((k+1)/3-.5)-.126,36)
                            for k in range(3)])
    along,z=np.meshgrid(offsets,np.linspace(1.54,1.846,39))
    xy=start+along[:,:,None]*wall["axis"]
    return np.concatenate((xy,z[:,:,None]),axis=2)


def sample(photo,positions,cam):
    # Orthorectified sampling of the nominal glass plane, solely for a diagnostic.
    yaw,pitch=map(radians,(cam["yaw_deg"],cam["pitch_deg"]))
    f=np.array([cos(yaw)*cos(pitch),sin(yaw)*cos(pitch),sin(pitch)])
    r=np.array([-sin(yaw),cos(yaw),0])
    v=positions*[1.,-1.,1.]-np.array(cam["eye_world_cm"])*.01
    if abs(cam["roll_deg"])>.001 or np.min(v@f)<=0:
        raise ValueError("Unexpected camera roll or position")
    half=np.array(cam["output_size"])/2
    focus=half[0]/tan(radians(cam["fov_h_deg"])*.5)
    pixels=half+focus*np.stack((v@r,-(v@np.cross(f,r))),axis=-1)/(v@f)[:,:,None]
    idx=np.floor(pixels).astype(int)
    if np.any(idx<0) or np.any(idx>=cam["output_size"]):
        raise ValueError("Window outside shot")
    return photo[idx[:,:,1],idx[:,:,0]]


def diff(a,b):
    delta=np.max(np.abs(a.astype(np.int16)-b.astype(np.int16)),axis=-1)
    return dict(changed=int((delta>22).sum()),mean=round(float(delta.mean()),4))


def check(valid):
    verify(full=True)
    if signature(WORK,"","packages")!=digest(WORK/"packages.json"):
        raise ValueError("Verify the material import")
    for k,project in (("Control",BASE),("Reveal",TRIAL)):
        check_run(k,project,WORK,HERE/"reveal.ps1",mesh=HIP,poses=POSES,additional=(GABLE,))
    positions=points(read(BUILD/"plan.json"),read(BUILD/(NAME+".json")))
    frames={}
    stats={}
    panes={}
    for key in POSES:
        meta=[WORK/run/(key+".json") for run in ("Reveal","Control")]
        cameras=list(map(read,meta))
        match(key,*cameras,targets=TARGETS)
        if key=="repeat":
            for i,run in enumerate(("Reveal","Control")):
                match("face",cameras[i],read(WORK/run/"face.json"),targets=TARGETS)
        paths=tuple(frame(key,b,WORK,"Reveal",POSES) for b in (False,True))
        frames[key]=paths
        pictures=[]
        for i,path in enumerate(paths):
            if (path.stat().st_mtime_ns<meta[i].stat().st_mtime_ns or
                (i==0 and meta[i].stat().st_mtime_ns<(WORK/"packages.json").stat().st_mtime_ns)):
                raise ValueError("Stale shot "+str(path))
            valid(path,(1920,1080))
            with Image.open(path) as image:
                data=np.asarray(image)[:,:,:3]
                pictures.append(data)
            if key in ("face","north","south","repeat","faceSun"):
                panes[key,i]=sample(data,positions,cameras[i])
        stats[key]=diff(*pictures)
        count=stats[key]["changed"]
        print(key,count,stats[key]["mean"])
        if key=="grocer" and count>200 or (not key.startswith("game") and key!="grocer" and count<500):
            raise ValueError("Inspect the control and subject in "+key)
    for i,label in enumerate(("revised","original")):
        stats[label]=dict(angles=diff(panes["north",i],panes["south",i]),
                          return_to_front=diff(panes["face",i],panes["repeat",i]))
        print(label,stats[label])
        if stats[label]["return_to_front"]["mean"]>4:
            raise ValueError("Recheck the same window on return")
    stats["face_material"]=diff(panes["face",0],panes["face",1])
    if stats["face_material"]["mean"]<2:
        raise ValueError("Check glass binding")
    (WORK/"comparison.json").write_text(json.dumps(stats,indent=1))
    return frames


if __name__=="__main__":
    from gallery import valid
    check(valid)
