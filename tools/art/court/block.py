"""Court 12, an original four-storey apartment for the #757 look test.

Metres, origin at the centre of the footprint, street to the south. Each
elevation uses its own (along, inward, up) frame. Keep the openings, the
window treatment and the projections attached to the same bay.
"""
import math
import random

WIDTH, DEPTH, STOREY, GROUND = 21, 12, 3.0, .72
EAVES = GROUND + 4 * STOREY + .22
OVERHANG, SLOPE = .38, .44

# ambientCG set, repeat width in metres, linear pigment, roughness scale, metal
# The zinc uses the pitting of cast concrete for its weathered oxide layer.
SURFACES = {
    "Brick": ("Bricks105", 2.04, (.37, .27, .38), .99, 0),
    "Stone": ("Concrete042A", 2.4, (.88, .87, .82), 1, 0),
    "Base": ("Concrete042A", 2.4, (.50, .53, .55), 1, 0),
    "Lime": ("Concrete048", 1.8, (.92, .98, 1.06), .81, 0),
    "Zinc": ("Concrete042A", 3.1, (1.1, 1.22, 1.3), .68, .23),
    "Tin": ("Concrete042A", 2.3, (1.35, 1.46, 1.52), .64, .25),
    "Iron": ("Concrete042A", 1.3, (.105, .12, .133), .72, .38),
    "Oxide": ("Metal064", 1.55, (.57, .48, .43), .94, .23),
    "Petrol": ("Concrete042A", 1.8, (.18, .43, .45), .72, .14),
    "Ochre": ("Concrete042A", 1.8, (.52, .22, .12), .8, .1),
    "Pane": (None, 1, (.019, .032, .043), .17, .19),
    "Smoke": (None, 1, (.042, .052, .054), .24, .08),
    "Linen": ("Concrete048", 1.5, (.37, .395, .39), .38, 0),
    "Road": ("Asphalt031", 4, (.55, .535, .52), .91, 0),
    "Paving": ("PavingStones151", 2.7, (1, .985, .96), .99, 0),
    "Earth": ("Ground108", 3.4, (.8, .83, .76), 1, 0),
    "Grass": ("Grass004", 3, (.47, .39, .454), 1, 0),
}


def roof_z(x, y):
    return EAVES + SLOPE * min(WIDTH/2 + OVERHANG - abs(x), DEPTH/2 + OVERHANG - abs(y))


def window(m, rng, x, bottom, top, width, door=False, inset=.155):
    """Sashes, transom and sill. Choose blinds per opening in local space."""
    a, b = x - width/2, x + width/2
    box = m.box
    paint = rng.choice(["Lime"]*6 + ["Stone", "Base", "Iron"])
    pane = rng.choice(["Pane", "Pane", "Smoke"])
    box(pane, a, inset+.055, bottom, b, inset+.095, top)
    # Recessed fabrics, with a depth break at the sash. No world-grid seams.
    shade = rng.random()
    if shade < .42:
        span = width * rng.uniform(.12, .44)
        for i, direction in ((a, 1), (b, -1)):
            for k in range(6):
                u, v = sorted((i + direction*span*k/6, i + direction*span*(k+1)/6))
                box("Linen", u, inset+.04 + .01*(k%2), bottom+.04, v, inset+.06, top-.02)
    elif shade < .67:
        stop = top - rng.uniform(.22, top-bottom-.12)
        box("Linen", a+.02, inset+.042, stop, b-.02, inset+.06, top-.02)
        box("Stone", a+.02, inset+.031, stop, b-.02, inset+.056, stop+.027)
    for u in (a, b-.065):
        box(paint, u, inset-.01, bottom, u+.065, inset+.08, top)
    for z in (bottom, top-.07):
        box(paint, a, inset-.015, z, b, inset+.072, z+.07)
    n = 3 if width > 1.75 else 2
    for k in range(1, n):
        u = a + width*k/n
        box(paint, u-.031, inset-.02, bottom, u+.031, inset+.06, top)
    if door or rng.random() < .6:
        box(paint, a+.04, inset-.01, top-.455, b-.04, inset+.055, top-.402)
    if door:
        box(paint, a+.04, inset-.018, bottom+.026, a+width/n-.035, inset+.03, bottom+.63)
    else:
        box("Tin", a-.065, min(-.102, inset-.065), bottom-.055, b+.065, inset+.02, bottom+.01, bevel=.009)


