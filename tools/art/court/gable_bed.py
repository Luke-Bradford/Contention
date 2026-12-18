"""Derive a shared fire contact surface for all three LODs of each fallen roof."""
import json
import numpy as np

from gable import ROOFS, box, sources
from ruin_burn import SOURCE, checked, surface

N = 64


def heights(tris, piece):
    """Upper envelope in piece space. Vertical triangles have no horizontal support."""
    (cx, cy, _), (dx, dy, _) = box(piece)
    q = (np.arange(N)+.5)/N-.5
    x, y = cx+q*dx, cy+q*dy
    bed = np.full((N, N), -np.inf)
    for p, a, b in tris.astype(float):
        u, v = a-p, b-p
        det = u[0]*v[1]-u[1]*v[0]
        if abs(det) < 1e-10:
            continue
        i, j = np.searchsorted(x, [min(p[0], a[0], b[0]), max(p[0], a[0], b[0])], side='left')
        k, l = np.searchsorted(y, [min(p[1], a[1], b[1]), max(p[1], a[1], b[1])], side='left')
        if i == j or k == l:
            continue
        dx, dy = x[None, i:j]-p[0], y[k:l, None]-p[1]
        s = (dx*v[1]-dy*v[0])/det
        t = (dy*u[0]-dx*u[1])/det
        z = p[2]+s*u[2]+t*v[2]
        top = bed[k:l, i:j]
        np.maximum(top, z, out=top, where=(s >= 0) & (t >= 0) & (s+t <= 1))
    return bed


def profiles(root):
    rows = json.loads(checked(root/'manifest.json', SOURCE))['assets']
    by_id = {r['id']: r for r in rows}
    for piece in ROOFS:
        lods = by_id[piece]['LODs']
        if [m['lod'] for m in lods] != [0, 1, 2]:
            raise ValueError(piece)
        yield piece, np.array([heights(surface(checked(root/m['file'], m['sha256'])), piece) for m in lods])


def contact(lods):
    # Use a common height across LOD changes. Extend the envelope locally over
    # sub-texel cracks. The depth test still cuts the fire at actual timbers.
    if np.isnan(lods).any() or np.isposinf(lods).any():
        raise ValueError('Invalid roof height')
    z = np.median(lods, axis=0)
    if not np.isfinite(z).any():
        raise ValueError('No contact surface')
    while np.isneginf(z).any():
        extended = np.pad(z, 1, constant_values=-np.inf)
        taps = np.lib.stride_tricks.sliding_window_view(extended, (3, 3))
        z = np.where(np.isfinite(z), z, taps.max((2, 3)))
    return np.rint(127*np.clip(z, -1, 1)+128).astype('u1')


def anchors(piece, lods, image):
    (cx, cy, _), (dx, dy, _) = box(piece)
    points = []
    for mirror in (False, True):
        row = []
        for x, y in sources(piece, mirror):
            u, v = N*((x-cx)/dx+.5)-.5, N*((y-cy)/dy+.5)-.5
            i, j = int(u), int(v)
            b = np.array([1-v+j, v-j]) @ image[j:j+2, i:i+2] @ [1-u+i, u-i]
            z = (b-128)/127.
            actual = lods[:, round(v), round(u)]
            if not np.isfinite(actual).all() or max(abs(actual-z)) > .10:
                raise ValueError((piece, x, y, z, actual))
            row.append([round(q, 5) for q in (x, y, z)])
        points.append(row)
    return points


def atlas(root):
    beds = np.zeros((N*2, N*4), 'u1')
    contacts = {}
    for i, (piece, lods) in enumerate(profiles(root)):
        y, x = divmod(i, 4)
        bed = contact(lods)
        beds[y*N:(y+1)*N, x*N:(x+1)*N] = bed
        centre, size = box(piece)
        contacts[piece] = dict(tile=i, centre_m=centre, size_m=size, sources_m=anchors(piece, lods, bed))
    return contacts, beds
