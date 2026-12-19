"""An approach through a harvested headland in the private tank study. Metres."""

from math import cos, exp, sin, sqrt, tau
from random import Random

import brew_track
import ardent_verge
import bough_field
from brew_track import wheel, axis, bank_edge, far_edge, ramp, bed as base, cover as original_cover


def gate(x, y):
    # The lane joins a tramline around the end of the stand.
    along = y - bank_edge(x)
    return (
        x
        + 2.0
        + 0.096 * along
        - 0.036 * max(0.0, along) ** 2
        - 1.34 * sin(0.21 * along)
        + 0.17 * sin(0.86 * along)
    )


def lifted(x, y):
    lateral = y - axis(x)
    outer = ramp((abs(x) - 16.0) / 13.0)
    bank = y - bank_edge(x)
    approach = 1.0 - ramp((abs(gate(x, y)) - 1.55) / 2.5)
    shoulder = 0.68 * exp(-(((bank - 0.23) / 2.26) ** 2)) - 0.32 * exp(-(((bank - 2.63) / 1.11) ** 2))
    rise = (1.31 + 0.61 * cos(0.103 * x - 0.31) + 0.24 * sin(0.31 * x)) * ramp((-bank + 1.8) / 7.0)
    knoll = 6.9 * exp(-(((x + 40.0) / 38.0) ** 2) - ((y + 43.0) / 24.0) ** 2)
    ridge = 5.6 * exp(-(((x - 36.0) / 31.0) ** 2) - ((y + 65.0) / 32.0) ** 2)
    basin = -2.26 * exp(-(((x - 14.0) / 40.0) ** 2) - ((y - 25.0) / 25.0) ** 2)
    fall = ramp((lateral - 4.0) / 15.0)
    blend = max(outer, ramp((abs(lateral) - 6.55) / 5.3))
    edge = ramp((abs(lateral) - 1.67) / 3.3)
    return blend * (
        rise
        + shoulder
        - approach * 0.93 * exp(-(((bank - 0.36) / 3.42) ** 2))
        + (knoll + ridge) * ramp((-bank + 2.0) / 16.0)
        + fall * (basin + 0.82 * sin(0.069 * x + 0.12 * y))
        + outer * (1.26 * sin(0.054 * x) + 0.57 * cos(0.17 * x + 0.04 * y) + 0.52 * edge)
    )


def bed(x, y):
    old = base(x, y)
    z = old + lifted(x, y)
    # A packed crossing carries traffic over the ditch. Feather both ends
    # into the profile before reaching the runner or the higher stubble.
    bank = y - bank_edge(x)
    fill = (1.0 - ramp((abs(gate(x, y)) - 1.62) / 1.8)) * (1.0 - ramp((abs(bank) - 1.74) / 4.3))
    fill *= ramp((abs(y - axis(x)) - 4.4) / 1.9)
    if fill:
        grade = 0.20 + 0.13 * (3.0 - bank) + 0.033 * sin(2.4 * y + 1.72 * x)
        z += (grade - z) * fill
    q = y - axis(x)
    if abs(q) > 4.4:
        return z
    side = -1 if q < 0 else 1
    # The strip underneath the runner stays seated on the original contact.
    d = abs(y - wheel(x, side))
    free = ramp((abs(x) - 3.86) / 3.28)
    if not free:
        return z
    flat = (
        0.081
        + 0.021 * sin(1.05 * x - 0.91 * q)
        + 0.014 * cos(3.82 * x + 1.55 * q)
        + 0.009 * sin(7.5 * q + 1.6 * x)
    )
    depth = ramp(0.55 + 0.29 * cos(0.72 * x + 0.77 * q) + 0.31 * sin(1.63 * x - 0.42 * q))
    dip = (0.041 + 0.059 * depth) * exp(-(((d + 0.064 * sin(2.8 * x + 0.43 * q)) / 0.38) ** 2))
    soil = flat - dip + ramp((abs(q) - 1.8) / 2.3) * 0.132 * cos(0.75 * x + 0.67 * q)
    return z + free * (soil - old) * (1.0 - ramp((abs(q) - 2.47) / 1.81))


