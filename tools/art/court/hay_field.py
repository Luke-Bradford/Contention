"""Traffic entering a cut field and rough grazing on its damp edge. Local metres."""

from math import cos, hypot, sin, sqrt, tau
from random import Random

import ardent_verge
import bough_field
import marl_field as farm
from brew_fittings import Metal, mul
from brew_track import axis, bank_edge, far_edge, ramp

bed, cover, damp, surface = farm.bed, farm.cover, farm.damp, farm.surface


# Two bends share a mouth at the ditch. Inside wheels cut the corner.
# Loosen the gravel on both sides of the compressed tyre patches.
TRAFFIC = """
float junction=x+1.43+.12*warp+.1*bits;
float enter=1.-smoothstep(-.25,2.44,lateral);
float reachLane=1.-smoothstep(5.64,7.22,-lateral);
float radial=length(float2(min(0.,junction-6.1),lateral+6.1))-6.1;
float radialB=length(float2(max(0.,junction+7.3),lateral+7.3))-7.3;
float approachR=1.-smoothstep(5.6,7.86,junction);
float approachL=1.-smoothstep(6.5,8.9,-junction);
float bendR=1.-smoothstep(.09,.53+aa,abs(abs(radial+.09*bits)-1.1)+.23*grain);
float bendL=1.-smoothstep(.06,.47+aa,abs(abs(radialB+.09*bits)-1.09)+.29*grain);
float wheelArc=max(approachR*bendR,.65*approachL*bendL)*enter*reachLane;
float mouthWidth=min(abs(radial),abs(radialB)+.39)+.21*bits+.22*grain;
float gateFade=1.-smoothstep(4.96,9.8,abs(junction));
float runOver=(1.-smoothstep(1.29,2.92,mouthWidth))*enter*reachLane*gateFade;
float drift=saturate(.45+band+.46*warp+.83*bits+1.48*grain);
float3 silt=lerp(dirt*float3(.51,.45,.34),dry*float3(.94,.87,.68),drift);
float tyreMask=saturate(wheelArc*(.91+grain+.36*band));
field=lerp(field,silt,runOver*(.46+.41*washed));
field=lerp(field,silt*.31,saturate(1.26*tyreMask));
exposure*=1.-.64*runOver*(1.-behind);
float scrubEdge=1.-smoothstep(.1,.4,abs(mouthWidth-1.63));
field*=1.-.25*scrubEdge*enter*reachLane*gateFade;
float3 lichen=lerp(float3(.076,.074,.035),float3(.24,.18,.083),drift);
float laid=smoothstep(.07,.9,.55+bits+.72*warp+.87*grain);
float baleRun=y+.173*x+.0024*x*x+.28*warp;
float windCut=sin(1.87*baleRun+1.11*bits+.64*warp);
float lowland=ley*(1.-thicket);
float grassSeed=1.-smoothstep(.06,.57,abs(windCut-.8)+.87*grain+.71*bits);
float3 longCut=lerp(lichen,green,saturate(.71+.34*band-.6*grain+.046*windCut));
field=lerp(field,longCut,lowland*(.09+.29*laid));
field*=1.+lowland*(.022*windCut+.043*grassSeed*laid+.61*bits+1.16*grain-.33*Wear.g);
float rowBreak=saturate(.41+1.8*grain+.66*bits+.48*warp);
float dryHead=head*(1.-thicket)*(1.-trampled);
float3 ripe=lerp(dry*float3(.97,.72,.36),dirt*float3(.72,.58,.32),rowBreak);
field=lerp(field,ripe,dryHead*(.19+.31*laid));
field*=1.+dryHead*(.94*grain+.34*bits-.11*drift);
float lanes=1.-smoothstep(1.71,3.7,abs(lateral-laneBend)+.26*warp);
float openGround=saturate(1.-thicket-head-runOver-lanes*exposure-trampled)*(1.-contact);
float autumn=saturate(.36+.27*warp+.45*grain+.46*bits+.23*band);
float hayEdge=saturate(.36+.58*sin(.36*x+.28*y+.62*warp)+.49*bits+.83*grain);
float3 thatchBody=lerp(dirt*float3(.53,.47,.27),grass*float3(.89,.84,.56),autumn);
field=lerp(field,thatchBody,openGround*(.15+.32*hayEdge));
field*=1.+openGround*(.78*grain+.39*bits+.13*warp-.17*band-.12);
float3 gravel=dry*float3(.61,.47,.32)*(.66+.87*seed);
float laneCrown=lanes*(1.-smoothstep(.86,1.55,abs(lateral-laneBend)+.22*warp));
field=lerp(field,gravel,laneCrown*(.07+.14*drift)*(.85-.72*behind));
// Coarser stems at the low water line.
float rushMix=smoothstep(.21,.58,Wear.g+.081*bits+.09*grain);
float3 coarseGrass=lerp(float3(.061,.067,.024),float3(.24,.165,.057),autumn);
float rushPatch=saturate(.5+warp*.78+bits*.87+grain+.49*sin(.22*x+.43*y+.62*warp));
field=lerp(field,coarseGrass,lowland*rushMix*rushPatch*.62);
field*=1.-.21*lowland*rushMix-.22*brush;
float straightTyre=1.-smoothstep(.06,.38,abs(abs(curve+.09*warp)-1.08)+.23*bits+.14*grain);
field*=1.-(.17+.18*washed)*straightTyre*(1.-smoothstep(2.1,5.6,edge))*(1.-smoothstep(5.,12.,-edge));
float crossFade=smoothstep(4.,9.2,x+1.6*bits+.39*warp);
float breaks=smoothstep(.86,1.34,abs(flow.y))*(1.-smoothstep(1.71,2.23,abs(flow.y)));
float clayLip=breaks*crossFade*(1.-smoothstep(8.6,13.7,x))*washed;
clay*=1.+.29*clayLip*(.5-grip)*2.5*(1.-smoothstep(.047,.106,fwidth(flow.x)));
field=lerp(field,clay,saturate(.44*clayLip));
// Carry the older wheel cuts past the puddles without laying new stamps.
float worn=saturate((.055+.11*washed+.14*wetTrail)*deflect*trail*(.47+.76*drift));
float ridgeTuft=laneCrown*deflect*laid*(1.-runOver)*(1.-trail)*(1.-contact);
field=lerp(field,lerp(green*.87,sod,.56),.55*ridgeTuft);
field*=1.-worn;
clay*=1.-worn*.67;
// The near wheel track has shorter grass on its outer shoulder.
float shortHay=smoothstep(1.78,3.27,lateral-laneBend)*(1.-smoothstep(5.1,7.4,lateral-laneBend));
field=lerp(field,sod*(.81+.53*seed+.76*grain),shortHay*(.28+.37*drift));
"""


