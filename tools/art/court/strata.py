"""Private Vale impact study. One 1 m height grid shared by the dust and fragments."""

from dataclasses import dataclass
from math import cos, floor, isfinite, sin

import eject

SIDE = 32
ACROSS = 8
ATLAS = SIDE * ACROSS
RADIUS = 12
CELLS = 2 * RADIUS + 1
LIMIT = 4.0
RISE = {'road': 7.2, 'verge': 13.0}
GROUND = ("BedSlot", "BedLow", "BedSpan", "GridEast", "GridNorth", "YawC", "YawS")
VOLUME = eject.PARAMS + GROUND
CHIPS = eject.PARAMS[:2] + GROUND


@dataclass(frozen=True)
class Site:
    x: float
    y: float
    z: float
    yaw: float
    slot: int
    low: float
    span: float
    tile: bytes

    def header(self):
        return (self.slot, self.low, self.span, RADIUS + self.x - floor(self.x),
                RADIUS + self.y - floor(self.y), cos(self.yaw), sin(self.yaw))

    def cube(self, cue):
        """Local centre above the contact, instance scale for Unreal's 100 cm cube."""
        w, d, _ = eject.BOX
        rise = RISE[cue]
        return self.low + .5*(rise+self.span), (w, d, rise+.4+self.span)

    def sample(self, x, y):
        """CPU mirror of the shader. Inputs are shot-local UE metres, result relative to contact."""
        _, low, span, east, north, c, s = self.header()
        a, b = east + c*x - s*y, north - s*x - c*y
        i, j = floor(a), floor(b)
        if not 0 <= i < CELLS or not 0 <= j < CELLS:
            raise ValueError("Outside shot profile")
        k = 4 * (j*SIDE + i)
        return low + span * triangle(*self.tile[k:k+4], a-i, b-j) / 255.


def triangle(sw, se, nw, ne, u, v):
    """The Vale terrain joins southwest to northeast. No bilinear smoothing over the diagonal."""
    return (1-max(u, v))*sw + max(u-v, 0.)*se + max(v-u, 0.)*nw + min(u, v)*ne


def profile(ground, x, y, yaw, slot, *, extent=1024):
    """Ground returns pre-hit heights in metres at integer sim vertices, including prior damage."""
    if type(slot) is not int or not 0 <= slot < ACROSS**2 or not all(map(isfinite, (x, y, yaw, extent))):
        raise ValueError("Invalid site or atlas slot")
    i0, j0 = floor(x)-RADIUS, floor(y)-RADIUS
    if min(i0, j0) < 0 or max(i0, j0) + CELLS > extent:
        raise ValueError("Incomplete terrain")
    stride = CELLS + 1
    verts = [ground(i0+i, j0+j) for j in range(stride) for i in range(stride)]
    if not all(map(isfinite, verts)):
        raise ValueError("Bad surface")
    low = min(verts)
    span = max(.01, max(verts)-low)
    if span > LIMIT:
        raise ValueError("Height range exceeds fragment bounds")
    offsets = (0, 1, stride, stride+1)
    k = RADIUS * (stride + 1)
    z = triangle(*(verts[k+d] for d in offsets), x-floor(x), y-floor(y))
    # Reserve the alpha endpoints. Transparent-colour padding on PNG import
    # must never replace the other three corners of a valid cell.
    low -= .01
    span += .02
    codes = [round((v-low)*255/span) for v in verts]
    tile = bytearray(SIDE*SIDE*4)
    for j in range(CELLS):
        for i in range(CELLS):
            p = 4 * (j*SIDE+i)
            tile[p:p+4] = bytes(codes[stride*j+i+d] for d in offsets)
    return Site(x, y, z, yaw, slot, low-z, span, bytes(tile))


def atlas(sites):
    """RGBA8 in texture row order. Never share a slot between live impacts."""
    data = bytearray(ATLAS*ATLAS*4)
    used = set()
    for site in sites:
        if site.slot in used:
            raise ValueError("Live slot reused")
        used.add(site.slot)
        a, b = site.slot % ACROSS, site.slot // ACROSS
        for j in range(SIDE):
            k = 4 * ((b*SIDE+j)*ATLAS + a*SIDE)
            data[k:k+4*SIDE] = site.tile[4*SIDE*j:4*SIDE*(j+1)]
    return bytes(data)
