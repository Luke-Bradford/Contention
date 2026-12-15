"""Verify the recorded #916 study and build a local three-frame photo comparison."""
import argparse
import hashlib
from html import escape
import json
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
STUDY = json.loads((HERE/'vale_study.json').read_text(encoding='utf-8'))


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def verify(folder, plan):
    raw = plan.read_bytes()
    if (json.loads(raw)['id'] != STUDY['survey']
            or digest(raw) not in (STUDY['map_sha256_crlf'], STUDY['map_sha256_lf'])
            or digest(raw.replace(b'\r\n', b'\n')) != STUDY['map_sha256_lf']):
        raise ValueError('Different Vale map. Recheck the study against the new survey.')
    with ZipFile(folder/'grade.zip') as archive:
        rec = json.loads(archive.read('grade.json'))
        if (digest(archive.read('grade.rg32f')) != STUDY['grade_rg32f_sha256']
                or rec['sha256'] != STUDY['grade_rg32f_sha256']
                or rec['map_sha256'] != STUDY['map_sha256_crlf']):
            raise ValueError('Grade does not match the study')
    for name, sha in STUDY['records_sha256'].items():
        data = (folder/name).read_bytes()
        if digest(data) != sha:
            raise ValueError(name)
        record = json.loads(data)
        if record['map_sha256'] != STUDY['map_sha256_crlf']:
            raise ValueError(name)
        for channel in ('edges', 'parcels', 'albedo', 'substrate'):
            if channel in record:
                file = record[channel]
                if digest((folder/file['file']).read_bytes()) != file['sha256']:
                    raise ValueError(channel)


def gallery(folder, refs):
    credits = json.loads((refs/'credits.json').read_text(encoding='utf-8'))
    photos = {r['id']: r for r in credits}
    labels = []
    for key, (_, photo, _) in STUDY['cameras'].items():
        row = photos[photo]
        path = (refs/row['photo']).resolve(strict=True)
        labels.append(dict(src=path.as_uri(), author=row['author'], license=row['license'],
                           source=row['source'], license_url=row['license_url']))
        for stage in ['before', *STUDY['steps']]:
            if not (folder/stage/(key+'.png')).is_file():
                raise FileNotFoundError(f'{stage}/{key}.png')
    full = [k for k in STUDY['cameras'] if all(
        (folder/(s+'-full')/(k+'.png')).is_file() for s in ('before', 'buildings'))]
    data = json.dumps(dict(shots=STUDY['cameras'], steps=STUDY['steps'], refs=labels, full=full))
    template = (HERE/'vale_review.html').read_text(encoding='utf-8')
    html = template.replace('STUDY_DATA', escape(data, quote=True))
    (folder/'index.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('folder', 'map', 'refs'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    verify(args.folder, args.map)
    gallery(args.folder, args.refs)