def cover(x, y):
    soil, wet = original_cover(x, y)
    d = y - axis(x)
    r = sin(0.22 * x - 0.19 * y) + 0.46 * cos(0.68 * x + 0.84 * y) + 0.39 * sin(4.6 * y + 0.72 * x)
    dry = ramp((r + 0.37) / 1.23)
    offset = abs(abs(d) - 1.46)
    pond = ramp((0.33 - offset + 0.055 * sin(5.4 * x) - 0.034 * cos(9.0 * y)) / 0.24)
    wet *= pond * ramp((0.54 - r) / 1.2)
    soil *= 1.0 - (0.09 + 0.53 * dry) * ramp((abs(x) - 4.2) / 8.0)
    soil = max(soil, 0.54 * ramp((1.8 - abs(d)) / 0.58) * ramp(0.46 + 0.38 * r))
    return soil, wet


def swale():
    """Uneven fingers of regrowth, underbrush underneath the taller canopy."""
    rng = Random(7398)
    r = rng.uniform
    woods = list(bough_field.margin_trees())
    # Deep oak and alder returns by the ditch, a mixed stand at the crest.
    for x, setback, broad, depth, count in (
        (-52.0, -9.0, 14.0, 6.0, 8),
        (-19.0, -8.7, 7.4, 6.1, 6),
        (11.0, -6.0, 5.0, 4.0, 4),
        (27.0, -6.0, 18.0, 7.0, 8),
        (53.0, -14.0, 9.0, 13.0, 11),
        (-36.0, -50.0, 13.0, 17.0, 10),
        (46.0, -49.0, 20.0, 9.0, 14),
        (-46.0, 31.0, 14.0, 11.0, 10),
        (36.0, 37.0, 16.0, 11.0, 11),
    ):
        for j in range(count):
            a = rng.random() * tau
            w = sqrt(rng.random())
            xx = x + broad * w * cos(a)
            yy = bank_edge(x) + setback + depth * w * sin(a)
            if abs(yy - axis(xx)) < 6.0 or abs(gate(xx, yy)) < 4.0:
                continue
            if any((xx - u) ** 2 + (yy - v) ** 2 < 6.25 for _, u, v, _, _ in woods):
                continue
            name = rng.choice(("oak_0", "oak_1", "alder_0", "birch_1", "birch_2", "pine_1"))
            woods.append(("tree_" + name, xx, yy, r(0.82, 1.32) * (1.12 - 0.42 * w), r(-180.0, 180.0)))
    yield from woods
    for name, x, y, scale, rot in woods:
        if abs(y - bank_edge(x)) < 2.3:
            continue
        for _ in range(rng.randint(5, 10)):
            a = rng.random() * tau
            xx, yy = x + r(1.4, 6.5) * cos(a), y + r(1.4, 5.8) * sin(a)
            if abs(yy - axis(xx)) < 4.6 or abs(gate(xx, yy)) < 3.0:
                continue
            yield "shrub_" + str(rng.randrange(3)), xx, yy, r(0.6, 1.44) * max(0.74, scale), r(-180.0, 180.0)


def shrubs():
    for name, x, y, s, yaw in bough_field.scrub():
        if abs(gate(x, y)) < 3.24 and abs(y - bank_edge(x)) < 10.0:
            continue
        d = y - bank_edge(x)
        if abs(d) < 4.2 and abs(x) < 60.0:
            y += 0.83 * sin(x * 0.31 + 0.2 * d) + 0.35 * cos(0.27 * x - 1.14 * d)
            s *= 0.85 + 0.32 * sin(0.42 * x + 0.115 * y) + 0.23 * sin(1.43 * x + 0.26 * y)
        if abs(y - axis(x)) > 3.9:
            yield name, x, y, s, yaw


