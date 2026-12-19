"""Run 13 light vehicle bodywork. Faces carry xyz, normal, UV and linear RGBA per corner."""
import numpy as np


DOORS = ('neg_front', 'neg_rear', 'pos_front', 'pos_rear')


def hinge(key):
    # Lower pin, vehicle coordinates in Blender metres. Positive Y is left.
    x = .763 if key.endswith('front') else -.925
    side = 1 if key.startswith('pos') else -1
    return np.array([x-.035, side*1.048, 1.26])


def masks(faces, row):
    """Bound the cuts to this exact triangulation, before posing or joining running gear."""
    if set(row['doors']) != set(DOORS):
        raise ValueError('Incomplete cabin')
    left = np.ones(len(faces), bool)
    parts = {}
    for name in DOORS:
        part = np.zeros_like(left)
        for start, stop in row['doors'][name]:
            if not 0 <= start < stop <= len(left) or not left[start:stop].all():
                raise ValueError(f'Overlapping or invalid interval for {name}')
            part[start:stop] = True
            left[start:stop] = False
        pin = hinge(name)
        p = faces[part, :, :3].reshape(-1, 3)
        lo, hi = p.min(0), p.max(0)
        if (np.min(p[:, 1]*np.sign(pin[1])) <= .78 or hi[0] > pin[0]+.16
                or lo[0] < pin[0]-1.72 or hi[0]-lo[0] < 1.2 or lo[2] < .75 or hi[2] > 2.26):
            raise ValueError(f'Unexpected cut for {name}: {lo} to {hi}')
        parts[name] = part
    return left, parts


def flat(tris):
    """Face normals for the cut edge, inner skin and bent plates."""
    a, b, c = tris[:, :, :3].transpose(1, 0, 2)
    axis = np.cross(b-a, c-a)
    length = np.linalg.norm(axis, axis=1)
    if not (length > 1e-9).all():
        raise ValueError('Collapsed triangle')
    tris[:, :, 3:6] = (axis/length[:, None])[:, None, :]
    return tris


def rim(glass, key, lod):
    """An uneven ring of shards on the rubber seal, UVs interpolated on the actual pane."""
    p = glass[:2].reshape(-1, 12)
    _, ids = np.unique(p[:, :3], axis=0, return_index=True)
    if len(ids) != 4:
        raise ValueError('Expected one window')
    p = p[ids]
    delta = p-p.mean(0)
    p = p[np.argsort(np.arctan2(delta[:, 2], delta[:, 0]))]
    if hinge(key)[1] > 0:
        p = p[::-1]
    centre = p.mean(0)
    pieces = []
    seed = DOORS.index(key)+1
    # Shorter slivers at the top. Leave uninterrupted gaps between clusters.
    n = (13, 7, 3)[lod]
    for edge, (a, b) in enumerate(zip(p, np.roll(p, -1, axis=0))):
        for i in range(n):
            k = edge*n+i+1
            if (7*k+seed) % 11 in (2, 3, 4):
                continue
            x, y = a+(b-a)*i/n, a+(b-a)*(i+1)/n
            tip = x+(y-x)*(.51+.32*np.sin(k*4+seed))
            tip += (centre-tip)*(.09+.23*np.cos(k*1.71+seed)**2)
            tip[1] += .009*np.sin(k*5+seed)
            tip[8:11] = np.minimum(1., tip[8:11]*(.53+1.45*np.cos(k)**2))
            pieces.append([x, y, tip])
    return flat(np.asarray(pieces))


def panels(faces, mask, row, key, lod):
    """Preserve the entire outer door until broken. Back the thin window frame for tumbling."""
    a, b = row['glazing'][key]
    if not 16 <= a < b <= len(faces) or b-a != (4 if lod == 0 else 2) or not mask[a-16:b].all():
        raise ValueError(key)
    glass = faces[a:b]
    if np.ptp(glass[:, :, 2]) < .3 or np.ptp(glass[:, :, 0]) < .75:
        raise ValueError('Wrong glazing')
    frame = faces[a-16:a]
    inner = frame[:, ::-1].copy()
    inner[:, :, 8:11] *= .44
    # Reversed winding shades the cabin-facing surface even with a single-sided material.
    inner[:, :, 3:6] *= -1
    whole = np.concatenate((faces[mask], inner))
    metal = mask.copy()
    metal[a:b] = False
    teeth = rim(glass, key, lod)
    broken = np.concatenate((faces[metal], inner, teeth, flat(teeth[:, ::-1].copy())))
    pin = hinge(key)
    for block in (whole, broken):
        block[:, :, :3] -= pin
    # Pull the free edge away from the sill, drop the latch and twist the upper frame.
    # A dead band around the pin keeps both hinge tubes seated.
    bent = broken.copy()
    x, y, z = bent[:, :, :3].transpose(2, 0, 1)
    t = np.clip((-x-.09)/1.45, 0, 1)
    high = np.clip(z-.29, 0., 1.)
    y += np.sign(pin[1])*t*(.145+.35*high)
    z -= t*(.103+.21*high)
    x += .094*t*high
    bent[:, :, 8:11] *= (1.-.46*t)[:, :, None]
    return {'whole': whole, 'broken': broken, 'bent': flat(bent)}


def surfaces(faces, key, glazed):
    """The broad exterior plate and glass triangles in hinge space, for cosmetic contact."""
    # Exclude bevels, badges, struts and the rear cap by projected area and winding.
    tri = faces[:, :, :3]
    a, b, c = tri.transpose(1, 0, 2)
    outside = np.cross(b-a, c-a)[:, 1]*np.sign(hinge(key)[1])
    low = tri[:, :, 2].max(axis=1) < .45
    parts = {'plate': tri[low & (outside > .45)]}
    if glazed:
        parts['glass'] = tri[(tri[:, :, 2].min(axis=1) > .5) & (outside > .2)]
    if any(len(group) != 2 for group in parts.values()):
        raise ValueError(f'Unexpected contact triangles on {key}')
    return parts


def check_assembly(actual, carrier, whole, motion, original):
    """Reopened FBX in metres. Whole panels are contiguous after the cabin cut."""
    if (len(actual) != len(carrier)+len(whole) or not len(whole) or not len(carrier)
            or motion.shape != original.shape or not len(motion)
            or not np.allclose(motion, original, rtol=0, atol=1.e-6)):
        raise ValueError('Different face count or wheel channels')
    # The importer preserves polygon order. Wheel meshes may precede
    # or follow the cabin. Find where the four panels were inserted.
    tol = 1.e-5
    difference = np.max(np.abs(actual[:len(carrier)]-carrier), axis=(1, 2))
    changed = np.flatnonzero(difference > tol)
    start = int(changed[0]) if len(changed) else len(carrier)
    expected = np.concatenate([carrier[:start], whole, carrier[start:]])
    error = np.max(np.abs(actual-expected))
    if not error <= tol:
        raise ValueError('Door or carrier mismatch')
    return float(error)