def balcony(m, rng, x, z, enclosed, colour, glazing=window):
    box, rod = m.box, m.rod
    a, b = x - 1.34, x + 1.34
    box("Stone", a-.055, -1.18, z-.17, b+.055, .14, z, bevel=.021)
    box("Iron", a-.005, -1.135, z, b+.005, -1.085, z+.065)
    for u in (a+.22, b-.22):
        rod("Iron", (u, .02, z-.59), (u, -.82, z-.17), .041)
    for u in (a, b):
        box("Iron", u-.026, -1.145, z, u+.026, -1.078, z+1.04)
        box("Iron", u-.03, -1.14, z+.99, u+.03, .02, z+1.04)
        if enclosed:
            box(colour, u-.022, -1.1, z+.06, u+.022, .01, z+.99)
            box("Smoke", u-.02, -1.1, z+1.04, u+.02, .01, z+2.82)
            for y in (-1.11, -.56, -.03):
                box("Lime", u-.04, y-.03, z+1, u+.04, y+.03, z+2.85)
        else:
            for i in range(8):
                rod("Iron", (u, -.13*i-.1, z), (u, -.13*i-.1, z+1), .012, sides=5)
    box("Iron", a-.04, -1.16, z+.99, b+.04, -1.065, z+1.046)
    if enclosed:
        box(colour, a, -1.122, z+.065, b, -1.09, z+.995)
        for i in range(18):
            u = a+.075+i*.148
            box(colour, u, -1.14, z+.078, u+.022, -1.12, z+.98)
        box("Tin", a-.065, -1.24, z+2.805, b+.065, .03, z+2.86, bevel=.012)
        glazing(m, rng, x, z+1.04, z+2.81, b-a, inset=-1.138)
    else:
        for k in range(21):
            u = a+.12*(k+1)
            rod("Iron", (u, -1.112, z+.04), (u, -1.112, z+1), .013, sides=5)
        if rng.random() < .65:
            for k in range(3):
                u = a+.04+k*.88
                box(colour, u, -1.095, z+.12, u+.84, -1.064, z+.79)
        # Window boxes and a cupboard distinguish occupied bays.
        if rng.random() < .55:
            box("Ochre", a+.09, -1.33, z+.8, a+.96, -1.09, z+1.015, bevel=.014)
            box("Earth", a+.12, -1.308, z+1.015, a+.93, -1.12, z+1.03)
        box(colour, b-.48, -.65, z, b-.04, -.05, z+rng.uniform(.6, 1.38), bevel=.01)


