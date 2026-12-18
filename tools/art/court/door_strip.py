"""Bake a compact first-surface query for the separable doors. Input is in Unreal cm."""
import numpy as np

from door_geometry import DOORS
from door_mass import vector


def cabin(record, rest):
    """Remove the immobilised cabin's rigid transform once, before clipping."""
    axes = np.asarray(record['rotation'], float)
    if (axes.shape != (3, 3) or not np.allclose(axes.T@axes, np.eye(3), atol=1e-6, rtol=0)
            or np.linalg.det(axes) <= 0):
        raise ValueError('Invalid cabin rotation')
    pins = np.asarray([record['pins_cm'][k] for k in DOORS])
    anchors = np.asarray([rest['pins_cm'][k] for k in DOORS])
    delta = pins-anchors@axes.T
    if not np.isfinite(delta).all() or np.abs(delta-delta[0]).max() > .001:
        raise ValueError('Door offsets do not agree')
    return axes, np.where(np.abs(delta[0]) < 1.e-10, 0., delta[0])


def surfaces(triangles, zones, whole):
    """Only the exterior pairs in the original manifest may change a panel."""
    if set(zones) != ({'plate', 'glass'} if whole else {'plate'}):
        raise ValueError('Unexpected panel surface')
    labels = np.full(len(triangles), 'hardware')
    for name, pair in zones.items():
        if np.shape(pair) != (2, 3, 3):
            raise ValueError('Expected a pair of triangles')
        for face in pair:
            match = np.flatnonzero(np.max(np.abs(triangles-face), axis=(1, 2)) < .001)
            if len(match) != 1 or labels[match[0]] != 'hardware':
                raise ValueError('Unresolved face')
            labels[match[0]] = name
    return labels


def groups(points, indices):
    if len(indices) <= 16:
        yield indices
    else:
        axis = np.ptp(points[indices], axis=0).argmax()
        order = indices[np.argsort(points[indices, axis], kind='stable')]
        mid = ((len(order)+15)//16//2)*16
        yield from groups(points, order[:mid])
        yield from groups(points, order[mid:])


def xyz(p):
    return '{'+','.join(f'{v:.8e}f' for v in p)+'}'


def mesh(name, faces, right, labels=None):
    """Keep every triangle touching the selected slab, including occluders."""
    if (not np.isfinite(faces).all() or np.abs(faces).max()>327
            or np.abs(faces[:, :, 1]).max()>=145):
        raise ValueError('Outside profile bounds')
    raw = faces*np.array([1, 1 if right else -1, 1])
    keep = ((raw[:, :, 1].max(1)>=89.99) & (raw[:, :, 2].max(1)>=89.99)
            & (raw[:, :, 2].min(1)<=225.01))
    if not keep.any():
        raise ValueError('Empty profile')
    if labels is None:
        labels = np.full(len(faces), 'hardware')
    elif not keep[labels!='hardware'].all():
        raise ValueError('Missing panel surface')
    q = faces[keep].astype(np.float32)
    labels = labels[keep]
    q[q == 0] = 0.  # Canonicalise signed zero before indexing.
    points, indices = np.unique(q.reshape(-1, 3), axis=0, return_inverse=True)
    if len(points) > 65536:
        raise ValueError('Too many vertices')
    indices = indices.reshape(-1, 3)
    lines = ['inline constexpr Point '+name+'_v[] = {']
    lines.extend('    '+xyz(p)+',' for p in points)
    lines.extend(['};', 'inline constexpr Group '+name+'_g[] = {'])
    for batch in groups(q.mean(axis=1), np.arange(len(q))):
        lo = xyz(q[batch].min((0, 1)))
        hi = xyz(q[batch].max((0, 1)))
        lines.append('    {'+lo+', '+hi+', {')
        for i in batch:
            lines.append('        {'+','.join(map(str, indices[i]))+',Surface::'+labels[i]+'},')
        lines.append('    }},')
    lines.append('};')
    lines.append('inline constexpr Mesh '+name+'{'+name+'_v, '+name+'_g};')
    return lines


def header(manifest, digest, read):
    files = manifest['files']
    mounts = manifest['mounts']
    lines = ['// doors.json SHA-256 '+digest, '#pragma once', '#include "door_contact.h"',
             'namespace CourtDoor::Side', '{']
    lines.append('inline constexpr char sourceDigest[] = "'+digest+'";')
    for unit in ('adc_ltv', 'edp_ltv'):
        rest = mounts[unit+'_intact']
        doors = []
        for i, key in enumerate(DOORS):
            pin = rest['pins_cm'][key]
            skins = []
            for state in ('whole', 'broken', 'bent'):
                name = f'{unit}_{key}_{state}'
                path = name+'_lod0.fbx'
                faces = read(path, files[path])
                zones = surfaces(faces, files[path]['faces_cm'], state=='whole')
                lines.extend(mesh(name, faces+pin, i<2, zones))
                skins.append(name)
            doors.append('{'+vector(pin)+', {'+', '.join(skins)+'}}')
        for pose in ('intact', 'damaged'):
            name = unit+'_'+pose
            axes, origin = cabin(mounts[name], rest)
            path = name+'_carrier_lod0.fbx'
            body = (read(path, files[path])-origin)@axes
            lines.extend(mesh(name+'_right', body, True))
            lines.extend(mesh(name+'_left', body, False))
            lines.append('inline constexpr Kit '+name+'{')
            lines.append('    {'+', '.join(map(vector, axes.T))+'}, '+vector(origin)+',')
            lines.append('    {'+name+'_right, '+name+'_left}, {')
            lines.append('        '+',\n        '.join(doors)+'}};')
    return '\n'.join(lines+['}', ''])