def grasses():
    rng = Random(141)
    r = rng.uniform
    for name, x, y, s, a in bough_field.verge():
        near = abs(y - axis(x))
        # Drift from dense pockets on the bank into the shorter hay.
        if near > 2.23:
            y += r(-1.0, 1.0) * min(near - 2.19, 2.72)
        if ((x + 9.95) / 2.46) ** 2 + ((y + 2.55) / 1.86) ** 2 < 1.0:
            continue
        if abs(gate(x, y)) < 1.77 and abs(y - bank_edge(x)) < 12.0:
            continue
        deep = 0.5 + 0.5 * sin(0.3 * x + 0.4 * y + cos(0.9 * y - 0.33 * x))
        s *= 0.41 + 0.53 * deep
        yield name, x, y, s, a
    for _ in range(412):
        u = r(-54.0, 54.0)
        v = far_edge(u) + r(-2.1, 8.8) if rng.random() < 0.57 else bank_edge(u) + r(-2.0, 4.5)
        lean = r(-32.0, 21.0)
        for j in range(11):
            x, y = u + r(-1.0, 1.0), v + r(-1.23, 1.23)
            if abs(y - axis(x)) < 2.47 or abs(gate(x, y)) < 2.25 or (x + 10.0) ** 2 + (y + 2.6) ** 2 < 7.0:
                continue
            yield "grass_" + str(rng.randrange(3)), x, y, r(0.46, 1.07), lean + r(-78.0, 113.0)


def surface():
    return brew_track.surface(height=bed)


