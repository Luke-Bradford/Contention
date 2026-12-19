"""Field margins for the private tank study. No gameplay scattering or state choices."""

from bisect import bisect_right
from math import cos, floor, sin
from random import Random

from brew_track import axis, bank_edge as bank, bed, far_edge as margin, ramp


FALL_OAK = (-19, 0.7, "oak_0", 0.82)


def is_fall_oak(name, x, y):
    u, depth, species, _ = FALL_OAK
    return name == "tree_" + species and x == u and y == bank(u) + depth


def margin_trees():
    """Small trees on a ditch, older oak and evergreen cover on drier shoulders."""
    rng = Random(725)
    r, pick = rng.uniform, rng.choice
    # A break opposite the gate, then a wet stretch on the inside of the bend.
    for x, depth, name, scale in [
        (-97, 0.6, "oak_1", 1.09),
        (-89, -1.9, "pine_0", 0.83),
        (-83, 0.8, "pine_1", 0.91),
        (-78, -1.4, "birch_0", 0.72),
        (-71, 0.9, "pine_2", 0.79),
        (-58, -0.9, "alder_0", 0.73),
        (-54, 1.1, "alder_0", 0.94),
        (-48, -1.0, "birch_2", 0.73),
        (-31, 0.1, "birch_1", 0.86),
        (-25, -0.9, "birch_0", 0.78),
        FALL_OAK,
        (-13, -0.7, "birch_1", 0.64),
        (8, 0.4, "alder_0", 0.91),
        (13, -1.2, "alder_0", 0.67),
        (17, 0.6, "birch_0", 1.12),
        (27, -0.9, "oak_1", 0.92),
        (36, -1.4, "pine_1", 0.94),
        (40, 1.3, "pine_0", 0.77),
        (46, -0.1, "pine_2", 1.0),
        (49, 1.1, "birch_0", 0.93),
        (62, 0.1, "oak_0", 1.08),
        (81, 0.6, "birch_2", 0.85),
    ]:
        yield "tree_" + name, x, bank(x) + depth, scale, r(-180, 180)

    # A few young trees reach out of the bank at the headlands.
    for x, depth, species, size in [
        (-62, -3.6, "birch_2", 0.45), (-51, -4.5, "birch_0", 0.49),
        (-34, -3.4, "oak_1", 0.42), (-22, -3.5, "oak_0", 0.46),
        (15, -4.1, "birch_2", 0.38), (42, -4.4, "pine_1", 0.51),
        (46, -5.4, "pine_0", 0.34), (51, -5.6, "birch_1", 0.42),
    ]:
        yield "tree_" + species, x, bank(x) + depth, size, r(-180, 180)

    # The ends run out of shot. Tight pine stands open into a lower fringe
    # of volunteer birches on the meadow side of each wood.
    for x, y, tangent, count in [
        (-112, 41, 0.03, 35), (38, 30, -0.01, 38),
        (29, -69, 0.29, 51), (-134, -39, -0.36, 46),
    ]:
        taken = []
        for j in range(count):
            belt = 4.8 + 5.4 * (0.5 + 0.5 * cos(0.49 * j))
            u, v = j * 1.79 + r(-1.8, 1.8), r(-belt, belt)
            a, b = x + u, y + u * tangent + v
            if abs(b - axis(a)) < 7 or any((a - px)**2 + (b - py)**2 < 14 for px, py in taken):
                continue
            taken.append((a, b))
            edge = abs(v) / belt
            key = pick(["birch_0", "birch_1", "birch_2", "oak_0"]) if edge > 0.68 else pick(
                ["pine_0", "pine_1", "pine_2", "pine_1", "oak_1"])
            yield "tree_" + key, a, b, r(0.84, 1.23) * (1.0 - 0.27 * edge), r(-180, 180)
            if edge > 0.73 and j % 2:
                # Younger trees face the open ground. Keep roots off the lane.
                near = b - 3.3 if y > 0 else b + 3.3
                if abs(near - axis(a + 1.5)) > 6:
                    yield "tree_" + ("birch_1" if j % 3 else "pine_1"), a + 1.5, near, 0.36 + 0.15 * edge, 79 * j % 360


