"""Second pass. Preserve intact bay positions, street datum and roof across both states."""
import math
import random

import block

SURFACES = {
    "Render": ("PaintedPlaster017", 2.7, (.79, .77, .61), .96, 0),
    "Sage": ("Plaster002", 2.3, (.49, .61, .53), .98, 0),
    "Paper": ("Plaster001", 1.75, (.94, .70, .46), .97, 0),
    "Char": ("Concrete047A", 1.9, (.12, .115, .105), 1, 0),
    "Lath": ("Wood099", 1.62, (.57, .44, .31), 1, 0),
    "Core": ("Concrete034", 1.25, (.59, .58, .57), 1, 0),
    "Fireclay": ("Bricks105", 1.65, (.54, .30, .25), .95, 0),
    "Pitch": ("Concrete046", 2.54, (.31, .32, .33), .95, 0),
    "Drape": ("Plaster007", 1.4, (.32, .235, .165), .63, .05),
    "Glint": (None, 1, (.054, .085, .103), .113, .54),
}


class Court:
    stacks = ((-7.46, -1.36, 1.02), (-2.43, -2.25, 1.63), (3.08, -2.45, .95),
              (6.93, -.72, 1.44), (-3.95, 1.88, 1.26), (3.16, 2.09, 1.08))

    def __init__(self, damaged=False, annex=False):
        self.damaged = damaged
        self.annex = annex

    def missing(self, side, i, j):
        return self.damaged and side == 0 and j in (1, 2) and i in (2, 3)

    def glaze(self, m, _, x, bottom, top, width, door=False, inset=.155):
        """Individual lights, a dark gasket, pleated fabric and cast sill."""
        rng = random.Random(f"court.{m.side}.{x}.{bottom}.{self.annex}")
        a, b = x-width/2, x+width/2
        n = 3 if width > 1.75 else 2
        tint = rng.choice(["Lime"]*6 + ["Stone", "Iron", "Base"])
        shade = rng.random()
        box = m.box
        box("Iron", a, inset+.071, bottom, b, inset+.09, top)
        transom = door or rng.random() < .57
        for i in range(n):
            left, right = a+i*width/n, a+(i+1)*width/n
            if i:
                box(tint, left-.033, inset-.023, bottom, left+.033, inset+.065, top)
            l, r = left+(.07 if not i else .038), right-(.07 if i == n-1 else .038)
            z0 = bottom+(.62 if door and not i else .068)
            # Very small angular differences break up broad sky highlights.
            p = inset+.048
            q = p+rng.uniform(-.013, .014)
            m.solid("Pane", [(l,p,top-.07), (r,q,top-.07), (r,q+.02,top-.07), (l,p+.02,top-.07)], top-.07-z0)
            if shade < .52 and (not i or i == n-1):
                start, direction = (l, 1) if not i else (r, -1)
                span = (r-l)*rng.uniform(.34, .96)
                curtain = "Linen" if shade < .38 else "Drape"
                for k in range(7):
                    u, v = sorted((start+direction*span*k/7, start+direction*span*(k+1)/7))
                    h = top-.07
                    y = inset+.023
                    dy = (-1)**k*.012
                    m.solid(curtain, [(u,y-dy,h),(v,y+dy,h),(v,y+dy+.009,h),(u,y-dy+.009,h)], h-z0)
            elif .52 <= shade < .7:
                stop = max(z0+.04, top-(top-bottom)*(.3+(shade-.52)*2.6))
                box("Linen", l, inset+.024, stop, r, inset+.037, top-.07)
                box("Base", l, inset+.011, stop, r, inset+.03, stop+.022)
        for u in (a, b-.064):
            box(tint, u, inset-.016, bottom, u+.064, inset+.064, top)
        for z in (bottom, top-.065):
            box(tint, a, inset-.018, z, b, inset+.064, z+.065)
        if transom:
            box(tint, a+.04, inset-.014, top-.443, b-.04, inset+.066, top-.398)
        if door:
            box(tint, a+.05, inset-.01, bottom+.02, a+width/n-.027, inset+.055, bottom+.625)
        else:
            y = min(-.102, inset-.065)
            box("Tin", a-.065, y, bottom-.049, b+.065, inset+.02, bottom+.01, bevel=.008)
            box("Zinc", a-.068, y-.009, bottom-.078, b+.068, y+.01, bottom-.033)

    def cap(self, m, x, y, z):
        if x < -6 or x > 5:
            return False
        m.box("Base", x-.59, y-.43, z-.09, x+.59, y+.43, z+.025, bevel=.02)
        if x < 0:
            for u in (-.42, .42):
                m.box("Fireclay", x+u-.075, y-.33, z, x+u+.075, y+.33, z+.29)
            m.box("Iron", x-.36, y-.25, z, x+.36, y+.25, z+.18)
            m.box("Tin", x-.67, y-.49, z+.28, x+.67, y+.49, z+.365, bevel=.018)
        else:
            m.rod("Zinc", (x,y,z), (x,y,z+.58), .226, sides=16)
            m.rod("Iron", (x,y,z+.52), (x,y,z+.72), .19, sides=16)
            m.rod("Tin", (x,y,z+.7), (x,y,z+.772), .327, sides=16)
        return True

    def __call__(self, m):
        for side, length in enumerate((21,12,21,12)):
            m.frame(side, (6 if not side%2 else 10.5))
            m.group = "Footing"
            block.elevation(m, side, length, random.Random(757), self)
        m.frame(0)
        if self.annex:
            terrace(m)
        else:
            block.roof(m, random.Random(191), self)
        if self.damaged:
            opened_rooms(m)
        m.frame(0)


