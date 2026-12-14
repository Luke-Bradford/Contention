"""Parked ADC cabs. Store the chosen combination once per persistent vehicle ID."""
from collections import Counter
from variation import seed

# Linear RGB multipliers for the original paint, kept within the ADC family.
COATS={"sage":(.59,.716,.66),"sand":(1.16,1.045,.90),"ochre":(.826,.706,.554)}
CARGO=("bare","tarpaulin","rolls")
IDS=("11","22","32")
# Unreal cm. The row follows the verge opposite the village shop.
PARK=((51864,-50521,9.5,158),(51927,-50106,9.5,149),(51885,-49666,9.5,164))


def finish(key,coat,load):
    if load not in CARGO or coat not in COATS:
        raise ValueError("Unknown load or paint")
    stable="adc/light/"+key
    def draw(label):
        return seed(stable,"fleet/"+label)/2**32
    fade=.94+.12*draw("bleach")
    return dict(id=stable,load=load,coat=coat,
                shade=[round(c*fade,5) for c in COATS[coat]],
                # Two offsets in local metres and a dry road dirt weight
                film=[round(9*draw("x"),5),round(9*draw("y"),5),round(.21+.69*draw("grit"),5)])


def roster(keys=IDS,previous=None):
    """Balance each feature within a group. Retain absent vehicles for later return."""
    values=list(keys)
    old=dict(previous or {})
    if any(not isinstance(k,str) or not k or k!=k.strip() or "/" in k or "\0" in k
           for k in [*values,*old]) or len(set(values))!=len(values):
        raise ValueError("Use unique stable vehicle IDs")
    for k,p in old.items():
        if p!=finish(k,p.get("coat"),p.get("load")):
            raise ValueError("Stale appearance record")
    keys=sorted(values)
    counts={f:Counter(old[k][f] for k in keys if k in old) for f in ("coat","load")}
    pairs=Counter((old[k]["coat"],old[k]["load"]) for k in keys if k in old)
    for i,k in enumerate(keys):
        if k in old:
            continue
        neighbours=[old[keys[j]] for j in (i-1,i+1) if 0<=j<len(keys) and keys[j] in old]
        def cost(pair):
            a,b=pair
            repeat=sum((p["coat"]==a)+(p["load"]==b) for p in neighbours)
            return (repeat,counts["coat"][a]+counts["load"][b],pairs[pair],
                    seed("adc/light/"+k,"fleet/"+a+"/"+b),pair)
        coat,load=min(((a,b) for a in COATS for b in CARGO),key=cost)
        old[k]=finish(k,coat,load)
        counts["coat"][coat]+=1
        counts["load"][load]+=1
        pairs[coat,load]+=1
    return old
