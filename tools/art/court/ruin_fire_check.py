"""Check fire anchors by direct triangle distance, then measure the mask over surviving masonry."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import ruin_burn as burn


def clearance(tris, xz):
    """Shortest distance from the extrusion line at XZ to any projected triangle, in metres."""
    a = tris.astype(float)
    e = np.roll(a, -1, axis=1)-a
    p = np.asarray(xz)-a
    signed = e[..., 0]*p[..., 1]-e[..., 1]*p[..., 0]
    inside = (signed.min(1) >= 0) | (signed.max(1) <= 0)
    if np.any(inside & (np.abs(signed.sum(1)) > 1e-10)):
        return 0.
    t = (e*p).sum(2)/np.maximum(1.e-16, (e*e).sum(2))
    return float(np.linalg.norm(p-e*np.clip(t, 0, 1)[..., None], axis=2).min())


def footprint(height, angle):
    """Approximate screen pixels per metre at ground focus at the stock 1920 px framing."""
    low, high, p, q = (12, 90, 28, 50) if height <= 90 else (90, 1500, 50, 82)
    pitch = np.radians(p+(q-p)*burn.smooth(0, 1, np.log(height/low)/np.log(high/low)))
    scale = 960/np.tan(np.radians(25))*np.sin(pitch)/height
    return scale*np.cos(np.radians(angle)), scale*np.cos(pitch)


def exposure(mask, tile, h, px, pz):
    """Projected area of strong lintel soot on the actual wall mask, excluding the hole."""
    x, _ = h['xz_m']
    top = h['lintel_m']
    width = h['span_m'][0]
    step = burn.PIXELS
    j, i = np.mgrid[:mask.shape[0], :mask.shape[1]]
    centre = (i+.5)/step
    above = (j+.5)/step
    visible = mask & (np.abs(centre-x) <= width*.5) & (above >= top) & (above < top+.7)
    xpix = np.floor((centre[visible]+.25)/4.5*burn.TILE).astype(int)
    zpix = np.floor((above[visible]+.45)/9.4*burn.TILE).astype(int)
    # A box filter at about one pixel. Evaluate against the selected tile only.
    radius = max(.5, .5*max(burn.TILE/(px*4.5), burn.TILE/(pz*9.4)))
    low = int(min(3, np.ceil(np.log2(2*radius))))
    small = tile.resize((burn.TILE >> low,)*2, Image.Resampling.BOX)
    strength = np.asarray(small)[zpix >> low, xpix >> low]
    return float((strength >= 102).sum()*px*pz/step**2)


def check(root, out):
    source = json.loads(burn.checked(root/'manifest.json', burn.SOURCE))
    release = json.loads(Path(__file__).with_name('ruin_fire_release.json').read_bytes())
    doc = json.loads(burn.checked(out/'ruin_fire.json', release['index_sha256']))
    if doc['r14_manifest'] != burn.SOURCE:
        raise ValueError('Kit mismatch')
    for name in ('T_Lintel.png', 'T_AshGrain.png'):
        burn.checked(out/name, doc['textures'][name])
    red = Image.open(out/'T_Lintel.png').getchannel(0)
    results = {(h, a): [] for h in (40, 150) for a in (0, 45)}
    distances = []
    keys = sorted(a['id'] for a in source['assets'] if a['kind'] in ('wall', 'breach'))
    if sorted(doc['pieces']) != keys:
        raise ValueError('Missing wall')
    for a in source['assets']:
        row = doc['pieces'].get(a['id'])
        if row is None:
            continue
        if row['tile'] != keys.index(a['id'])+1:
            raise ValueError(a['id'])
        y, x = (n*burn.TILE for n in divmod(row['tile'], burn.GRID))
        tile = red.crop((x, y, x+burn.TILE, y+burn.TILE))
        if bool(tile.getbbox()) != bool(row['openings']):
            raise ValueError('Unexpected soot on blank piece or empty mask')
        for level in a['LODs']:
            tris = burn.triangles(burn.checked(root/level['file'], level['sha256']))
            mask = burn.projected(tris, a['size_m'][0])
            for h in row['openings']:
                distances.append(clearance(tris, h['xz_m']))
                for camera, areas in results.items():
                    if level['lod'] == (1 if camera[0] == 40 else 2):
                        areas.append(exposure(mask, tile, h, *footprint(*camera)))
    if len(distances) != 765 or not np.isfinite(distances).all() or min(distances) < .06:
        raise ValueError(f'Blocked anchor {min(distances, default=0)}')
    print(f'{len(distances)} rays, narrowest clearance {min(distances):.4f} m')
    for key, areas in results.items():
        if len(areas) != 255 or min(areas) < 1:
            raise ValueError(f'Lost soot over a lintel at {key}')
        print(key, 'projected soot area in px^2 min, median, max', np.round(np.percentile(areas, [0, 50, 100]), 2),
              'under 1 px^2', sum(x < 1 for x in areas))


if __name__ == '__main__':
    check(Path(sys.argv[1]), Path(sys.argv[2]))
