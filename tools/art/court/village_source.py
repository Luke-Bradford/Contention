"""Rebuild one Brodek home from its own Run 20 source, checking the shipped GLB."""
from pathlib import Path
import hashlib
import json
import os
import struct
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
DATA=ROOT/"data/maps/greybox_01"
ORIGIN=Path(os.getenv("CONTENTION_BUILDINGS_R20","D:/Contention/work/assets-r20-map01-buildings"))
OUT=ROOT/"Saved/Court/Brodek"
ID="village_house_1"
sys.path.insert(0,str(ORIGIN/"source"))
sys.dont_write_bytecode=True
import buildings as kit
import glb
from model import Survey


def get(path,field):
    return next(a for a in json.loads(path.read_bytes())[field] if a["id"]==ID)


def load():
    source=ORIGIN/"glb"/(ID+"_lod0.glb")
    feature=get(DATA/"map.json","features")
    dressing=get(DATA/"dressing.json","buildings")
    record=get(ORIGIN/"manifest.json","buildings")
    if not (record["footprint_map_m"]==feature["polygon"] and record["parts"]==[
            {k:v for k,v in p.items() if k!="construction"} for p in dressing["parts"]]):
        raise ValueError("House changed since Run 20, check the survey")
    building=kit.Building(Survey(feature,dressing))
    mesh=building.build(0)
    # Compare indices and every per-corner attribute before cutting any openings.
    payload=source.read_bytes()
    magic,version,size,n,kind=struct.unpack_from("<4sIII4s",payload)
    assert (magic,version,size,kind)==(b"glTF",2,len(payload),b"JSON")
    doc=json.loads(payload[20:20+n])
    def channel(idx):
        entry=doc["accessors"][idx]
        view=doc["bufferViews"][entry["bufferView"]]
        start=28+n+view.get("byteOffset",0)+entry.get("byteOffset",0)
        assert "byteStride" not in view and entry["componentType"] in (5125,5126)
        dtype="<f4" if entry["componentType"]==5126 else "<u4"
        return np.frombuffer(payload,dtype,count=view["byteLength"]//4,offset=start).reshape(entry["count"],-1)
    primitives=doc["meshes"][0]["primitives"]
    packed=list(glb.primitives(mesh))
    assert len(packed)==len(primitives)
    for (name,verts,idx),p in zip(packed,primitives):
        assert doc["materials"][p["material"]]["name"]==name
        np.testing.assert_array_equal(channel(p["indices"]).ravel(),idx)
        for attr,data in zip(("POSITION","NORMAL","TEXCOORD_0","TEXCOORD_1","COLOR_0"),
                    (glb.gltf_axis(verts[:,:3]),glb.gltf_axis(verts[:,3:6]),verts[:,6:8],verts[:,8:10],verts[:,10:13])):
            np.testing.assert_allclose(channel(p["attributes"][attr]),data,rtol=0,atol=1e-6)
    record["source_sha256"]=hashlib.sha256(payload).hexdigest()
    print("PASS",ID,"source checked against GLB",len(mesh.faces),record["source_sha256"])
    return building,mesh,record


if __name__=="__main__":
    b,m,row=load()
    for w in b.ranges[0].walls:
        print(w.index,w.a,w.along,[(i,o.kind,round(o.mid,2),round(o.bottom,2),round(o.top,2),round(o.width,2)) for i,o in enumerate(w.openings)])
    print([k for k in m.parts if k.startswith("opening/2/0")])
