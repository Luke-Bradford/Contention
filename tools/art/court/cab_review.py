"""Encode local camera plates and publish two verified outcomes as one private review."""
from contextlib import ExitStack, suppress
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfileobj
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

from bodywork_review import FRAMES
from bodywork_rules import FPS, validate
from cab_fire import FINISH, RECT

HERE = Path(__file__).resolve().parent
TILES = {40: 'tile40', 150: 'region150'}
COLD = {'truck.mp4'} | {f'{z}-{f}.webp' for z in RECT for f in FRAMES}
HOT = {f'{camera}.{ext}' for camera in ('close', '40', '150') for ext in ('mp4', 'webp')}


def discard_empty(dest):
    # Another process may have populated this directory. Leave its files
    # alone and let the original encode or copy error reach the caller.
    with suppress(OSError):
        dest.rmdir()


def encode(root, ffmpeg, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=dest.parent, prefix='encode-') as folder:
        stage = Path(folder)/'review'
        encode_files(root, ffmpeg, stage)
        hashes(stage, HOT)
        # mkdir reserves the release atomically even if another encoder
        # finished in the meantime. Never replace a directory on POSIX.
        with ExitStack() as rollback:
            dest.mkdir()
            rollback.callback(discard_empty, dest)
            for name in sorted(HOT):
                output = dest/name
                with (stage/name).open('rb') as source, output.open('xb') as stream:
                    rollback.callback(output.unlink, missing_ok=True)
                    copyfileobj(source, stream)
            rollback.pop_all()


def encode_files(root, ffmpeg, dest):
    from PIL import Image

    def check(path, size):
        with Image.open(path) as image:
            if image.size != size:
                raise ValueError(f'Wrong dimensions {path}')
            image.verify()

    def run(*args):
        subprocess.run([ffmpeg, '-nostdin', '-loglevel', 'error', '-n', *args], check=True)

    # Validate every input first. Never encode a last-frame hold over a gap.
    for i in range(1, FINISH+1):
        for height, (_, _, w, h) in RECT.items():
            check(root/TILES[height]/f'{i:04}.png', (w, h))
        check(root/'close'/f'{i:04}.png', (1280, 720))
    for height in RECT:
        for i in (1, FINISH+1):
            check(root/f'rt{height}'/f'{i:04}.png', (1920, 1080))
    check(root/'close'/f'{FINISH+1:04}.png', (1280, 720))
    dest.mkdir(exist_ok=False)
    movie = ['-frames:v', str(FINISH), '-c:v', 'libx264', '-crf', '19', '-pix_fmt', 'yuv420p',
             '-threads', '6', '-movflags', '+faststart', '-g', '72', '-an']
    frames = ['-framerate', str(FPS), '-start_number', '1', '-i']
    run(*frames, root/'close/%04d.png', *movie, dest/'close.mp4')
    for height, (x, y, _, _) in RECT.items():
        run('-loop', '1', '-framerate', str(FPS), '-i', root/f'rt{height}/0001.png',
            *frames, root/TILES[height]/'%04d.png', '-filter_complex',
            f'[0][1]overlay=x={x}:y={y}:shortest=1:format=rgb', *movie, dest/f'{height}.mp4')
    for view, source in [('close', 'close'), ('40', 'rt40'), ('150', 'rt150')]:
        run('-i', root/source/f'{FINISH+1:04}.png', '-frames:v', '1', '-c:v', 'libwebp',
            '-quality', '91', dest/f'{view}.webp')


def hashes(directory, names):
    result = {}
    for name in sorted(names):
        try:
            raw = (directory/name).read_bytes()
        except FileNotFoundError as exc:
            raise ValueError(f'Incomplete release at {directory}, missing {name}') from exc
        if (raw[4:8] != b'ftyp' if name.endswith('.mp4') else raw[:4] != b'RIFF' or raw[8:12] != b'WEBP'):
            raise ValueError('Invalid media '+name)
        result[name] = sha256(raw).hexdigest()
    return result


def check_mesh(record, name):
    kit = json.loads((HERE/'bodywork.json').read_bytes())
    if (record.get('unit') != kit['unit'] or record.get('front') != kit['front']
            or record.get('body_sha256') != kit['parts']['crushed']['sha256']
            or record.get('presentation_only') is not True):
        raise ValueError('Wrong bodywork mesh for '+name)


def check_smoke(root):
    folder = root/'Rising'
    record = json.loads((HERE/'cab_smoke.json').read_bytes())
    check_mesh(record, 'cab_smoke')
    if json.loads((folder/'cab_smoke.json').read_bytes()) != record:
        raise ValueError('Wrong smoke revision')
    for filename, digest in record['sha256'].items():
        if sha256((folder/filename).read_bytes()).hexdigest() != digest:
            raise ValueError('Wrong texture '+filename)


def check_assets(root):
    check_smoke(root)
    for record, folder, key in [('cab_fire', 'Assets', 'decal'), ('cab_loop', 'Loop', None)]:
        name = record+'.json'
        expected = json.loads((HERE/name).read_bytes())
        check_mesh(expected, name)
        if json.loads((root/folder/name).read_bytes()) != expected:
            raise ValueError('Wrong revision '+name)
        texture = expected[key] if key else expected
        filename = texture['file' if key else 'texture']
        if sha256((root/folder/filename).read_bytes()).hexdigest() != texture['sha256']:
            raise ValueError('Wrong texture '+filename)


def publish(root):
    root = root.resolve()
    if root.parts[-3:] != ('Court', 'Organic', 'CabFire'):
        raise ValueError('Expected the pinned Court/Organic/CabFire directory')
    site = root.parent.parent.parent/'Art'
    if site.resolve() != site or not (site/'index.html').is_file():
        raise ValueError('Build the local art gallery first')
    cold = root.parent/'Bodywork'
    validate(cold/'Cab')
    check_assets(root)
    page = (HERE/'cab_review.html').read_text(encoding='utf8')
    for token, record, source, names in [('__MEDIA__', 'bodywork_review', cold, COLD),
                                         ('__FIRE__', 'cab_review', root, HOT)]:
        media = hashes(source/'review', names)
        if media != json.loads((HERE/(record+'.json')).read_bytes()):
            raise ValueError('Wrong media release '+record)
        if page.count(token) != 1:
            raise ValueError('Wrong page template '+token)
        page = page.replace(token, json.dumps(media, sort_keys=True))
    content = page.encode()
    target = site/'cab-fire.html'
    temp = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix='cab-', suffix='.new', delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content)
        temp.replace(target)
        temp = None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(target, sha256(content).hexdigest())


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        raise SystemExit('cab_review.py CAB_FIRE_ROOT [FFMPEG]')
    path = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3:
        encode(path, sys.argv[2], path/'review')
    else:
        publish(path)