def scrub():
    rng = Random(1249)
    r = rng.uniform
    for first, end in [(-105, -69), (-60, -38), (-31, -8), (4, 22), (26, 57), (61, 105)]:
        x = first
        while x < end:
            strength = r(0.54, 1.24)
            width = r(0.48, 1.77)
            for _ in range(rng.randint(3, 8)):
                u, v = x + r(-0.93, 0.98), r(-width, width)
                yield f"shrub_{rng.randrange(3)}", u, bank(u) + v, strength * r(0.57, 1.21), r(-180, 180)
            x += r(1.17, 2.3)
    # Projections at an old gate, wet corners and the woodland skirt.
    for cx, width, reach in [(-55, 7, 5), (-22, 5, 4), (-12, 2, 2), (12, 7, 5), (47, 10, 7), (77, 4, 3)]:
        for _ in range(7 * width):
            x = cx + r(-width, width)
            y = bank(x) - r(-0.75, reach) * (1 - 0.6 * abs(x - cx) / width)
            yield f"shrub_{rng.randrange(3)}", x, y, r(0.57, 1.52), r(-180, 180)
    for _, x, y, scale, _ in margin_trees():
        if abs(y - bank(x)) < 2 or rng.random() < 0.17:
            continue
        for _ in range(rng.randint(3, 9)):
            a, b = x + r(-5, 5), y + r(-5, 5)
            if abs(b - axis(a)) > 5:
                yield f"shrub_{rng.randrange(3)}", a, b, scale * r(0.53, 1.16), r(-180, 180)


def _verge():
    # Knee-high clumps fade into the shorter cut. Leave the wheel paths
    # and the turret landing clear. The median grows outside the impact.
    rng = Random(4325)
    r = rng.uniform
    for _ in range(2790):
        x = r(-69, 69)
        zone = rng.random()
        if zone < 0.46:
            y = bank(x) + r(-1.67, 3.61)
        elif zone < 0.78:
            y = axis(x) + rng.choice([-1, 1]) * r(1.87, 5.16)
        elif zone < 0.92:
            y = margin(x) + r(-1.91, 2.53)
        else:
            y = axis(x)
        habitat = 0.55 * sin(0.62 * x + 0.79 * y) + 0.29 * sin(0.83 * y - 0.28 * x)
        gateway = abs(x + 2) < 4 and abs(y - bank(x)) < 4
        if habitat < -0.46 or gateway:
            continue
        for _ in range(rng.randint(3, 10)):
            a, b = x + r(-1.07, 1.05), y + r(-0.73, 0.79)
            lane = abs(b - axis(a))
            if lane < 2.03 and (lane > 0.67 or abs(a) < 5.5):
                continue
            spread = 0.63 + 0.37 * cos(0.42 * a - 0.57 * b + sin(0.81 * a))
            s = r(0.36, 1.26) * (0.58 + 0.42 * habitat + 0.57 * spread) if lane >= 2.03 else r(0.16, 0.58)
            s *= min(1.0, 0.36 + abs(lane - 1.94))
            if lane > 2.58 and rng.random() < 0.07:
                yield f"weeds_{rng.randrange(2)}", a, b, s * 0.73, r(-180, 180)
            else:
                yield f"grass_{rng.randrange(3)}", a, b, s, r(-180, 180)
    for _, x, y, _, _ in scrub():
        if abs(y - bank(x)) > 8:
            continue
        for _ in range(3):
            a, b = x + r(-1.58, 1.58), y + r(-1.58, 1.58)
            if abs(b - axis(a)) > 2.35:
                yield f"grass_{rng.randrange(3)}", a, b, r(0.46, 1.14), r(-180, 180)


def damp(x, y, z):
    """Seasonal wet ground stays in the low parts beyond the cut verge."""
    return ramp((y - margin(x)) / 5.) * ramp((.22 - z) / 1.18)


