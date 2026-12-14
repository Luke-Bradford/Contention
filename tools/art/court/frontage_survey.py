"""Measure the two front gates, mapped tracks and lowest stone steps in the private Battle scene."""
import sys,json
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bloom_project import FIELD,TRIAL,BUILD,GABLE,HIP,read,digest
from rose_project import SURVEY

OUT=FIELD/"Frontage"
DATA=TRIAL/"data/maps/greybox_01"
HOMES={GABLE:(SURVEY/"walls.json","plot_e1"),HIP:(FIELD/"Linden/Build/plan.json","plot_e3")}


def west(doc):
    choices=[]
    for wall in doc["walls"]:
        if wall["normal"][0]>=-.7:
            continue
        for opening in wall["windows"]:
            if opening["kind"]=="door" and opening["sill"]<.4:
                axis=np.array(wall["axis"])
                normal=np.array(wall["normal"])
                np.testing.assert_allclose([axis@normal,axis@axis,normal@normal],[0,1,1],atol=.00001)
                anchor=np.array(doc["centroid"])+wall["origin"]+axis*opening["x"]
                choices.append((anchor,normal,axis))
    door,=choices
    return door


def step(vertices,door):
    anchor,normal,axis=door
    relative=vertices[:,:2]-anchor
    lateral=relative@axis
    depth=relative@normal
    z=vertices[:,2]
    select=(abs(lateral)<.9)&(depth>.72)&(depth<1.35)&(z>.12)&(z<.3)
    if select.sum()<4:
        raise ValueError("Cannot find the lowest stair")
    d=float(depth[select].max())
    edge=select&(depth>d-.015)
    a,b=lateral[edge].min(),lateral[edge].max()
    if not 1.05<b-a<1.65 or abs(a+b)>.025:
        raise ValueError("Check stair edges")
    return anchor+d*normal,float(b-a),d


def plan(doc,plot,terrain,features,vertices):
    key=doc["address"].split("/")[-1]
    anchor,normal,axis=west(doc)
    toe,width,depth=step(vertices,(anchor,normal,axis))
    track=np.array(terrain["path_"+key.removeprefix("village_")]["line"],float)
    ends=[features["fence_"+plot+"_front_"+suffix]["line"] for suffix in ("s","n")]
    south=max(ends[0],key=lambda p:p[1])
    north=min(ends[1],key=lambda p:p[1])
    if south[0]!=north[0] or not track[-2,0]<south[0]<track[-1,0]:
        raise ValueError("Check frontage")
    delta=track[-1]-track[-2]
    gate=track[-2]+delta*((south[0]-track[-2,0])/delta[0])
    clear=[float(gate[1]-south[1]),float(north[1]-gate[1])]
    if min(clear)<width*.5 or toe[0]<track[-1,0]:
        raise ValueError("Door approach needs review")
    return dict(address=doc["address"],door=anchor.tolist(),normal=normal.tolist(),toe=toe.tolist(),
                step_width=width,step_depth=depth,gate=gate.tolist(),gate_south=south,gate_north=north,
                clearance_to_fence_lines=clear,track=track.tolist(),
                track_end_to_stair=float(np.linalg.norm(toe-track[-1])),
                offset_from_track_y=float(toe[1]-track[-1,1]))


def main():
    import bpy
    mapfile=DATA/"map.json"
    data=read(mapfile)
    terrain={item["id"]:item for item in data["terrain"]}
    features={item["id"]:item for item in data["features"]}
    files=[mapfile,Path(__file__).resolve()]
    results=[]
    for key,(survey,plot) in HOMES.items():
        name=Path(key).stem
        source=BUILD/(name+".blend")
        record=BUILD/(name+".json")
        files.extend([source,record,survey])
        doc=read(survey)
        info=read(record)
        np.testing.assert_allclose(info["polygon_map_m"],features[info["building_id"]]["polygon"],atol=.001,rtol=0)
        bpy.ops.wm.open_mainfile(filepath=str(source))
        mesh=bpy.data.objects[name].data
        mask={f.material_index for f in mesh.polygons if mesh.materials[f.material_index].name=="Mineral"}
        ids={i for f in mesh.polygons if f.material_index in mask for i in f.vertices}
        points=np.array([tuple(mesh.vertices[i].co) for i in ids])
        points[:,:2]+=info["centroid_map_m"]
        rec=plan(doc,plot,terrain,features,points)
        results.append(rec)
        print(rec,flush=True)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"survey.json").write_text(json.dumps(dict(inputs={str(f):digest(f) for f in files},houses=results),indent=1))


if __name__=="__main__":
    main()
