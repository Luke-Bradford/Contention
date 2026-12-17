"""Encode the two locked Vale cameras and a separate, private sound guide."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import wave

import numpy as np
from PIL import Image

from exchange_audio import BEDS, CUTS, RATE, read_bank, stereo
from vale_break import CUE, FPS, LAND, LAST, checked

SIZE = {40: (928, 864), 150: (512, 512)}
COUNT = LAST+FPS  # The last second is a cut to the cold wreck.


def events():
    # Staging only. The gun is outside the frame to the right.
    for i, key in enumerate(('glass', 'mirror', 'door')):
        yield 'reports', i, CUE[key]-3, .41, .56
        yield 'breaks', i, CUE[key], (.58, .54, .77)[i], -.07
    yield 'mirror', 0, LAND['mirror'], .28, .01
    yield 'door', 0, LAND['door'], .5, .02
    yield 'road', 0, LAND['door']+3, .18, .02


def add_clip(track, start, clip):
    """Keep mono or stereo tails inside the film, even on the last frame."""
    if not 0 <= start < len(track):
        raise ValueError(f'Cue {start} outside {len(track)} samples')
    window = track[start:start+len(clip)]
    window += clip[:len(window)]


def mix(bank, height):
    if height not in SIZE:
        raise ValueError('Camera height')
    n = COUNT*RATE//FPS
    t = np.arange(n)/RATE
    pan = 1. if height == 40 else .32
    sound = np.zeros((n, 2))
    add_clip(sound, 0, stereo(bank[BEDS['air']][:n]*.102, 0))
    for group, index, frame, level, side in events():
        clip = bank['802/wav/'+CUTS[group][index]]
        offset = frame*RATE//FPS
        add_clip(sound, offset, stereo(clip*level, pan*side))
    rng = np.random.default_rng(916)
    # Short high transients at fracture and at the actual glass landings.
    for frame in [CUE['glass']]*9+[v for k, v in LAND.items() if k.startswith('chip')]:
        start = frame*RATE//FPS+rng.integers(0, 670)
        times = np.arange(4800)/RATE
        ring = np.sin(2*np.pi*times*rng.uniform(2380, 9410))*np.exp(-rng.uniform(32, 124)*times)
        add_clip(sound, start, stereo(.028*ring, pan*rng.uniform(-.1, .18)))
    raw = rng.standard_normal(n)
    burn = .54*np.convolve(raw, np.ones(150)/150, mode='same')
    burn += .055*np.convolve(raw, np.ones(10)/10, mode='same')
    for start in rng.integers(2*RATE, 5*RATE, 134):
        add_clip(burn, start, rng.uniform(.027, .18)*rng.standard_normal(950)*np.exp(-np.arange(950)/145))
    burn *= np.interp(t, [0, 2, 2.62, 4.88, 5], [0., 0., .35, 1., 0.])
    sound += stereo(burn, -.085*pan)
    dry = sound.copy()
    for delay, level in ((3191, .19), (5790, .094), (9532, .067)):
        add_clip(sound, delay, dry[:, ::-1]*level)
    if height == 150:
        for ch in range(2):
            sound[:, ch] = .65*np.convolve(sound[:, ch], np.ones(6)/6, mode='same')
    fade = np.interp(t, [0, .06, 5.76, 6.], [0., 1., 1., 0.])
    return np.rint(25700*np.tanh(sound*1.7)*fade[:, None]).astype('<i2')


def encode(frames, height, wav, target, ff):
    if target.exists():
        raise FileExistsError(target)
    files = {i: frames/f'{i:03}.png' for i in (0, *range(CUE['glass'], LAST+1))}
    for i, path in files.items():
        size = (1920, 1080) if i in (0, LAST) else SIZE[height]
        with Image.open(path) as img:
            if img.size != size or img.mode != 'RGB':
                raise ValueError(path)
            img.verify()
    # The camera and light are locked. Every moving pixel is rendered in 3D.
    filters = (f"[0:v]split[still][street];[still]trim=end_frame={CUE['glass']},format=rgb24[hold];"
               # Feather only the outer 24 px of static scenery across denoiser boundaries.
               "[1:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':"
               "a='255*min(1,min(min(X,W-1-X),min(Y,H-1-Y))/24)'[region];"
               "[street][region]overlay=(W-w)/2:(H-h)/2:shortest=1:format=rgb,format=rgb24[move];"
               f"[2:v]trim=end_frame={FPS},format=rgb24[cold];"
               "[hold][move][cold]concat=n=3:v=1:a=0[film]")
    rate = str(FPS)
    suffix = '.exe' if sys.platform == 'win32' else ''
    args = [str(ff/('ffmpeg'+suffix)), '-v', 'error', '-n',
            '-loop', '1', '-framerate', rate, '-i', str(files[0]),
            '-f', 'image2pipe', '-framerate', rate, '-c:v', 'png', '-i', 'pipe:0',
            '-loop', '1', '-framerate', rate, '-i', str(files[LAST]), '-i', str(wav),
            '-filter_complex_threads', '2', '-filter_complex', filters, '-map', '[film]', '-map', '3:a',
            '-c:v', 'libx264', '-threads', '5', '-crf', '17', '-g', rate, '-pix_fmt', 'yuv420p',
            '-r', rate, '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', str(target)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as process:
        for i in range(CUE['glass'], LAST):
            process.stdin.write(files[i].read_bytes())
        process.stdin.close()
        if process.wait(timeout=180):
            raise ValueError('Encoder failed')
    info = json.loads(subprocess.check_output([str(ff/('ffprobe'+suffix)), '-v', 'error', '-count_frames',
                                               '-show_streams', '-of', 'json', str(target)]))
    video, audio = info['streams']
    if ((video['width'], video['height']) != (1920, 1080) or video['r_frame_rate'] != rate+'/1'
            or int(video['nb_read_frames']) != COUNT or abs(float(video['duration'])-COUNT/FPS) > .001
            or audio['channels'] != 2 or int(audio['sample_rate']) != RATE
            or abs(float(audio['duration'])-COUNT/FPS) > .023):
        raise ValueError('Unexpected movie')
    print(target.name, target.stat().st_size, sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    folder, work, ff, directory, h = sys.argv[1:]
    checked(Path(folder))
    dest = Path(directory)
    h = int(h)
    guide = mix(read_bank(Path(work)), h)
    path = dest/f'Break{h}.wav'
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((2, 2, RATE, len(guide), 'NONE', ''))
        stream.writeframes(guide.tobytes())
    encode(dest/f'clip{h}', h, path, dest/f'Break{h}.mp4', Path(ff))
