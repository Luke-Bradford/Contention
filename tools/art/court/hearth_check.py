"""Verify a staged hearth release against the run-14 wall geometry and the #1068 index."""
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

from hearth import RECESS_M, bounds
from hearth_bake import HERE, TILE, GRID, SIZE, FPS, examine
from ruin_burn import checked, projected, surface, SOURCE, PIXELS
from ruin_fire_check import footprint, exposure


def unpack(sheet):
    x, y, z = (4*n for n in SIZE)
    if sheet.shape != (y*(z//16), x*16, 4):
        raise ValueError('Wrong sheet size')
    return sheet.reshape(z//16, y, 16, x, 4).transpose(3, 1, 0, 2, 4).reshape(x, y, z, 4)


def check(kit, contacts, pack, project=None):
    index = json.loads((pack/'hearth.json').read_bytes())
    base = json.loads((HERE/'ruin_fire_release.json').read_bytes())
    if index['ruin_fire_sha256'] != base['index_sha256'] or index['fps'] != FPS or index['frame_xyz'] != list(SIZE):
        raise ValueError('Unexpected release')
    if project is not None:
        release = json.loads((HERE/'hearth_release.json').read_bytes())
        if len(release['sha256']) != 11 or len(base['dependency_sha256']) != 9:
            raise ValueError('Incomplete pack or dependency list')
        for p, digest in release['sha256'].items():
            checked(pack/p, digest)
        for p, digest in base['dependency_sha256'].items():
            checked(project/p, digest)
        print('11 release files and 9 shared dependencies verified')
    table = json.loads(checked(contacts/'ruin_fire.json', base['index_sha256']))['pieces']
    manifest = json.loads(checked(kit/'manifest.json', SOURCE))
    for name in ('T_Embers.png', 'T_Streak.png'):
        checked(pack/name, index['textures'][name])
    field = unpack(np.asarray(Image.open(pack/'T_Embers.png')))
    if examine(field) != index['flux']:
        raise ValueError('Flux curve mismatch')
    atlas = Image.open(pack/'T_Streak.png')
    if atlas.size != (GRID*TILE, GRID*TILE) or atlas.crop((0, 0, TILE, TILE)).getbbox():
        raise ValueError('Missing atlas margin')
    if set(index['first']) != {k for k, r in table.items() if r['openings']}:
        raise ValueError('Wrong piece set')
    slots = []
    results = {(h, a): [] for h in (40, 150) for a in (0, 45)}
    for row in manifest['assets']:
        piece = row['id']
        if piece not in index['first']:
            continue
        openings = table[piece]['openings']
        masks = {}
        for lod in row['LODs']:
            t = surface(checked(kit/lod['file'], lod['sha256']))
            masks[lod['lod']] = projected(t[..., (0, 2)], row['size_m'][0])
        for j, hole in enumerate(openings):
            slot = index['first'][piece]+j
            slots.append(slot)
            y, x = divmod(slot, GRID)
            tile = atlas.crop((x*TILE, y*TILE, (x+1)*TILE, (y+1)*TILE)).getchannel(0)
            centre, size = bounds(hole)
            face_error = abs(centre[1]+size[1]*.5+RECESS_M)
            if face_error > 1e-6 or any(m[int(centre[2]*PIXELS), int(centre[0]*PIXELS)] for m in masks.values()):
                raise ValueError(f'Blocked centre or protrusion {piece} {j}')
            for camera, values in results.items():
                mask = masks[1 if camera[0] == 40 else 2]
                values.append(exposure(mask, tile, hole, *footprint(*camera)))
    if sorted(slots) != list(range(1, GRID**2)):
        raise ValueError('Duplicate or missing deposit')
    for camera, values in results.items():
        print(camera, 'effective soot area px2, min, median, max', np.round(np.percentile(values, [0, 50, 100]), 2))
        if min(values) <= 0:
            raise ValueError('No deposit on the lintel')


if __name__ == '__main__':
    check(*(Path(s) for s in sys.argv[1:]))
