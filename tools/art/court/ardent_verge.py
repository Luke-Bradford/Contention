"""The tank's trail, including the private turret drop. Metres in the track frame."""

from math import cos, sin, tau
from random import Random

from bough_field import Footprints, Surface
from brew_fittings import Metal, mul
from brew_track import axis, bank_edge, ramp, wheel

# Use the existing two scans. The grounding lives on the surface through
# camera motion, with the fresh tread ending just ahead of the runner.
TREAD = """float grip=smoothstep(-.7,.43,cos(32.*(flow.x+.11*abs(abs(flow.y)-1.41))+.36*bits));
float fresh=smoothstep(-4.8,-2.9,flow.x)*(1.-smoothstep(5.5,10.,flow.x));
float trackPrint=fresh*shoes*(1.-smoothstep(.042,.12,fwidth(flow.x)));"""


def contact(tread, scar=None):
    return """
float2 flow=float2(.961*x-.276*y,.276*x+.961*y);
float2 furrow=float2(.81*flow.x,.96*flow.y)+float2(.17,.34);
float3 sodden=Texture2DSample(Loam,LoamSampler,furrow*.69).rgb;
float bits=clamp((sodden.r-dry.r)*2.7,-.46,.46);
float edgeMask=4.*Wear.r*(1.-Wear.r);
float mulch=smoothstep(-.2,.53,2.1*grain+bits+.35*warp);
float shoes=(1.-smoothstep(.18,.4,abs(abs(flow.y)-1.41)+.19*bits));
""" + tread + """
float crown=1.-smoothstep(0.,2.6,abs(lateral));
float shoulders=1.-smoothstep(.49,1.19,traffic-.62*bits-.35*grain);
float spill=shoulders*(1.-shoes)*(1.-smoothstep(2.2,11.,abs(x)));
float spat=spill*smoothstep(.16,.59,bits+1.66*grain+.21*warp);
float3 lighter=lerp(sod,dirt*float3(.91,.72,.51),.67);
field=lerp(field,lighter,saturate(.44*edgeMask*mulch+.26*spill+.68*spat));
exposure=saturate(exposure-.48*edgeMask*mulch+.41*spat+.16*trackPrint);
clay*=1.15+.64*bits+.205*trackPrint*(1.-2.*grip);
float awayFromTank=smoothstep(5.7,17.,abs(x));
float fades=smoothstep(-.24,.55,.36*warp+.22*bits+.7*grain+.7*band);
exposure*=1.-awayFromTank*(.19+.54*fades)*(1.-Wear.g);
field=lerp(field,lighter,awayFromTank*edgeMask*mulch*.49);
field*=1.+(.24-.11*crown)*bits;
// Dry straw left behind the header. Windrows run out as the vehicle
// turns at the headland, patches of lodged straw remain near the edge.
float windrow=abs(frac((plough+.32*warp+.11*bits)/6.5)-.5)*6.5;
float mass=smoothstep(-.37,.56,band+.14*bits+.17*sin(.52*turn));
float remnants=(1.-smoothstep(.05,.51+.22*mass+aa,windrow))*(1.-smoothstep(.17,.68,aa));
float residue=mass*(.13+.87*remnants)*head*endPass;
field=lerp(field,lerp(dry*float3(.83,.62,.37),float3(.38,.295,.148),mulch),.52*residue);
""" + (FIXED_SKID if scar is None else scar)


FIXED_SKID = """
// The first rim bite, then a short skid across grass. Same timing as throw().
float2 bite=p+float2(8.851,2.699);
float2 skid=p+float2(9.69+.43*Slide,2.53+.11*Slide);
float cutRim=length(float2(.86*skid.x,skid.y))+.36*grain+.27*bits;
float first=1.-smoothstep(.37,1.19,length(bite)+.37*grain+.21*bits);
float scour=1.-smoothstep(.91,1.76,cutRim);
float contact=smoothstep(0.,.2,Slide)*max(first,scour);
float lip=smoothstep(1.02,1.39,cutRim)*(1.-smoothstep(1.45,1.7,cutRim));
field=lerp(field,sodden*float3(.41,.265,.137)*(.81+.37*lip+bits),contact);
field*=1.-.48*contact*(1.-smoothstep(.8,1.36,cutRim));
"""


CONTACT = contact(TREAD)


class Landing(Footprints):
    @staticmethod
    def soil(contact=CONTACT):
        return Footprints.soil(contact)