def verge():
    """Move some verge grass into the hollows without increasing its budget."""
    rng = Random(7542)
    for name, x, y, scale, angle in _verge():
        if name.startswith("grass") and abs(y - axis(x)) > 2.6 and rng.random() < 0.23:
            # The cut misses the bottoms of the wet hollows. Use the
            # elevation of this field to favour their uneven margins.
            for _ in range(10):
                a = rng.uniform(-67., 65.)
                b = margin(a) + rng.triangular(1.2, 43., 5.)
                if b <= axis(a) + 6:
                    continue
                wet = damp(a, b, bed(a, b))
                tuft = .44 * sin(.63 * a - .44 * b) + .24 * cos(1.2 * a + .72 * b)
                if wet + tuft > rng.uniform(.24, .87):
                    x, y = a, b
                    scale = (.42 + wet * .57 + tuft * .6) * rng.uniform(.6, 1.48)
                    break
        yield name, x, y, scale, angle


class Surface:
    """Height on the two triangles of a Brew strip quad, in metres."""

    def __init__(self, vertices):
        self.points = vertices
        self.width = next(i for i, p in enumerate(vertices) if i and p[0] == vertices[0][0])
        self.xs = [x * .01 for x, _, _ in vertices[:self.width]]
        self.ys = [y * .01 for _, y, _ in vertices[::self.width]]
        self.edge = [y * .01 - self.ys[0] for _, y, _ in vertices[:self.width]]

    def height(self, x, y):
        i = bisect_right(self.xs, x) - 1
        if not 0 <= i < self.width - 1:
            raise ValueError("Outside strip length")
        u = (x - self.xs[i]) / (self.xs[i + 1] - self.xs[i])
        cross = y - ((1 - u) * self.edge[i] + u * self.edge[i + 1])
        j = bisect_right(self.ys, cross) - 1
        if not 0 <= j < len(self.ys) - 1:
            raise ValueError("Outside strip width")
        v = (cross - self.ys[j]) / (self.ys[j + 1] - self.ys[j])
        k = j * self.width + i
        a, b = self.points[k][2], self.points[k + 1][2]
        c, d = self.points[k + self.width][2], self.points[k + self.width + 1][2]
        if u + v <= 1:
            return .01 * (a + u * (b - a) + v * (c - a))
        return .01 * (d + (1 - u) * (c - d) + (1 - v) * (b - d))