def terrace(m):
    """A neighbouring building of the same period with a later flat-roof conversion."""
    m.group = "Attic"
    z = block.EAVES
    m.box("Pitch", -10.6,-6.1,z,10.6,6.1,z+.13)
    for side in range(4):
        d,w = (6,10.5) if not side%2 else (10.5,6)
        m.frame(side, d)
        m.box("Render", -w,0,z,w,.29,z+.58)
        m.box("Tin", -w-.04,-.04,z+.58,w+.04,.33,z+.635)
    m.frame(0)
    for x,y in ((-7,-1.5),(-3.4,2),(3.4,-1),(7,1.5)):
        m.box("Stone", x-.72,y-.39,z,x+.72,y+.39,z+1.21)
        m.box("Iron", x-.61,y-.28,z+1.21,x+.61,y+.28,z+1.44)
        m.box("Tin", x-.84,y-.53,z+1.44,x+.84,y+.53,z+1.52)
    m.box("Render", -2,-1.2,z,2,1.7,z+2.68)
    m.box("Zinc", -2.12,-1.29,z+2.68,2.12,1.85,z+2.83)
    m.box("Petrol", -.53,-1.23,z+.12,.53,-1.18,z+2.22)
    for x in (-9,-5,4,8):
        m.rod("Zinc", (x,3,z), (x,3,z+1.05), .14)
        m.rod("Iron", (x,3,z+1.03), (x,3,z+1.12), .23)


def fragment(m, rng, x,y,z, size):
    """Unequal broken ends with a common bearing plane."""
    n = rng.randint(4,7)
    base, top = [], []
    for i in range(n):
        angle = math.tau*i/n
        dx,dy = math.cos(angle)*size, math.sin(angle)*size
        base.append((x+dx,y+dy*.71,z))
        top.append((x+dx*rng.uniform(.42,.95), y+dy*rng.uniform(.44,.85), z+size*rng.uniform(.26,.91)))
    m.prism(rng.choice(["Core","Fireclay","Char","Core","Brick","Lath"]), base, top)


