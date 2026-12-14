"""Assign approved cosmetic roof meshes once, in a small authored parking layout."""
from collections import Counter
from variation import seed
from haul_project import KINDS

AVAILABLE=frozenset(("Bare","Rolls",*KINDS.values()))
PACKED={"adc/light/"+key:value for key,value in KINDS.items()}
MIXED={**PACKED,"adc/light/11":"Bare"}


def fit(options,lines,stored=None):
    """Each line lists stable IDs along a row or column. Missing vehicles retain their records."""
    selected=dict(stored or {})
    if any(not isinstance(k,str) or not k or k.strip()!=k or "\0" in k for k in [*options,*selected]):
        raise ValueError("Use stable vehicle IDs")
    allowed={k:frozenset(v) for k,v in options.items()}
    if any(not v or not v<=AVAILABLE for v in allowed.values()):
        raise ValueError("Use compatible cosmetic meshes")
    if any(v not in allowed.get(k,AVAILABLE) for k,v in selected.items()):
        raise ValueError("Check stored appearance against model")
    near={k:set() for k in allowed}
    across={k:set() for k in allowed}
    for line in lines:
        ids=list(line)
        if len(set(ids))!=len(ids) or not set(ids)<=allowed.keys():
            raise ValueError("Check parking order")
        for gap,graph in ((1,near),(2,across)):
            for a,b in zip(ids,ids[gap:]):
                graph[a].add(b)
                graph[b].add(a)
    counts=Counter(selected[k] for k in allowed if k in selected)
    pending=allowed.keys()-selected.keys()
    # Place the least flexible members first. Resolve ties independently of input order.
    def order(k):
        choices=allowed[k]-{selected[n] for n in near[k] if n in selected}
        return len(choices),-len(near[k]),seed(k,"roof/order"),k
    while pending:
        k=min(pending,key=order)
        pending.remove(k)
        direct=Counter(selected[n] for n in near[k] if n in selected)
        second=Counter(selected[n] for n in across[k]-near[k] if n in selected)
        def score(model):
            return direct[model],second[model],counts[model],seed(k,"roof/"+model),model
        selected[k]=min(allowed[k],key=score)
        counts[selected[k]]+=1
    return selected


def experiment():
    """Measure repeats in 100 shuffles of the same small yard used by fleet_parking."""
    from random import Random
    rng=Random(417)
    lot=list(map(str,range(24)))
    total=[0,0]
    hits=[[0,0],[0,0]]
    sizes=Counter()
    for yard in range(100):
        rng.shuffle(lot)
        ids=[f"adc/light/{yard}/{n}" for n in lot]
        options={k:AVAILABLE for k in ids}
        draw={k:min(AVAILABLE,key=lambda v:(seed(k,"roof/"+v),v)) for k in ids}
        rows=[ids[i:i+6] for i in range(0,24,6)]
        lines=[*rows,*zip(*rows)]
        assigned=fit(options,lines)
        sizes.update(assigned.values())
        for line in lines:
            for i,gap in enumerate((1,2)):
                for a,b in zip(line,line[gap:]):
                    total[i]+=1
                    for count,record in zip(hits,(draw,assigned)):
                        count[i]+=record[a]==record[b]
    return total,hits,dict(sorted(sizes.items()))


if __name__=="__main__":print(experiment())
