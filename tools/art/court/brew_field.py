"""Land use for the private camera study. Inputs are Vale textures and local metres."""

from math import sin
from random import Random

from brew_track import axis, bank_edge as bank, far_edge as margin, ramp


def woody():
    for row in thickets():
        if abs(row[2] - axis(row[1])) > 3.2:
            yield row


def thickets():
    """Grow out of the bank and field corners. Avoid a second row on the opposite verge."""
    rng = Random(1719)
    rand, pick = rng.uniform, rng.choice
    # Tall trees leave long breaks and understorey at the edge of a crown.
    for cx, depth, amount, kind in (
        (-82, -1, 9, "alder"),
        (-49, -3.5, 6, "birch"),
        (-28, -3, 5, "birch"),
        (-16, -1, 1, "alder"),
        (8, -2, 3, "birch"),
        (17, -4, 5, "alder"),
        (45, -2, 8, "alder"),
        (71, -3, 4, "birch"),
    ):
        for j in range(amount):
            x = cx + (rand(-7.0, 7.0) if j else 0)
            y = bank(x) + depth + rand(-1.1, 1.2)
            key = "tree_" + kind + "_" + str(rng.randrange(2) if kind == "birch" else 0)
            yield key, x, y, rand(0.51, 0.96) if j else rand(0.87, 1.24), rand(-180, 180)
    # The lane has an opening opposite the headland.
    for origin, stop in ((-104, -65), (-61, -47), (-44, -14), (-8.3, -2.1), (3.3, 21), (29, 54), (56, 98)):
        x = origin
        while x < stop:
            spread = rand(0.65, 2.55)
            density = rand(0.6, 1.53)
            for j in range(rng.randint(4, 11)):
                d = rand(-spread, spread)
                u = x + rand(-1.1, 1.1)
                if abs(d) < 1.0 and j % 2:
                    key = pick(["shrub_0", "shrub_1", "shrub_2"])
                else:
                    key = pick(["shrub_0", "shrub_1", "shrub_2", "grass_2"])
                yield key, u, bank(u) + 0.62 * d, rand(0.68, 1.31) * density, rand(-164, 179)
            x += rand(1.12, 2.46)
    for _ in range(89):
        x = rand(-88.0, 88.0)
        y = margin(x) + rand(0.0, 2.4)
        if not (x < -24 or x > 18) or sin(0.36 * x) > 0.37:
            continue
        for _ in range(rng.randint(1, 5)):
            yield (
                pick(["shrub_1", "shrub_2", "grass_2"]),
                x + rand(-1.5, 1.5),
                y + rand(-1.0, 1.0),
                rand(0.36, 0.95),
                rand(-180.0, 180.0),
            )
    for cx, cy in ((-62, 34), (46, 26), (74, -54), (-72, -62), (71, 57), (-37, 54)):
        for i in range(27):
            yield (
                pick(["tree_birch_0", "tree_birch_1", "tree_alder_0", "tree_alder_0"]),
                cx + rand(-14.0, 14.0),
                cy + rand(-6.0, 6.0),
                rand(0.68, 1.33),
                rand(-180.0, 180.0),
            )


def grass():
    rng = Random(864)
    rand, pick = rng.uniform, rng.choice
    for _ in range(2680):
        x = rand(-46.0, 46.0)
        # Tall weeds and straw collect on the ditch slopes. A narrow broken
        # strip of cut grass crosses the centre of the track.
        u = rng.random()
        if u < 0.52:
            y = bank(x) + rand(-1.5, 3.2)
        elif u < 0.76:
            y = axis(x) + rng.choice([-1, 1]) * rand(1.94, 4.4)
        elif u < 0.93:
            y = margin(x) + rand(-1.38, 1.87)
        else:
            y = axis(x) + rand(-0.45, 0.45)
        n = 0.5 * sin(0.47 * x - y * 0.73) + 0.35 * sin(y * 0.24 + x * 0.93) + 0.24 * sin(x * 1.8 + y)
        if n < -0.53:
            continue
        for _ in range(rng.randint(3, 11)):
            a, b = x + rand(-1.16, 1.16), y + rand(-0.48, 0.48)
            lane = abs(b - axis(a))
            if (0.67 < lane < 1.98) or (lane < 0.67 and abs(a) < 4.1):
                continue
            big = lane > 2.45 and n > 0
            h = (
                (0.45 + 0.29 * n + rand(-0.06, 0.19)) * ramp((lane - 1.5) / 1.25)
                if lane > 0.67
                else rand(0.14, 0.28)
            )
            if h < 0.13:
                continue
            kind = (
                pick(["weeds_0", "weeds_1", "weeds_0"])
                if big and rng.random() < 0.27
                else pick(["grass_0", "grass_2", "grass_1"])
            )
            yield kind, a, b, h, rand(-180, 180)


