"""Physical proxies for run 13 doors. Inputs in Unreal cm, X forward, Y right."""
import numpy as np


def inverse_diagonal(faces, centre):
    """Diagonal inverse inertia per unit mass, integrated over the LOD0 sheet."""
    p = np.asarray(faces, float)-centre
    a, b, c = p.transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(b-a, c-a), axis=1)
    if not np.isfinite(area).all() or area.sum() <= 0:
        raise ValueError('Invalid door area')
    if np.linalg.norm(np.average(p.mean(axis=1), axis=0, weights=area)) > .02:
        raise ValueError('Door centre differs from manifest')
    # Integral of each squared coordinate over a triangle, divided by its area.
    moments = (p.sum(axis=1)**2 + (p*p).sum(axis=1))/12
    mean = np.average(moments, axis=0, weights=area)
    diagonal = mean.sum()-mean
    if not np.isfinite(diagonal).all() or diagonal.min() < 1:
        raise ValueError('Degenerate door')
    return 1/diagonal


def vector(xyz):
    x, y, z = xyz
    return f'{{{x:.10g}, {y:.10g}, {z:.10g}}}'


def profile(centre, faces, hull, key):
    # Blender +Y is left. The exported Unreal panel is flipped across Y.
    side = {'pos_front': -1, 'pos_rear': -1, 'neg_front': 1, 'neg_rear': 1}[key]
    if not 4 <= len(hull) <= 64:
        raise ValueError('Unexpected number of supports')
    inverse = inverse_diagonal(faces, centre)
    offsets = np.asarray(hull)-centre
    if not np.isfinite(offsets).all() or np.linalg.norm(offsets, axis=1).max() >= 200:
        raise ValueError('Invalid hull')
    points = ',\n        '.join(map(vector, sorted(offsets.tolist())))
    return f'{{{vector(centre)}, {vector(inverse)}, {side}, {len(offsets)}, {{\n        {points}\n    }}}}'
