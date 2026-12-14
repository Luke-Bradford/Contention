"""Change only the authored ClayTile primitive. Keep every non-roof vertex, index and material."""
import hashlib,struct,json,sys
from pathlib import Path
import numpy as np
from pantile_project import HERE,BUILD,STATES,digest,read
from pantile_kit import HALF,SPAN,point,pieces,lining,ridge,cover,CONTENTS,NORTH,SOUTH
from pantile_weather import uv,bake
from apron_survey import MANIFEST

sys.path.insert(0,str(HERE.parents[1]/"unreal"))
import ruin_kit
KEYS=("POSITION","NORMAL","TEXCOORD_0","TEXCOORD_1","COLOR_0","indices")


class Surface:
    def __init__(self):
        self.vertices=[]
        self.quads=[]

    def face(self,side,points,c,sheltered=False):
        # Local slope coordinates increase towards the gutter. Reverse the southern winding.
        v=points if side==NORTH else points[::-1]
        for x,s,h,shade in v:
            self.vertices.append((*point(side,x,s,h),*uv(side,x,s,sheltered),x/1.16,s/.994,
                                  *(shade*k for k in c)))
        self.quads.append(side)

    def arrays(self):
        v=np.array(self.vertices,dtype=np.float32).reshape(-1,4,10)
        a,b,c,d=(v[:,i,:3] for i in range(4))
        n1=np.cross(b-a,c-a)
        n2=np.cross(c-a,d-a)
        for n in (n1,n2):
            if np.min(np.linalg.norm(n,axis=1))<1.e-7:
                raise ValueError("Collapsed face")
        n=n1+n2
        n/=np.linalg.norm(n,axis=1)[:,None]
        # Project cheeks and front edges separately so their UVs have positive area.
        p,q,r=v[:,0,3:5],v[:,1,3:5],v[:,2,3:5]
        area=(q[:,0]-p[:,0])*(r[:,1]-p[:,1])-(r[:,0]-p[:,0])*(q[:,1]-p[:,1])
        vertical=np.abs(area)<1.e-10
        patch=np.array([(0,0),(.004,0),(.004,.0014),(0,.0014)],np.float32)
        for k,factor in ((3,1),(5,24)):
            v[vertical,:,k:k+2]=v[vertical,:1,k:k+2]+patch*factor
        out=v.reshape(-1,10)
        indices=np.arange(len(out),dtype=np.uint32).reshape(-1,4)[:,[0,1,2,0,2,3]]
        if not np.isfinite(v).all() or not np.isfinite(n).all() or np.max(out[:,7:])>1:
            raise ValueError("Invalid geometry")
        return dict(POSITION=out[:,:3],NORMAL=n.repeat(4,axis=0),
                    TEXCOORD_0=out[:,3:5],TEXCOORD_1=out[:,5:7],COLOR_0=out[:,7:],
                    indices=indices.reshape(-1,1))


def unpack(blob):
    magic,version,total,size,kind=struct.unpack_from("<4sIII4s",blob)
    if (magic,version,total,kind)!=(b"glTF",2,len(blob),b"JSON") or blob[24+size:28+size]!=b"BIN\x00":
        raise ValueError("Check glTF")
    return json.loads(blob[20:20+size]),blob[28+size:]


def pack(meta,data):
    meta["buffers"]=[dict(byteLength=len(data))]
    header=json.dumps(meta,separators=(",",":")).encode()
    header+=b" "*(-len(header)%4)
    return (struct.pack("<4sIII4s",b"glTF",2,len(header)+28+len(data),len(header),b"JSON")+header+
            struct.pack("<I4s",len(data),b"BIN\x00")+data)


def parts(g):
    prim,=[p for p in g["meshes"][0]["primitives"] if g["materials"][p["material"]]["name"]=="ClayTile"]
    keys=dict(prim["attributes"],indices=prim["indices"])
    if set(keys)!=set(KEYS) or prim["mode"]!=4:
        raise ValueError("Check tile layout")
    return {g["accessors"][index]["bufferView"]:(g["accessors"][index],key) for key,index in keys.items()}


