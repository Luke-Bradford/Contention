"""Author two-digit door IDs for one group. No dependence on paint, position or the sim RNG."""
from variation import seed

# Retain the markings shown in the signed Battle trial when extending this group.
SHOP={"adc/light/11":"87","adc/light/22":"46","adc/light/32":"30"}


def markings(ids,saved=None):
    """Keep absent IDs reserved. Save this result with the group's appearance choices."""
    current=list(ids)
    out=dict(saved or {})
    if any(not isinstance(i,str) or not i or i.strip()!=i or "\0" in i for i in [*current,*out]):
        raise ValueError("Invalid vehicle ID")
    if len(set(current))!=len(current):raise ValueError("Repeated vehicle ID")
    if any(not isinstance(m,str) or len(m)!=2 or not m.isascii() or not m.isdigit() for m in out.values()):
        raise ValueError("Invalid door mark")
    used=set(out.values())
    if len(used)!=len(out):raise ValueError("Two saved vehicles share a mark")
    available={f"{i:02d}" for i in range(100)}-used
    additions=set(current)-out.keys()
    if len(additions)>len(available):raise ValueError("Out of two-digit marks in this group")
    for key in sorted(additions):
        mark=min(available,key=lambda n:(seed(key,"fleet/stencil/"+n),n))
        out[key]=mark
        available.remove(mark)
    return out


def trial():
    """Check that the current three rendered choices agree with the saved art assignments."""
    from fleet_livery import roster
    projected={v["id"]:f"{int(9*v['film'][0]+4*v['film'][1])%100:02d}" for v in roster().values()}
    if projected!=SHOP:raise ValueError("Check printed numbers against the park layout")
    return markings(projected,SHOP)
