"""Vale planting recipes. Output instance anchors for a PCG or ISM consumer."""
import hashlib
import json
import math
from random import Random

import numpy as np

from vale_plan import MAP, OUT

PPM = 2
SIDE = 1024*PPM
RADII = {'rush': .72, 'grass': .69, 'scrub': 1.18, 'alder': 2.7, 'fruit': 2.05}


def sites(world, radii=RADII):
    """Build distance bands, then cut exclusion corridors before scattering."""
    from PIL import Image, ImageDraw
    habitat = Image.new('L', (SIDE, SIDE))
    draw = ImageDraw.Draw(habitat)
    blockers = []

    def units(points):
        return [(x*PPM, y*PPM) for x, y in points]

    for t in world['terrain']:
        if 'polygon' in t:
            p = units(t['polygon'])
            if t['class'] == 'marsh':
                draw.polygon(p, 2)
                draw.line(p+p[:1], 2, 13*PPM, joint='curve')
            elif t['class'] == 'forest':
                draw.line(p+p[:1], 1, 14*PPM, joint='curve')
            elif t['id'].endswith('_plot'):
                draw.polygon(p, 3)
            elif t['class'] == 'field':
                draw.line(p+p[:1], 1, 5*PPM, joint='curve')
        else:
            p = units(t['line'])
            road = t['class'] == 'road'
            draw.line(p, 1, (17 if road else 12)*PPM, joint='curve')
            blockers.append((p, 5.9 if road else 2.05 if t['id'].endswith('_lane') else 1.64, False))
    for f in world['features']:
        if 'polygon' in f:
            blockers.append((units(f['polygon']), .9, True))
        if f['type'] == 'hedge':
            draw.line(units(f['line']), 4, 7*PPM, joint='curve')
        if f['type'] == 'wall':
            blockers.append((units(f['line']), .52, False))
    water = next(t for t in world['terrain'] if t['class'] == 'water')
    blockers.append((units(water['polygon']), .1, True))
    # Preserve church walk and the pedestrian links through each street plot.
    blockers.append((units([(425, 507), (505, 507), (505, 558), (425, 558)]), .5, True))
    for t in world['terrain']:
        if t['id'].endswith('_plot'):
            p = t['polygon']
            x, y = np.mean([p[0], p[-1]], axis=0)
            blockers.append((units([(x-32, y), (x+32, y)]), 1.9, False))

    def clearance(radius):
        result = Image.new('L', habitat.size, 1)
        mask = ImageDraw.Draw(result)
        for pts, width, closed in blockers:
            if closed:
                mask.polygon(pts, 0)
            r = math.ceil((radius+width+.4)*PPM)
            mask.line(pts+pts[:1] if closed else pts, 0, 2*r+1)
            for xy in pts:
                mask.circle(xy, r, 0)
        return np.array(result)

    return np.array(habitat), {k: clearance(r) for k, r in radii.items()}


