"""Folded panel coordinates. All vectors are in mesh-local Unreal centimetres."""
import numpy as np

from door_geometry import DOORS
from door_mass import vector
from plate_shader import PLANE_CM
from wreck_records import PAIRS

SHAPES = ('whole', 'broken', 'bent')


def check(ok, context):
    if not ok:
        raise ValueError(context)


def corners(files, unit, key, shape):
    pair = np.array(files[f'{unit}_{key}_{shape}_lod0.fbx']['faces_cm']['plate'])
    if key.startswith('pos'):
        pair = pair[:, [0, 2, 1]]
    (a, b, c), (a2, c2, d) = pair
    check(np.allclose([a, c], [a2, c2]) and a[0] < b[0] and d[2] > a[2], key)
    return np.array([a, b, c, d])


def verify(q, faces, name):
    # Match the vertex shader. Only permit complete triangles on the outer sheet.
    a, b, c, d = q
    e = c-a
    v = faces-a
    t = np.cross(e, v)
    lower = t @ np.cross(e, b-a) >= 0
    f = np.where(lower[..., None], b-a, d-a)
    n = np.cross(e, f)
    check(np.isfinite(n).all() and (np.linalg.norm(n, axis=-1) > 1).all(), name)

    def dot(x, y):
        return (x*y).sum(-1)

    height = abs(dot(v, n))/np.linalg.norm(n, axis=-1)
    along = dot(np.cross(v, f), n)/dot(n, n)
    side = dot(t, n)/dot(n, n)
    uv = np.stack([along+lower*side, along+(~lower)*side], axis=-1)
    outside = abs(uv-.5).max(2)-.5
    valid = (outside < .035) & ((height < PLANE_CM) | ((outside > .01) & (height < .55)))
    ok = valid.all(1)
    chart = uv[ok]
    p, r, s = chart.transpose(1, 0, 2)
    area = np.linalg.det(np.stack([r-p, s-p], axis=1))*.5

    covered = abs(area).sum()
    coarse = name.endswith('_lod2.fbx')
    check(np.all(area > 0) if '_neg_' in name else np.all(area < 0), name)
    check(1.08 < covered < 1.10 if coarse else abs(covered-1) < 1e-4, name)
    if name.endswith('.fbx'):
        check(len(area) == 2, name)
    else:
        check(len(area) in (84, 96), name)
    return float(height[ok].max())


def header(table, digests):
    rows = ['// SHA-256 '+name+' '+digest for name, digest in digests]
    rows += ['#pragma once', '#include "plate_scars.h"', 'namespace CourtDoor::Paint', '{']
    for unit in ('adc_ltv', 'edp_ltv'):
        for state in ['', *(label+'_' for label, _ in PAIRS.values())]:
            label = state.rstrip('_') or 'driving'
            rows.append(f'inline constexpr Sheets {unit}_{label}{{{{')
            for key in DOORS:
                rows.append('    {')
                for shape in SHAPES:
                    q = table[f'SM_{unit}_{state}{key}_{shape}']
                    rows.append('        {'+', '.join(map(vector, q))+'},')
                rows.append('    },')
            rows.append('}};')
    return '\n'.join(rows+['}', ''])


def rotation(source, mounts):
    """Map hinge offsets to a posed Wreck13 mesh, without moving its pivot."""
    source = np.asarray(source)
    dest = np.asarray(mounts)
    for points in (source, dest):
        check(points.shape == (4, 3) and np.isfinite(points).all(), 'Bad hinge coordinates')
    x = source-source.mean(0)
    y = dest-dest.mean(0)
    u, s, vt = np.linalg.svd(x.T@y)
    rot = u @ np.diag([1., 1., np.linalg.det(u@vt)]) @ vt
    check(s[1] > 1 and np.allclose(x@rot, y, rtol=0, atol=.001), 'Hinges moved')
    return rot
