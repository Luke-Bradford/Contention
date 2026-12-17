"""Bake the #1035 fire contacts and soot of the installed run-14 ruin kit."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from mg_output import release


SOURCE = '188640dcdf4ea2af6b941bf95e12cba943b0d492c7c28125943d41b4f1ee798d'
PIXELS = 40  # contact probes per metre
TILE = 128
GRID = 16


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f'Changed input {path}')
    return data


def surface(raw):
    """The pinned wall GLBs have one primitive in identity space. Return UE local XYZ in metres."""
    n, = struct.unpack_from('<I', raw, 12)
    doc = json.loads(raw[20:20+n])
    node, = doc['nodes']
    part, = doc['meshes'][0]['primitives']
    if (node.get('mesh') != 0 or any(node.get('translation', ()))
            or set(node)-{'name', 'mesh', 'translation'} or part.get('mode', 4) != 4):
        raise ValueError('Unexpected wall transform or topology')

    def array(key, size):
        a = doc['accessors'][key]
        v = doc['bufferViews'][a['bufferView']]
        dtype = np.dtype({5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']])
        stride = v.get('byteStride', size*dtype.itemsize)
        offset = n+28+v.get('byteOffset', 0)+a.get('byteOffset', 0)
        return np.ndarray((a['count'], size), dtype, raw, offset, (stride, dtype.itemsize))

    p = array(part['attributes']['POSITION'], 3)
    indices = array(part['indices'], 1).reshape(-1, 3)
    return p[:, (0, 2, 1)][indices]


def projected(tris, width):
    """Conservative occupied pixels at any depth, including frames and protruding masonry."""
    image = Image.new('L', (round(width*PIXELS), 9*PIXELS))
    draw = ImageDraw.Draw(image)
    for t in np.floor(tris*PIXELS).astype(int).reshape(-1, 6).tolist():
        draw.polygon(t, 255)
    return np.asarray(image) > 0


def apertures(solid):
    """Through-openings across all three LODs. Require a sill, lintel and material on both sides."""
    clear = ~solid
    for axis in (0, 1):
        clear &= np.logical_or.accumulate(solid, axis=axis)
        clear &= np.flip(np.logical_or.accumulate(np.flip(solid, axis), axis=axis), axis)
    # Peel off irregular edges before component tracing. Discard narrow cracks.
    inside = np.asarray(Image.fromarray(clear.astype('u1')).filter(ImageFilter.MinFilter(7))).copy()
    height, width = inside.shape
    holes = []
    for y, x in np.argwhere(inside):
        if not inside[y, x]:
            continue
        inside[y, x] = 0
        area = [(int(y), int(x))]
        for j, i in area:
            for yy, xx in ((j-1, i), (j+1, i), (j, i-1), (j, i+1)):
                if 0 <= yy < height and 0 <= xx < width and inside[yy, xx]:
                    inside[yy, xx] = 0
                    area.append((yy, xx))
        if len(area) < .045*PIXELS**2:
            continue
        cells = np.array(area)[:, ::-1]
        lo, hi = cells.min(0)-3, cells.max(0)+4
        size = (hi-lo)/PIXELS
        if min(size) < .32 or size[1] < .42:
            continue
        centre = (lo+hi)*.5
        at = cells[np.sum((cells+.5-centre)**2, axis=1).argmin()]+.5
        holes.append(dict(xz_m=(at/PIXELS).tolist(), span_m=size.tolist(), lintel_m=hi[1]/PIXELS))
    return holes


def scan(root):
    doc = json.loads(checked(root/'manifest.json', SOURCE))
    for a in sorted(doc['assets'], key=lambda a: a['id']):
        if a['kind'] not in ('wall', 'breach'):
            continue
        masks = [projected(surface(checked(root/r['file'], r['sha256']))[..., (0, 2)], a['size_m'][0])
                 for r in a['LODs']]
        yield a, apertures(np.logical_or.reduce(masks)), masks


def smooth(a, b, x):
    u = np.clip((x-a)/(b-a), 0, 1)
    return u*u*(3-2*u)


def noise(rng, u, v, freq):
    """Periodic smooth value noise in normalised coordinates, including over displaced domains."""
    seeds = rng.standard_normal((freq, freq), dtype='f')
    x, y = u*freq, v*freq
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    a, b = smooth(0, 1, x-i), smooth(0, 1, y-j)

    def row(k):
        return seeds[k % freq, i % freq]*(1-a)+seeds[k % freq, (i+1) % freq]*a

    return row(j)*(1-b)+row(j+1)*b


def grid(n):
    u = (np.arange(n, dtype='f')+.5)/n
    return np.meshgrid(u, u)


def grain(n):
    """Multi-scale smoke deposits, crumbling aggregate and crazed mineral lines."""
    rng = np.random.default_rng(1035)
    u, v = grid(n)
    wx = u+.013*noise(rng, u, v, 13)+.002*noise(rng, u, v, 75)
    wy = v+.013*noise(rng, u, v, 13)+.002*noise(rng, u, v, 75)
    cloud = sum(noise(rng, wx, wy, f)/f**.47 for f in (3, 6, 12, 24, 48, 96, 192))
    grit = .5*noise(rng, wx, wy, 35)+.32*noise(rng, wx, wy, 120)+.24*noise(rng, wx, wy, 305)
    # Difference of distances to the two closest jittered seeds, with periodic boundary conditions.
    cells = 19
    seeds = rng.uniform(.18, .82, (cells, cells, 2))
    x, y = wx*cells, wy*cells
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    first = second = np.full_like(u, np.inf)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            p = seeds[(j+dy) % cells, (i+dx) % cells]
            d = np.hypot(i+dx+p[..., 0]-x, j+dy+p[..., 1]-y)
            second = np.minimum(second, np.maximum(first, d))
            first = np.minimum(first, d)
    fracture = (1-smooth(.004, .052, second-first))*smooth(-.8, .55, grit+.28*cloud)
    return np.stack((.5+.25*cloud, .5+.31*grit, fracture), axis=-1)


def crest_height(wall, x):
    """Extend the nearest crest into the atlas padding for filtering at both ends of a wall."""
    last = (len(wall)-np.argmax(wall[::-1], axis=0))/PIXELS
    # All pieces share a 4.5 m tile. Padding beyond the piece is never another wall.
    column = np.clip(np.floor(x*PIXELS).astype(int), 0, wall.shape[1]-1)
    return last[column]


def deposit(a, holes, masks):
    """Local X and Z in metres. Positive texture V points up the building."""
    rng = np.random.default_rng(int(sha256(a['id'].encode()).hexdigest()[:8], 16))
    u, v = grid(TILE)
    x, z = u*4.5-.25, v*9.4-.45
    drift = noise(rng, u, v, 7)
    curls = noise(rng, u, v, 20)
    turbulence = .62*noise(rng, u, v, 35)+.44*noise(rng, u, v, 81)
    soot, hot = np.zeros_like(x), np.zeros_like(x)
    for opening in holes:
        cx, cz = opening['xz_m']
        width, height = opening['span_m']
        head = opening['lintel_m']
        # Burned lintel, half-height streaks either side, longer fingers above the head.
        up = z-head
        loft = np.maximum(0, up)
        dx = x-cx-loft*rng.uniform(-.18, .18)
        bend = .095*drift+.05*curls+.038*turbulence
        r = np.abs(dx+bend*smooth(-.55, 1.45, up))
        rim = np.maximum(np.abs(x-cx)-width*.5, np.abs(z-cz)-height*.5)
        sides = np.exp(-np.square(np.maximum(0, rim+.045*curls)/.145))
        narrow = noise(rng, u+.06*bend, v*.27, 31)
        top = rng.uniform(1.25, 2.45)+.37*narrow+.26*drift+.16*turbulence
        hood = (1-smooth(.21, .64, r/(width+.31*loft)))*smooth(-.72, -.15, up)
        fingers = hood*(1-smooth(.16, 1., loft/np.maximum(.25, top)))
        soot = np.maximum(soot, np.maximum(sides*(.40+.40*smooth(-.5, .1, up)), fingers))
        hot = np.maximum(hot, np.exp(-np.maximum(0., rim)/.55))
    # Heat and exposed aggregate on the ragged crest, away from any guessed window grid.
    roof = crest_height(masks[0], x)
    hot = np.maximum(hot, .83*(1-smooth(.06, .85, roof-z+.11*drift+.05*curls)))
    flakes = smooth(.54, 1.19, .77*hot+.34*curls+.22*turbulence+.12*drift)
    return np.stack((soot*(.91+.16*turbulence), hot, flakes), axis=-1)


def save(path, data):
    rgb = np.rint(np.clip(data, 0, 1)*255).astype('u1')
    Image.fromarray(rgb).save(path)
    return sha256(path.read_bytes()).hexdigest()


def bake(root, out):
    with release(out) as stage:
        atlas = np.zeros((GRID*TILE, GRID*TILE, 3), 'u1')
        table = {}
        for tile, (a, openings, masks) in enumerate(scan(root), 1):
            row, col = divmod(tile, GRID)
            values = deposit(a, openings, masks)
            atlas[row*TILE:(row+1)*TILE, col*TILE:(col+1)*TILE] = np.rint(255*np.clip(values, 0, 1))
            table[a['id']] = dict(tile=tile, openings=openings)
        if len(table) != 174 or sum(len(r['openings']) for r in table.values()) != 255:
            raise ValueError('Changed wall set or openings')
        Image.fromarray(atlas).save(stage/'T_Lintel.png')
        hashes = {'T_Lintel.png': sha256((stage/'T_Lintel.png').read_bytes()).hexdigest(),
                  'T_AshGrain.png': save(stage/'T_AshGrain.png', grain(1024))}
        doc = dict(r14_manifest=SOURCE, textures=hashes, pieces=table)
        (stage/'ruin_fire.json').write_text(json.dumps(doc, indent=2)+'\n', encoding='utf8', newline='\r\n')
        print(hashes)


if __name__ == '__main__':
    bake(Path(sys.argv[1]), Path(sys.argv[2]))
