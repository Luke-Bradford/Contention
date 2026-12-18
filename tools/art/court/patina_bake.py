"""Match Run 13 authored plate triangles through pose changes, before wreck subdivision."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

# Column vectors in UE centimetres. Wreck13 has an extra quarter turn.
KIT = np.array([[0., -1., 0., 0.], [1., 0., 0., 0.], [0., 0., 1., 0.], [0., 0., 0., 1.]])
PARTS = ('Hull', 'Turret', 'Gun')
STATES = ('burnt', 'disabled', 'turret_off')


def checked(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha:
        raise ValueError(path)
    return data


def shift(cm):
    m = np.eye(4)
    m[:3, 3] = cm
    return m


def pose(node):
    x, y, z, w = node.get('rotation', (0, 0, 0, 1))
    skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    rot = np.eye(3)+2*skew@(w*np.eye(3)+skew)
    if 'matrix' in node or 'scale' in node or not np.allclose(rot.T@rot, np.eye(3), atol=1e-6):
        raise ValueError(node)
    m = shift(np.array(node['translation'])[[0, 2, 1]]*100)
    m[:3, :3] = rot[[0, 2, 1]][:, [0, 2, 1]]
    return m


def authored(blob, detached=None):
    size, = struct.unpack_from('<I', blob, 12)
    doc = json.loads(blob[20:20+size])
    data = memoryview(blob)[28+size:]
    nodes = {node['name']: node for node in doc['nodes']}

    def stream(i, dtype, width, component):
        a = doc['accessors'][i]
        view = doc['bufferViews'][a['bufferView']]
        if a['componentType']!=component or a['type']!=('VEC3' if width==3 else 'SCALAR'):
            raise ValueError(a)
        start = view.get('byteOffset', 0)+a.get('byteOffset', 0)
        step = np.dtype(dtype).itemsize
        return np.ndarray((a['count'], width), dtype, data, start, (view.get('byteStride', width*step), step))

    def triangles(name):
        prim, = doc['meshes'][nodes[name]['mesh']]['primitives']
        xyz = stream(prim['attributes']['POSITION'], '<f4', 3, 5126)
        ids = stream(prim['indices'], '<u2', 1, 5123)
        return xyz[ids.reshape(-1, 3)][..., [0, 2, 1]].astype(float)*100

    hull = pose(nodes['hull'])
    if detached is None:
        ring = pose(nodes['turret_pivot'])
        top = np.linalg.inv(ring)@hull@ring@pose(nodes['turret_pose'])
    else:
        # Export removes the posed throw and centres the detached mesh on its bounds.
        hull = KIT@hull
        top = shift(detached)@KIT
    return [(hull, triangles('hull')), (top@pose(nodes['turret']), triangles('turret')),
            (top@pose(nodes['weapon']), triangles('weapon'))]


def read_section(data):
    n, count = struct.unpack_from('<II', data)
    vertices = np.frombuffer(data, '<f4', n*3, 8).reshape(-1, 3)
    indices = np.frombuffer(data, '<u4', count, 8+n*12).reshape(-1, 3)
    return vertices.astype(float), indices


def sources(army, wreck, unit):
    rows = json.loads(checked(wreck/'wrecks.json', '46d41b542777818393cb80e9cf1dabe489a48512b155f1b9d58b50f5e9c050b4'))
    name = 'SM_'+unit+'detached'
    record = json.loads(checked(wreck/'Vehicles'/(name+'.json'), rows[name]['record_sha256']))
    socket = np.array(record['turret_ring_m'])*[100., -100., 100.]
    groups = []
    for state in STATES:
        row = rows['SM_'+unit+state]
        groups.append(authored(checked(army/row['source'], row['source_sha256']),
                               socket if state=='turret_off' else None))
    return groups


def masks(groups, state, section):
    """Join render indices to complete source faces, independent of seam duplication and winding."""
    vertices, indices = section
    matrix, triangles = groups[state]
    local = (vertices-matrix[:3, 3])@matrix[:3, :3]
    # The input consists of the same authored float32 positions in three poses.
    # Only the UE round trip needs tolerance. Resolve the unique vertex within
    # 0.002 cm via overlapping bins, rejecting ambiguous matches.
    points, ids = np.unique(np.concatenate([t.reshape(-1, 3) for _, t in groups]), axis=0, return_inverse=True)
    lookup = np.full(len(local), -1)
    for offset in (0., .25, .5, .75):
        def keys(v):
            x, y, z = np.floor(v*50+offset).astype(np.int64).T
            return (x*1000000+y)*1000000+z

        keys_src = keys(points)
        order = np.argsort(keys_src)
        sorted_keys = keys_src[order]
        keys_dst = keys(local)
        lo, hi = np.searchsorted(sorted_keys, keys_dst), np.searchsorted(sorted_keys, keys_dst, 'right')
        for k in range(int((hi-lo).max())):
            rows, = np.where(lo+k<hi)
            candidates = order[lo[rows]+k]
            close = np.max(np.abs(points[candidates]-local[rows]), axis=1)<.002
            rows, candidates = rows[close], candidates[close]
            old = lookup[rows]
            lookup[rows] = np.where((old==-1)|(old==candidates), candidates, -2)
    faces = {}
    cursor = 0
    for i, (_, mesh) in enumerate(groups):
        for key in map(tuple, np.sort(ids.reshape(-1, 3)[cursor:cursor+len(mesh)], axis=1)):
            faces[key] = faces.get(key, 0) | (1<<i)
        cursor += len(mesh)
    flags = [faces.get(key, 0) for key in map(tuple, np.sort(lookup[indices], axis=1))]
    flags = [x if x & (1<<state) else 0 for x in flags]
    # A duplicate must not silently make up for a missed plate.
    mapped = np.sort(lookup[indices[np.asarray(flags)>0]], axis=1)
    start = sum(len(mesh) for _, mesh in groups[:state])
    original = np.sort(ids.reshape(-1, 3)[start:start+len(triangles)], axis=1)
    if Counter(map(tuple, mapped))!=Counter(map(tuple, original)):
        raise ValueError('Incomplete armour section')
    return flags


def cpp_pose(matrix):
    def vec(v):
        return '{'+','.join(f'{x:.12g}' for x in v)+'}'

    return '{'+vec(matrix[:3, 3])+',{'+','.join(map(vec, matrix[:3, :3].T))+'}}'


def bake(army, wreck, mesh, target):
    pins = json.loads(Path(__file__).with_name('steel_release.json').read_bytes())['sha256']
    lines = ['#pragma once', '#include "tank_scars.h"', 'namespace CourtDoor::Steel::Scars {']
    for side in ('adc', 'edp'):
        unit = side+'_mbt_'
        groups = sources(army, wreck, unit)
        names = []
        for i, suffix in enumerate(('', '_Damaged')):
            rows = []
            for j, part in enumerate(PARTS):
                name = unit+part+suffix
                section = read_section(checked(mesh/(name+'.raw'), pins['Mesh/'+name+'.raw']))
                flags = masks([g[j] for g in groups], i, section)
                runs = [(k, value) for k, value in enumerate(flags, 1)
                        if k==len(flags) or value!=flags[k]]
                lines.append('inline constexpr Run '+name+'[] = {')
                for start in range(0, len(runs), 8):
                    lines.append('    '+''.join('{%d,%d},'%r for r in runs[start:start+8]))
                lines.append('};')
                rows.append(name)
            names.append('    {'+', '.join(rows)+'},')
        lines.append('inline constexpr Bank '+side+' = {{')
        for i, prefix in ((0, np.eye(4)), (1, np.eye(4)), (0, KIT), (1, KIT), (2, np.eye(4))):
            lines.append('    {'+', '.join(cpp_pose(prefix@m) for m, _ in groups[i])+'},')
        lines.extend(['}, {', *names, '}};'])
    lines.append('}')
    with target.open('x', encoding='ascii', newline='\n') as f:
        f.write('\n'.join(lines)+'\n')
