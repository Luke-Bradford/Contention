"""Preflight for the complete run 13 wreck set, shared by tests and Unreal Python."""
import hashlib
import json
import math

MIN_MOUNT_SEPARATION_CM = 1.0

PAIRS = {'intact': ('burnt', 'seated'), 'damaged': ('disabled', 'disabled_seated'),
         'knocked_out': ('turret_off', 'detached')}
UNITS = [f'{f}_{u}' for f in ('adc', 'edp') for u in ('apc', 'ifv', 'ltv', 'mbt')]


def point(p):
    if not (isinstance(p, list) and len(p) == 3 and
            all(type(x) in (int, float) and math.isfinite(x) and abs(x) < 15 for x in p)):
        raise ValueError(f'Invalid ring or mount {p}')
    return p


def socket_cm(row):
    x, y, z = point(row['turret_ring_m'])
    return 100*x, -100*y, 100*z


def pair(body, turret):
    a, b = point(body['turret_ring_m']), point(turret['turret_ring_m'])
    origin = point(turret['mount_m'])
    if body['state'] == 'turret_off':
        if math.dist(point(body['separation_m']), origin) > .0001:
            raise ValueError('Throw origin differs between pieces')
    elif any(b):
        raise ValueError('Seated turret origin off ring')
    if math.dist(a, [x+y for x, y in zip(b, origin)]) > .0001:
        raise ValueError('Ring does not line up')


def records(root, read_record):
    manifest = json.loads((root/'wrecks.json').read_bytes())
    expected = {f'SM_{unit}_{part}' for unit in UNITS for parts in PAIRS.values() for part in parts}
    if not isinstance(manifest, dict) or set(manifest) != expected:
        raise ValueError('Missing or unexpected vehicle entries')
    result = {}
    for unit in UNITS:
        for state, parts in PAIRS.items():
            rows = []
            for part in parts:
                name = f'SM_{unit}_{part}'
                meta = manifest[name]
                path = root/'Vehicles'/f'{name}.json'
                if (meta['source'] != f'assets/{unit}/{state}_lod0.glb' or
                        hashlib.sha256(path.read_bytes()).hexdigest() != meta['record_sha256']):
                    raise ValueError(f'Source or sidecar changed for {name}')
                row = read_record(str(path))
                if (row['name'] != name or row['state'] != part or row['unit'] != unit or
                        row['slots'] != ['BurntSteel'] or
                        hashlib.sha256(path.with_suffix('.fbx').read_bytes()).hexdigest() != row['sha256']):
                    raise ValueError(f'Mesh or identity changed for {name}')
                result[name] = row
                rows.append(row)
            pair(*rows)
    return result


DOORS = ('neg_front', 'neg_rear', 'pos_front', 'pos_rear')
SHAPES = ('whole', 'broken', 'bent')


def split_records(root, bodies, read_record):
    """Return the six wreck carriers and 72 panels, with four local mounts on each carrier."""
    index = json.loads((root/'wreck_doors.json').read_bytes())
    names = [f'SM_{unit}_{lower}' for unit in UNITS if unit.endswith('_ltv') for lower, _ in PAIRS.values()]
    labels = ['carrier', *(key+'_'+shape for key in DOORS for shape in SHAPES)]
    if not isinstance(index, dict) or set(index) != {base+'_'+label for base in names for label in labels}:
        raise ValueError('Incomplete or unexpected wreck door set')
    result = {}
    for base in names:
        source = bodies[base]
        for suffix in labels:
            name = base+'_'+suffix
            path = root/'Vehicles'/f'{name}.json'
            if hashlib.sha256(path.read_bytes()).hexdigest() != index[name]:
                raise ValueError('Changed panel record '+name)
            row = read_record(str(path))
            if (row['name'] != name or row['unit'] != source['unit'] or row['state'] != source['state']
                    or row['slots'] != ['BurntSteel']
                    or hashlib.sha256(path.with_suffix('.fbx').read_bytes()).hexdigest() != row['sha256']):
                raise ValueError('Wrong wreck or mesh '+name)
            result[name] = row
        carrier = result[base+'_carrier']
        if any(carrier.get(k) != source.get(k) for k in ('turret_ring_m', 'attach_m', 'separation_m')):
            raise ValueError('Carrier sockets changed on '+base)
        mounts = {}
        for key in DOORS:
            poses = [point(result[f'{base}_{key}_{shape}']['mount_m']) for shape in SHAPES]
            if not all(p == poses[0] for p in poses):
                raise ValueError(f'Panel variants disagree on {base} {key}')
            x, y, z = poses[0]
            mounts['Door_'+key] = (x*100, -y*100, z*100)
        pins = list(mounts.values())
        if any(math.dist(a, b) < MIN_MOUNT_SEPARATION_CM for i, a in enumerate(pins) for b in pins[:i]):
            raise ValueError(f'Overlapping mounts within {MIN_MOUNT_SEPARATION_CM:g} cm on {base}')
        carrier['panel_sockets_cm'] = mounts
    return result