def entrance(m, centre, annex=False):
    box, rod = m.box, m.rod
    x = centre
    z = GROUND
    box("Iron", x-1.04, .1, z, x+1.04, .22, z+2.46)
    for u in (x-.95, x+.012):
        box("Petrol", u, .062, z, u+.938, .14, z+2.11, bevel=.012)
        box("Pane", u+.1, .051, z+.97, u+.84, .067, z+1.98)
        box("Iron", u+.08, .032, z+.1, u+.86, .065, z+.17)
    for u in (x-.12, x+.12):
        rod("Tin", (u, .006, z+.86), (u, .006, z+1.34), .022)
        for h in (.86, 1.34):
            rod("Tin", (u, .006, z+h), (u, .065, z+h), .023)
    box("Smoke", x-.95, .073, z+2.16, x+.95, .11, z+2.39)
    box("Stone", x-1.5, -1.23, -.06, x+1.5, .14, z, bevel=.015)
    for i in range(4):
        y = -1.23 - .305*i
        box("Stone", x-1.47, y-.309, -.06, x+1.47, y, z*(4-i)/5, bevel=.012)
    for s in (-1, 1):
        u = x+s*1.35
        for y, h in ((-.32, z), (-1.1, z), (-2.32, z/5)):
            rod("Iron", (u, y, h-.02), (u, y, h+.9), .029)
        rod("Iron", (u, -.22, z+.9), (u, -1.1, z+.9), .032)
        rod("Iron", (u, -1.1, z+.9), (u, -2.43, z/5+.85), .032)
        rod("Petrol", (u, -.025, z+1.72), (u, -1.7, z+2.53), .045)
    box("Petrol", x-1.66, -1.96, z+2.51, x+1.66, .04, z+2.66, bevel=.022)
    box("Zinc", x-1.72, -2.02, z+2.66, x+1.72, .055, z+2.73, bevel=.012)
    box("Lime", x-.31, -.84, z+2.457, x+.31, -.63, z+2.51)
    box("Iron", x-1.32, -.055, z+1.1, x-1.095, .02, z+1.46)
    for i in range(4):
        box("Tin", x-1.295, -.066, z+1.15+i*.044, x-1.125, -.054, z+1.17+i*.044)
    # Enamel street number and a bank of mailboxes.
    box("Petrol", x+1.63, -.051, z+1.78, x+2.105, .01, z+2.105, bevel=.008)
    digit = ((.218,.131,.032,.13), (.329,.061,.032,.2), (.218,.131,.16,.032)) if annex else (
        (.226,.227,.135,.034), (.329,.143,.032,.097), (.226,.143,.135,.032),
        (.226,.061,.032,.09), (.226,.061,.135,.032))
    for u, h, w, d in ((.105, .061, .034, .2), (.067, .226, .042, .035), *digit):
        box("Lime", x+1.63+u, -.058, z+1.78+h, x+1.63+u+w, -.05, z+1.78+h+d)
    for k in range(2):
        for i in range(3):
            u, h = x+1.145+k*.286, z+.84+i*.215
            box("Base", u, -.145, h, u+.278, .015, h+.21, bevel=.009)
            box("Iron", u+.04, -.15, h+.134, u+.238, -.144, h+.157)
            box("Lime", u+.046, -.151, h+.049, u+.14, -.146, h+.092)


def condenser(m, x, z):
    """Retrofit on angle brackets. Refrigerant lines turn into the wall."""
    box, rod = m.box, m.rod
    box("Lime", x-.435, -.44, z, x+.435, -.056, z+.56, bevel=.025)
    for u in (x-.31, x+.31):
        box("Zinc", u-.025, -.45, z-.04, u+.025, .017, z)
        rod("Base", (u, .01, z-.3), (u, -.346, z-.025), .017)
    rod("Iron", (x-.11, -.439, z+.28), (x-.11, -.45, z+.28), .221, sides=20)
    for i in range(-6, 7):
        h = .031*i
        w = math.sqrt(.221**2 - h*h)
        box("Stone", x-.11-w, -.459, z+.275+h, x-.11+w, -.448, z+.285+h)
    box("Petrol", x+.21, -.449, z+.39, x+.365, -.438, z+.475)
    rod("Tin", (x+.42, -.21, z+.13), (x+.55, -.21, z+.13), .03)
    rod("Tin", (x+.55, -.21, z+.13), (x+.55, .04, z+.4), .03)


