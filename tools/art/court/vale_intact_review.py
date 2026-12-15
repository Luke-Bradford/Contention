"""Build a local comparison of the two exterior treatments and village photos."""
import argparse
from html import escape
import json
from pathlib import Path


def review(folder, refs):
    if not (folder/'intact.json').is_file():
        raise FileNotFoundError(folder/'intact.json')
    photos = {r['id']: r for r in json.loads((refs/'credits.json').read_bytes())}
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    for shot, photo in [('plots-40', 'town-1'), ('village-150', 'village-1')]:
        for where in [folder/'preview', folder.parent/'buildings-full']:
            if not (where/(shot+'.png')).is_file():
                raise FileNotFoundError(where/(shot+'.png'))
        row = photos[photo]
        image = (refs/row['photo']).resolve(strict=True)
        if not image.is_relative_to(refs.resolve()) or not image.is_file():
            raise ValueError(photo)
        for field in ('source', 'license_url'):
            if not row[field].startswith('https://'):
                raise ValueError(field)
        values = dict(image=image.as_uri(), author=row['author'], license=row['license'],
                      source=row['source'], rights=row['license_url'])
        for name, value in values.items():
            template = template.replace('@'+shot+'-'+name+'@', escape(value, quote=True))
    (folder/'index.html').write_text(template, encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('refs', type=Path)
    args = parser.parse_args()
    review(args.folder, args.refs)
