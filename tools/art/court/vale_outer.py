"""Stage the two missing #915 exteriors from the private Homes exports."""
import argparse
import hashlib
import json
import math
from tempfile import TemporaryDirectory
from pathlib import Path
import sys

# The shared importer is in this repository (tools/unreal/asset_import_rules.py).
TOLERANCE_M = .0001

# UV0 repeat in metres, linear base RGB, roughness multiplier, metallic.
SURFACES = {
    'Render': ('Plaster007', 2.715, (.578, .574, .507), .92, 0),
    'Brick': ('Bricks105', 1.265, (.684, .497, .414), .98, 0),
    'Stone': ('Concrete042A', 1.45, (.846, .799, .729), 1, 0),
    'Ash': ('Wood099', 1.73, (.445, .369, .298), .99, 0),
    'Paint': ('Wood098', 1.27, (.182, .327, .346), .87, 0),
    'Sheet': ('Metal064', 2.276, (.412, .425, .414), .95, .57),
    'Iron': ('Metal064', 1.344, (.144, .148, .152), 1, .65),
    'Tile': ('Concrete034', 1.915, (.738, .342, .213), .91, 0),
    'Gap': (None, 1, (.012, .011, .01), .965, 0),
    'Glass': (None, 1, (.028, .035, .041), .21, 0),
}


def checked(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Stale Homes source '+path.name)
    return data


def package(build, vale, output):
    rules = Path(__file__).resolve().parents[2]/'unreal'
    if str(rules) not in sys.path:
        sys.path.insert(0, str(rules))
    from asset_import_rules import check_record

    if output.exists():
        raise FileExistsError(output)
    homes = json.loads((build/'homes.json').read_bytes())
    weather = json.loads((build/'small_weather.json').read_bytes())
    models = json.loads((vale/'layout.json').read_bytes())['models']
    world = json.loads((vale/'maps/brodek_vale/map.json').read_bytes())
    plots = {f['id']: f['polygon'] for f in world['features'] if f.get('type') == 'building'}
    if world.get('id') != 'brodek_vale' or set(plots) != set(models):
        raise ValueError('Wrong Vale layout')
    files = {}
    for key, count in [('village_cottage', 4), ('village_barn', 9)]:
        name = 'SM_'+key
        spec = homes[name]
        rec = json.loads(checked(build/(name+'.json'), spec['record']))
        if (rec['name'] != name or rec['building_id'] != key or rec['plan'] != weather[key]['plan']
                or spec['readback'] != [{}, {}] or not math.dist(rec['pivot_m'], (0, 0, 0)) <= TOLERANCE_M):
            raise ValueError('Check Homes survey '+name)
        x, y = zip(*rec['polygon_map_m'])
        lo, hi = (min(x), min(y)), (max(x), max(y))
        midpoint = [sum(pair)/2 for pair in zip(lo, hi)]
        if not math.dist(midpoint, rec['centroid_map_m']) <= TOLERANCE_M:
            raise ValueError('Off-centre wall line '+name)
        rec['footprint_m'] = [b-a for a, b in zip(lo, hi)]
        rec['vale_plots'] = []
        for plot, model in models.items():
            if model['source'] != key:
                continue
            dx, dy = model['offset']
            translated = [(a+dx, b+dy) for a, b in rec['polygon_map_m']]
            if len(translated) != len(plots[plot]) or not all(
                    math.dist(p, q) <= TOLERANCE_M for p, q in zip(translated, plots[plot])):
                raise ValueError('Different Vale footprint '+plot)
            rec['vale_plots'].append(plot)
        if len(rec['vale_plots']) != count:
            raise ValueError('Unexpected Vale count '+name)
        rec['surfaces'] = {slot: SURFACES[slot] for slot in rec['slots']}
        rec['sha256'] = spec['fbx']
        files[name+'.fbx'] = checked(build/(name+'.fbx'), rec['sha256'])
        rec['masks'] = {}
        for layer in ('Rain', 'Coat'):
            mask = key+'_'+layer+'.png'
            digest = weather[key]['masks'][mask]
            files[mask] = checked(build/mask, digest)
            rec['masks'][mask] = digest
        check_record(rec)
        files[name+'.json'] = (json.dumps(rec, indent=1, allow_nan=False)+'\n').encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)/'ready'
        stage.mkdir()
        for name, payload in files.items():
            (stage/name).write_bytes(payload)
        stage.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('build', 'vale', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    package(args.build, args.vale, args.output)