def elevation(m, side, length, rng, style=None):
    box, rod = m.box, m.rod
    main = side % 2 == 0
    left, right = -length/2, length/2
    box("Base", left, -.045, -.05, right, .31, GROUND, bevel=.012)
    box("Stone", left, -.088, GROUND-.105, right, .04, GROUND-.018, bevel=.012)
    for x in ([-8.9, -5.1, -3.25, 3.25, 5.1, 8.9] if main else [-3.2, 2.4]):
        box("Iron", x-.358, -.056, .137, x+.358, -.04, .534)
        for j in range(8):
            u = x-.32+.09*j
            box("Base", u, -.07, .14, u+.024, -.055, .534)
    for i in range(4):
        z = GROUND + i*STOREY
        m.group = f"Level_{i+1}"
        prev = left
        # End elevations leave a solid party wall around a small service stack.
        bays = list(range(-3, 4)) if main else [-1, 1]
        for j in bays:
            if style and style.missing(side, i, j):
                if j == 1:
                    box("Brick", prev, 0, z, 1.5, .29, z+STOREY)
                prev = 7.5
                continue
            x = 3*j
            entry = main and j == 0 and i == 0
            deck = main and abs(j) == (1 if style and style.annex else 2) and i > 0
            w = 2.06 if entry else 2.15 if deck else 1.88 if abs(j) == 3 else 1.41
            bottom = z if entry else z+.03 if deck else z+.77
            top = z + (2.46 if entry else 2.31)
            a, b = x-w/2, x+w/2
            box("Brick", prev, 0, z, a, .29, z+STOREY)
            if bottom > z:
                box("Brick", a, 0, z, b, .29, bottom)
            box("Brick", a, 0, top, b, .29, z+STOREY)
            if entry:
                entrance(m, x, style and style.annex)
            else:
                glazing = style.glaze if style else window
                glazing(m, rng, x, bottom, top, w, door=deck)
                box("Stone", a-.115, -.025, top, b+.115, .04, top+.106, bevel=.007)
                if deck:
                    enclosed = (side, j, i) in {(0, -2, 2), (0, 2, 3), (0, 2, 1), (2, -2, 1), (2, 2, 2)}
                    if style:
                        rng = random.Random(900*side+17*i+j)
                    colour = rng.choice(["Petrol", "Base", "Stone", "Oxide", "Ochre"])
                    if style and style.annex:
                        enclosed = (side + i + j//2) % 3 != 0
                    balcony(m, rng, x, z, enclosed, colour, glazing)
            prev = b
        box("Brick", prev, 0, z, right, .29, z+STOREY)
    m.group = "Services"
    for wall, u, h in ((0, -3.25, 3.72), (0, 3.12, 9.69), (1, -2.85, 6.74), (2, -8.95, 6.72)):
        if wall == side and not (style and style.missing(side, 3, round(u/3))):
            condenser(m, u, h)
    box("Brick", left, 0, GROUND+12, right, .29, EAVES)
    box("Stone", left-.14, -.14, EAVES-.2, right+.14, .16, EAVES-.06, bevel=.012)
    box("Iron", left-.25, -.25, EAVES-.065, right+.25, .06, EAVES+.01)
    rod("Zinc", (left-.38, -.38, EAVES-.05), (right+.38, -.38, EAVES-.05), .09)
    for u in (left+.44, right-.44):
        rod("Zinc", (u, -.135, .34), (u, -.135, EAVES-.39), .074)
        rod("Zinc", (u, -.135, EAVES-.39), (u, -.38, EAVES), .078)
        rod("Iron", (u, -.135, .34), (u, -.375, .15), .087)
        for k in range(7):
            h = .45+1.94*k
            rod("Iron", (u, -.135, h), (u, -.135, h+.06), .085)
            box("Iron", u-.03, -.1, h, u+.03, .015, h+.06)
    if not main:
        box("Base", -.65, -.29, .47, .65, .02, 1.58, bevel=.021)
        for k in range(8):
            box("Iron", -.5, -.31, .6+k*.08, .5, -.289, .62+k*.08)
        for u in (-.44, -.26, .4):
            rod("Iron", (u, -.1, 1.56), (u, -.1, EAVES-.14), .023)
        for i in (-1, 1):
            # The service cables sag in catenary-like spans between anchors.
            def cable(t):
                return (i*(.4+5*t), -.09, 3.6+t*.54-1.55*t*(1-t))
            for k in range(10):
                rod("Iron", cable(k/10), cable((k+1)/10), .018, sides=5)


def roof(m, rng, style=None):
    """Four slopes. Trim each standing seam at the hip or the ridge."""
    m.group = "Roof"
    m.frame(0)
    box, rod = m.box, m.rod
    a, b = WIDTH/2 + OVERHANG, DEPTH/2 + OVERHANG
    box("Iron", -a, -b, EAVES-.055, a, b, EAVES+.005)
    for side in range(4):
        w, d = (a, b) if side%2 == 0 else (b, a)
        m.frame(side)
        # Standing seam sheets cut along the diagonal at each end.
        def point(x, v):
            return (x, v-d, EAVES+.016 + v*SLOPE)
        count = round(2*w/.53)
        for j in range(count):
            x, y = (w*(2*k/count-1) for k in (j, j+1))
            def end(u):
                return min(w-abs(u), b)
            nodes = [point(x, 0), point(y, 0)]
            for u in (y, w-b, b-w, x):
                p = point(u, end(u))
                if x <= u <= y and end(u) > .001 and p not in nodes:
                    nodes.append(p)
            m.solid("Tin" if rng.random() < .12 else "Zinc", nodes, .036)
            if j:
                rod("Zinc", point(x, 0), point(x, end(x)), .021, sides=6)
        rod("Tin", point(-w, 0), point(b-w, b), .083)
    m.frame(0)
    ridge = roof_z(0, 0)
    rod("Tin", (b-a, 0, ridge+.02), (a-b, 0, ridge+.02), .117)
    # Lead aprons follow the roof plane around each vent stack.
    stacks = ((-7.1, -1.7, 1.36), (-2.75, -2.48, 1.62), (2.74, -2.48, 1.52),
              (7.1, -1.7, 1.47), (-3.05, 2.53, 1.56), (3.05, 2.53, 1.57))
    for x, y, h in (style.stacks if style else stacks):
        z = roof_z(x, y) + h
        apron = [(x+u, y+v, roof_z(x+u, y+v)+.097)
                 for u, v in ((-.66, -.54), (.66, -.54), (.66, .54), (-.66, .54))]
        m.solid("Iron", apron, .107)
        box("Brick", x-.5, y-.35, EAVES, x+.5, y+.35, z, bevel=.012)
        if style and style.cap(m, x, y, z):
            continue
        box("Stone", x-.57, y-.42, z-.08, x+.57, y+.42, z+.04, bevel=.018)
        for u in (x-.26, x+.26):
            rod("Oxide", (u, y, z), (u, y, z+.29), .148, sides=12)
            rod("Iron", (u, y, z+.265), (u, y, z+.298), .165, sides=12)
            rod("Pane", (u, y, z+.296), (u, y, z+.303), .13, sides=12)
    for x in (-5.1, -.78, .78, 5.1):
        for s in (-1, 1):
            if style and (x, s) in {(.78, -1), (-5.1, 1), (-.78, 1)}:
                continue
            def corner(u, v, h):
                y = s*3.68 + v
                return (x+u, y, roof_z(x+u, y)+h)
            for colour, w, d, h in (("Iron", .58, .78, .1), ("Tin", .5, .7, .18), ("Smoke", .435, .635, .192)):
                m.solid(colour, [corner(u, v, h) for u, v in ((-w, -d), (w, -d), (w, d), (-w, d))], .094)
            rod("Tin", corner(0, -.69, .2), corner(0, .69, .2), .022)
    x, y = 3.63, 2.05
    rod("Iron", (x, y, ridge-1.1), (x, y, ridge+2.62), .032)
    for u in (-1, 1):
        rod("Iron", (x, y, ridge+1), (x+u*1.31, y+.6, roof_z(x+u*1.31, y+.6)), .011)
    rod("Tin", (x-1, y, ridge+2.4), (x+1, y, ridge+2.4), .022)
    for j in range(7):
        u = x-.92+j*.29
        rod("Tin", (u, y-.56+j*.046, ridge+2.42), (u, y+.56-j*.046, ridge+2.42), .014, sides=5)


def building(m):
    rng = random.Random(757)
    for side, length in enumerate((WIDTH, DEPTH, WIDTH, DEPTH)):
        m.frame(side, (DEPTH if side%2 == 0 else WIDTH)/2)
        m.group = "Foundation"
        elevation(m, side, length, rng)
    roof(m, rng)


def street(m):
    """A shared street section for both models. No scaled texture on a unit cube."""
    m.group = "Site"
    box, rod = m.box, m.rod
    rng = random.Random(120)
    box("Grass", -180, -180, -.52, 180, 180, -.22)
    box("Road", -180, -19.35, -.32, 180, -10.68, -.146)
    for s in (-1, 1):
        if s == 1:
            for a, b in ((-180, -24.6), (-19.9, 19.9), (24.6, 180)):
                box("Paving", a, -10.72, -.24, b, -5.72, -.008)
        else:
            box("Paving", -180, -22.92, -.24, 180, -19.32, -.008)
        y = -10.72 if s == 1 else -19.32
        for i in range(-60, 60):
            if s == 1 and 18.95 < abs((i+.5)*1.12) < 25:
                continue
            box("Stone", i*1.12, y-.088, -.188, i*1.12+1.11, y+.088, .007, bevel=.012)
    box("Grass", -180, -5.73, -.3, 180, 180, -.039)
    box("Paving", -2, 5.96, -.12, 2, 31, -.012)
    box("Road", -180, 30.98, -.1, 180, 36.98, -.032)
    for s in (-1, 1):
        box("Road", s*22.25-2.35, -10.69, -.17, s*22.25+2.35, 31, -.026)
        for x in (s*18.7, s*25.8):
            box("Paving", x-.9, -5.72, -.1, x+.9, 31, -.024)
        # Front boundary returns to the rear service lane, with gate piers.
        for i in range(11):
            y = -4.43+i*3.2
            x = s*16.95
            box("Base", x-.178, y-.18, -.06, x+.178, y+.18, 1.42, bevel=.012)
            box("Stone", x-.218, y-.212, 1.42, x+.218, y+.212, 1.52, bevel=.012)
            if i != 10:
                box("Base", x-.11, y+.17, -.08, x+.11, y+3.03, .49)
                for z in (.55, 1.22):
                    box("Iron", x-.025, y+.17, z, x+.025, y+3.03, z+.047)
                for k in range(21):
                    a = y+.26+.132*k
                    box("Iron", x-.014, a, .48, x+.014, a+.028, 1.31)
    for s in (-1, 1):
        box("Paving", 11.25*s-.9, -5.74, -.12, 11.25*s+.9, 8, -.011)
        box("Paving", s*6.06-4.16, 5.85, -.12, s*6.06+4.16, 7.99, -.016)
    for x in range(-62, 63, 6):
        box("Lime", x, -15.09, -.15, x+2.09, -14.975, -.142)
    for x in (-21, -6, 9, 24):
        rod("Iron", (x, -12, -.16), (x, -12, -.136), .38, sides=32)
        rod("Base", (x, -12, -.136), (x, -12, -.133), .337, sides=32)
        for j in range(9):
            y = -10.85-j*.04
            box("Iron", x-.25, y, -.149, x+.25, y+.023, -.135)
    # Paired raised beds frame the entrance, kept clear of either flight of steps.
    for x in (-6.52, 6.52):
        box("Base", x-3.69, -8.19, -.05, x+3.69, -6.64, .185, bevel=.02)
        box("Grass", x-3.6, -8.11, .181, x+3.6, -6.73, .194)
        for k in range(10):
            u, v = x-3.1+k*.68, rng.uniform(-7.64, -7.15)
            height = rng.uniform(.28, .86)
            for j in range(9):
                mid = (u+rng.uniform(-.12, .12), v+rng.uniform(-.13, .13), .19+height*.54)
                rod("Oxide", (u, v, .19), mid, .012, sides=4)
                for _ in range(2):
                    tip = (u+rng.uniform(-.32, .32), v+rng.uniform(-.31, .31), .19+height*rng.uniform(.66, 1.2))
                    rod("Iron", mid, tip, .006, sides=4)
        for u in (x-3.56, x-1.79, x, x+1.79, x+3.56):
            rod("Iron", (u, -8.12, .18), (u, -8.12, .61), .026)
        rod("Iron", (x-3.59, -8.12, .61), (x+3.59, -8.12, .61), .021)
    for x in (-35.2, -10.95, 13.25, 37.45):
        rod("Base", (x, -10.05, -.06), (x, -10.05, .57), .14, sides=12)
        rod("Zinc", (x, -10.05, .54), (x, -10.05, 6.75), .074, sides=12)
        rod("Zinc", (x, -10.05, 6.68), (x, -11.5, 7.11), .051)
        box("Iron", x-.215, -12.02, 7.026, x+.215, -11.24, 7.187, bevel=.048)
        box("Lime", x-.162, -11.97, 7, x+.162, -11.4, 7.041, bevel=.015)
