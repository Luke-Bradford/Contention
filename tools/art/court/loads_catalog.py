"""Art-side sidecar for stable character assignments. The simulation does not read this."""
from collections import Counter
import json
from pathlib import Path
from loads_project import BUILD,WORK,kit,digest,read,independent
from loads_cloth import CHOICES
from pack_choices import KEYS,choose
from variation import seed


def assign(people,previous=None):
    # The output retains absent IDs so a returning character keeps the same
    # clothing. A caller must scope these keys to a persistent roster.
    current=sorted(people)
    if len(current)!=len(set(current)) or any(not isinstance(s,str) or not s.strip() for s in current):
        raise ValueError("Use unique, persistent character IDs")
    result=dict(previous or {})
    if not set(result.values())<=set(CHOICES):
        raise ValueError("Unknown saved garment")
    used=Counter(result[k] for k in current if k in result)
    for idx,key in enumerate(current):
        if key in result:
            continue
        near={result.get(current[n]) for n in (idx-1,idx+1) if 0<=n<len(current)}
        # Stable, separate tie-breaks for each finished mesh. Avoid fitting
        # the same bag on neighbouring IDs when a comparable option exists.
        def rank(name):
            return (used[name]+int(name in near),name in near,seed(key,name),name)
        chosen=min(CHOICES,key=rank)
        result[key]=chosen
        used[chosen]+=1
    return result


def catalogue():
    report=read(BUILD/"rigged.json")
    data={}
    for name in CHOICES:
        if name=="plain":
            root=kit.BUILD
            meshes=read(root/"kit.json")["lods"]
            verified=read(root/"readback.json")["inputs"]
        else:
            root=BUILD
            meshes=report["meshes"][name]
            verified=read(root/"verified.json")
        paths=[root/m["fbx"] for m in meshes]
        if name!="plain":
            paths.append(root/(name+".png"))
        files={}
        for p in paths:
            sha=digest(p)
            if sha!=verified[str(p)]:
                raise ValueError("Changed export "+str(p))
            files[p.relative_to(WORK.parent).as_posix()]=sha
        data[name]=dict(triangles=[m["triangles"] for m in meshes],files=files,
                        kit_material="M_ADCWornCloth" if name=="plain" else "M_ADC_"+name)
    # The first group was resolved in the source study. Preserve those
    # assignments for the same IDs in the private level.
    assignments=assign(KEYS)
    if assignments!={k:v["load"] for k,v in choose(KEYS).items()}:
        raise ValueError("Different visual identities")
    for mode in ("Roll","Cover"):
        actors=read(WORK/mode/"report.json")["actors"]
        if {a["id"]:a["load"] for a in actors}!=assignments:
            raise ValueError("Map and catalogue disagree")
    return dict(scope="private ADC 0 clothing review",rig=read(kit.WORK/"bindings.json")["skeleton"],
                example_assignments=assignments,loads=data)


if __name__=="__main__":
    out=independent(WORK/"catalogue.json",WORK)
    doc=catalogue()
    out.write_text(json.dumps(doc,indent=1))
    print("Checked catalogue",out,doc["example_assignments"])