class Footprints:
    """Local blue and alpha vertex channels for the bank and fallen leaf cover."""

    def __init__(self, *, fringe=(), woody=None):
        self.cells = {}
        for plants in ((margin_trees(), scrub(), fringe) if woody is None else woody):
            for name, x, y, scale, _ in plants:
                shrub = name.startswith("shrub")
                radius = scale * (1.58 if shrub else 6.5 if "oak" in name else 4.65)
                for u in range(floor((x - radius) / 4), floor((x + radius) / 4) + 1):
                    for v in range(floor((y - radius) / 4), floor((y + radius) / 4) + 1):
                        self.cells.setdefault((u, v), []).append((x, y, 1 / (radius * radius), shrub))

    def cover(self, x, y):
        brush = litter = 0.0
        for a, b, inv, shrub in self.cells.get((floor(x / 4), floor(y / 4)), ()):
            near = 1 - ((x - a) ** 2 + (y - b) ** 2) * inv
            if shrub:
                brush = max(brush, near)
            else:
                litter = max(litter, near)
        return brush, litter

    @staticmethod
    def soil(contact="", *, imprint=True):
        import brew_field

        # Keep the original track and drainage, changing only the crop,
        # vegetation contact and the disturbed lips of the two tank ruts.
        return brew_field.soil(
            imprint=imprint,
            shade="""
float leaves=smoothstep(.045,.95,Wear.a+grain*.26);
float brush=smoothstep(.04,.9,Wear.b+grain*.4);
float thicket=max(saturate(.8*brush+.39*leaves),leaves);
float3 litter=lerp(float3(.082,.065,.041),float3(.207,.134,.073),
                   saturate(1.8*grain+.27*band+.44*seed+.19));
head*=1.-smoothstep(.04,.57,thicket);
""",
            passes="""
// Traffic turns across the stubble at the ends. Rows break up at damp
// crossings and wear away in the shade at the wood boundary.
float tramBreak=smoothstep(-.63,.55,.3+band+.7*sin(.081*x+.22*y));
tram*=.19+.81*tramBreak;
rows*=.36*smoothstep(.1,.64,.4+.3*band+2.*grain);
""",
            mulch="""
float cutBand=.5+.5*sin(1.62*turn+warp*.26);
float compact=head*(1.-smoothstep(1.6,7.4,away+.49*warp));
field=lerp(field,lerp(sod,dirt*.68,.6),compact*(.31+.25*cutBand));
field=lerp(field,lerp(dry*.59,litter,.67),thicket*.86);
// Use the same terrain moisture as the grass, including roughness.
float hollow=saturate(Wear.g+.24*band+.81*grain);
float rushes=smoothstep(.11,.55,hollow)*(1.-smoothstep(.63,.97,hollow));
float wetland=smoothstep(.52,.98,hollow)*saturate(.59+.48*band+grain);
float tussock=saturate(.42+1.42*grain+.24*warp+.41*sin(.63*x-.44*y)+.23*cos(1.2*x+.72*y));
float3 straw=lerp(float3(.075,.066,.034),float3(.278,.217,.112),tussock);
float3 marsh=lerp(straw,dirt*float3(.43,.46,.27),wetland);
float pasture=smoothstep(0.,6.,margin);
float cut=.5+.5*cos(.3*x-.23*y+.004*y*y+band);
float growth=smoothstep(-.39,.56,band+.41*sin(.061*x+.33*y)+grain);
field=lerp(field,lerp(dirt*.46,sod,.69),pasture*saturate(.05+.19*cut+.32*growth));
field=lerp(field,marsh,pasture*saturate(wetland+rushes*(.46+.38*tussock)));
field*=1.+pasture*(.12*warp+.51*grain-.12*growth);
float mouth=smoothstep(1.1,4.25,abs(x+2.+edge*.36)+band);
float entrance=(1.-mouth)*(1.-smoothstep(0.,10.,abs(edge-1.)));
field=lerp(field,lerp(sod,dirt*.55,.63),entrance*.8);
// Shallow tractor arcs turn off the muddy approach through the gap.
float gateRun=x+2.+.11*edge-.041*edge*edge+.15*warp;
float sidePath=abs(abs(gateRun)-.98)+.21*grain;
float turnoff=(1.-smoothstep(.13,.43,sidePath))*(1.-smoothstep(5.,12.,abs(edge)));
field=lerp(field,dirt*float3(.51,.442,.354),turnoff*saturate(.31+.55*band+.21*grain));
float fringe=saturate((.8*brush+.71*leaves)*(1.-.85*Wear.r));
field*=1.-.27*fringe;
""",
            tracking="""
// Worn-in muddy sections alternate with flattened dry turf. Protect
// standing water and the full contact patch directly under the hull.
float dryLip=smoothstep(3.5,10.,abs(x))*(1.-Wear.g);
float sward=smoothstep(-.17,.65,band+grain+.47*sin(.155*x+.41*y));
float torn=smoothstep(.04,.64,.28+1.73*grain+.32*warp);
clay=lerp(clay,sod*(.76+.52*grass.g),dryLip*sward*(.34+.57*torn));
exposure*=1.-.35*dryLip*sward*torn;
float traffic=abs(abs(lateral)-1.46);
float crush=(1.-smoothstep(.26,.78,traffic+.34*grain))*(1.-smoothstep(2.7,10.8,abs(x)));
float tread=.5+.5*stepMark;
field=lerp(field,clay*(.73+.48*seed),crush*saturate(.31+grain*1.31+.24*tread));
""" + contact,
        )
