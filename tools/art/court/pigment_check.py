"""Compare live placement inputs to an independent reference and to exchanged addresses."""
import argparse,json,re
from patina_check import BAD,POSES,frames,match,photo,registration,contrast
from pigment_project import WORK,WASH,HERE,MODES,verify,read,digest
from wash_check import SCRIPT,inspect as masks,compare


def inspect(report):
    if set(report["fixed"])!=set(POSES) or set(report["changed"])!=set(POSES):
        raise ValueError("Missing a view")
    for k,sample in report["fixed"].items():
        # An unchanged launch pair reached 0.399 mean display levels and a peak-channel p95 of 2.
        if sample["over22"]>200 or sample["mean"]>.5 or sample["p95"]>3:
            raise ValueError(("Check placement inputs",k,sample))
    delta=report["changed"]
    if delta["whole_shop"]>200:raise ValueError("Check unchanged shop")
    for k,minimum in (("whole_corner",120000),("whole_entry",60000),("whole_street",60000),
                      ("whole_west",25000),("whole_streetSun",35000),("whole_game40",5000),
                      ("whole_game90",600),("whole_game150",150),("light_street",50000),
                      ("open_street",40000),("partial_street",15000),("ruin_corner",2000),
                      ("back_corner",15000),("reset_street",60000)):
        if delta[k]<minimum:raise ValueError(("Inspect finish",k,delta[k]))
    if set(report["mark"])!={mode+"_"+stage for mode in ("Live","Swap") for stage in ("light","open","reset")}:
        raise ValueError("Missing surviving wall sample")
    for label,(same,shifted) in report["mark"].items():
        if same>=4. or shifted<=2*same:raise ValueError(("Inspect surviving wall",label))


def review(valid,full=False,save=False):
    groups={}
    scales=set()
    for mode in MODES:
        verify(mode,full=full)
        home=WORK/mode
        scales.add(read(home/"bindings.json")["scale"])
        log=(home/"Import.log").read_text(encoding="utf-8-sig")
        if "Verified placement material for six static models" not in log or re.search(BAD,log):
            raise ValueError("Check the shader "+mode)
        groups[mode]=frames(mode,valid,WORK/"Stills",WORK,SCRIPT)
    scale,=scales
    for mode in ("Full","FullOther"):
        masks(mode,False)
        groups[mode]=frames(mode,valid,WASH/"Stills",WASH,SCRIPT)
    record=dict(scale=scale,images={m:{k:digest(v[0]) for k,v in group.items()} for m,group in groups.items()},
                materials={m:digest((WORK if m in MODES else WASH)/m/"bindings.json") for m in groups})
    for mode in groups:
        for k in POSES:
            match(k.split("_")[1],groups["Live"][k][1],groups[mode][k][1],targets={})
    file=WORK/"review.json"
    if save:
        result=dict(record=record,fixed={},changed={},mark={})
        for k in POSES:
            actual=photo(groups["Live"][k])
            result["fixed"][k]=compare(actual,photo(groups["Static"][k]))
            result["changed"][k]=contrast(actual,photo(groups["Swap"][k]))
        for mode in ("Live","Swap"):
            def sample(stage):
                return photo(groups[mode][stage+"_street"])[661:706,852:950].copy()
            original=sample("whole")
            for stage in ("light","open","reset"):
                result["mark"][mode+"_"+stage]=registration(sample(stage),original)
        print(result["changed"],result["mark"])
        print("Maximum pixels over 22 on static reference",max(v["over22"] for v in result["fixed"].values()))
        inspect(result)
        file.write_text(json.dumps(result,indent=1))
    else:
        result=read(file)
        if result["record"]!=record:raise ValueError("Recheck shared finish")
        inspect(result)
    return groups


if __name__=="__main__":
    from gallery import valid
    p=argparse.ArgumentParser()
    p.add_argument("--full",action="store_true")
    review(valid,p.parse_args().full,True)
