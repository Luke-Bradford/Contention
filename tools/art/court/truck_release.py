"""Keep the accepted-for-review file list explicit, including the alternate camera pair."""
import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from truck_timing import END, FPS


FILES = ('truck.mp4', 'intact.webp', 'damaged.webp', 'battle.png')
PIN = Path(__file__).with_name('truck_release.json')
BATTLE = 'vd_04_burning.png'


def record(root):
    root = Path(os.path.abspath(root))
    result = {}
    pair = []
    for name in FILES:
        path = root/name
        if path.is_symlink() or path.absolute() != path.resolve():
            raise ValueError('Unexpected linked path '+name)
        try:
            data = path.read_bytes()
        except OSError as error:
            raise ValueError('Missing or unreadable review file '+str(path)) from error
        if name.endswith('.mp4'):
            if data[4:8] != b'ftyp':
                raise ValueError('Invalid truck movie')
        else:
            try:
                with Image.open(BytesIO(data)) as img:
                    expected = ('PNG', (1920, 1080)) if name == 'battle.png' else ('WEBP', (1024, 576))
                    if (img.format, img.size) != expected:
                        raise ValueError('Check format and size of '+name)
                    img.load()
                    if name.endswith('.webp'):
                        pair.append(img.convert('RGB'))
            except OSError as error:
                raise ValueError('Corrupt review image '+str(path)) from error
        result[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if len(pair) != 2:
        raise ValueError('Expected exactly two inspection images')
    # At least 1% of pixels must change by more than twelve luminance levels.
    difference = ImageChops.difference(*pair).convert('L')
    if sum(difference.histogram()[13:])*100 < difference.width*difference.height:
        raise ValueError('Unchanged inspection pair')
    return result


def read_index(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError, UnicodeError) as error:
        raise ValueError('Missing or malformed review index '+str(path)) from error


def review(court):
    root = court/'Organic/TruckDamage'
    if not root.exists():
        return []
    local = read_index(root/'release.json')
    if local != read_index(PIN) or local != record(root):
        raise ValueError('Unverified truck damage review')
    assets = {key.split('.')[0]: '../Court/Organic/TruckDamage/'+key+'?v='+local[key]['sha256'][:16]
              for key in FILES}
    return [dict(key='truck', title='Cargo truck', src=assets.pop('truck'), **assets)]


def publish(frames, shot, destination, encoder):
    destination = Path(os.path.abspath(destination))
    if destination.resolve() != destination:
        raise ValueError('Unexpected linked destination')
    if shot.name != BATTLE or not shot.is_file():
        raise ValueError('Expected the #957 battle capture')
    expected = [frames/f'{i:04}.png' for i in range(1, END+1)]
    if any(not p.is_file() for p in expected):
        raise ValueError('Incomplete truck animation')
    if destination.exists():
        raise FileExistsError(destination)
    # Stage missing parents too. A failed encode leaves no empty review folders.
    parent = next((p for p in destination.parents if p.exists()), None)
    if parent is None or not parent.is_dir():
        raise NotADirectoryError(destination.parent)
    relative = destination.relative_to(parent)
    with TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp)/relative
        stage.mkdir(parents=True)
        encode(frames, shot, stage, encoder)
        target = parent/relative.parts[0]
        if os.path.lexists(target):
            raise FileExistsError(target)
        (Path(tmp)/relative.parts[0]).rename(target)


def encode(frames, shot, destination, encoder):
    cmd = [encoder, '-nostdin', '-n', '-loglevel', 'error', '-xerror', '-framerate', str(FPS),
           '-start_number', '1', '-i', str(frames/'%04d.png'), '-frames:v', str(END),
           '-an', '-c:v', 'libx264', '-threads', '4', '-pix_fmt', 'yuv420p', '-crf', '20',
           '-preset', 'slow', '-movflags', '+faststart', str(destination/'truck.mp4')]
    subprocess.run(cmd, check=True)
    for name in ('intact.webp', 'damaged.webp'):
        shutil.copyfile(frames/name, destination/name)
    shutil.copyfile(shot, destination/'battle.png')
    release = record(destination)
    (destination/'release.json').write_text(json.dumps(release, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('frames', 'shot', 'destination'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--encoder', default='ffmpeg')
    publish(**vars(parser.parse_args()))