def ranges(g):
    return [slice(v["byteOffset"],v["byteOffset"]+v["byteLength"]) for v in g["bufferViews"]]


def replace(src,arrays):
    g,original=unpack(ruin_kit.strip_glb(src))
    roof=parts(g)
    data=bytearray()
    preserve=hashlib.sha256()
    for i,rg in enumerate(ranges(g)):
        view=g["bufferViews"][i]
        if i not in roof:
            piece=original[rg]
            preserve.update(piece)
        else:
            acc,key=roof[i]
            v=arrays[key]
            if acc.get("byteOffset",0) or acc["componentType"]!=(5125 if key=="indices" else 5126):
                raise ValueError(key)
            acc["count"]=len(v)
            if key=="POSITION" or "min" in acc:
                acc.update(min=v.min(axis=0).tolist(),max=v.max(axis=0).tolist())
            piece=v.tobytes()
        view.update(byteOffset=len(data),byteLength=len(piece))
        data+=piece
        data+=b"\0"*(-len(data)%4)
    blob=pack(g,data)
    other,content=unpack(blob)
    if any(k in other for k in ("images","textures","samplers")):
        raise ValueError("Expected mesh only")
    unchanged=hashlib.sha256()
    ends=parts(other)
    for i,rg in enumerate(ranges(other)):
        if i not in ends:
            unchanged.update(content[rg])
        elif content[rg]!=arrays[ends[i][1]].tobytes():
            raise ValueError("GLB roundtrip")
    if unchanged.digest()!=preserve.digest():
        raise ValueError("Modified another primitive")
    total=sum(other["accessors"][p["indices"]]["count"] for p in other["meshes"][0]["primitives"])//3
    info=dict(triangles=total,clay=len(arrays["indices"])//3,unchanged=unchanged.hexdigest(),
              slots=[m["name"] for m in other["materials"]])
    return blob,info


def sites(items,state):
    changes=[]
    for p in items:
        condition=p.condition(state)
        if condition!="set":
            changes.append(dict(site=p.site,row=p.row,column=p.i,condition=condition))
    return changes


def build():
    out=bake()
    files=[MANIFEST,out,Path(ruin_kit.__file__)]
    files.extend(HERE/("pantile_"+tag+".py") for tag in ("project","kit","weather","export"))
    barn,=[r for r in read(MANIFEST)["buildings"] if r["id"]=="farm_barn"]
    if barn["footprint_map_m"]!=[[208,364],[234,364],[234,376],[208,376]] or barn["ridge_height_m"]!=10:
        raise ValueError("Resurvey roof")
    items=list(pieces())
    report={s:dict(changed=sites(items,s),levels=[]) for s in STATES}
    for lod in range(3):
        source=MANIFEST.parent/barn["lods"]["lod"+str(lod)]["glb"]
        files.append(source)
        src=source.read_bytes()
        for state in STATES:
            mesh=Surface()
            for side in (NORTH,SOUTH):
                lining(mesh,side,state,lod)
            for p in items:
                cover(mesh,p,lod,state)
            ridge(mesh,lod)
            blob,stats=replace(src,mesh.arrays())
            file=BUILD/(state+str(lod)+".glb")
            file.write_bytes(blob)
            files.append(file)
            report[state]["levels"].append(stats)
            print(lod,state,stats["triangles"],flush=True)
        if len({r["levels"][lod]["unchanged"] for r in report.values()})!=1:
            raise ValueError("Non-roof geometry changed")
    data=dict(sources={str(f.resolve()):digest(f) for f in files},states=report,tiles=len(items))
    (BUILD/"report.json").write_text(json.dumps(data,indent=1))


if __name__=="__main__":
    build()