class Edge(farm.Edge):
    @staticmethod
    def soil():
        return bough_field.Footprints.soil(
            ardent_verge.contact(farm.PADS) + farm.TURN + TRAFFIC, imprint=False
        )


def clear(x, y):
    """Preserve the lane, turning arcs, landing and passage over the ditch."""
    q = y + 0.286745 * x
    if abs(y - axis(x)) < 2.16:
        return False
    if ((x + 9.95) / 2.59) ** 2 + ((y + 2.55) / 2.12) ** 2 < 1.24:
        return False
    if q >= 0.0:
        return True
    if q < -5.58:
        return abs(farm.gate(x, y)) > 2.14
    right = hypot(min(0.0, x + 1.43 - 6.1), q + 6.1) - 6.1
    left = hypot(max(0.0, x + 1.43 + 7.3), q + 7.3) - 7.3
    return min(abs(left), abs(right)) > 1.87


def fringe():
    """Vary the reach of natural regeneration into the meadow."""
    rng = Random(9602)
    r = rng.uniform
    for x, y, length, az, width in (
        (31, 22, 19, 0.43, 5),
        (47, 14, 28, -0.23, 4),
        (-43, 33, 24, -0.44, 4),
        (-21, 25, 9, 0.83, 3),
        (-40, -7, 21, -0.39, 3),
        (24, -13, 13, 0.16, 3),
    ):
        for _ in range(15):
            u, v = r(-length, length), r(-width, width)
            a = x + cos(az) * u - sin(az) * v
            b = y + sin(az) * u + cos(az) * v + 1.28 * sin(0.28 * u)
            if abs(b - axis(a)) < 6.9:
                continue
            top = r(0.68, 1.42)
            for j in range(11):
                w = sqrt(rng.random())
                angle = rng.random() * tau
                px, py = a + 3.9 * w * cos(angle), b + 3.16 * w * sin(angle)
                if abs(py - axis(px)) > 4.54:
                    yield (
                        "shrub_" + str(rng.randrange(3)),
                        px,
                        py,
                        top * (1.55 - w) * r(0.61, 1.41),
                        r(-180, 180),
                    )


