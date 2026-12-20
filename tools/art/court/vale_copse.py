"""Break Vale's field rows and wood margins into discontinuous, layered stands."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image, ImageDraw
from vale_vegetation import PPM, SIDE, sites
from vale_map_digest import map_digests

HERE = Path(__file__).resolve().parent
SURVEY = HERE.parents[2]/'data/maps/brodek_vale'
STUDY = json.loads((HERE/'vale_study.json').read_bytes())
# Crown radius at maturity in metres and relative population weights.
SPECIES = {'tree_birch': (3., 28), 'tree_hornbeam': (4., 35),
           'tree_pine': (3., 15), 'tree_oak': (6., 22)}


def seeds(world, rng):
    # Surveyed mature oaks stay put. Leave several standing alone.
    for row in world['trees']:
        if row['asset'] == 'tree_oak' and rng.random() < .77:
            yield row['id'], *row['at'], rng.uniform(0, math.tau), rng.randint(3, 9)
    # Use the local tangent of each wood boundary. Sample both sides in
    # scatter(), retaining only the outside so we never double the forest.
    for patch in world['terrain']:
        if patch['class'] != 'forest':
            continue
        points = patch['polygon']
        skip = rng.uniform(20, 90)
        for (x, y), (u, v) in zip(points, points[1:]+points[:1]):
            length = round(math.hypot(u-x, v-y), 10)
            while skip < length:
                yield (patch['id'], x+(u-x)*skip/length, y+(v-y)*skip/length,
                       round(math.atan2(v-y, u-x), 10), rng.randint(5, 13))
                skip += rng.uniform(48, 142)
            skip -= length


def allowed(world):
    radii = {k: r for k, (r, _) in SPECIES.items()}
    radii['shrub_understorey'] = 1.25
    _, masks = sites(world, radii)
    # Exclude the full rasterised field, forest, urban and marsh polygons plus
    # the road, track, wall, building, pond and pedestrian reservations.
    mask = Image.new('L', (SIDE, SIDE), 1)
    pen = ImageDraw.Draw(mask)
    for patch in world['terrain']:
        if patch['class'] in ('forest', 'urban', 'marsh', 'field') and 'polygon' in patch:
            pen.polygon([(x*PPM, y*PPM) for x, y in patch['polygon']], 0)
    outside = np.asarray(mask)
    return {k: np.logical_and(m, outside) for k, m in masks.items()}


def scatter(world, assets, plants):
    masks = allowed(world)
    stems = [r['at'] for r in world['trees']]
    stems += [(r['x'], r['y']) for r in plants if r['kind'] in ('alder', 'fruit')]
    result = []
    for anchor, x, y, angle, count in seeds(world, Random(1178)):
        # Per-group streams keep local clearance rejections local.
        rng = Random(f'91635:{anchor}:{x:.5f}:{y:.5f}')
        dominant = rng.choices(list(SPECIES), weights=[v[1] for v in SPECIES.values()])[0]
        cos, sin = round(math.cos(angle), 10), round(math.sin(angle), 10)
        taken = 0
        for _ in range(count*12):
            if taken == count:
                break
            along, across = rng.uniform(-14, 14), rng.uniform(-11, 11)
            u = round(x+cos*along-sin*across, 3)
            v = round(y+sin*along+cos*across, 3)
            if min(u, v, 1024-u, 1024-v) < 6:
                continue
            kind = dominant if rng.random() < .52 else rng.choice(list(SPECIES))
            if not masks[kind][int(v*PPM), int(u*PPM)]:
                continue
            if any((u-i)**2+(v-j)**2 < 5.5**2 for i, j in stems):
                continue
            low, high = assets[kind]['height_m']
            height = rng.uniform(low, high)
            radius = SPECIES[kind][0]*rng.uniform(.87, 1.)*math.sqrt(height/high)
            result.append(dict(group=anchor, asset=kind, x=u, y=v, height=round(height, 3),
                               radius=round(radius, 3), yaw=round(rng.uniform(0, math.tau), 5)))
            stems.append((u, v))
            taken += 1
    # Low broken skirts around taller stands, with daylight between clumps.
    brush = 'shrub_understorey'
    existing = [(r['x'], r['y']) for r in plants if r['kind'] == 'scrub']
    for tree in result[:]:
        rng = Random(f"brush:{tree['x']}:{tree['y']}")
        if rng.random() < .4:
            continue
        angle = rng.uniform(0, math.tau)
        for _ in range(rng.randint(2, 6)):
            t = angle+rng.uniform(-1.5, 1.5)
            reach = rng.uniform(1.5, 5.5)
            u = round(tree['x']+reach*round(math.cos(t), 10), 3)
            v = round(tree['y']+reach*round(math.sin(t), 10), 3)
            if min(u, v, 1024-u, 1024-v) < 1.5 or not masks[brush][int(v*PPM), int(u*PPM)]:
                continue
            if any((u-i)**2+(v-j)**2 < 1.25**2 for i, j in existing):
                continue
            if any((u-i)**2+(v-j)**2 < 1.1**2 for i, j in stems):
                continue
            height = rng.uniform(*assets[brush]['height_m'])
            result.append(dict(group=tree['group'], asset=brush, x=u, y=v,
                               height=round(height, 3), radius=round(.48*height, 3),
                               yaw=round(rng.uniform(0, math.tau), 5)))
            existing.append((u, v))
    return result


def export(folder):
    raw = (SURVEY/'map.json').read_bytes()
    digest = map_digests(raw)[0]
    plants = (folder.parent/'plants.json').read_bytes()
    plant_hash = hashlib.sha256(plants).hexdigest()
    if digest != STUDY['map_sha256_lf'] or plant_hash != STUDY['records_sha256']['plants.json']:
        raise ValueError('Expected the original #935 planting and Vale map')
    assets = json.loads((SURVEY/'dressing.json').read_bytes())['assets']
    rows = scatter(json.loads(raw), assets, json.loads(plants)['instances'])
    doc = dict(map_sha256_lf=digest, plants_sha256=plant_hash, instances=rows)
    folder.mkdir(exist_ok=True, parents=True)
    tmp = folder/'copse.tmp'
    tmp.write_bytes((json.dumps(doc, indent=2)+'\n').encode())
    tmp.replace(folder/'copse.json')
    print(Counter(r['asset'] for r in rows))
    print(Counter(r['group'] for r in rows))


def verify_delivery(folder):
    """Pin the bytes of the actual private release, independent of regeneration."""
    doc = (folder/'copse.json').read_bytes()
    release = json.loads((HERE/'vale_copse_release.json').read_bytes())
    if hashlib.sha256(doc).hexdigest() != release['sha256']:
        raise ValueError('Different copse delivery')
    data = json.loads(doc)
    counts = Counter(r['asset'] for r in data['instances'])
    if (counts != release['counts'] or data['map_sha256_lf'] != release['map_sha256_lf']
            or data['plants_sha256'] != release['plants_sha256']):
        raise ValueError('Different planting inputs or counts')
    print('Verified copse delivery', counts)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    (verify_delivery if args.verify else export)(args.folder.resolve())
