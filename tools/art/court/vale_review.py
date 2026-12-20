"""Verify the recorded #916 study and build a local three-frame photo comparison."""
import argparse
import hashlib
from html import escape
import json
from pathlib import Path
from zipfile import ZipFile

from vale_buildings import profile
from vale_map_digest import map_digests

HERE = Path(__file__).resolve().parent
STUDY = json.loads((HERE/'vale_study.json').read_text(encoding='utf-8'))


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def verify_wear(folder, plan):
    """Check the building pass alone, independent of any terrain output."""
    raw = plan.read_bytes()
    world = json.loads(raw)
    if (world['id'] != STUDY['survey']
            or digest(raw) not in (STUDY['map_sha256_crlf'], STUDY['map_sha256_lf'])
            or map_digests(raw)[0] != STUDY['map_sha256_lf']):
        raise ValueError('Different Vale map. Recheck the study against the new survey.')
    wear = json.loads((folder/'wear.json').read_bytes())
    if wear.get('map_sha256') not in (STUDY['map_sha256_crlf'], STUDY['map_sha256_lf']):
        raise ValueError('Unrecognized wear survey')
    names = {r['id'] for r in world.get('features', []) if r.get('type')=='building'}
    if not names or names != set(wear.get('buildings', {})):
        raise ValueError('Mismatched building IDs')
    for name, art in wear['buildings'].items():
        if any(art.get(k) != v for k, v in profile(name).items()):
            raise ValueError(f'Changed controls for {name}')


def verify(folder, plan):
    verify_wear(folder, plan)
    with ZipFile(folder/'grade.zip') as archive:
        rec = json.loads(archive.read('grade.json'))
        if (digest(archive.read('grade.rg32f')) != STUDY['grade_rg32f_sha256']
                or rec.get('sha256') != STUDY['grade_rg32f_sha256']
                or rec.get('map_sha256') != STUDY['map_sha256_crlf']):
            raise ValueError('Grade does not match the study')
    for name, sha in STUDY['records_sha256'].items():
        data = (folder/name).read_bytes()
        if digest(data) != sha:
            raise ValueError(name)
        record = json.loads(data)
        if record.get('map_sha256') != STUDY['map_sha256_crlf']:
            raise ValueError(name)
        for channel in ('edges', 'parcels', 'albedo', 'substrate'):
            if channel in record:
                file = record[channel]
                if digest((folder/file['file']).read_bytes()) != file['sha256']:
                    raise ValueError(channel)


def gallery(folder, refs, battle=None):
    credits = json.loads((refs/'credits.json').read_text(encoding='utf-8'))
    photos = {r['id']: r for r in credits}
    labels = []
    baselines = {}
    if battle is not None:
        for key in STUDY['battle']:
            shot = battle/(key+'.png')
            if not shot.is_file():
                raise FileNotFoundError(f'Missing Battle capture {shot}')
            baselines[key] = shot.resolve(strict=True).as_uri()
    shots = (STUDY['battle'] if battle is not None else {}) | STUDY['cameras']
    for key, (_, photo, _) in shots.items():
        row = photos[photo]
        path = (refs/row['photo']).resolve(strict=True)
        labels.append(dict(src=path.as_uri(), author=row['author'], license=row['license'],
                           source=row['source'], license_url=row['license_url']))
        for stage in STUDY['steps'] if key in baselines else ['before', *STUDY['steps']]:
            base = folder/'matched' if key in baselines else folder
            frame = base/stage/(key+'.png')
            if not frame.is_file():
                raise FileNotFoundError(frame)
    full = [k for k in STUDY['cameras'] if all(
        (folder/(s+'-full')/(k+'.png')).is_file() for s in ('before', 'buildings'))]
    data = json.dumps(dict(shots=shots, steps=STUDY['steps'], refs=labels, full=full, baselines=baselines))
    template = (HERE/'vale_review.html').read_text(encoding='utf-8')
    html = template.replace('STUDY_DATA', escape(data, quote=True))
    (folder/'index.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('folder', 'map'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--refs', type=Path, help='Also verify and display the full five-step handoff')
    parser.add_argument('--battle', type=Path, help='Include the five original #915 captures')
    args = parser.parse_args()
    if args.battle and not args.refs:
        parser.error('--battle requires --refs')
    if args.refs:
        verify(args.folder, args.map)
        gallery(args.folder, args.refs, args.battle)
        print('Verified the Vale release and built the local comparison')
    else:
        verify_wear(args.folder, args.map)
        print('Verified Vale building controls')
