"""Check fire anchors by direct triangle distance, then measure the mask over surviving masonry."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import ruin_burn as burn


RECESS_M = .05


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


def roots(opening):
    """Local XZ in metres for the centre, smoke origin and ground-pivot flame origin."""
    x, z = opening['xz_m']
    rise = .25*min(opening['span_m'])
    return ((x, z), (x, z+rise), (x, z-rise))


def footprint(height, angle):
    """Approximate screen pixels per metre at ground focus at the stock 1920 px framing."""
    low, high, p, q = (12, 90, 28, 50) if height <= 90 else (90, 1500, 50, 82)
    pitch = np.radians(p+(q-p)*burn.smooth(0, 1, np.log(height/low)/np.log(high/low)))
    scale = 960/np.tan(np.radians(25))*np.sin(pitch)/height
    return scale*np.cos(np.radians(angle)), scale*np.cos(pitch)


def sightlines():
    """Directions from a straight, unscaled wall to each test camera at ground focus."""
    for height in (40, 150):
        px, pz = footprint(height, 0)
        slope = np.tan(np.arccos(pz/px))
        for yaw in np.radians([-45, 0, 45]):
            yield np.array([np.sin(yaw), np.cos(yaw), slope])


def occluded(surface, xz, direction):
    """Two-sided ray test towards the camera from just inside the exterior face."""
    a = surface[:, 0]
    e1, e2 = surface[:, 1]-a, surface[:, 2]-a
    s = (xz[0], -RECESS_M, xz[1])-a
    p = np.cross(direction, e2)
    q = np.cross(s, e1)
    det = np.sum(e1*p, axis=1)
    valid = np.abs(det) > 1e-10
    det = np.where(valid, det, 1.)
    u = np.sum(s*p, axis=1)/det
    v = np.sum(q*direction, axis=1)/det
    t = np.sum(e2*q, axis=1)/det
    return bool(np.any(valid & (u >= 0) & (v >= 0) & (u+v <= 1) & (t >= 0)))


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
    distances, fixed = [], set()
    directions = list(sightlines())
    sight_count = 0
    keys = sorted(a['id'] for a in source['assets'] if a['kind'] in ('wall', 'breach'))
    if sorted(doc['pieces']) != keys:
        raise ValueError('Missing wall')
    for a in source['assets']:
        row = doc['pieces'].get(a['id'])
        if row is None:
            continue
        if row['tile'] != keys.index(a['id'])+1:
            raise ValueError(a['id'])
        top, left = (n*burn.TILE for n in divmod(row['tile'], burn.GRID))
        tile = red.crop((left, top, left+burn.TILE, top+burn.TILE))
        if bool(tile.getbbox()) != bool(row['openings']):
            raise ValueError('Unexpected soot on blank piece or empty mask')
        for level in a['LODs']:
            surface = burn.surface(burn.checked(root/level['file'], level['sha256']))
            tris = surface[..., (0, 2)]
            front = surface[surface[:, :, 1].max(axis=1) >= -RECESS_M]
            mask = burn.projected(tris, a['size_m'][0])
            for index, h in enumerate(row['openings']):
                origins = roots(h)
                distances.append([clearance(tris, point) for point in origins])
                for origin in origins[1:]:
                    for direction in directions:
                        if occluded(front, origin, direction):
                            raise ValueError(f"Hidden root on {a['id']} LOD{level['lod']} at {origin}")
                        sight_count += 1
                x, z = h['xz_m']
                if clearance(tris, (x, z+.60)) < 1e-6:
                    fixed.add((a['id'], index))
                for camera, areas in results.items():
                    if level['lod'] == (1 if camera[0] == 40 else 2):
                        areas.append(exposure(mask, tile, h, *footprint(*camera)))
    if len(distances) != 765 or not np.isfinite(distances).all() or np.min(distances) < .06:
        raise ValueError('Missing or blocked anchor')
    print(len(distances), 'rays each, minimum centre, smoke, flame clearance in m',
          np.round(np.min(distances, axis=0), 4))
    print(len(fixed), 'openings blocked in at least one LOD if smoke uses a fixed 60 cm rise')
    print(sight_count, 'unobstructed sightlines to smoke and flame origins')
    for key, areas in results.items():
        if len(areas) != 255 or min(areas) < 1:
            raise ValueError(f'Lost soot over a lintel at {key}')
        print(key, 'projected soot area in px^2 min, median, max', np.round(np.percentile(areas, [0, 50, 100]), 2),
              'under 1 px^2', sum(x < 1 for x in areas))


def check_packages(out, project):
    """Verify the actual staged delivery and its dependencies, separate from a source rebake."""
    release = json.loads(Path(__file__).with_name('ruin_fire_release.json').read_bytes())
    for field, base, count in (('install_sha256', out, 8), ('dependency_sha256', project, 9)):
        entries = release[field]
        if len(entries) != count:
            raise ValueError(f'Incomplete release {field}')
        for path, pin in entries.items():
            checked_path = base/path
            if not checked_path.resolve().is_relative_to(base.resolve()):
                raise ValueError(path)
            burn.checked(checked_path, pin)
        print(field, count, 'verified')


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit('ruin_fire_check.py KIT BAKE [PROJECT_FOR_PACKAGE_CHECK]')
    check(Path(sys.argv[1]), Path(sys.argv[2]))
    if len(sys.argv) == 4:
        check_packages(Path(sys.argv[2]), Path(sys.argv[3]))