def opened_rooms(m):
    """A lost pair of front bays, two exposed floors, their returns and broken balcony."""
    m.frame(0,6)
    r = random.Random(734)
    box, rod = m.box,m.rod
    m.group = "Opened flats"
    for i, z in enumerate((6.72, 9.72)):
        wall = ("Sage", "Paper")[i]
        box("Char",1.32,4.4,z,7.74,4.65,z+3)
        box(wall,1.38,4.29,z,5.56,4.42,z+3)
        box(wall,6.52,4.29,z,7.57,4.42,z+3)
        box(wall,5.56,4.29,z+2.18,6.52,4.42,z+3)
        for x in (1.39,7.46):
            box(wall,x,.26,z,x+.15,4.4,z+3)
        box("Lath",1.55,4.21,z,5.55,4.3,z+.13)
        # A half-standing dividing wall, exposed studs and a run of shelves.
        box("Char",4.33,1.74,z,4.45,4.3,z+2.9)
        for k in range(6):
            box("Lath",4.32,1.65-k*.22,z,4.41,1.72-k*.22,z+2.86-k*.22)
        if i:
            box("Lath",1.79,3.58,z,3.86,4.24,z+.83)
            box("Stone",1.74,3.49,z+.83,3.92,4.26,z+.91)
            for k in range(3):
                box("Base",1.84+k*.65,3.55,z+.1,2.44+k*.65,3.59,z+.77)
                box("Lath",1.86,3.9,z+1.52+k*.41,3.68,4.3,z+1.56+k*.41)
        else:
            # Low upholstered seat against the return and a detached door across it.
            box("Petrol",1.62,1.53,z+.08,2.47,3.49,z+.48,.039)
            box("Petrol",1.65,1.53,z+.46,1.93,3.49,z+.92,.044)
            m.solid("Lath",[(1.82,1.62,z+.97),(2.76,1.79,z+.64),
                           (3.84,3.24,z+.29),(2.97,3.41,z+.53)],.076)
        # Slab front is a fractured line, separate skim, core and floor finish.
        outline = [(1.34,.02,z)]
        for k in range(1,23):
            outline.append((1.34+6.29*k/23, .02+r.random()*(.08 if not i else .51), z))
        outline.extend([(7.63,.02,z),(7.63,4.5,z),(1.34,4.5,z)])
        m.solid("Core",outline,.224)
        m.solid("Lath",[(x,y+.06,h+.035) for x,y,h in outline],.04)
        for x,s in ((1.5,1),(7.5,-1)):
            for k in range(30):
                h = z+k*.1
                spread = max(.04, (.76 if i else 1.34) - k*.079)
                if i:
                    spread += max(0,(k-20)*.115)
                end = x+s*(spread+r.uniform(.01,.32)+(.23 if s<0 and k%8<4 else 0))
                left,right = sorted((x,end))
                box("Brick",left, r.uniform(-.005,.015),h,right,.19,h+.099)
                u,v = sorted((x,end+s*r.uniform(.01,.14)))
                box("Char" if k%4 else "Core",u,.19,h,v,.294,h+.098)
        for k in range(116):
            x = r.uniform(1.6,7.39)
            fragment(m,r,x,r.uniform(.69,2.62),z+.035,r.uniform(.033,.28))
        for k in range(13):
            x = r.uniform(2,7)
            rod("Iron",(x,.68,z-.103),(x+r.uniform(-.14,.14),-.23,z-r.uniform(.1,.36)),.013,5)
    box("Char",1.32,.01,12.49,7.66,4.58,12.72)
    for k in range(16):
        x = 1.5+k*.38
        rod("Lath",(x,1.08,12.5),(x+.14,r.uniform(-.44,.15),r.uniform(11.65,12.42)),.037,5)
    m.solid("Core", [(4.63,-.83,6.11),(6.28,-1.05,6.27),(7.37,-.53,6.45),(7.37,.21,6.72),(4.63,.21,6.72)],.145)
    rod("Iron",(7.29,.04,7.6),(7.34,-.86,7.18),.035)
    rod("Iron",(7.34,-.86,7.18),(5.9,-1.47,6.17),.031)
    for k in range(7):
        t = k/8
        rod("Iron",(7.34-1.44*t,-.86-.61*t,7.18-1.01*t),(7.3-1.24*t,-.56-.4*t,6.36-.15*t),.015)
    # Rubble in the raised bed. Leave the street spill in its own mesh so bounds stay put.
    for k in range(137):
        x = r.triangular(2.95,9.1,5.86)
        y = r.uniform(-2.06,-.77)
        fragment(m,r,x,y,.19,r.uniform(.048,.39))
    for k in range(17):
        x = r.uniform(3.26,7.05)
        rod(r.choice(["Lath","Iron"]),(x,-2,.26),(x+r.uniform(-1,1),-1.31,r.uniform(.26,.73)),.041,5)
