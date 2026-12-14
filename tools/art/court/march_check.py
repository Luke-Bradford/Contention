"""Keep paired frames, material assignments, poses and rig checks together."""
import re
from pathlib import Path
import numpy as np
from PIL import Image
from march_project import WORK,HERE,BUILD,SOURCE,TEAMS,MODES,read,digest,verify
from march_cast import cast,KITS
from fabric_cut import cut
from field_check import signature
from field_snapshot import CORE
from fabric_check import ISSUES,difference
from rose_battle import match
from apron_check import AERIAL

GROUP={"All six":"both","ADC":"adc","EDP":"edp","Front":"front","Above":"near",
       "40 m":"game40","90 m":"game90","150 m":"game150","Low sun":"groupSun","ADC in sun":"adcSun",
       "EDP in sun":"edpSun","40 m in sun":"game40Sun","90 m in sun":"game90Sun"}
DETAIL={"Dry bag":"drybag","Bedroll":"roll","Folded canvas":"wrap","Two pouches":"pouches",
        "ADC profile":"adcSide","EDP profile":"edpSide"}


ROOT=WORK/"Shots"
RECIPE=HERE/"march_views.json"
VIEWS=read(RECIPE)
POSES=tuple(VIEWS)

def check_assets(data):
    if data["roster"]!=cast():
        raise ValueError("Stale roster")
    for path,sha in data["files"].items():
        if digest(Path(path))!=sha:
            raise ValueError(path)
    for t in TEAMS:
        if {p["kit"] for p in data["roster"][t].values()}!=set(KITS[t]):
            raise ValueError("Missing kit")
        for key in KITS[t][1:]:
            near,mid,far=rows=data["assets"][key]
            if not near["triangles"]>mid["triangles"]>far["triangles"]>0:
                raise ValueError(key)
            for i,item in enumerate(rows):
                name=f"SM_{t}_{key}"
                fbx=name+(f"_lod{i}" if i else "")+".fbx"
                contact=item["contact"]
                if (name!=item["name"] or item["fbx"]!=fbx or str(BUILD/fbx) not in data["files"] or
                    item["parts"]<2 or item["shade"][0]>=item["shade"][-1] or
                    set(contact)!={"Walk","Run","Idle","Kneel","Prone","Crawl"} or
                    sum(sample["frames"] for sample in contact.values())!=855 or
                    any(sample["contact"] or sample["joints"] for sample in contact.values())):
                    raise ValueError("Fit check "+fbx)


def verify_actors(a,b):
    models=read(SOURCE/"Tailored"/"record.json")["models"]
    stage=read(HERE/"march_stage.json")
    for mode,r in zip(MODES,(a,b)):
        if (r["mode"]!=mode or r["status"]!="saved" or len({p["actor"] for p in r["actors"]})!=6 or
                len({p["gear"] for p in r["actors"] if p["gear"]})!=(4 if mode=="Individual" else 0)):
            raise ValueError("Incomplete "+mode)
    if a["inputs"]!=b["inputs"]:
        raise ValueError("Different source")
    subjects=[(t,p,v) for t,people in cast().items() for p,v in zip(people.values(),stage[t],strict=True)]
    for (t,p,ref),original,new in zip(subjects,a["actors"],b["actors"],strict=True):
        plain=dict(p,kit="plain",cut=list(cut(t+"/0")),weather=[.4,.3,1.],model=None)
        mat="MI_March_"+p["id"].replace("/","_")
        if (new["person"]!=p or original!=dict(new,actor=original["actor"],gear=None,person=plain) or
                bool(new["gear"])!=bool(p["model"]) or new["ref"]!=ref or new["slot"]!=0 or
                new["mat"]!="/Game/Bench/Field/March/"+mat+"."+mat or new["mesh"]!=models[t]["mesh"] or
                new["clip"]!=f"/Game/Units/Soldiers/Anims_{t}_0/A_Walk.A_Walk" or abs(new["time"]-ref["phase"]*1.5)>.001):
            raise ValueError("Inspect "+p["id"])


def run(mode,full):
    verify(mode,full=full)
    return capture(mode,WORK,"cast.json",RECIPE)