def fringe():
    """Volunteer growth inside the wet headland and around old tree groups."""
    rng = Random(581)
    r = rng.uniform
    for x, setback, species, size in (
        (-73, 4.4, "birch_1", .65), (-67, 2.6, "pine_0", .78),
        (-58, 5.8, "oak_1", .67), (-28, 4.3, "oak_1", .87),
        (-20, 5.8, "alder_0", .93), (-15, 4.2, "oak_0", .59),
        (-10, 2.2, "birch_0", .53), (7, 4.6, "oak_1", .69),
        (12, 5.8, "birch_1", .89), (19, 5.5, "birch_2", .49),
        (33, 3.4, "pine_2", .67), (39, 5.3, "pine_1", 1.12),
        (50, 2.3, "oak_0", .67), (65, 2.7, "birch_0", .46),
    ):
        y = bank_edge(x) - setback
        yield "tree_" + species, x, y, size, r(-180., 180.)
        for _ in range(rng.randint(9, 23)):
            a, b = x+r(-3., 3.), y+r(-2., 4.)
            yield "shrub_" + str(rng.randrange(3)), a, b, r(.63, 1.59), r(-180., 180.)


def tuft(mesh, ground, rng, x, y, height, lean, azimuth, colour):
    """Arched blades opening from a common root, with upward-facing normals."""
    r = rng.uniform
    z = ground.height(x, y) - .018
    for _ in range(4):
        a = azimuth + r(-1.24, 1.24)
        c, s = cos(a), sin(a)
        w = r(.009, .026)
        reach, h = lean*r(.59, 1.42), height*r(.67, 1.26)
        u, v = x + reach*c, y + reach*s
        dz = max(0., ground.height(u, v) - z)
        tip = u, v, z + h + dz
        mid = x + .33*reach*c, y + .33*reach*s, z + .74*h + .47*dz
        left = mid[0] - s*w, mid[1] + c*w, mid[2]
        right = mid[0] + s*w, mid[1] - c*w, mid[2]
        tint = mul(colour, r(.69, 1.14))
        mesh.face([(x, y, z), right, left], mul(tint, .74))
        mesh.face([left, right, tip], tint)
        # Thin grass blades transmit skylight even at grazing angles.
        for i in range(-6, 0):
            mesh.normals[i] = (-.32*c, -.32*s, .9474)


def shoulder(vertices):
    ground = Surface(vertices)
    rng = Random(448)
    r = rng.uniform
    cover = Metal()
    for _ in range(1280):
        x = r(-22., 21.)
        side = rng.choice((-1, 1))
        strip = rng.random()
        if strip < .46:
            y = wheel(x, side) + side*r(.38, 1.9)
        elif strip < .91:
            y = axis(x) + side*r(2.46, 8.)
        else:
            if abs(x) < 4.4:
                continue
            y = axis(x) + r(-.74, .74)
        patch = .51+.31*sin(.71*x+.56*y)+.27*cos(1.8*y-.31*x)
        colour = mul((.196, .209, .119), r(.71, 1.35))
        for _ in range(2+int(7*patch)):
            a, b = x+r(-.61, .61), y+r(-.49, .49)
            if ((a+9.95)/2.46)**2 + ((b+2.55)/1.86)**2 < 1. or (abs(a+2.) < 3.7 and b < -5.3):
                continue
            d = min(abs(b-wheel(a, s)) for s in (-1., 1.))
            if d < .36:
                continue
            up = ramp((d-.36)/1.16)
            lean = .11+.21*(1.-up)
            tuft(cover, ground, rng, a, b, .031 + up*(.078+.24*patch), lean,
                 r(-.8, .58) + up*r(-1., 1.), colour)
    return cover


def contact_grass(vertices):
    ground = Surface(vertices)
    standing, down = Metal(), Metal()
    rng = Random(1441)
    r = rng.uniform
    for _ in range(328):
        angle, radius = r(0., tau), rng.random()**.5
        x, y = -9.95+2.46*radius*cos(angle), -2.55+1.86*radius*sin(angle)
        tint = mul((.237, .236, .136), r(.53, 1.29))
        tuft(standing, ground, rng, x, y, r(.17, .43), .17, .43, tint)
        tuft(down, ground, rng, x, y, .025+.16*ramp((radius-.73)/.31), .29, angle,
             mul(tint, .46+.42*radius))
    return standing, down
