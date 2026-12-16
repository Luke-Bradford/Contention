"""Offline, timed VFX studies. Project particles into the two locked Cycles passes."""
import argparse
from functools import lru_cache
from hashlib import sha256
import json
from math import exp, isfinite, sin
from pathlib import Path
import random
import re
import subprocess

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

FPS = 24
SIZE = 1280, 720
# Seconds to ignition after the opening action, flame size in scene units.
SCENES = {'pickup': (2.1, 1.55), 'truck': (3.4, 2.3), 'armour': (.7, 1.84), 'cottage': (.4, 2.12)}
PACKS = ('Import/combat.json', 'Followup/followup.json', 'Kills/kills.json')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def ramp(v):
    t = min(max(v, 0.), 1.)
    return t*t*(3-2*t)


def display(i):
    x = i/255
    return round(255*(12.92*x if x <= .0031308 else 1.055*x**(1/2.4)-.055))


def load_sheets(root):
    sheets = {}
    for pack in PACKS:
        path = root/pack
        doc = json.loads(path.read_bytes())
        pins = doc['textures' if pack == PACKS[0] else 'sha256']
        for row in doc['effects']:
            key = row['name']
            if (not re.fullmatch('[a-z0-9_]+', key) or key in sheets or row['texture'] != key+'.png'
                    or row['frames'] != 64 or row['grid'] != [8, 8] or row['tile_px'] != 256
                    or row['pivot_uv'] != [.5, .9609375] or type(row['loop']) is not bool
                    or row['colour'] not in ('linear emissive', 'sRGB')
                    or not isfinite(row['duration_s']) or not 0 < row['duration_s'] <= 60
                    or row['alpha'] != 'straight' or row['order'] != 'row-major top left'):
                raise ValueError('Unexpected atlas '+key)
            file = path.parent/'Textures'/row['texture']
            if digest(file) != pins[file.name]:
                raise ValueError('Atlas digest '+key)
            with Image.open(file) as im:
                if im.size != (2048, 2048) or im.mode != 'RGBA':
                    raise ValueError('Unexpected channels or resolution '+key)
                alpha = np.asarray(im.getchannel('A')).reshape(8, 256, 8, 256)
                if (alpha[:, [0, -1]].any() or alpha[:, :, :, [0, -1]].any()
                        or (not row['loop'] and alpha[-1, :, -1].any())):
                    raise ValueError('Tile edge or one-shot tail '+key)
            sheets[key] = row, file, pins[file.name]
    return sheets


# Up to 12 RGBA sheets, 16 MiB each. Only the offline encoder decodes these.
@lru_cache(maxsize=12)
def atlas(file, linear):
    with Image.open(file) as im:
        if linear:
            return im.point([display(i) for i in range(256)]*3+list(range(256)))
        return im.copy()


def tile(sheet, seconds):
    row, file, _ = sheet
    phase = seconds/row['duration_s']
    if not row['loop'] and not 0 <= phase < 1:
        return None
    frame = min(int((phase % 1)*64), 63)
    x, y = frame % 8*256, frame//8*256
    return atlas(file, row['colour'] == 'linear emissive').crop((x, y, x+256, y+256))


@lru_cache(maxsize=16)
def soft_foot(frame):
    """Taper the emissive base in tile space, before sampling against the model."""
    y, x = np.mgrid[:256, :256]
    edge = 248+3*np.sin(x*.22+frame)+2*np.sin(x*.8)
    return Image.fromarray((np.clip((edge-y)/23, 0, 1)*255).astype('uint8'))


def scorch():
    rng = np.random.default_rng(916)
    y, x = np.mgrid[-1:1:192j, -1:1:192j]
    r = np.hypot(x, y)
    for grid in (9, 27, 81, 192):
        field = Image.fromarray(rng.random((grid, grid)).astype('float32'))
        r += .14*(np.asarray(field.resize((192, 192)))-.5)
    return Image.fromarray((236*np.clip(1-r*1.24, 0, 1)**1.5).astype('uint8'))


