"""Choose linked details once per address. The list is the complete undamaged house."""
from dataclasses import dataclass
from variation import seed
from sill_form import PLACES


@dataclass(frozen=True)
class Choice:
    code:int
    style:str
    tint:tuple


def slots(address,removed=(),neighbour=()):
    # Always reserve even the missing sills. A damaged window should never make
    # another window acquire a planter. Restrict these keys to the surveyed gable.
    ranking=sorted(PLACES,key=lambda n:seed(address,f"sill/position/{n}"))
    styles=["ivy","grass","cut"]
    number=1+int(seed(address,"sill/care")%5>=1)+int(seed(address,"sill/space")%5>=2)
    styles.sort(key=lambda s:seed(address,"sill/kind/"+s))
    # Resolve a conflict only when dressing a new empty plot. The caller supplies
    # the saved, intact choices of its neighbour. Save this result before damage.
    if neighbour:
        from itertools import permutations
        avoid={s.code:s.style for s in neighbour}
        # Prefer unused designs too. On a diagonal street view two different
        # windows can sit next to each other in the picture.
        styles.sort(key=lambda kind:kind in avoid.values())
        first=ranking[:number]
        ranking=min(permutations(ranking,number),key=lambda order:(
            sum(avoid.get(n)==s for n,s in zip(order,styles)),
            sum((a>=50)!=(b>=50) for a,b in zip(first,order)),
            sum(a!=b for a,b in zip(first,order))))
    placements=dict(zip(ranking,styles[:number]))
    result=[]
    for code in PLACES:
        if code in removed:
            continue
        def fraction(channel):
            return seed(address,f"sill/{channel}/{code}")/(2**32-1)
        exposure=.79+.37*fraction("age")
        warm=.093*(2*fraction("hue")-1)
        tint=tuple(round(exposure*k,4) for k in (1+warm,1.,1-warm))
        result.append(Choice(code,placements.get(code,"empty"),tint))
    return result


def street(addresses):
    result={}
    previous=()
    for address in addresses:
        if address in result:
            raise ValueError("Duplicate plot")
        previous=result[address]=slots(address,neighbour=previous)
    return result
