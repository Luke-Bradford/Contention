"""Shared road cases and rolled weather covers for crew and transport views."""
from mathutils import Vector
from math import tau,cos,sin
from depot_parts import Parts,DARK,FABRIC,RUBBER,STEEL


def case(m,pos,scale=1):
    def box(p,d,k):
        m.box(Vector(pos)+Vector(p)*scale,Vector(d)*scale,k)
    box((0,0,.14),(.59,.357,.26),2)
    box((0,0,.225),(.60,.365,.014),RUBBER)
    box((0,0,.26),(.61,.377,.054),0)
    for side in (-1,1):
        for x in (-.26,-.10,.10,.26):
            box((x,0,.14),(.035,.38,.28),0)
        box((side*.297,0,.115),(.02,.19,.094),DARK)
        box((side*.31,0,.136),(.017,.154,.021),STEEL)
        box((0,.182*side,.124),(.122,.004,.046),m.id)
        for x in (-.185,.185):
            box((x,side*.191,.223),(.055,.017,.077),STEEL)
            box((x,side*.202,.224),(.03,.01,.049),RUBBER)
        for y in (-.124,.124):
            box((0,y,.29),(.54,.021,.014),2)


def canvas(m,pos,length,r):
    def hoop(t,d):
        ring=[]
        for j in range(20):
            a=tau*j/20
            rad=r*d*(1+.044*sin(3*a+t*4)+.026*cos(7*a+t*7))
            ring.append(Vector(pos)+Vector((length*t,cos(a)*rad,sin(a)*rad*.84)))
        return ring
    m.stack([hoop(t,d) for t,d in [(-.5,.78),(-.477,1),(-.37,1.07),(-.30,.91),
           (-.19,1),(.07,1.09),(.26,.96),(.3,.87),(.43,1.03),(.5,.85)]],FABRIC,smooth=True)
    for s in (-1,1):
        m.stack([hoop(t*s,1.015) for t in (.274,.33)],DARK,smooth=True)
        m.stack([hoop(t*s,d) for t,d in ((.503,.73),(.508,.6),(.506,.4),(.518,.25))],
                [0,DARK,FABRIC],smooth=True)


def baggage(team,role):
    m=Parts(team)
    if role=='engineer':
        case(m,(0,0,0),1.15)
        case(m,(.04,0,.344),.86)
        canvas(m,(.06,.33,.111),.67,.13)
    elif role=='mortar':
        case(m,(-.79,0,0))
        case(m,(-.8,-.05,.299),.92)
        case(m,(.82,.1,0))
        canvas(m,(.78,.1,.385),.51,.11)
        # Single static, capped set prop for the fictional mortar unit.
        m.tube((0,0,.006),(0,0,.08),.29,DARK,10)
        m.tube((0,0,.043),(.37,0,1.28),.081,STEEL,24)
        m.tube((.365,0,1.257),(.385,0,1.326),.089,RUBBER,24)
        m.tube((.192,0,.68),(.22,0,.774),.10,DARK,12)
        for s in (-1,1):
            m.tube((.22,0,.7),(.51,.35*s,.019),.027,STEEL)
            m.box((.51,.35*s,.022),(.14,.095,.035),RUBBER)
    elif role=='mg':
        case(m,(0,0,0),.79)
        canvas(m,(.01,0,.311),.44,.097)
    return m.finish(role+' | Team equipment',.003) if m.v else None
