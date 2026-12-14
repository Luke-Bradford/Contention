"""Alternative surveyed plots for the nine houses. Coordinates are in local street metres."""
from dataclasses import dataclass
from math import cos,sin,radians
from eaves_check import cottage,OUT as SOURCE,HERE,read,digest,row
from lane_garden import choose

OUT=SOURCE.parent/"Plots"
# Authored boundary lines, door setback, bearing and boundary wall for this street.
# None of these are inferred from transient neighbours or decorative colour.
LINES=(-56.,-37.,-24.4,-12.,-1.2,10.9,30.5,42.6,54.4,68.2)
FRONTS=((-1.9,90,-7.17),(3.9,-4,-5.2),(-2.18,7,-7.84),
        (.61,0,-6.15),(4.92,3.4,-5.93),(-2.66,-90,-7.81),
        (1.53,-2.8,-4.31),(-1.37,.9,-7.67),(5.68,11,-5.19))
THRESHOLD=3.024


@dataclass(frozen=True)
class Parcel:
    number:int
    limits:tuple
    angle:float
    door:tuple
    start:tuple
    fence:float

    def place(self,x,y):
        a=radians(self.angle)
        return (self.door[0]+cos(a)*x-sin(a)*(y-THRESHOLD),
                self.door[1]+sin(a)*x+cos(a)*(y-THRESHOLD))

    def bounds(self):
        pts=[self.place(x,y) for x in (-.96,12.96 if cottage(self.number) else 20.36)
             for y in (-.515,8.515)]
        return tuple(map(min,zip(*pts))),tuple(map(max,zip(*pts)))


def lots():
    for j,(x,angle,fence) in enumerate(FRONTS):
        number=31+j
        lo,hi=LINES[j:j+2]
        if abs(angle)==90:
            if not cottage(number):raise ValueError("Only short houses on side courts")
            y=lo+4.6 if angle>0 else hi-4.6
            door=(x+(8-THRESHOLD if angle>0 else THRESHOLD),y)
            start=(door[0],y+(-2.77 if angle>0 else 2.77))
        else:
            ref=Parcel(number,(lo,hi),angle,(x,0),(),fence)
            a,b=ref.bounds()
            y=(lo+hi-a[1]-b[1])/2
            door=start=(x,y)
        item=Parcel(number,(lo,hi),angle,door,start,fence)
        a,b=item.bounds()
        if (min(a[1]-lo,hi-b[1])<.45 or min(start[1]-lo,hi-start[1])<1.78 or
            a[0]-fence<1.55 or b[0]>26. or start[0]-fence<2.8):
            raise ValueError((number,a,b,start))
        yield item


def inputs():
    return {str(p):digest(p) for p in [SOURCE/"checks.json",SOURCE/"Eaves.blend",
            *(HERE/(name+".py") for name in ("street_lots","street_assemble","street_border","frontage_form","lane_garden","lane_views"))]}