# The shadowed plough and pale straw turn around the headland. A folded
# meadow catches the damp at its toe. Sampling is in local field metres.
TURN = """
float curve=x+2.+.096*edge-.036*pow(max(edge,0.),2.)-1.34*sin(.21*edge)+.17*sin(.86*edge);
float passCurve=x+2.+.096*edge-.67*sin(.21*edge)+.44*cos(.137*x-.015*edge);
float arch=abs(curve)+.12*warp;
float seam=abs(arch-1.09)+.21*grain+.19*bits;
float fork=(1.-smoothstep(.14,.46+aa,seam))*(1.-smoothstep(3.2,10.5,edge));
float trampled=(1.-smoothstep(1.42,3.02,arch+grain))*(1.-smoothstep(4.,10.,edge))*(1.-smoothstep(6.,14.,-edge));
float turnout=trampled*(1.-smoothstep(.59,.98,band));
float terrace=away+.88*sin(x*.13)+.42*warp;
float runIn=smoothstep(2.,15.,terrace);
float plow=lerp(terrace,passCurve,runIn);
float gap=abs(frac((passCurve+6.)/12.)-.5)*12.;
float rail=1.-smoothstep(.08,.29+aa,abs(gap-1.06)+.19*bits);
float pile=saturate(.32+.44*band+.79*bits+.57*sin(.19*x-.12*y+.26*warp));
float strawBed=.48+(.04+.19*pile)*sin(1.86*plow+.19*grain)+.09*cos(4.59*plow);
float harvestMark=cos(17.3*plow+.63*bits+.44*warp)*(1.-smoothstep(.12,.34,fwidth(plow)));
float patchy=saturate(.44+band+.38*bits+.43*grain+.38*sin(.19*x-.092*y));
float3 cutSoil=lerp(dirt*float3(.57,.43,.36),dry*float3(.83,.676,.46),patchy);
float3 stems=lerp(float3(.106,.071,.035),float3(.35,.249,.136),saturate(.24+strawBed*.72+1.16*grain));
float3 stubble=lerp(cutSoil,stems,saturate(.25+.45*patchy+.095*pile*harvestMark+.29*grain));
stubble*=1.-.34*rail*runIn*saturate(.65+.57*band+.42*bits);
float turnrow=abs(abs(frac((terrace+.57*warp)/6.1)-.5)*6.1-.96);
float bendTrack=(1.-smoothstep(.09,.29+aa,turnrow+.06*bits))*(1.-runIn);
stubble*=1.-.32*bendTrack*saturate(.76+.47*band);
float windrowEdge=abs(frac((passCurve+.13*warp)/5.7)-.5)*5.7;
float chaff=(1.-smoothstep(.11,.53+aa,windrowEdge+.19*bits))*pile*runIn;
stubble=lerp(stubble,float3(.367,.251,.127)*(.82+.44*seed),chaff*.56);
field=lerp(field,stubble,head*.93);
field=lerp(field,lerp(sod*.63,dirt*.43,saturate(.44+grain+.31*band)),turnout*.82);
field=lerp(field,dirt*float3(.38,.30,.22),fork*saturate(.68+grain+.27*band+.46*bits)*(1.-smoothstep(10.,21.,-edge)));
float patch=margin+.32*warp;
float ley=smoothstep(-.8,1.4,patch);
float fray=saturate(.69*band+.56*sin(.26*x+.27*y+.8*warp)+.44*bits+grain+.48);
float3 green=lerp(float3(.032,.046,.012),float3(.114,.14,.035),saturate(.44+seed+.51*bits));
float3 thatch=lerp(grass*float3(.46,.44,.3),sod*float3(.83,.78,.58),.72);
float3 swardMass=lerp(green,thatch,fray)*(.76+.29*seed+.44*grain+.27*bits);
float swale=sin(.91*y+.13*x+.27*warp)+.48*sin(2.16*y+.35*x-.37*warp);
field=lerp(field,swardMass*(1.+.069*swale),ley*(.85-.26*wetland)*(1.-thicket));
float moss=smoothstep(.11,.91,.41+.21*warp+.83*bits+1.4*grain+.23*sin(.52*x+.24*y));
float rootEdge=saturate((1.-abs(2.*fringe-1.))*(.65+.54*grain));
field=lerp(field,lerp(litter*.78,green*.48,moss),saturate(.66*rootEdge+.48*thicket));
field*=1.-.28*brush;
float turf=smoothstep(.12,.8,.43+band+.47*bits-.3*grain);
float path=(1.-smoothstep(1.55,3.1,abs(lateral)+.23*warp));
field=lerp(field,lerp(green*.91,sod*.65,moss),(.28+.32*turf)*(1.-path)*(1.-head)*(1.-ley)*(1.-thicket)*(1.-trampled));
float washed=saturate(.47+1.37*grain+.48*bits+.47*warp);
float edgeRag=1.-smoothstep(.19,.71,traffic+.28*bits-.21*warp);
float deflect=smoothstep(2.5,9.,abs(x));
exposure=saturate(exposure*(.79+.41*washed)+.66*spat+.47*edgeRag*washed*(1.-deflect));
field=lerp(field,clay*.77,edgeRag*washed*(1.-deflect)*.56);
clay=clay*float3(.83,.74,.61)*(.8+.55*washed)*(1.-.54*Wear.g);
float fodder=saturate(.31+band+.97*grain+.7*bits);
float apron=1.-smoothstep(1.1,2.81,abs(lateral)+.43*warp);
float churned=apron*deflect*saturate(.41+.52*band+1.1*grain+.28*bits);
field=lerp(field,lerp(dirt*.38,green*.88,fodder),.67*churned);
field=lerp(field,lerp(green,dirt*.45,.69),trampled*(.33+.27*washed));
float headcut=ley*(1.-thicket)*(.41+.54*fodder);
field=lerp(field,swardMass*float3(.96,.87,.74),headcut*.58);
exposure*=1.-deflect*saturate(.21+.29*grain+.27*warp);
float laneBend=smoothstep(4.,30.,abs(x))*(3.5*sin(.073*x)+1.1*sin(.15*x+.2));
// The lane turns parallel to the bank at the ends. Recover the same
// min and max used by the strip, removing the margin's colour warp.
laneBend=min(lateral-margin+.36*warp-4.55,max(lateral-edge+6.75,laneBend));
float3 older=lerp(clay*float3(1.,.94,.78),dirt*.53,.33);
float offset=abs(abs(lateral-laneBend-.12*sin(.5*x)-.07*bits)-1.46);
float trail=1.-smoothstep(.12,.46,offset+.24*grain+.15*bits);
float wetTrail=saturate(.51+.33*band+.72*bits+.28*sin(.47*x+.38*y));
float footNoise=saturate(.56+.79*grain+.39*bits+.25*band);
float treadWear=saturate(trail*(.29+.6*wetTrail+.27*footNoise));
float behind=smoothstep(2.,6.,x)*(1.-smoothstep(10.,23.,x));
float rimMass=(1.-smoothstep(.03,.38,abs(offset-.44)+.33*grain))*footNoise;
float debris=smoothstep(.22,.52,bits+grain+.17*warp)*rimMass;
field=lerp(field,older,saturate(treadWear*.67+debris*.9));
field*=1.-(1.-thicket)*saturate(.22*rimMass+.22*trail*wetTrail);
clay*=1.-.32*wetTrail;
// Only mud that holds an edge takes a print. Wet churn fills the grooves.
float packed=trail*behind*shoes*saturate(.74+grain+.61*bits+.21*warp-.68*Wear.g);
clay*=1.+packed*(1.-2.*grip)*.40*(1.-smoothstep(.047,.106,fwidth(flow.x)));
clay*=1.-.44*debris+.14*footNoise;
exposure=saturate(exposure+treadWear*(.27+.39*behind)+.4*debris)*(.96-.18*deflect);
field=lerp(field,older,.26*trampled);
field*=1.-.23*trampled*washed;
// Splayed gravel fans out on the apron at the end of each approach.
float approach=abs(curve+.37*sin(.63*edge)+.21*warp)-1.02;
float scar=(1.-smoothstep(.12,.62,abs(approach)+.28*bits))*(1.-smoothstep(4.,12.,abs(edge)));
field=lerp(field,clay*float3(.87,.86,.79),scar*saturate(.4+.31*washed+.23*grain));
float matted=smoothstep(.16,.78,.52+.48*warp+grain+.36*bits+.43*sin(.26*x+.41*y));
float reed=ley*matted*saturate(.46+.31*sin(.62*y-.13*x)+.64*grain+.34*bits);
field=lerp(field,lerp(dry*float3(.7,.57,.28),green,.36),reed*.47);
float skidLip=smoothstep(.9,1.12,cutRim)*(1.-smoothstep(1.3,1.92,cutRim));
field=lerp(field,clay*(.63+.58*washed),saturate(Slide*(.72*contact+skidLip*.58)));
field*=1.-Slide*(.27*contact+.18*first);

float roughHay=saturate(.36+.3*sin(.45*x-.32*y)+bits+.95*grain+.28*warp);
float sweep=.5+.5*cos(.74*x+.22*y+.27*warp);
float swaleEdge=saturate(2.6*Wear.g*(1.-Wear.g));
float3 dampGrass=lerp(float3(.043,.054,.021),float3(.169,.134,.056),roughHay);
field=lerp(field,dampGrass*lerp(.54,1.21,sweep),swaleEdge*.84);
float gully=1.-smoothstep(.33,2.2,abs(edge-2.46)+.47*warp);
field=lerp(field,dampGrass*.51,gully*(.33+.46*roughHay)*(1.-trampled));
float snag=1.-smoothstep(1.62,3.36,abs(arch-1.53)+.21*warp);
float patchwork=snag*head*(1.-smoothstep(5.,15.,abs(edge)));
field=lerp(field,dirt*float3(.46,.38,.22),patchwork*(.36+.23*roughHay));


"""


