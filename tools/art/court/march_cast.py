"""Persistent cosmetic records for an individual in a faction and role."""
from collections import Counter
from variation import seed
from fabric_cut import cut
from march_project import HERE,TEAMS,read

JOINT="spine_03"
SPECS=read(HERE/"sleeve_roles.json")
# Stable example IDs owned by the presentation study. Never an actor array index.
ROSTER={"adc":("14","27","43"),"edp":("16","22","36")}
KITS={"adc":("plain","bedroll","drybag"),"edp":("plain","wrap","pannier")}


def appearance(team,key,kit):
    if kit not in KITS[team]:
        raise ValueError("Unfitted accessory")
    identity=f"{team}/{SPECS[team]['role']}/{key}"
    def draw(field):
        return seed(identity,"march/"+field)/2**32
    dye=cut(identity)
    # Use different hash channels for print placement, canvas tone, wash and soil.
    return dict(id=identity,team=team,role=SPECS[team]["role"],kit=kit,
                cut=list(dye),weather=[round(.16+.74*draw("rain"),4),
                    round(.10+.65*draw("soil"),4),round(.74+.36*draw("dye"),4)],
                model=None if kit=="plain" else f"SM_{team}_{kit}")


def assign(team,people,previous=None):
    ids=list(people)
    if not all(isinstance(k,str) and k.strip()==k and k and "/" not in k and "\0" not in k for k in ids):
        raise ValueError("Use stable roster IDs")
    if len(set(ids))!=len(ids):
        raise ValueError("Duplicate ID")
    ids.sort()
    prior=dict(previous or {})
    for k,r in prior.items():
        if r!=appearance(team,k,r["kit"]):
            raise ValueError("Corrupt or incompatible saved appearance")
    used=Counter(prior[k]["kit"] for k in ids if k in prior)
    for index,k in enumerate(ids):
        if k in prior:
            continue
        near={prior[ids[j]]["kit"] for j in (index-1,index+1) if 0<=j<len(ids) and ids[j] in prior}
        def rank(load):
            return (used[load]+int(load in near),load in near,seed(team+"/"+k,"carry/"+load),load)
        choice=min(KITS[team],key=rank)
        prior[k]=appearance(team,k,choice)
        used[choice]+=1
    return prior


def cast():
    return {t:assign(t,ROSTER[t]) for t in TEAMS}