class Scene:
    def __init__(self, root, name, sheets):
        folder = root/name
        pose = json.loads((folder/'pose.json').read_bytes())
        self.camera = np.asarray(pose['camera'])
        self.focal = pose['focal']
        self.origin = np.asarray(pose['source'])
        if (self.camera.shape != (4, 4) or self.origin.shape != (3,)
                or not np.isfinite(self.camera).all() or not np.isfinite(self.origin).all()
                or not 100 <= self.focal <= 5000):
            raise ValueError('Invalid camera '+name)
        self.name, self.sheets = name, sheets
        self.base, self.lit = [Image.open(folder/(s+'.png')).convert('RGB') for s in ('base', 'lit')]
        if self.base.size != SIZE or self.lit.size != SIZE:
            raise ValueError('Mismatched lighting passes for '+name)
        self.delay, self.size = SCENES[name]
        self.used = set()
        self.char = scorch()
        self.jets = [1.16, 2.53, 2.97, 5.34] if name == 'armour' else []
        self.building = name == 'cottage'

    def project(self, pos):
        x, y, z, _ = self.camera @ (*pos, 1)
        if not -1e5 < z < -1:
            raise ValueError('Point outside the scene')
        scale = -self.focal/z
        return 640+x*scale, 360-y*scale, scale

    def put(self, key, age, pos, width, height, strength, *, drift=0, mirror=False):
        if strength <= .003 or min(width, height) <= .02:
            return
        sprite = tile(self.sheets[key], age)
        if sprite is None:
            return
        self.used.add(key)
        x, y, scale = self.project(pos)
        w, h = max(1, round(width*scale)), max(1, round(height*scale))
        if max(w, h) > 4096:
            raise ValueError('Sprite exceeds the stage')
        u, v = self.sheets[key][0]['pivot_uv']
        if key in ('fire_loop', 'building_fire', 'cookoff_jet', 'interior_glow'):
            sprite.putalpha(ImageChops.multiply(sprite.getchannel('A'), soft_foot(int(age*24) % 16)))
        if key in ('oil_column', 'smoke_heavy', 'building_smoke'):
            # Fade the base of each detached rising billow into the young smoke below.
            fade = Image.linear_gradient('L').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            fade = fade.point(lambda i: min(255, i*4))
            sprite.putalpha(ImageChops.multiply(sprite.getchannel('A'), fade))
        if mirror:
            sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            u = 1-u
        if drift:
            # Shear relative to the emitter. Leave room on the downwind side.
            dx = drift*256/width
            pad = int(abs(dx))+1
            sprite = sprite.transform((256+pad*2, 256), Image.Transform.AFFINE,
                                      (1, dx/256, -pad-dx*v, 0, 1, 0), Image.Resampling.BILINEAR)
            x -= pad*w/256
        sprite = sprite.resize((round(w*sprite.width/256), h), Image.Resampling.BILINEAR)
        mask = sprite.getchannel('A')
        if strength < .998:
            mask = mask.point(lambda i: int(i*strength))
        self.image.paste(sprite, (round(x-u*w), round(y-v*h)), mask)

    def soot(self, growth):
        x, y, s = self.project(self.origin)
        w = .66+growth*2.28
        if self.building:
            w *= .53
        h = w*{'pickup':.48, 'truck':.97, 'armour':.39, 'cottage':2.9}[self.name]
        if self.name in ('truck', 'cottage'):
            y -= s*h*.23
        mark = self.char.resize((round(w*s), round(h*s)))
        self.image.paste((16, 13, 11), (round(x-mark.width/2), round(y-mark.height/2)),
                         mark.point(lambda i: round(i*(.87 if self.building else 1.0))))

    def sparks(self, time, start, count, rising):
        rng = random.Random(round(start*100)+916)
        draw = ImageDraw.Draw(self.image, 'RGBA')
        for _ in range(count):
            age = time-start-rng.uniform(0, 6.8 if rising else .09)
            speed = np.array([rng.uniform(-1, 1), rng.uniform(-1, .25), rng.uniform(-.38, 1)])
            life = rng.uniform(.24, 1.55 if rising else .98)
            length = rng.uniform(.005, .023)
            if not 0 < age < life:
                continue

            def trajectory(t):
                if rising:
                    return self.origin+speed*(.34+t*.4)+(.4*t*t, 0, 1.65*t)
                return self.origin+speed*(5*(1-exp(-2*t)))+(0, 0, -4.905*t*t)

            pos = trajectory(age)
            if pos[2] < .02:
                continue
            head = self.project(pos)[:2]
            tail = self.project(trajectory(age-length))[:2]
            fade = 1-age/life
            draw.line([tail, head], (255, 128, 31, int(fade*75)), width=4)
            draw.line([tail, head], (255, int(120+116*fade), int(172*fade), int(245*fade)), width=1)

    def render(self, seconds):
        t = seconds-.86
        p = self.origin
        burn = t-self.delay
        glow = ramp(burn/.47)
        flame = ramp((burn-.14)/2.05)
        flash = exp(-max(0, t)*13) if t >= 0 and not self.building else 0
        jet = sum(ramp((t-j)*20)*ramp((j+.55-t)*2.7) for j in self.jets)
        flicker = .73+.084*sin(15*t)+.062*sin(28*t)+.043*sin(6*t)
        spill = min(1, flash*1.58+glow*(.16+.76*flame)*flicker+.5*jet)
        self.image = Image.blend(self.base, self.lit, spill)
        if t < 0:
            return self.image
        if not self.building or glow:
            self.soot(flame)
        if not self.building:
            self.put('puff_metal', t, p, 2.1, 1.7, .73)
            self.put('penetration', t, p, 1.62, 1.35, .88)
            self.put('dust_burst', t-.08, (p[0], -1.7, .03), 5.2, 2.1, .46, drift=.65)
            self.put('fireball', t*1.72, p, 1.36, 1.16, .82)
            self.put('smoke_heavy', t*2.32, p, 3.4, 2.6, .62, drift=.6)
        self.put('smoke_light', t*1.23, p, 2.65, 3.22, .49, drift=1.3)
        self.put('smoulder_loop', t, p, 2.8, 3.3, ramp(t/.88)*.72, drift=1.05)
        # The base stays coupled to the model while billows rise and drift away.
        growth = ramp((burn+.42)/2.45)
        height = self.size*(.5+growth*2.64)
        self.put('building_smoke', t, p, height*.49, height*.64, growth*.72, drift=height*.16)
        self.put('building_smoke' if self.building else 'oil_column',
                 t, p, height*.86, height, growth*.91, drift=height*.24)
        for n in range(5):
            age = burn-n*.89
            if 0 <= age < 4.4:
                w = self.size*(.5+age*.65)
                self.put('smoke_heavy', .75+age*1.6, p+(.25*age**1.5, 0, .84*age),
                         w, w, .34*ramp(age), mirror=bool(n % 2))
        if self.building and glow:
            draw = ImageDraw.Draw(self.image, 'RGBA')
            for x in (408, 433):
                draw.rectangle((x, 336, x+12, 375), (255, 118, 27, int(224*glow*flicker)))
        frame = self.image.crop((391, 304, 452, 389)) if self.building else None
        self.put('interior_glow', t, p, .87, .73, glow*.85)
        for j in self.jets:
            self.put('cookoff_jet', t-j, p, 2.3, 3.32, .96, drift=.33)
        if flame and self.name in ('pickup', 'truck'):
            for i in range(7):
                spread = flame*(i-3)*.21
                z = -.05-.17*abs(spread)+.07*sin(i*4.6)
                root = p+(spread, -.12, z)
                h = (.52+.18*sin(i*3.7+t*4)+.28*flame)*self.size
                self.put('fire_loop', t*1.17+i*.48, root, h*.68, h, flame*.85,
                         drift=h*.16, mirror=i % 2)
        for i, dx in enumerate((-.21, .23, 0)):
            offset = np.array([dx, -.03, .01]) if not self.building else np.array([0, dx*.51, 0])
            size = self.size*(.09+flame**.62)*(.72+.18*i+.09*sin(5*t+i))
            key = 'building_fire' if self.building else 'fire_loop'
            self.put(key, t+i*.67, p+offset, size*(.46 if self.building else .64), size*(.72 if self.building else 1),
                     .9*glow, drift=size*(.13+.06*sin(4*t+i)), mirror=i == 1)
        if frame is not None:
            # Local window mullions and sill occlude the lower flame in this locked shot.
            mask = Image.new('L', frame.size)
            bars = ImageDraw.Draw(mask)
            bars.rectangle((29, 30, 35, 75), fill=196)
            bars.polygon([(0, 72), (61, 78), (61, 85), (0, 85)], fill=255)
            self.image.paste(frame, (391, 304), mask.filter(ImageFilter.GaussianBlur(.8)))
        else:
            self.sparks(t, 0, 88, False)
        for j in self.jets:
            self.sparks(t, j, 34, False)
        self.sparks(t, self.delay+.48, 214, True)
        # Local light scatter, confined to highlights brighter than the background.
        small = self.image.resize((320, 180))
        peaks = small.getchannel('R').point(lambda i: max(0, i-218)*3)
        halo = peaks.filter(ImageFilter.GaussianBlur(6)).resize(SIZE)
        haze = Image.new('RGB', SIZE)
        haze.paste((255, 126, 37), (0, 0, *SIZE), halo)
        return ImageChops.screen(self.image, haze)