# The cultivated side has long passes, a turning strip, wheel pairs and
# interrupted drill rows. The opposite meadow has broad arcs from mowing.
def soil(*, shade="", passes="", mulch="", tracking="", imprint=True):
    step = "cos(40.*(x-.26*y+.18*abs(abs(lateral)-1.46))) * (1.-smoothstep(.046,.135,fwidth(x)))" if imprint else "0."
    return f"""
float2 p=Tex/.26;
float x=p.x, y=p.y;
float2 uv=float2(.83*x+.56*y, .83*y-.56*x);
float3 grass=Texture2DSample(Turf,TurfSampler,uv*.234).rgb;
float3 stalk=Texture2DSample(Turf,TurfSampler,p*.111+float2(.83,.21)).rgb;
float3 dry=Texture2DSample(Loam,LoamSampler,uv.yx*.327).rgb;
float3 dirt=Texture2DSample(Loam,LoamSampler,p*.134).rgb;
float coarse=Texture2DSample(Loam,LoamSampler,p*.019+float2(.21,.69)).r;
float seed=saturate(dot(grass,float3(1.,1.7,.43)));
float grain=(dry.r-dirt.r)*1.43+.11*(seed-.5);
float wash=Texture2DSample(Loam,LoamSampler,uv*.043).r;
float warp=.36*sin(.38*x-.136*y+2.3*coarse)+.32*sin(.77*y+.52*x)+.21*sin(1.33*x+2.63*y)+grain+2.6*(wash-.20);
float band = .48*warp + .43*sin(.17*x+.43*y) + 1.44*(coarse-.21);
float edge = y+10.5-.98*sin(.2*x)+.22*x;
float bank = 1.-smoothstep(.4,4.,abs(edge-.65)+band);
float ditch = 1.-smoothstep(.31,1.28,abs(edge-2.8)+grain);
float3 sod = lerp(float3(.064,.072,.033),float3(.198,.166,.086),saturate(.49+band*.37+.19*seed));
float3 field = sod*(.65+1.14*grass.g+.81*stalk.r+grain*.69);
field=lerp(field,Base,.23);
field=lerp(field,field*float3(.69,.62,.48),bank);
field*=1.-.37*ditch;
float away = -edge-4.75+warp*.27;
float head = smoothstep(-.82,1.2,away);
float shelter=1.-smoothstep(0.,8.,min(length((p-float2(74.,-54.))*float2(.52,1.)),
                     length((p-float2(-72.,-62.))*float2(.51,.92)))-6.+warp);
head*=1.-shelter;
{shade}float turn = away + .34*sin(x*.21);
float plough = .949*x-.316*y+.026*warp+1.44*sin(.052*y+.044*x);
float run = lerp(turn,plough,smoothstep(3.35,3.58,away));
float swatch = cos(1.72*run);
float pair = abs(abs(frac((run+2.15)/13.)-.5)*13.-.86);
float aa = max(.015,fwidth(run));
float tram = (1.-smoothstep(.09,.22+aa,pair))*(1.-smoothstep(.25,.92,aa));
float rows = cos(26.*run+.52*warp)*(1.-smoothstep(.045,.22,aa));
float endPass=smoothstep(3.79,6.9,away+.54*warp);
{passes}float stripe = 1.+.045*swatch+.091*rows-tram*endPass*(.17+.067*warp)+.047*sin(.24*run)+.066*band;
float3 harvest=lerp(float3(.147,.098,.058),float3(.32,.236,.12),saturate(.24+.89*seed+.17*warp));
harvest*=stripe*(.58+dry.r*.56+dirt.r*.46+grain*.65)*float3(.87,.84,.79);
field=lerp(field,harvest,head);
float margin=y-7.1+.176*x-1.53*sin(.1*x+.23)+.36*warp;
float meadow=smoothstep(-.7,1.1,margin);
float swath = sin(2.06*(y+.16*x+.0023*x*x)+.21*warp);
float3 hay=lerp(float3(.114,.113,.051),float3(.18,.183,.079),saturate(.52+.19*band+.12*swath+.2*seed));
field=lerp(field,hay*(.71+stalk.g+grass.r+grain*.73+.08*warp),meadow);
{mulch}float exposure=saturate(Wear.r+(grain+.258*warp)*4.*Wear.r*(1.-Wear.r));
float3 clay = (dry*.68+dirt*.32)*float3(.54,.452,.369)*(1.-.34*Wear.g);
float lateral=y+.286745*x;
float stepMark={step};
clay*=1.+.23*stepMark*exp(-.024*x*x)+.14*band;
{tracking}return max(.003,lerp(field,clay,exposure));
"""


SOIL = soil()


def straw(*, gateway=False):
    """Seed heads, bent away from the bank in ragged patches. Metres."""
    from math import cos
    from brew_track import bed
    from brew_fittings import Metal, mul

    rng = Random(81)
    rand = rng.uniform
    m = Metal()
    for patch in range(148):
        u = rand(-27.0, 24.0)
        if patch % 4 == 0:
            v = axis(u) + rng.choice((-1, 1)) * rand(2.58, 3.32)
        elif patch % 4 == 1:
            v = margin(u) + rand(-0.94, 1.28)
        else:
            v = bank(u) + rand(0.85, 3.84)
        if -13 < u < -8.12 and v < axis(u):
            continue
        tall = rand(0.23, 0.71)
        fall = rand(0.08, 0.59)
        dry = rand(0.55, 1.18)
        for j in range(rng.randint(24, 75)):
            x = u + rng.triangular(-1.6, 1.6)
            y = v - 0.17 * (x - u) + rng.triangular(-0.67, 0.67)
            if abs(y - axis(x)) < 2.09:
                continue
            z = bed(x, y) - 0.026
            h = rand(0.62, 1.35) * tall
            a = rand(-0.86, 0.67)
            lean = h * (fall + rand(-0.28, 0.42))

            def point(t, s):
                return (x + lean * t * t + s * sin(a), y + 0.11 * lean * t + s * cos(a), z + t * h)

            shade = mul((0.36, 0.31, 0.174), dry * rand(0.61, 1.11))
            if gateway and abs(x + 2) < 4 and abs(y - bank(x)) < 4.1:
                continue
            for bottom, top, span, light in (
                (0.0, 0.54, 0.018, 0.45),
                (0.54, 0.91, 0.012, 1.0),
                (0.91, 1.0, 0.021, 1.48),
            ):
                pts = [
                    point(bottom, -span),
                    point(bottom, span),
                    point(top, span * 0.57),
                    point(top, -span * 0.57),
                ]
                m.face(pts, mul(shade, light))
                m.face(pts[::-1], mul(shade, light * 0.91))
    return m
