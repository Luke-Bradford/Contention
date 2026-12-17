"""Check the emitted single-mesh Blender GLBs in the placement frame."""
import json
import struct

import numpy as np

MODELS = [(f, 'gpmg', s, 'grip' if s == 'carried' else 'ground')
          for f in ('adc', 'edp') for s in ('carried', 'deployed')] + [
    ('edp', 'atgm_command', 'carried', 'pack'),
    ('edp', 'atgm_command', 'deployed', 'ground'),
    ('adc', 'atgm_light', 'carried', 'shoulder'),
]


def geometry(data):
    magic, version, length, n, tag = struct.unpack_from('<4sIII4s', data)
    if (magic, version, length, tag) != (b'glTF', 2, len(data), b'JSON'):
        raise ValueError('Bad GLB')
    meta = json.loads(data[20:20+n])
    size, tag = struct.unpack_from('<I4s', data, 20+n)
    if tag != b'BIN\0' or size+28+n != length or meta.get('images') or meta.get('skins'):
        raise ValueError('Expected an untextured static payload')
    node, = meta['nodes']
    if node.get('mesh') != 0 or set(node) - {'name', 'mesh'}:
        raise ValueError('Expected an identity node')
    part, = meta['meshes'][0]['primitives']
    if (part.get('mode', 4) != 4 or meta['materials'][part['material']]['name'] != 'Kit'
            or not {'TEXCOORD_0', 'NORMAL', 'POSITION'}.issubset(part['attributes'])):
        raise ValueError('Expected triangles with Kit attributes')

    def read(i, shape):
        acc = meta['accessors'][i]
        view = meta['bufferViews'][acc['bufferView']]
        t = acc['componentType']
        if acc['type'] != shape or ('byteStride' in view or view.get('buffer', 0)):
            raise ValueError('Expected packed attributes')
        channels = {'VEC2': 2, 'VEC3': 3, 'SCALAR': 1}[shape]
        dtype = {5123: '<u2', 5125: '<u4'}[t] if channels == 1 else {5126: '<f4'}[t]
        start = 28+n+view.get('byteOffset', 0)+acc.get('byteOffset', 0)
        result = np.frombuffer(data, dtype, count=acc['count']*channels, offset=start)
        if not np.isfinite(result).all():
            raise ValueError('Non-finite attribute')
        return result.reshape(-1, channels)

    p = read(part['attributes']['POSITION'], 'VEC3')
    uv = read(part['attributes']['TEXCOORD_0'], 'VEC2')
    normals = read(part['attributes']['NORMAL'], 'VEC3')
    tri = read(part['indices'], 'SCALAR').reshape(-1, 3)
    if (len(uv) != len(p) or len(normals) != len(p) or tri.max() >= len(p)
            or uv.min() < 0 or uv.max() > 1):
        raise ValueError('Invalid mesh arrays')
    if len(np.unique(tri)) != len(p):
        raise ValueError('Unreferenced geometry')
    a, b, c = p[tri].transpose(1, 0, 2)
    if np.any(np.linalg.norm(np.cross(b-a, c-a), axis=1) < 1.e-10):
        raise ValueError('Degenerate triangles')
    return p[:, [0, 2, 1]]*[1, -1, 1], tri


def inspect(data, state, kind, lod, attachments):
    p, tri = geometry(data)
    if len(tri) > (6500, 2400, 600)[lod]:
        raise ValueError(f'LOD{lod} over budget at {len(tri)}')
    lo, hi = p.min(0), p.max(0)
    if not (.75 < hi[0]-lo[0] < 1.5 and np.all(hi-lo > .045)):
        raise ValueError('Scale')
    muzzle = np.array(attachments['muzzle'])
    if (muzzle.shape != (3,) or not np.isfinite(muzzle).all() or
            np.linalg.norm(p-muzzle, axis=1).min() > .063 or abs(hi[0]-muzzle[0]) > .06):
        raise ValueError(f'Check muzzle {muzzle} against {hi}')
    if state == 'deployed':
        if abs(lo[2]) > .0002:
            raise ValueError(f'Ground pivot {lo}')
        feet = p[p[:, 2] < .0002]
        if kind == 'gpmg':
            if (np.ptp(feet[feet[:, 0] > .4, 1]) < .38 or
                    not (feet[:, 1] > .33).any() or hi[2] < .36):
                raise ValueError('Missing bipod or tin')
        elif np.ptp(feet[:, 1]) < .74 or np.ptp(feet[:, 0]) < .76 or hi[2] < .8:
            raise ValueError('Missing tripod')
    return dict(triangles=len(tri), bounds_m=np.round([lo, hi], 6).tolist())
