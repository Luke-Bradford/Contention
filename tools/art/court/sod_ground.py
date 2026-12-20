"""Geographic controls for the west-lane contact material and low verge growth."""

from math import cos, sin
from random import Random

from alloy_grade import EAST, NORTH, SOUTH, WEST

PASTURE = """
// Keep cultivation in the fields. Let the verge read as one run of sod,
// broken by old roots, trampling and patches of dry exposed ground.
float turf = smoothstep(.36,.67,growth+.12*bank)*(1.-gravel)*(1.-smoothstep(.18,.62,bare));
float3 matGrass = lerp(Grass.rgb,GrassB.rgb,.31)*float3(.42,.33,.35);
float dryTop = smoothstep(.56,.88,growth+.17*bank-.11*wet);
float3 tufts = matGrass + lerp(float3(.048,.035,.012),float3(.031,.032,.014),dryTop);
tufts *= (1.-.42*wet)*(1.-.55*roots)*clamp(1.+.57*bank,.78,1.18);
field = lerp(field,tufts,.74*turf);
"""

# COVER supplies scalar tuft (grass coverage). PASTURE supplies float3 tufts
# (colour). Vertex alpha on this moving study carries flattened
# stalks over hollows even where the pressure mask shows untouched soil.
LAID = """
float dryGrass = saturate(.46+.46*tuft-.17*wet);
float folded = Press*smoothstep(.08,.46,growth)*(1.-lane)*(1.-smoothstep(.26,.74,bare));
float3 residue = lerp(cover,tufts,.43)*float3(.74,.62,.42);
cover = lerp(cover,residue,folded*dryGrass);
rough = lerp(rough,clamp(.85+.066*ridge-.56*damp,.28,.96),lane);
"""

CONTACT = """
float2 uv = AreaUV.xy;
float live = all(uv>0.) && all(uv<1.) ? saturate(Amount) : 0.;
float3 mark = saturate(float3(1.-TrackData.r,TrackData.gb))*live;
if (!any(mark)) return float4(Prior.rgb,Dry.r);
// Packed farm ruts retain moisture. Grass resists tearing on either side.
float rut = saturate((128. - Lane.r*255.)*.01);
float packed = max(Strip.r, smoothstep(.09,.39,Lane.b+.75*rut));
float damp = max(.55*smoothstep(.04,.72,Mask.b),Lane.g*packed);
float cover = smoothstep(.28,.64,Growth.b+.44*(Grass.g-.16));
float roots = saturate(cover*(1.-.94*Mask.g)*(1.-.72*packed));
float clod = smoothstep(.04,.23,Clay.r);
float breakUp = saturate(.33+.72*clod+.75*(Grass.g-.16)-.39*Growth.g);
float edge = mark.b*(1.-smoothstep(.21,.78,mark.r));
float press = saturate(mark.r*(.78+.36*breakUp));
float strain = mark.g*(1.22-.36*roots+.25*damp)+.27*press;
float torn = smoothstep(.13,1.,strain+.26*(.48-breakUp));
float3 stem = lerp(float3(.57,.51,.45),float3(.65,.56,.42),roots);
float3 sod = Prior.rgb*lerp(1.,stem,press);
float3 dry = lerp(Clay.rgb,Stones.rgb,.32)*float3(.49,.43,.36);
float3 wet = lerp(Mud.rgb,Clay.rgb,.21)*float3(.22,.19,.15);
float3 soil = lerp(dry,wet,saturate(.11+.96*damp+.42*press+.26*Growth.g));
float3 exposed = lerp(Prior.rgb,soil,.57+.37*breakUp);
float3 used = lerp(sod,exposed*(1.-.29*press),torn);
float3 lip = lerp(Prior.rgb,dry,.37)*float3(1.25,1.13,.84);
return float4(lerp(used,lip,edge),lerp(Dry.r,min(.86-.44*damp,Dry.r),torn));
"""


def laid_grass(route, contact):
    """Sweep two runs across the grass at the 12.5 cm survey nodes."""
    result = {}
    # Sample the moving centre of each run. The footprint of a swinging
    # end is wider. Leave soil at the ends to the pressure solve.
    for x, y, a in dict.fromkeys(route):
        c, s = cos(a), sin(a)
        for offset in (-1.49, 1.49):
            east, north = x - offset*s, y + offset*c
            i, j = round(east*8), round(north*8)
            for u in range(i-6, i+7):
                for v in range(j-6, j+7):
                    dx, dy = u/8.-east, v/8.-north
                    side = abs(dy*c-dx*s)
                    along = abs(dx*c+dy*s)
                    tipped = min(1., (.53-side)/.25, (.45-along)/.23)
                    if tipped > 0:
                        result[u, v] = max(result.get((u, v), 0), round(255*tipped))
    # Yield to the soil response under load. This layer bridges weak prints.
    for i, j in result:
        weight = max(0., 1.-1.45*contact(i/8., j/8.))
        result[i, j] = round(weight*result[i, j])
    return result


def patches(grade, plants):
    """Short, sheltered shoots around groups of existing grass. Skip the farm ruts."""
    rng = Random(981)
    for kind, x, y, angle, width, height in plants:
        if kind >= 4 or width < .5 or not (324 < x < 416 and 762 < y < 805):
            continue
        # Work within the lane survey. Reject clusters too far from a bank.
        i, j = round(x*8), round(y*8)
        if not any(grade.node(i, j+d)[1] for d in range(-48, 49, 12)):
            continue
        if rng.random() > .39:
            continue
        drift = rng.uniform(-.38, .38)
        for k in range(rng.randrange(2, 5)):
            dx, dy = rng.gauss(0., .65), rng.gauss(0., .36)
            u, v = x+dx, y+dy+.29*dx
            if not (WEST <= u <= EAST and SOUTH <= v <= NORTH):
                continue
            mm, apron, _, _ = grade.node(round(8*u), round(8*v))
            if apron or mm < -8:
                continue
            size = 1. / (1. + dx*dx + dy*dy)
            family = "Straw" if kind >= 2 and k % 3 else "Bent"
            yield (family+"_"+str(k % 2), u, v, angle + drift + rng.uniform(-.5, .5),
                   width * rng.uniform(.63, .94), height * size * rng.uniform(.31, .62))
