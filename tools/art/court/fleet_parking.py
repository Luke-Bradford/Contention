"""Arrange cosmetic finishes in a parked group once, before saving the art records."""
from itertools import combinations, pairwise
from fleet_livery import finish, roster


def matches(a,b):
    coat=a[0]==b[0]
    load=a[1]==b[1]
    return (int(coat and load),int(load)+int(coat),int(load))


def arrange(keys,adjacent,previous=None):
    """Use authored neighbours even when the vehicle IDs are in an unrelated order.

    Retain the full roster's pair counts and each ID's own wear and fading.
    The roof silhouette breaks ties between equal numbers of repeated features.
    Existing records, including absent vehicles, never enter the swap pool.
    """
    ids=list(keys)
    records=roster(ids,previous)
    graph={k:set() for k in ids}
    for a,b in adjacent:
        if a==b or a not in graph or b not in graph:
            raise ValueError("Expected two distinct parked IDs from this layout")
        graph[a].add(b)
        graph[b].add(a)
    pairs={k:(records[k]["coat"],records[k]["load"]) for k in ids}
    fresh=sorted(graph.keys()-(previous or {}).keys())
    if not fresh or not any(graph.values()):return records

    # An edge joining the two candidates has the same score after a swap.
    # Each accepted change strictly decreases the whole layout's score.
    def local(first,second,x,y):
        total=[0,0,0]
        for key,other,p in ((first,second,x),(second,first,y)):
            for n in graph[key]:
                if n==other:continue
                same,repeats,loads=matches(p,pairs[n])
                total[0]+=same
                total[1]+=repeats
                total[2]+=loads
        return total

    # Work on a small authored group. A pass with no improvement ends the search.
    while True:
        improved=False
        for a,b in combinations(fresh,2):
            x,y=pairs[a],pairs[b]
            if x!=y and local(a,b,y,x)<local(a,b,x,y):
                pairs[a],pairs[b]=y,x
                improved=True
        if not improved:break
    for key in fresh:
        records[key]=finish(key,*pairs[key])
    return records


def report():
    """Test the photographed row and shuffle IDs across an illustrative yard."""
    import json
    from random import Random
    from fleet_livery import IDS,PARK
    from fleet_project import BUILD
    saved=json.loads((BUILD/"loads.json").read_text())["roster"]
    positions=dict(zip(IDS,PARK,strict=True))
    order=sorted(IDS,key=lambda k:positions[k][1])
    result=arrange(IDS,pairwise(order))
    if result!=saved:raise ValueError("Mismatch with parked vehicle finishes")
    print("Shop matches saved records",order)

    # Four rows, six bays. Compare across the aisle as well as along each row.
    ids=[str(i) for i in range(24)]
    rng=Random(417)
    before=roster(ids)
    counts=[[0,0,0],[0,0,0]]
    total=0
    for _ in range(100):
        rng.shuffle(ids)
        rows=[ids[i:i+6] for i in range(0,24,6)]
        edges=[edge for line in [*rows,*zip(*rows)] for edge in pairwise(line)]
        total+=len(edges)
        for counter,group in zip(counts,(before,arrange(ids,edges)),strict=True):
            for a,b in edges:
                paint=group[a]["coat"]==group[b]["coat"]
                roof=group[a]["load"]==group[b]["load"]
                counter[0]+=paint and roof
                counter[1]+=paint
                counter[2]+=roof
    print(total,"adjacent pairs. Both, paint, load. ID order then layout",counts)


if __name__=="__main__":report()
