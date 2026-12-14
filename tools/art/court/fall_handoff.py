"""Build a local test bundle. Never extract into shared Content."""
import hashlib,json,os,zipfile
from pathlib import Path
from fall_project import SITES,TRIAL,BUILD,WORK,MAP,PACKAGES,read,digest,independent,verify,SITE
from fall_family import family
from fall_check import run


def bundle():
    verify(full=True)
    records=family()
    for mode in ("Control","Models"):
        run(mode)
    refs=read(WORK/"registry.json")
    pkg=read(WORK/"packages.json")
    data=read(WORK/"copy.json")
    if refs["packages"]!=digest(WORK/"packages.json"):
        raise ValueError("Read the dependencies again")
    files={}
    for rel,sha in refs["files"].items():
        path=independent(TRIAL/rel,TRIAL)
        if (not rel.startswith("Content/Bench/") and rel not in PACKAGES or path.suffix!=".uasset"
            or sha!=(pkg["files"][rel] if rel in PACKAGES else data[rel][0])):
            raise ValueError(rel)
        files[rel]=path
        for ext in (".uexp",".ubulk",".uptnl"):
            side=path.with_suffix(ext)
            if side.exists():
                files[side.relative_to(TRIAL).as_posix()]=independent(side,TRIAL)
    if not set(PACKAGES)<=files.keys():
        raise ValueError("Incomplete set")
    for model in SITES:
        for ext in (".fbx",".json"):
            files["Build/"+model+ext]=independent(BUILD/(model+ext),WORK)
    digests={name:digest(path) for name,path in files.items()}
    for key,sha in refs["files"].items():
        if digests[key]!=sha:
            raise ValueError("Changed since readback "+key)
    out=dict(purpose="Private development test only. Extract into an empty staging folder. Keep the five meshes together.",
             map=MAP,map_sha256=digest(TRIAL/MAP),building=SITE,index=7,commit=read(WORK/"runtime.json")["commit"],
             sockets_cm=dict(zip(("Footprint_Min","Footprint_Max"),records[0]["walls_cm"],strict=True)),
             source="Build/*.fbx with matching .json, three UV channels and vertex colours. Use explicit wall sockets.",
             states={str(i):dict(name=name,mesh=PACKAGES[i],source_triangles=records[i]["triangles"],
                     **pkg["info"][name]) for i,name in enumerate(SITES)},
             dependencies=refs["graph"],sha256=digests)
    content=json.dumps(out,indent=1).encode()
    temp=independent(WORK/"house.part",WORK)
    final=independent(WORK/"village_house_4.zip",WORK)
    with zipfile.ZipFile(temp,"w") as z:
        z.writestr("handoff.json",content)
        for rel,path in files.items():
            z.write(path,rel)
    with zipfile.ZipFile(temp,"r") as z:
        if z.read("handoff.json")!=content or set(z.namelist())!=set(files)|{"handoff.json"}:
            raise ValueError("Check manifest")
        for rel,want in digests.items():
            if hashlib.sha256(z.read(rel)).hexdigest()!=want:
                raise ValueError(rel)
    os.replace(temp,final)
    independent(WORK/"handoff.json",WORK).write_bytes(content)
    print("Verified private package",len(refs["files"]),"Unreal files",final.stat().st_size,"bytes",digest(final))


if __name__=="__main__":
    bundle()
