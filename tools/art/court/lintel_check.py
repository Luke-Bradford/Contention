"""Check registration across the change from per-opening soot to a single burnt wall tile."""
from io import BytesIO
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import ruin_burn as burn
from ruin_fire_check import footprint


def shared_area(wall, active, fallen, hole, scale):
    """Projected masonry below each plume, excluding holes. Approximate box-filtered masks."""
    height, width = wall.shape
    z, x = np.ogrid[:height, :width]
    above = (z+.5)/burn.PIXELS-hole['lintel_m']
    side = abs((x+.5)/burn.PIXELS-hole['xz_m'][0])
    j, i = np.where(wall & (above>=0.) & (above<1.4) & (side<=.5*hole['span_m'][0]))
    u = np.floor(((i+.5)/burn.PIXELS+.25)*burn.TILE/4.5).astype(int)
    v = np.floor(((j+.5)/burn.PIXELS+.45)*burn.TILE/9.4).astype(int)
    px, pz = scale
    lod = int(np.clip(np.ceil(np.log2(max(burn.TILE/(px*4.5), burn.TILE/(pz*9.4)))), 0, 3))

    def strength(mask):
        filtered = mask.resize((burn.TILE >> lod,)*2, Image.Resampling.BOX)
        return np.asarray(filtered)[v >> lod, u >> lod]/255.

    # Count clearly stained pixels which still have a deposit after collapse.
    early = strength(active) >= .5
    retained = early & (strength(fallen) >= .25)
    area = px*pz/burn.PIXELS**2
    return early.sum()*area, retained.sum()*area


def tile(atlas, index):
    if not 1<=index<burn.GRID**2:
        raise ValueError(index)
    y, x = (i*burn.TILE for i in divmod(index, burn.GRID))
    return atlas.crop((x, y, x+burn.TILE, y+burn.TILE))


def check(kit, ruins, hearth):
    base = Path(__file__).resolve().parent
    old = json.loads((base/'ruin_fire_release.json').read_bytes())
    new = json.loads((base/'hearth_release.json').read_bytes())
    walls = json.loads(burn.checked(ruins/'ruin_fire.json', old['index_sha256']))
    openings = json.loads(burn.checked(hearth/'hearth.json', new['sha256']['hearth.json']))
    if openings['ruin_fire_sha256']!=old['index_sha256'] or walls['r14_manifest']!=burn.SOURCE:
        raise ValueError('Wrong release')

    def atlas(root, pin, name):
        data = burn.checked(root/name, pin['textures'][name])
        return Image.open(BytesIO(data)).getchannel(0)

    active = atlas(hearth, openings, 'T_Streak.png')
    fallen = atlas(ruins, walls, 'T_Lintel.png')
    results = {(h, a): [] for h in (40, 150) for a in (0, 45)}
    for row in json.loads(burn.checked(kit/'manifest.json', burn.SOURCE))['assets']:
        key = row['id']
        if key not in openings['first']:
            continue
        piece = walls['pieces'][key]
        ash = tile(fallen, piece['tile'])
        for level in row['LODs']:
            if level['lod'] not in (1, 2):
                continue
            height = 40 if level['lod']==1 else 150
            tris = burn.surface(burn.checked(kit/level['file'], level['sha256']))
            wall = burn.projected(tris[..., (0, 2)], row['size_m'][0])
            for j, hole in enumerate(piece['openings']):
                hot = tile(active, openings['first'][key]+j)
                for angle in (0, 45):
                    scale = footprint(height, angle)
                    results[height, angle].append(shared_area(wall, hot, ash, hole, scale))
    for view, values in results.items():
        early, shared = verify_overlap(values)
        print(view, len(early), 'smallest shared area px2', round(min(shared), 3),
              'retained', round(sum(shared)/sum(early), 4))


def verify_overlap(values):
    if len(values)!=burn.GRID**2-1:
        raise ValueError('Missing opening')
    early, shared = np.array(values).T
    if not (np.isfinite(values).all() and (shared>=1.).all() and (shared<=early).all()
            and shared.sum()>=.90*early.sum()):
        raise ValueError('Missing or shifted deposit')
    return early, shared


if __name__=='__main__':
    check(*(Path(x) for x in sys.argv[1:]))
