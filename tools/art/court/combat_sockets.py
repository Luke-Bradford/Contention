"""Cosmetic socket placement on settled Motorpool art, in model metres."""
import hashlib
import json
import math
from numbers import Real
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np


def roof_sites(group, length, lids):
    """Project preferred art marks onto exposed faces of this particular state."""
    samples = []
    for v, faces, _ in group:
        a, b, c = v[faces].transpose(1, 0, 2)
        with np.errstate(invalid='ignore', over='ignore'):
            normal = np.cross(b-a, c-a)
        # normal.z is the signed XY determinant. Carry the filtered values
        # with their triangles so no discarded face can reach the division.
        det = normal[:, 2]
        keep = np.isfinite(normal).all(axis=1) & (np.abs(det) > .001) & (
            np.abs(det) > np.hypot(normal[:, 0], normal[:, 1]))
        if keep.any():
            samples.append((a[keep], b[keep], c[keep], det[keep]))
    if not samples:
        raise ValueError('No roof geometry')
    a, b, c, det = (np.concatenate(column) for column in zip(*samples))
    ab, ac = b-a, c-a

    def height(x, y):
        dx, dy = x-a[:, 0], y-a[:, 1]
        u = (dx*ac[:, 1]-dy*ac[:, 0])/det
        v = (dy*ab[:, 0]-dx*ab[:, 1])/det
        return np.max(a[:, 2]+u*ab[:, 2]+v*ac[:, 2], initial=-np.inf,
                      where=(u >= 0) & (v >= 0) & (u+v <= 1))

    centres = (a+b+c)/3
    w = np.ptp(centres[:, 0])
    sites = []
    targets = [*lids, (-.13*w, -.16*length), (.11*w, .12*length), (0., -.29*length)]
    for x, y in targets:
        # Prefer the modelled lid. Combined cab and chassis meshes have no
        # named vents. Use broad exterior panels for their visual substitutes.
        z = height(x, y)
        if not np.isfinite(z) or z < .54*centres[:, 2].max():
            d = np.hypot(centres[:, 0]-x, centres[:, 1]-y)
            x, y, _ = centres[np.argmax(centres[:, 2] - 1.1*d)]
            z = height(x, y)
        if (np.isfinite(z) and z > 0 and
                all(np.hypot(x-p[0], y-p[1]) > .35 for p in sites)):
            sites.append(np.round([x, y, z], 4).tolist())
        if len(sites) == 3:
            break
    if len(sites) < 2:
        raise ValueError('Missing distinct visual anchors')
    return sites


def refreshed_record(path, key, state, anchors):
    """Check identity, FBX and existing registration before editing metadata."""
    row = json.loads(path.read_bytes())
    if (row['name'] != path.stem or row['unit'] != key or row['state'] != state or
            row['sha256'] != hashlib.sha256(path.with_suffix('.fbx').read_bytes()).hexdigest()):
        raise ValueError('Stale vehicle '+path.stem)
    for name in ('fire', 'smoke'):
        if row['attach_m'][name] != anchors[name]:
            raise ValueError('Changed geometry '+path.stem)
    row['attach_m']['hatches'] = anchors['hatches']
    validate_anchors(row)
    return row


def validate_anchors(row):
    anchors = row['attach_m']
    if set(anchors) != {'fire', 'smoke', 'hatches'}:
        raise ValueError('Missing anchors')
    sites = anchors['hatches']
    if not isinstance(sites, list) or not 2 <= len(sites) <= 4:
        raise ValueError('Expected two to four hatch points')
    for site in [anchors['fire'], anchors['smoke'], *sites]:
        if not isinstance(site, list) or len(site) != 3 or not all(
                isinstance(v, Real) and not isinstance(v, bool) and math.isfinite(v)
                and x-.001 <= v <= y+.001
                for x, y, v in zip(*row['bounds'], site, strict=True)):
            raise ValueError('Off mesh '+row['unit'])
    if len({tuple(s) for s in sites}) != len(sites):
        raise ValueError('Repeated hatch')


def publish_sockets(root, records, expected):
    """Publish a full Vehicles tree. Keep the previous tree for recovery."""
    live = root/'Vehicles'
    if (not expected or set(records) != {live/(k+'.json') for k in expected}
            or live.is_symlink() or not live.is_dir()):
        raise ValueError('Expected a complete vehicle refresh')
    backup = root/('Vehicles.previous-'+uuid4().hex)
    with TemporaryDirectory(dir=root, prefix='.sockets-') as temp:
        staged = Path(temp)/'Vehicles'
        shutil.copytree(live, staged)
        for path, row in records.items():
            (staged/path.name).write_text(json.dumps(row, indent=2, allow_nan=False)+'\n',
                                          encoding='utf8')
        live.rename(backup)
        try:
            staged.rename(live)
        except BaseException as publish_error:
            try:
                backup.rename(live)
            except OSError as rollback_error:
                raise RuntimeError(
                    f'Vehicle publish failed ({publish_error!r}) and recovery failed '
                    f'({rollback_error!r}). Restore {backup} to {live}.'
                ) from rollback_error
            raise
    return backup