# Give both track shoes a single pitch. Ease the pressure out of the
# print on dry turf. Leave the head of the lane clear ahead of the hull.
PADS = """float grouser=abs(abs(flow.y)-1.41);
float padPitch=31.42*(flow.x+.095*grouser)+.93*bits+.43*warp+1.16*step(0.,flow.y);
float grip=smoothstep(-.39,.29,cos(padPitch));
float trackPrint=0.;"""


class Edge(ardent_verge.Landing):
    @staticmethod
    def soil():
        return bough_field.Footprints.soil(ardent_verge.contact(PADS) + TURN, imprint=False)


def spaced(rows, gap):
    """Keep one centre per exclusion radius in input order."""
    from math import floor

    cells = {}
    for row in rows:
        _, x, y, _, _ = row
        i, j = floor(x / gap), floor(y / gap)
        if any(
            (a - x) ** 2 + (b - y) ** 2 < gap * gap
            for u in range(i - 1, i + 2)
            for v in range(j - 1, j + 2)
            for a, b in cells.get((u, v), ())
        ):
            continue
        cells.setdefault((i, j), []).append((x, y))
        yield row


def planting():
    woods = list(swale())
    trees = [p for p in woods if p[0].startswith("tree_")]
    # Give just the fixed fall-test oak priority in its own layer.
    trees.sort(key=lambda p: not bough_field.is_fall_oak(*p[:3]))
    brush = list(shrubs()) + [p for p in woods if p[0].startswith("shrub_")]
    return list(spaced(trees, 4.1)), list(spaced(brush, 1.15)), list(spaced(grasses(), 0.235))


