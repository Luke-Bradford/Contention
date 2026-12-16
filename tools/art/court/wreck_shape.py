"""Geometry checks for the single burnt wreck performance study, in local metres."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

NAME = 'SM_adc_mbt_burnt'
SOURCE = '67cb57f7c7c12023a0d3ffab39e0e8f286e75ad0d1d5ecf4abbb46d3a1f6d35e'
META = '8b23fac5c01862f67da71743234b511f30c37bba48d4084823946f9b915bc19f'
VIEWS = tuple(range(0, 360, 45))
LEVELS = {40: (.066, 40000), 150: (.118, 19000)}


def verify(folder, record):
    """Verify the input against the release record before reading geometry."""
    path = folder/(NAME+'.fbx')
    if record['name'] != NAME or record['sha256'] != SOURCE or sha256(path.read_bytes()).hexdigest() != SOURCE:
        raise ValueError('Wrong study mesh')
    if (record['state'], record['unit'], record['front'], record['units'],
            record['slots'], record['triangles']) != ('burnt', 'adc_mbt', '-Y', 'metres', ['BurntSteel'], 637769):
        raise ValueError('Wrong wreck metadata')
    sidecar = (folder/(NAME+'.json')).read_bytes()
    if sha256(sidecar).hexdigest() != META or json.loads(sidecar) != record:
        raise ValueError('Wrong source sidecar')
    return path


def cluster(xyz, faces, paint, step):
    """Average neighbouring vertices and linear paint before simplifying the surface."""
    if not np.isfinite(step) or step <= 0 or not np.isfinite(xyz).all() or not np.isfinite(paint).all():
        raise ValueError('Invalid cluster input')
    cells = np.floor(xyz/step+.5).astype(np.int64)
    ids = np.ravel_multi_index((cells-cells.min(0)).T, np.ptp(cells, axis=0)+1)
    _, group = np.unique(ids, return_inverse=True)
    counts = np.bincount(group)

    def means(values):
        return np.stack([np.bincount(group, a)/counts for a in values.T], axis=1).astype('f')

    # array_mesh removes collapsed and duplicate triangles, then repacks the
    # surviving vertices and generates metre-based UVs on the new triangles.
    points = means(xyz)
    reduced = group[faces]

    def normals(vertices, triangles):
        a, b, c = vertices[triangles].transpose(1, 0, 2)
        return np.cross(b-a, c-a)

    # Keep the original outward side when neighbouring corners move past
    # each other. Give the widest source surface priority at coincident faces.
    before = normals(xyz, faces)
    after = normals(points, reduced)
    flipped = np.sum(before*after, axis=1) < 0
    reduced[flipped] = reduced[flipped, ::-1]
    order = np.argsort(-np.sum(before*before, axis=1), kind='stable')
    return points, reduced[order], means(paint)


def compare(a, b):
    """Compare two first-hit depth buffers. Zero denotes an empty pixel."""
    if a.shape != b.shape or any(not np.isfinite(c).all() or c.min() < 0 for c in (a, b)):
        raise ValueError('Invalid depth data')
    common, covered = (a > 0) & (b > 0), (a > 0) | (b > 0)
    if not common.any():
        raise ValueError('No shared silhouette')
    delta = np.abs(a[common]-b[common])
    return dict(union_px=int(covered.sum()), shared_px=int(common.sum()),
                iou=round(float(common.sum()/covered.sum()), 5),
                depth_p95_m=round(float(np.percentile(delta, 95)), 4))


def report(level, measurements):
    if level not in LEVELS or set(measurements) != set(VIEWS):
        raise ValueError('Missing view')
    near = level == 40
    for angle, hit in measurements.items():
        if (not 0 < hit['shared_px'] <= hit['union_px'] or hit['union_px'] < (1000 if near else 100)
                or not (.98 if near else .97) <= hit['iou'] <= 1.
                or not 0 <= hit['depth_p95_m'] <= (.24 if near else .40)):
            raise ValueError(f'Inspect the {level} m profile at {angle} degrees: {hit}')
    return dict(height_m=level, measurements=measurements)


def validate(folder):
    pins = json.loads(Path(__file__).with_name('wreck_lod.json').read_bytes())
    if json.loads((folder/'wreck_lod.json').read_bytes()) != pins:
        raise ValueError('Wrong LOD study release')
    if pins['source_sha256'] != SOURCE or pins['sidecar_sha256'] != META:
        raise ValueError('Source revision changed')
    if [item['height_m'] for item in pins['levels']] != list(LEVELS):
        raise ValueError('Missing study height')
    for item in pins['levels']:
        record = item['asset']
        height = item['height_m']
        if record['name'] != NAME+'_view'+str(height):
            raise ValueError('Wrong mesh name')
        report(height, {int(a): value for a, value in item['measurements'].items()})
        path = folder/record['name']
        if (json.loads(path.with_suffix('.json').read_bytes()) != record
                or sha256(path.with_suffix('.fbx').read_bytes()).hexdigest() != record['sha256']):
            raise ValueError('Wrong mesh release '+record['name'])


if __name__ == '__main__':
    import sys
    validate(Path(sys.argv[1]))