def seep():
    """Younger growth follows the rim of the damp hollow below the track."""
    rng = Random(8419)
    r = rng.uniform
    for _ in range(118):
        u, v = r(-21.0, 29.0), r(13.0, 51.0)
        z = bed(u, v)
        if not -2.17 < z < -1.09:
            continue
        shelter = 0.37 * cos(0.36 * v + 0.61 * u) + sin(0.48 * u - 0.17 * v)
        if shelter < -0.29:
            continue
        if rng.random() < 0.44:
            name = rng.choice(("alder_0", "birch_0", "birch_2"))
            yield "tree_" + name, u, v, r(0.31, 0.69), r(-180.0, 180.0)
        for _ in range(22):
            x = u + rng.triangular(-4.2, 4.2)
            y = v + 0.51 * (u - x) + r(-1.83, 1.83)
            t = 1.0 - ramp(abs(bed(x, y) + 1.85) / 1.31)
            if t > 0.09:
                yield (
                    "shrub_" + str(rng.randrange(3)),
                    x,
                    y,
                    (0.32 + 1.16 * t) * r(0.55, 1.39),
                    r(-180, 180),
                )


def planting():
    trees, scrub, grass = farm.planting()
    # Keep every existing tree. An overlap requires a layout correction.
    if any(not clear(x, y) for _, x, y, _, _ in trees):
        raise ValueError("Existing tree occupies the turnout or landing")
    shrubs = [p for p in scrub if clear(*p[1:3])]
    shrubs.extend(p for p in fringe() if clear(*p[1:3]))
    for row in seep():
        if not clear(*row[1:3]):
            continue
        if row[0].startswith("tree_"):
            trees.append(row)
        else:
            shrubs.append(row)
    stems = [
        (n, x, y, s * (0.74 + 0.24 * sin(0.81 * x - 0.38 * y)), a)
        for n, x, y, s, a in grass
        if clear(x, y)
    ]
    return (
        list(farm.spaced(trees, 4.1)),
        list(farm.spaced(shrubs, 1.41)),
        list(farm.spaced(stems, 0.281)),
    )


def shoulder(vertices):
    """In rough pasture long, overlapping sweeps run along the break of slope."""
    ground = bough_field.Surface(vertices)
    result = Metal()
    rng = Random(55113)
    r = rng.uniform
    for j in range(527):
        u = r(-32.0, 32.0)
        zone = j % 7
        if zone < 2:
            v = bank_edge(u) + r(-0.61, 5.02)
        elif zone < 4:
            v = axis(u) + rng.choice([-1, 1]) * r(2.41, 4.21)
        else:
            v = far_edge(u) + rng.triangular(-5.2, 21.0, 2.0)
        seed = sin(0.64 * u - 0.53 * v) + 0.53 * cos(1.16 * v + 0.23 * u)
        elevation = ground.height(u, v)
        stalk = 0.32 + 0.12 * seed + r(-0.08, 0.14)
        wet = seed > 0.27 or elevation < -0.7
        tint = (0.096, 0.118, 0.044) if wet else (0.196, 0.158, 0.087)
        if zone < 2:
            stalk += 0.18
        tilt = r(-2.1, 1.8)
        for _ in range(37):
            x = u + rng.triangular(-3.31, 3.31)
            y = (
                v
                + (0.46 * sin(0.36 * v + 0.8 * u) - 0.16) * (x - u)
                + rng.triangular(-1.28, 1.28)
                + 0.26 * sin(x * 1.33)
            )
            if not clear(x, y):
                continue
            near = abs(y - axis(x))
            grown = 0.42 + 0.58 * ramp((near - 2.38) / 3.15)
            h = max(0.074, stalk * r(0.44, 1.45) * grown)
            az = tilt + 0.57 * sin(0.93 * x - 0.62 * y) + r(-0.49, 0.49)
            ardent_verge.tuft(result, ground, rng, x, y, h, 0.84 * h, az, mul(tint, r(0.47, 1.62)))
    return result