def shoulder(vertices):
    """Set the uncut grass in drifts behind the wheel scars and in the ditch."""
    from brew_fittings import Metal, mul

    ground = bough_field.Surface(vertices)
    result = Metal()
    rng = Random(2741)
    r = rng.uniform
    for index in range(235):
        u = r(-26.0, 25.0)
        zone = index % 5
        if zone < 2:
            v = bank_edge(u) + r(0.21, 4.9)
        elif zone == 2:
            v = far_edge(u) + r(-2.8, 4.8)
        else:
            v = axis(u) + rng.choice((-1, 1)) * r(2.26, 4.03)
        stature = r(0.30, 0.84) if zone < 3 else r(0.16, 0.42)
        shaded = zone < 2 or (zone == 2 and ground.height(u, v) < 0.0)
        shade = (0.085, 0.124, 0.041) if shaded else (0.244, 0.212, 0.105)
        tilt = r(-0.33, 0.46)
        for _ in range(38):
            x = u + rng.triangular(-2.24, 2.24)
            y = v - 0.24 * (x - u) + rng.triangular(-0.99, 0.99) + 0.18 * sin(2.54 * x)
            if abs(y - axis(x)) < 2.03 or ((x + 9.95) / 2.46) ** 2 + ((y + 2.55) / 1.86) ** 2 < 1.32:
                continue
            if y < axis(x) and abs(gate(x, y)) < 2.44:
                continue
            gain = 0.71 + 0.19 * sin(1.9 * x + 0.93 * y) + 0.22 * cos(2.42 * y - 0.62 * x)
            height = stature * gain * r(0.74, 1.28)
            draft = 0.18 + 0.28 * sin(0.32 * x - 0.61 * y) + r(-0.62, 0.52)
            ardent_verge.tuft(
                result,
                ground,
                rng,
                x,
                y,
                height,
                max(0.09, 0.71 * height),
                tilt + draft,
                mul(shade, r(0.65, 1.44)),
            )
    return result


def damp(x, y, z):
    # Confine open mud to low spots, with a broken fringe of wet sward.
    runoff = 0.12 * sin(1.17 * y + 0.59 * x) + 0.18 * cos(0.53 * x - 0.87 * y) + 0.07 * sin(3.1 * x - 0.76 * y)
    return ramp((y - far_edge(x)) / 5.0) * ramp((-1.24 - z + runoff) / 1.83) * 0.73
