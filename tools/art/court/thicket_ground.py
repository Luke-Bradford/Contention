"""West lane study. Give the roots a shared understory and an unploughed margin."""

from math import cos, pi, sin
from random import Random

import sod_ground


# The tillage survey already carries the spread of roots around growing
# stems, separate from wetness, wheel pressure and height. Use it before
# WHEELS and CONTACT to leave both vehicle responses in charge.
PASTURE = sod_ground.PASTURE + """
float rim = saturate(Verge.x);
float under = smoothstep(.14,.62,max(roots,rim)+.81*rim*(Grass.g-.15)+.23*rim*bank);
float mulch = smoothstep(.46,.94,roots+.37*(Clay.r-.14));
float3 leafBed = lerp(loam,dead,.55)*float3(.63,.53,.37);
float3 edgeGrass = lerp(green*float3(.81,.94,.57),dead*.84,saturate(.81*Verge.y+.53*bank-.67*wet));
float3 border = lerp(edgeGrass,leafBed,mulch)*(1.-.38*wet)*(1.-.45*roots);
field = lerp(field,border,under*(1.-smoothstep(.32,.83,bare)));
"""


# On a bank, one shoe can span a hollow while the opposite shoe
# carries the weight. Press covers leaning stems where no soil was torn.
LAID = sod_ground.LAID + """
float stalks = Press*(1.-lane)*(1.-smoothstep(.34,.74,bare));
float mats = saturate(.61+.48*tuft-.83*wet+.38*bank);
float3 laidStems = lerp(dead,green,.47)*float3(.53,.44,.34);
cover = lerp(cover,laidStems*(1.-.42*wet),stalks*mats);
rough = lerp(rough,.72-.21*wet,stalks);
"""


class Headland:
    """A wider untilled strip on the flanks of each hedge, short at each end."""

    def __init__(self, parts, shrubs, canopies):
        self.stools = {}

        def root(x, y, yaw, length, breadth, strength):
            # Index only bins the ellipse can actually reach.
            r = max(length, breadth)
            for i in range(int((x-r)//8), int((x+r)//8)+1):
                for j in range(int((y-r)//8), int((y+r)//8)+1):
                    self.stools.setdefault((i, j), []).append(
                        (x, y, cos(yaw), sin(yaw), length, breadth, strength))

        for part in parts:
            x, y = part["xy"]
            if 254 < x < 480 and 710 < y < 866:
                root(x, y, part["yaw"], 2.03, 3.55+part["radius"]+.51*sin(.47*x-.23*y), 1.22)
        for x, y, radius, _ in shrubs:
            root(x, y, .28, 2.56+radius, 1.54+radius, .83)
        for x, y, height in canopies:
            root(x, y, .24, .52*height, .31*height, 1.1)

    def __call__(self, u, v):
        meadow = 0.
        for x, y, c, s, length, breadth, strength in self.stools.get((u//8, v//8), ()):
            dx, dy = u-x, v-y
            d = ((dx*c + dy*s)/length)**2 + ((dy*c - dx*s)/breadth)**2
            meadow = max(meadow, min(1., strength*(1.-d)))
        # Vary the standing hay and the damp green floor over several metres.
        old = .49 + .28*sin(.51*u-.83*v) + .21*cos(.38*u+.24*v)
        return meadow, old


def margin(parts, shrubs, canopies, grade):
    """Rooted sweeps, each with its own seed. No bridging missing hedge sections."""
    def cluster(kind, x, y, yaw, radius, height):
        rng = Random(f"thicket916/{kind}/{x}/{y}")
        tree = kind == "oak"
        hedge = kind == "hedge"
        density = .5 + .31*sin(.64*x + .35*y) + .19*sin(.61*y - .24*x)
        turns = 11 if tree else 2 if hedge else 1 + int(density > .55)
        for i in range(turns):
            if hedge:
                a = yaw + (1 if i else -1) * pi*.5 + rng.uniform(-.24, .24)
            else:
                a = yaw + i * 2.4 + rng.uniform(-.43, .43)
            dx, dy = cos(a), sin(a)
            sweep = radius*rng.uniform(.65, 1.15)
            count = 5 if tree else 2 if hedge else 1
            for j in range(count):
                t = (j + rng.uniform(.16, .86))/count
                out = sweep * (.17 + .83*t)
                across = rng.uniform(-.38, .38)
                u, v = x + dx*out - dy*across, y + dy*out + dx*across
                if grade.node(round(8*u), round(8*v))[1]:
                    continue
                # Woody mass tapers out from the stool. Limit the width
                # along a hedge so even a short break stays open.
                if density > .15 or (tree and t < .54):
                    key = rng.choice(("Thorn", "Briar"))
                    w = min(1.46 if tree else .86, (.48+.65*density)*radius)
                    h = height*(1.-.66*t)*(.46+.29*density)
                    yield key, rng.randrange(2), u, v, a, w, min(h, 1.31 if tree else 1.06)
            for j in range(11 if tree else 7 if hedge else 5):
                out = sweep * rng.uniform(.89, 2.31 if hedge else 1.46 if tree else 2.04)
                across = rng.uniform(-.94, .94)
                u, v = x + dx*out - dy*across, y + dy*out + dx*across
                if grade.node(round(8*u), round(8*v))[1]:
                    continue
                key = "Bent" if density > .47 or rng.random() < .36 else "Straw"
                yield key, rng.randrange(2), u, v, yaw+rng.uniform(-.6, .6), rng.uniform(.53, 1.23), .51+.67*density

    for part in parts:
        x, y = part["xy"]
        if 254 < x < 480 and 710 < y < 866:
            yield from cluster("hedge", x, y, part["yaw"], part["radius"], min(2.4, part["height"]))
    for x, y, radius, height in shrubs:
        yield from cluster("scrub", x, y, .74*x + .11*y, radius, height)
    for x, y, height in canopies:
        yield from cluster("oak", x, y, .73*y, .32*height, .23*height)


def drift(x, y):
    """Nearby plants share sheltered growth and dry gaps on the bank."""
    cover = .49 + .27*sin(.59*x-.78*y) + .22*cos(.42*x+.39*y) + .14*sin(1.2*x+1.58*y)
    return max(0., min(1., (cover-.26)*1.87))


def grass(rows):
    for kind, x, y, yaw, width, height in rows:
        if kind >= 4:
            yield kind, x, y, yaw, width, height
            continue
        growth = drift(x, y)
        # Old pale heads survive here in patches among shorter green tillers.
        if growth < .46:
            kind %= 2
        yield kind, x, y, yaw, width*(.52+.47*growth), height*(.36+.76*growth)
