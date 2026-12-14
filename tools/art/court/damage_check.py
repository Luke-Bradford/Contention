"""Verify visible change and recovery on the same placed workshop in the Battle scenario."""
import json
import re

import numpy as np
from PIL import Image

from field_check import camera,read,signature
from field_snapshot import FIELD,digest

SEQUENCE={"whole":0,"chipped":1,"open":2,"back":1,"restore":-1}
POSES=("wall","yard","40")


def shot(root,state,pose):
    name=state+"_"+pose
    i=3*list(SEQUENCE).index(state)+POSES.index(pose)+1
    return root/"Damage"/f"Damage_{i:02}_{name}.png"


def changes(a,b):
    d=np.max(np.abs(a.astype(np.int16)-b.astype(np.int16)),axis=2)>25
    # Camera at x=492.94 looks square on from y=473.66, 96 degrees horizontally.
    # Sills and debris stay within the middle of the two projected sites.
    return [round(float(r.mean()),5) for r in (d[318:713,286:626],d[268:790,1185:1674],d[150:738,716:1056])]


def assess(frames):
    results={name:changes(frames[a],frames[b]) for name,a,b in (
        ("light","whole","chipped"),("deeper","chipped","open"),
        ("return","chipped","back"),("restore","whole","restore"))}
    a,b,c,d=results.values()
    if a[0]<.04 or a[1]<.025 or a[2]>.04:
        raise ValueError("Both light repairs should be visible with clear wall between them "+str(a))
    if b[0]>.055 or b[1]<.15 or b[2]>.04:
        raise ValueError("Change should be concentrated on the second site "+str(b))
    if max(*c,*d)>.04:
        raise ValueError("Failed to recover the earlier views "+str((c,d)))
    return results


def projected_sites(pose):
    """Project the measured pier, window and intervening plaster into a level capture."""
    if abs(pose["roll_deg"])>.001:
        raise ValueError("Use an unrolled camera")
    yaw,tilt,h=np.radians([pose[k] for k in ("yaw_deg","pitch_deg","fov_h_deg")])
    eye=np.array(pose["eye_world_cm"])/100
    centres=[]
    for x in (495.26,491.02,492.94):
        dx,dy,dz=np.array([x,-470.,1.6])-eye
        forward=dx*np.cos(yaw)+dy*np.sin(yaw)
        depth=forward*np.cos(tilt)+dz*np.sin(tilt)
        if depth<=0:
            raise ValueError("Camera on wrong side of house")
        scale=960/np.tan(h*.5)/depth
        centres.append((round(960+(-dx*np.sin(yaw)+dy*np.cos(yaw))*scale),
                        round(540-(dz*np.cos(tilt)-forward*np.sin(tilt))*scale)))
    return centres


def overview(root,pose,camera_data):
    """Check location and restoration at game scale without counting clouds, grass or units."""
    sites=projected_sites(camera_data)
    w,h=(28,40) if pose=="40" else (41,68)
    if any(x<w or x>1920-w or y<h or y>1080-h for x,y in sites):
        raise ValueError("Study region outside camera "+pose)
    samples={}
    for state in SEQUENCE:
        with Image.open(shot(root,state,pose)) as im:
            rgb=np.asarray(im.convert("RGB"),dtype=np.int16)
            samples[state]=np.stack([rgb[y-h:y+h,x-w:x+w] for x,y in sites])
    def count(a,b):
        delta=np.max(np.abs(samples[a]-samples[b]),axis=-1)>25
        return delta.sum(axis=(1,2))
    light=count("whole","chipped")
    deeper=count("chipped","open")
    repeat=count("chipped","back")
    restored=count("whole","restore")
    print(pose,"changed pixels at pier, window, clear wall",light,deeper,repeat,restored)
    area=4*w*h
    if (light[0]<.03*area or light[1]<.004*area or deeper[1]<.15*area or
        max(light[2],deeper[0],deeper[2],*repeat,*restored)>.04*area):
        raise ValueError("Check workshop damage at "+pose)


def check(root=FIELD,valid=None):
    folder=root/"Damage"
    specs=read(root/"Build/states.json")
    base=read(root/"Granary/bindings.json")["Granary"]
    control=read(root/"Build/Granary.json")
    bindings=read(folder/"bindings.json")
    if set(bindings)!={"Granary_s1","Granary_s2"} or specs["protected"]<52000 or specs["roof"]<41000:
        raise ValueError("Need two checked workshop models")
    for stage in ("capture","game","runtime","import"):
        if signature(root,"Damage",stage)!=signature(root,"Granary",stage):
            raise ValueError("Wrong workshop or different game "+stage)
    imports=(folder/"Import.log").read_text(errors="replace")
    if "Field trial imported Damage" not in imports or re.search("degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning",imports):
        raise ValueError("State import diagnostics")
    for key,rec in bindings.items():
        expected=specs["models"][key]
        name=expected["name"]
        if (not rec["nanite"] or rec["materials"]!=base["materials"] or rec["slots"]!=base["slots"]
            or rec["asset"]!=f"/Game/Environment/Buildings/Meshes/{name}.{name}"
            or expected["parent"]!=digest(root/"Build/Granary.fbx") or expected["centroid_map_m"]!=control["centroid_map_m"]
            or expected["pivot_m"]!=control["pivot_m"] or expected["polygon_map_m"]!=control["polygon_map_m"]):
            raise ValueError("Inconsistent state asset "+key)
        if (root/"Build"/(key+".fbx")).stat().st_mtime_ns>(folder/"bindings.json").stat().st_mtime_ns:
            raise ValueError("Stale state model "+key)
    text=(folder/"Damage.log").read_text(errors="replace")
    ref=(root/"Granary/Granary.log").read_text(errors="replace")
    match=re.search(r"Battle started on greybox_01, scenario slice \(seed 1, data hash \w+",ref).group(0)
    if (match not in text or "Battle view done:" not in text or
        re.search(r"LogMaterial: Warning|: Error:|model of village_house_1 .*does not fit",text)):
        raise ValueError("Wrong Battle, material or model")
    pattern=r"building village_house_1 \(house_rendered, 2 floors, state (\d)\): ([^\r\n]+)"
    sequence=[(int(s),label) for s,label in re.findall(pattern,text)]
    expected=[(i,"authored model SM_village_house_1_s"+str(i) if i else "run-20 model")
              for i in (0,1,2,1,0)]
    if sequence!=expected:
        raise ValueError("Unexpected state sequence "+str(sequence))
    views={}
    walls={}
    for state in SEQUENCE:
        for pose in POSES:
            path=shot(root,state,pose)
            if valid:
                valid(path,(1920,1080))
            if path.stat().st_mtime_ns<(folder/"bindings.json").stat().st_mtime_ns:
                raise ValueError("Stale "+str(path))
            a=read(folder/(state+"_"+pose+".json"))
            camera(a,views.setdefault(pose,a),pose)
            if pose=="wall":
                np.testing.assert_allclose([*a["eye_sim_m"],a["eye_z_m"],a["yaw_deg"],a["pitch_deg"],a["fov_h_deg"]],
                                           [492.94,473.66,1.905,90,-2,96],atol=.0001,rtol=0)
                with Image.open(path) as im:
                    walls[state]=np.array(im.convert("RGB"))
            else:
                camera(a,read(root/"Granary/Front"/(pose+".json")),pose)
    result=assess(walls)
    for pose in ("yard","40"):
        overview(root,pose,views[pose])
    print("Damage fractions (pier, window, intervening wall)",result)
    return result


if __name__=="__main__":
    from gallery import valid
    check(valid=valid)