def encode(scene, output, encoder):
    args = [encoder, '-loglevel', 'error', '-nostdin', '-n', '-f', 'rawvideo', '-pix_fmt',
            'rgb24', '-s', '1280x720', '-r', str(FPS), '-i', '-', '-an', '-pix_fmt', 'yuv420p',
            '-c:v', 'libx264', '-threads', '4', '-preset', 'fast', '-crf', '17', '-movflags',
            '+faststart', str(output)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        try:
            for i in range(FPS*8):
                proc.stdin.write(scene.render(i/FPS).tobytes())
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Failed to encode '+scene.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('court', type=Path)
    parser.add_argument('passes', type=Path)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--encoder', default='ffmpeg')
    parser.add_argument('--stills', action='store_true')
    args = parser.parse_args()
    sheets = load_sheets(args.court/'Combat')
    args.dest.mkdir(parents=True, exist_ok=False)
    release = {}
    for name in SCENES:
        atlas.cache_clear()
        scene = Scene(args.passes, name, sheets)
        if args.stills:
            for i, time in enumerate((.92, 2.27, 6.58)):
                scene.render(time).save(args.dest/f'{name}{i}.png')
            continue
        output = args.dest/(name+'.mp4')
        encode(scene, output, args.encoder)
        release[name] = dict(sha256=digest(output), bytes=output.stat().st_size,
                             atlases={key:sheets[key][2] for key in sorted(scene.used)})
        print(name, output.stat().st_size, flush=True)
    if release:
        (args.dest/'reel.json').write_text(json.dumps(release, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
