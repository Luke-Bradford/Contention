"""Publish a private, lazy-loading review after verifying the kit and rendered media."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile

from bodywork_rules import END, FPS, validate

HERE = Path(__file__).resolve().parent
FRAMES = (1, 22, 42, 58, 75, END)


def encode(root, ffmpeg):
    dest = root/'review'
    dest.mkdir(exist_ok=False)

    def run(*args):
        subprocess.run([ffmpeg, '-nostdin', '-loglevel', 'error', '-n', *args], check=True)

    for i in range(1, END+1):
        if not (root/'close'/f'{i:04}.png').is_file():
            raise ValueError(f'Missing inspection frame {i}')
    run('-framerate', str(FPS), '-start_number', '1', '-i', root/'close/%04d.png', '-frames:v', str(END),
        '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-threads', '6', '-movflags', '+faststart',
        '-g', '12', '-an', dest/'truck.mp4')
    for height in (40, 150):
        for f in FRAMES:
            run('-i', root/f'rt{height}'/f'{f:04}.png', '-frames:v', '1', '-c:v', 'libwebp',
                '-quality', '87', dest/f'{height}-{f}.webp')


def publish(root):
    validate(root/'Cab')
    media = {}
    names = ['truck.mp4']+[f'{z}-{f}.webp' for z in (40, 150) for f in FRAMES]
    for name in names:
        raw = (root/'review'/name).read_bytes()
        if (raw[4:8] != b'ftyp' if name.endswith('.mp4') else raw[8:12] != b'WEBP'):
            raise ValueError('Invalid format '+name)
        media[name] = hashlib.sha256(raw).hexdigest()
    if media != json.loads((HERE/'bodywork_review.json').read_bytes()):
        raise ValueError('Wrong review release')
    page = (HERE/'bodywork_review.html').read_text(encoding='utf8')
    if page.count('__MEDIA__') != 1:
        raise ValueError('Missing media placeholder')
    content = page.replace('__MEDIA__', json.dumps(media, sort_keys=True)).encode()
    target = root.parents[2]/'Art/bodywork.html'
    if not (target.parent/'index.html').is_file():
        raise ValueError('Build the art gallery first')
    temp = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix='bodywork-', suffix='.new', delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content)
        temp.replace(target)
        temp = None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(target, hashlib.sha256(content).hexdigest())


if __name__ == '__main__':
    path = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 3:
        encode(path, sys.argv[2])
    else:
        publish(path)
