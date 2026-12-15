"""World-space field, hedge and wheel paths for Brodek. All geometry in map metres."""
import hashlib
import json
import math
from random import Random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from vale_plan import MAP, OUT, read, pairs

PPM = 4
SIDE = 1024*PPM
COLOURS = {'open': (124, 127, 77), 'garden': (108, 120, 73), 'urban': (123, 111, 92),
           'forest': (77, 79, 46), 'marsh': (91, 93, 55), 'wheat': (113, 126, 65),
           'fallow': (137, 124, 77), 'ploughed': (94, 75, 62), 'stubble': (160, 137, 91)}


def path(points, amplitude, closed=False):
    """Round the turns, then move the line sideways with spatially coherent bends."""
    p = np.array(points, float)
    if closed:
        p = np.vstack((p, p[0]))
    rounded = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        for d in (a-b, c-b):
            rounded.append(b+d*min(.24, (1+amplitude*2)/max(.01, np.linalg.norm(d))))
    rounded.append(p[-1])
    pts = np.concatenate([np.linspace(a, b, max(1, math.ceil(math.dist(a, b)*2)), endpoint=False)
                          for a, b in pairs(rounded)] + [p[-1:]])
    x, y = pts.T
    delta = np.gradient(pts, axis=0)
    normal = np.column_stack((-delta[:, 1], delta[:, 0]))
    normal /= np.maximum(.001, np.linalg.norm(normal, axis=1)[:, None])
    wave = (.57*np.sin(x*.079+y*.113)+.35*np.sin(x*.239-y*.214)
            +.24*np.cos(x*.47+y*.34)+.081*np.sin(x*1.65-y*1.17))
    end = np.minimum(np.linalg.norm(pts-pts[0], axis=1), np.linalg.norm(pts-pts[-1], axis=1))
    return pts+normal*(amplitude*wave*np.minimum(1, end/4))[:, None], normal


def hedges(world):
    lanes = [t for t in world['terrain'] if 'line' in t]
    roads = np.concatenate([path(t['line'], 0)[0] for t in lanes])
    widths = np.concatenate([np.full(len(path(t['line'], 0)[0]), 6.6 if t['class']=='road' else 3.4)
                             for t in lanes])
    buildings = [np.array(b['polygon']) for b in world['features'] if b['type']=='building']
    lo = np.array([p.min(axis=0) for p in buildings])
    hi = np.array([p.max(axis=0) for p in buildings])
    records = []
    for item in world['features']:
        if item['type'] != 'hedge':
            continue
        rng = Random(item['id'])
        p, n = path(item['line'], 1.12)
        phase = rng.random()*6
        gap = rng.randrange(5, len(p)-5) if len(p)>48 else -100
        for j in range(1, len(p), 3):
            # Keep variation stable when one candidate hits an exclusion.
            v = rng.random()
            tree = v < .033
            width = 1.25+rng.uniform(-.32, .45)
            height = (rng.uniform(5.8, 10) if tree else
                      1.38+.55*math.sin(j*.105+phase)+rng.uniform(-.33, .84))
            x, y = p[j]+n[j]*rng.uniform(-.4, .4)
            if abs(j-gap)<7 or v>.956:
                continue
            if np.any((roads[:, 0]-x)**2+(roads[:, 1]-y)**2 < (widths+width)**2):
                continue
            if np.any(np.all((lo-width < (x, y)) & (hi+width > (x, y)), axis=1)):
                continue
            if min(x, y, 1024-x, 1024-y) < width:
                continue
            records.append(dict(feature=item['id'], xy=[round(float(x), 3), round(float(y), 3)],
                                yaw=round(math.atan2(-n[j, 0], n[j, 1]), 3),
                                radius=round(width, 3), height=round(height, 3), tree=tree))
    return records


def pixels(p):
    return [tuple(q) for q in np.rint(p*PPM).astype(int).tolist()]


def masks(world, layout, plants):
    colour = Image.new('RGB', (SIDE, SIDE), COLOURS['open'])
    verge, wheel, wet = [Image.new('L', (SIDE, SIDE)) for _ in range(3)]
    paint, edge, rut, pool = map(ImageDraw.Draw, (colour, verge, wheel, wet))
    for t in world['terrain']:
        if 'polygon' not in t or t['class']=='water':
            continue
        key = t['id']
        crop = layout['crops'].get(key, t['class'])
        if key.endswith('_plot'):
            crop = 'garden'
        big = key.startswith('strip_')
        p, _ = path(t['polygon'], 2.85 if big or crop=='marsh' else .81, True)
        paint.polygon(pixels(p), COLOURS[crop])
        if big or crop == 'garden':
            edge.line(pixels(p), 178, 10 if big else 4, joint='curve')
    for plant in plants:
        x, y = plant['xy']
        edge.circle((x*PPM, y*PPM), plant['radius']*PPM, fill=234)
    for t in world['terrain']:
        if 'line' not in t:
            continue
        name = t['id']
        road = t['class']=='road'
        lane = name.endswith('_lane')
        rng = Random(name)
        p, n = path(t['line'], .11 if road else .57 if lane else .32)
        edge.line(pixels(p), 203, 36 if road else 22 if lane else 14, joint='curve')
        if road:
            paint.line(pixels(p), (74, 71, 67), 24, joint='curve')
            continue
        if not lane:
            # A widening fan of turned soil at the mouth and at the yard end.
            for idx in (0, -1):
                x, y = p[idx]*PPM
                rut.circle((x, y), rng.uniform(7, 12), fill=152)
        rut.line(pixels(p), 108, 13 if lane else 11, joint='curve')
        for side in (-1, 1):
            line = p+side*n*(.82+.093*np.sin(p[:, 0]*.49+p[:, 1]*.33))[:, None]
            for j in range(0, len(p)-1, 5):
                stripe = pixels(line[j:j+6])
                rut.line(stripe, rng.randrange(158, 252), rng.choice((1, 2, 3)), joint='curve')
                if rng.random() < (.075 if lane else .14):
                    pool.line(stripe[:rng.randrange(2, 6)], rng.randrange(172, 256), rng.choice((2, 3)))
    return colour.filter(ImageFilter.GaussianBlur(1.8)), Image.merge('RGB', (
        verge.filter(ImageFilter.GaussianBlur(2.4)), wheel.filter(ImageFilter.GaussianBlur(.84)),
        wet.filter(ImageFilter.GaussianBlur(.55))))


def export(folder, source, layout):
    plan = source.read_bytes()
    world = json.loads(plan)
    plants = hedges(world)
    if world['id'] != 'brodek_vale' or not plants:
        raise ValueError('Expected Brodek Vale hedges')
    base, marks = masks(world, read(layout), plants)
    folder.mkdir(exist_ok=True, parents=True)
    record = dict(map_sha256=hashlib.sha256(plan).hexdigest(), pixels_per_m=PPM,
                  origin='southwest', hedge=plants, masks=['verge', 'wear', 'puddle'])
    for name, img in [('parcels', base), ('edges', marks)]:
        temp = folder/(name+'.tmp')
        img.save(temp, format='PNG')
        digest = hashlib.sha256(temp.read_bytes()).hexdigest()
        file = f'{name}-{digest[:16]}.png'
        temp.replace(folder/file)
        record[name] = dict(file=file, sha256=digest)
    temp = folder/'edges.tmp'
    temp.write_text(json.dumps(record, indent=1)+'\n', encoding='utf-8')
    temp.replace(folder/'edges.json')


if __name__ == '__main__':
    export(OUT/'Organic', MAP/'map.json', OUT/'layout.json')