def capture(mode,work,report,recipe):
    root=work/"Shots"
    views=read(recipe)
    folder=root/mode
    trial=work/mode/"Trial"
    for k,path in (("report",work/mode/report),("script",HERE/(work.name.lower()+".ps1")),
                   ("runtime",trial/CORE[3]),("views",recipe)):
        if signature(root,mode,k)!=digest(path):
            raise ValueError("Check "+k+" for "+mode)
    logs=(folder/(mode+".log")).read_text(encoding="utf-8-sig")
    imp=(folder/"Import.log").read_text(encoding="utf-8-sig")
    day=read(HERE/"daylight.json")
    lights=["overcast"]+[day[k]+" "+day["Village"][k] for k in ("cloud","sun")]
    if (re.search(ISSUES,logs+imp) or "Verified private "+work.name+" "+mode not in imp or
        "Battle view done:" not in logs or "LogExit: Exiting." not in logs or
        "Battle started on greybox_01, scenario slice (seed 1, data hash 0577f7201ec6d7eb)" not in logs or
        "Battle tick 1200 hash 74c59d1b4c411375" not in logs or
        any(f"Battle view: faction {k} drawn with 4 soldier model variant(s)" not in logs for k in TEAMS) or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.LightRig ([^\r\n]+)",logs)!=lights or
        re.findall(r"-ContentionAt [\d.]+ s: Contention.SoldierTint (\d+)",logs)!=["0"] or
        logs.count("taken with size: 1920 x 1080")!=len(views) or
        re.findall(r"CameraWrite: [^\r\n]+/(\w+)\.json ",logs)!=list(views)):
        raise ValueError("Inspect infantry logs for "+mode)
    return read(work/mode/report)


def camera(k,a,b,views=VIEWS):
    values=[float(v) for v in views[k].split()]
    key=k
    match(key,a,b,{})
    if len(values)==3:
        h=int(re.search(r"\d+",key).group())
        dx,dy=AERIAL[h]
        x,y,yaw=values
        base=.1
        values=[x+dx,y+dy,h+base,a["pitch_deg"],yaw,50]
    np.testing.assert_allclose([*a["eye_sim_m"],a["eye_z_m"],a["pitch_deg"],a["yaw_deg"],a["fov_h_deg"]],
                               values,rtol=0,atol=.003)


def inspect(k,images,delta):
    # Compare the actual figures. Wind in the verge and temporal noise
    # elsewhere in the frame are poor evidence of clothing variation.
    footprints=(300,530,782,1157,1380,1660)
    if k in ("both","groupSun","returnView"):
        counts=[int((delta[383:731,x-104:x+104]>20).sum()) for x in footprints]
        print("Six figures",counts)
        if min(counts)<500:
            raise ValueError("Missing person or identical kit "+k)
        for image in images:
            for x in footprints:
                y=438 if x<900 else 363
                r,g,b=image[y:y+70,x-76:x+76].transpose(2,0,1)
                mark=((r>g+20)&(r>b+20)) if x<900 else ((b>r+27)&(b>g+12))
                if mark.sum()<6:
                    raise ValueError(("Inspect faction tape",k,x,mark.sum()))
    if k.startswith("game"):
        count=int((delta[425:650,818:1110]>10).sum())
        print("At height",count)
        if count<10:
            raise ValueError("No signal at height "+k)
    elif (delta[220:828,230:1710]>22).sum()<4000:
        raise ValueError("Inspect uniform "+k)


def pairs(valid,work=WORK,report="cast.json",views=VIEWS):
    results={}
    for i,k in enumerate(views,1):
        paths=[work/"Shots"/m/f"{m}_{i:02}_{k}.png" for m in MODES]
        spec=[]
        pixels=[]
        for p,mode in zip(paths,MODES):
            valid(p,(1920,1080))
            meta=p.parent/(k+".json")
            if not p.stat().st_mtime_ns>=meta.stat().st_mtime_ns>=(work/mode/report).stat().st_mtime_ns:
                raise ValueError("Stale "+str(p))
            spec.append(read(meta))
            with Image.open(p) as im:
                pixels.append(np.asarray(im.convert("RGB"),dtype=np.int16))
        camera(k,*spec,views)
        before,after=pixels
        delta=np.abs(after-before).max(2)
        changed=delta>22
        print(k,int(changed.sum()),int(changed[350:720,780:1140].sum()),round(float(delta.max()),2))
        inspect(k,pixels,delta)
        if k=="both":
            first=pixels
        if k=="returnView":
            repeat=[difference(a,b)["mean"] for a,b in zip(first,pixels)]
            print("Repeat delta",repeat)
            if max(repeat)>9:
                raise ValueError("Revisit changed")
        results[k]=paths[::-1]
    return results


def cards(valid,image,full=True):
    check_assets(read(BUILD/"outfits.json"))
    verify_actors(*(run(mode,full) for mode in MODES))
    pairs_by_key=pairs(valid)
    def make(name,note,mapping):
        return dict(name=name,source="Unreal · posed in Battle",note=note,primary="Individual",baseline="Repeated",
                    views={label:image(pairs_by_key[k][0]) for label,k in mapping.items()},
                    installed={label:image(pairs_by_key[k][1]) for label,k in mapping.items()})
    return [
        make("Individual kit","Six fixed poses. Compare the same uniform repeated with individual print, fading, damp and luggage. The differences are subtle at play height. For moving squads choose Squad uniforms.",GROUP),
        make("Pack details","ADC has a dry bag or bedroll. EDP has folded canvas or two pouches. Each trio also has a plain pack. The bags follow the upper back. These posed figures have empty hands.",DETAIL)]
