"""The apron follows the mapped western approach. All coordinates are in map metres."""
from math import hypot,ceil
from dataclasses import dataclass
from tractor_kit import AXLES
from trailer_kit import FARM


@dataclass(frozen=True)
class Passage:
    name:str
    line:tuple
    gauge:float      # Half the track width, zero for a footpath.
    width:float      # Half a tyre width.
    wear:float
    kind:str="road"


def paths(info):
    tx,ty=info["tractor"]["centre"]
    trailer=info["trailer"]
    a,b=trailer["x"],trailer["y"]
    plug=a-FARM.axles[0]
    pivot=ty-AXLES[0][0]
    # The trailer points west. Tractor faces south, with different tracks on its two axles.
    return (
        Passage("gate",((250,414.1),(243,410.16),(236,406),(226,400),(217.5,395.08),(212,392)),.868,.184,1),
        Passage("old",((242,409.24),(232.1,404.49),(222.85,398.04),(217,395.25),(211.78,391.64)),.714,.146,.48),
        Passage("barn",((237,406.66),(230.09,402.05),(225.6,397.91),(222.4,392.47),(221.63,386.3),
                        (221.71,381.78),(221.31,378.49),(221,376)),.786,.173,.9),
        Passage("east",((243.75,410.56),(239.9,405.6),(238,396),(238.42,381.6),(238.7,373.07),
                        (237.61,370.2),(235.73,369.24),(234,369)),.845,.186,.74),
        Passage("trailer",((238.2,397.39),(237.5,393.29),(235.63,389.88),(232.93,387.8),
                           (230.4,b),(plug,b)),FARM.track,.155,.92,"towed"),
        Passage("rear",((228.95,401.73),(223.18,398.28),(219.31,394.93),
                        (218.15,392.12),(tx,pivot)),AXLES[0][1],AXLES[0][3],1,"lug"),
        Passage("front",((226.78,400.31),(221.6,396.7),(218.46,392.51),
                         (tx,389.42),(tx,ty-AXLES[1][0])),AXLES[1][1],AXLES[1][3],.84,"rib"),
        Passage("west",((214.28,393.37),(209.77,389.55),(205.72,382.97),(203.72,375.22),
                        (204.41,371.83),(206.12,369.65),(208,369)),.84,.175,.76),
        Passage("shed",((208.04,385.83),(202.6,381.27),(196.54,376.79),
                        (190.4,373.73),(184.12,372.97)),.766,.147,.58),
        Passage("car",((211.11,391.24),(205.74,391.82),(202.24,394.75),(201,398.61),(201,402.8)),.728,.102,.62),
        Passage("house",((212,392),(207,393.21),(198.49,395.25),(192.73,396.64),(187,398),(187,400)),0,.648,.94,"path"),
        Passage("step",((194.8,396.06),(193.5,399.5),(193.38,402.21),(192,403)),0,.51,.71,"path"),
        Passage("timber",((187,398),(182.2,392.51),(176.7,386.73),(172,382)),0,.485,.63,"path"),
        Passage("store",((191.5,374.33),(191.87,370.97),(191.65,366.1),(190,365)),0,.506,.67,"path"),
        Passage("storefront",((185.67,373.15),(183.33,372.18),(183,370)),0,.549,.76,"path"),
        Passage("walking",((214.3,392.87),(216.46,390),(216.39,387.6),(217.59,383.35),
                           (219.4,379.07),(221,376)),0,.45,.49,"path"))


def curve(pts,step=.73):
    """Cubic segments through stops, with tangent lengths bounded by the shorter chord."""
    def tangent(i):
        a=pts[max(i-1,0)]
        b=pts[min(i+1,len(pts)-1)]
        x,y=b[0]-a[0],b[1]-a[1]
        length=hypot(x,y)
        if not length:
            raise ValueError("Coincident route controls")
        span=min(hypot(x1-pts[i][0],y1-pts[i][1]) for x1,y1 in (a,b) if (x1,y1)!=pts[i])
        return x/length*span,y/length*span
    result=[pts[0]]
    for i,(p,q) in enumerate(zip(pts,pts[1:])):
        a,b=tangent(i),tangent(i+1)
        n=ceil(hypot(q[0]-p[0],q[1]-p[1])/step)
        if not n:
            raise ValueError("Empty curve")
        for j in range(1,n+1):
            t=j/n
            result.append(tuple(p[k]*(1-3*t*t+2*t**3)+q[k]*(3*t*t-2*t**3)
                         +a[k]*t*(1-t)**2-b[k]*t*t*(1-t) for k in (0,1)))
    return result