def scatter(world):
    zone, clear = sites(world)
    rng = Random(916)
    # 1024 m plus up to 1.4 m of displacement at 4.1 m per sample,
    # with an extra neighbour for interpolation, fits inside this lattice.
    clumps = np.random.default_rng(172).normal(size=(256, 256))
    rows = []
    cells = {}
    # Existing surveyed stems win spacing conflicts.
    def index(x, y):
        cells.setdefault((int(x//6), int(y//6)), []).append((x, y))

    for t in world['trees']:
        index(*t['at'])
    candidates = np.zeros_like(zone)
    candidates[::3, ::3] = 1
    for y, x in zip(*np.nonzero(((candidates > 0) & (zone > 0)) | (zone == 2))):
        jitter = .32 if zone[y, x] == 2 else .9
        u, v = x/PPM+rng.uniform(-jitter, jitter), y/PPM+rng.uniform(-jitter, jitter)
        u, v = round(float(u), 3), round(float(v), 3)
        roll, kind, size, yaw = [rng.random() for _ in range(4)]
        if min(u, v, 1024-u, 1024-v) < 3:
            continue
        i, j = round(u*PPM), round(v*PPM)
        h = zone[j, i]
        drift = .58+.18*math.sin(u*.41+v*.16)+.21*math.cos(v*.66-u*.21)
        if h == 2:
            # Broken stands with clearings, independent of the direction of tillage.
            a = (u+1.3*math.sin(.83*v))/4.1
            b = (v+1.4*math.cos(.59*u))/4.1
            r, s = int(a), int(b)
            da, db = a-r, b-s
            canopy = ((1-da)*((1-db)*clumps[s, r]+db*clumps[s+1, r])+
                      da*((1-db)*clumps[s, r+1]+db*clumps[s+1, r+1]))
            drift = max(0., .05+.96*canopy+.17*math.sin(.32*u+.19*v))
        if not h or roll > drift*(.87 if h in (2, 4) else .52):
            continue
        if h == 2:
            asset = 'alder' if kind < .013 else 'rush'
        elif h == 3:
            asset = 'fruit' if kind < .093 else 'scrub' if kind < .36 else 'grass'
        else:
            asset = 'scrub' if kind < (.49 if h == 4 else .18) else 'grass'
        if not clear[asset][j, i]:
            continue
        if asset in ('alder', 'fruit'):
            a, b = int(u//6), int(v//6)
            if any((u-r)**2+(v-s)**2 < 25 for m in range(a-1, a+2) for n in range(b-1, b+2)
                   for r, s in cells.get((m, n), [])):
                continue
            index(u, v)
        factor = .52+.48*size
        rows.append(dict(kind=asset, x=u, y=v,
                         yaw=round(yaw*math.tau, 3), radius=round(RADII[asset]*factor, 3),
                         height=round(dict(grass=.54, rush=1.38, scrub=2.18, alder=10.2, fruit=7.8)[asset]*factor, 3)))
    return rows


def terrain_grid(tiles):
    h = np.full((1025, 1025), np.nan, 'f')
    for pts in tiles:
        x, y, z = pts.T
        i, j = np.rint(x).astype(int), np.rint(y).astype(int)
        if np.any(abs(x-i)>.0001) or np.any(abs(y-j)>.0001):
            raise ValueError('Expected metre-spaced Vale tiles')
        ok = (i>=0) & (i<=1024) & (j>=0) & (j<=1024)
        index = j[ok]*h.shape[1]+i[ok]
        heights = z[ok].astype(h.dtype, copy=False)
        if not np.isfinite(heights).all():
            raise ValueError('Invalid Vale height samples')
        # Check both shared borders and repeated vertices within one tile.
        unique, first, inverse = np.unique(index, return_index=True, return_inverse=True)
        samples = heights[first]
        previous = h.flat[unique]
        if (np.any(samples[inverse] != heights) or
                np.any(np.isfinite(previous) & (previous != samples))):
            raise ValueError('Conflicting Vale heights at a tile seam')
        h.flat[unique] = samples
    if not np.isfinite(h).all():
        raise ValueError('Missing Vale height samples')
    return h


def sprays(triangles, seed, radius, count):
    """Replace long angular crown fans with clusters of small, inclined leaf planes."""
    rng = np.random.default_rng(seed)
    weights = rng.dirichlet([1, 1, 1], (len(triangles), count))
    anchor = np.einsum('ijk,ikl->ijl', weights, triangles).reshape(-1, 3)
    anchor += rng.normal(0, radius*.38, anchor.shape)
    a = rng.uniform(0, math.tau, len(anchor))
    long = np.column_stack((np.cos(a), np.sin(a), rng.uniform(-1, .87, len(a))))
    short = np.column_stack((-np.sin(a), np.cos(a), rng.uniform(-.56, .56, len(a))))
    length = rng.uniform(.46, 1.28, (len(a), 1))*radius
    long *= length
    short *= .61*length
    return np.stack((anchor-long, anchor+short, anchor+long, anchor-short), axis=1).astype('f')


def export(folder, source):
    plan = source.read_bytes()
    world = json.loads(plan)
    if world['id'] != 'brodek_vale' or world['size_m'] != 1024:
        raise ValueError('Expected the Vale survey')
    rows = scatter(world)
    if not rows or {r['kind'] for r in rows} != set(RADII):
        raise ValueError('Missing habitat')
    doc = dict(map_sha256=hashlib.sha256(plan).hexdigest(), instances=rows)
    folder.mkdir(exist_ok=True, parents=True)
    tmp = folder/'plants.tmp'
    tmp.write_text(json.dumps(doc, separators=(',', ':'))+'\n', encoding='utf-8')
    tmp.replace(folder/'plants.json')


if __name__ == '__main__':
    export(OUT/'Organic', MAP/'map.json')
