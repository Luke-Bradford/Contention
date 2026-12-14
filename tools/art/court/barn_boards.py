"""Measure the exposed base timber UV period without touching the game assets."""
import json,struct
import numpy as np
from apron_survey import MANIFEST
from apron_project import read


def timber(path):
    raw=path.read_bytes()
    magic,version,total,n,kind=struct.unpack_from("<4sIII4s",raw)
    if (magic,version,total,kind)!=(b"glTF",2,len(raw),b"JSON"):
        raise ValueError(path)
    gltf=json.loads(raw[20:20+n])
    if raw[24+n:28+n]!=b"BIN\x00":
        raise ValueError(path)
    def array(index):
        a=gltf["accessors"][index]
        v=gltf["bufferViews"][a["bufferView"]]
        if v.get("buffer",0) or "byteStride" in v or "sparse" in a:
            raise ValueError("Expected packed geometry")
        at=28+n+v.get("byteOffset",0)+a.get("byteOffset",0)
        fmt={5126:"<f4",5125:"<u4",5123:"<u2"}[a["componentType"]]
        size={"SCALAR":1,"VEC3":3,"VEC2":2}[a["type"]]
        return np.frombuffer(raw,dtype=fmt,count=a["count"]*size,offset=at).reshape(-1,size)
    p,=[p for p in gltf["meshes"][0]["primitives"] if gltf["materials"][p["material"]]["name"]=="TimberBoard"]
    ids=array(p["indices"]).reshape(-1,3)
    return tuple(array(p["attributes"][k])[ids].astype(float) for k in ("POSITION","TEXCOORD_0","TEXCOORD_1"))

def inspect():
    barn,=[p for p in read(MANIFEST)["buildings"] if p["id"]=="farm_barn"]
    if barn["footprint_map_m"]!=[[208,364],[234,364],[234,376],[208,376]]:
        raise ValueError("Resurvey the barn")
    for key,level in barn["lods"].items():
        pos,uv,age=timber(MANIFEST.parent/level["glb"])
        # The north wall of the exported barn lies on local Z = -6 in glTF.
        wall=np.max(abs(pos[:,:,2]+6),axis=1)<.001
        if not wall.any():
            raise ValueError("Missing wall")
        points=pos[wall].reshape(-1,3)
        primary=uv[wall].reshape(-1,2)
        span=np.ptp(points[:,:2],axis=0)
        tiles=np.ptp(primary,axis=0)
        pitch=span/tiles
        # All points, including those beside openings, follow the same projection.
        expected=np.column_stack((13-points[:,0],-points[:,1]))
        np.testing.assert_allclose(primary*pitch,expected,atol=.0001)
        np.testing.assert_allclose(pitch,[1.39,1.28],atol=.0001)
        if np.ptp(age[wall].reshape(-1,2),axis=0).min()<.01:
            raise ValueError("Check weather map")
        yield key,dict(width=round(span[0],3),horizontal=round(tiles[0],3),
                       vertical=round(tiles[1],3),board_width_mm=round(pitch[0]*1000/8,2))


if __name__=="__main__":
    for name,r in inspect():
        print(name,json.dumps(r))
