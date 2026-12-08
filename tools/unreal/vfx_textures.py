"""Self-made sprite textures for the combat effects (#223, docs/design/combat-vfx.md), so no marketplace or Fab
asset is needed (ADR-0009). Pure Python (no numpy): deterministic value noise, written as RGBA PNG files.

  python tools/unreal/vfx_textures.py --out Saved/Vfx

then tools/unreal/setup_vfx.py imports them. Files:
  T_VfxPuff.png    2 x 2 atlas of billowing smoke / dust puffs. RGB = baked light from above (each puff shades its own
                   lower half: cheap self-shadow, so a grey dust cloud reads as a volume, not a disc); A = density.
  T_VfxFlash.png   muzzle-flash star: a hot core and five uneven petals (rolled at random per flash by the game).
  T_VfxGlow.png    soft round glow (fireballs, sparks, light blooms).
  T_VfxStreak.png  tracer streak along U: dim tail at U = 0, bright head at U = 1, soft across V.
  T_VfxScorch.png  scorch mark: soot-black, ragged edge, thrown-out spokes (decal; A = opacity).
"""
import argparse
import math
import os
import struct
import zlib


def write_png(path, w, h, rgba):
    """rgba: flat list of floats 0..1, 4 per pixel, row-major from the top."""
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        row = rgba[y * w * 4:(y + 1) * w * 4]
        raw.extend(max(0, min(255, int(v * 255.0 + 0.5))) for v in row)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
        f.write(chunk(b"IEND", b""))


def hash2(x, y, seed):
    n = (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def value_noise(x, y, seed, period):
    """Tiling value noise (period cells), smoothstep-interpolated."""
    xi, yi = math.floor(x), math.floor(y)
    fx, fy = x - xi, y - yi
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)

    def h(a, b):
        return hash2(a % period, b % period, seed)

    a = h(xi, yi) + (h(xi + 1, yi) - h(xi, yi)) * sx
    b = h(xi, yi + 1) + (h(xi + 1, yi + 1) - h(xi, yi + 1)) * sx
    return a + (b - a) * sy


def fbm(u, v, seed, octaves=5, base=4):
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        f = base * (2 ** o)
        total += amp * value_noise(u * f, v * f, seed + o * 17, f)
        norm += amp
        amp *= 0.5
    return total / norm


def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def puff_tile(size, seed):
    """One puff: a cluster of round lobes, eroded by noise; then light marched from the top."""
    lobes = []
    for i in range(12):
        a = hash2(i, 1, seed) * math.tau
        r = 0.08 + 0.18 * hash2(i, 2, seed)
        lobes.append((0.5 + math.cos(a) * r, 0.52 + math.sin(a) * r * 0.85, 0.11 + 0.1 * hash2(i, 3, seed)))
    lobes.append((0.5, 0.55, 0.26))
    dens = [0.0] * (size * size)
    for y in range(size):
        v = (y + 0.5) / size
        for x in range(size):
            u = (x + 0.5) / size
            d = 0.0
            for (cx, cy, r) in lobes:
                q = ((u - cx) ** 2 + (v - cy) ** 2) / (r * r)
                if q < 1.0:
                    d = max(d, (1.0 - q))
            n = fbm(u, v, seed, 5, 6)
            d = smooth(0.0, 0.5, d * (0.2 + 1.6 * n * n) - 0.05)
            edge = smooth(0.5, 0.36, math.hypot(u - 0.5, v - 0.5))  # never touches the tile border
            dens[y * size + x] = d * edge
    out = []
    for y in range(size):
        for x in range(size):
            # Light from above: optical depth of the puff between this pixel and the top.
            depth = 0.0
            for yy in range(max(0, y - size // 3), y):
                depth += dens[yy * size + x] / size
            shade = 0.42 + 0.58 * math.exp(-depth * 5.0)
            out.append((shade, dens[y * size + x]))
    return out


def puff_atlas(path, tile=128):
    tiles = [puff_tile(tile, s) for s in (11, 23, 37, 41)]
    w = tile * 2
    px = [0.0] * (w * w * 4)
    for t, data in enumerate(tiles):
        ox, oy = (t % 2) * tile, (t // 2) * tile
        for y in range(tile):
            for x in range(tile):
                s, a = data[y * tile + x]
                i = ((oy + y) * w + ox + x) * 4
                px[i:i + 4] = [s, s, s, a]
    write_png(path, w, w, px)


def flash(path, size=128):
    px = []
    petals = [(i * math.tau / 5 + 0.3 * hash2(i, 5, 3), 0.55 + 0.45 * hash2(i, 6, 3)) for i in range(5)]
    for y in range(size):
        for x in range(size):
            u, v = (x + 0.5) / size * 2 - 1, (y + 0.5) / size * 2 - 1
            r, a = math.hypot(u, v), math.atan2(v, u)
            core = math.exp(-r * r * 30.0)
            petal = 0.0
            for (pa, plen) in petals:
                da = math.atan2(math.sin(a - pa), math.cos(a - pa))
                width = 0.28 * (1.0 - r / plen) if r < plen else 0.0
                if width > 0:
                    petal = max(petal, smooth(width, 0.0, abs(da)) * (1.0 - r / plen) ** 1.5)
            n = 0.75 + 0.25 * fbm((u + 1) / 2, (v + 1) / 2, 9, 3, 6)
            i = min(1.0, core + petal * n)
            px += [i, i, i, i]
    write_png(path, size, size, px)


def glow(path, size=64):
    px = []
    for y in range(size):
        for x in range(size):
            u, v = (x + 0.5) / size * 2 - 1, (y + 0.5) / size * 2 - 1
            r2 = u * u + v * v
            i = math.exp(-r2 * 5.0) * smooth(1.0, 0.8, math.sqrt(r2))
            px += [i, i, i, i]
    write_png(path, size, size, px)


def streak(path, w=128, h=16):
    px = []
    for y in range(h):
        for x in range(w):
            u, v = (x + 0.5) / w, (y + 0.5) / h * 2 - 1
            along = u ** 2.2 * smooth(1.0, 0.94, u)  # brightest just behind the head, rounded tip
            across = math.exp(-v * v * 6.0)
            i = along * across
            px += [i, i, i, i]
    write_png(path, w, h, px)


def scorch(path, size=256):
    px = []
    spokes = [(hash2(i, 7, 5) * math.tau, 0.6 + 0.4 * hash2(i, 8, 5)) for i in range(14)]
    for y in range(size):
        for x in range(size):
            u, v = (x + 0.5) / size, (y + 0.5) / size
            cu, cv = u * 2 - 1, v * 2 - 1
            r, a = math.hypot(cu, cv), math.atan2(cv, cu)
            n = fbm(u, v, 21, 5, 4)
            ray = 0.0
            for (sa, slen) in spokes:
                da = math.atan2(math.sin(a - sa), math.cos(a - sa))
                if r < slen:
                    ray = max(ray, smooth(0.09, 0.0, abs(da)) * (1.0 - r / slen))
            body = smooth(0.62, 0.25, r + (n - 0.5) * 0.35)
            alpha = 0.8 * min(1.0, body + ray * 0.7 * smooth(0.95, 0.4, r)) * smooth(1.0, 0.92, r)
            tone = 0.10 + 0.10 * n + 0.10 * smooth(0.2, 0.7, r)  # sooty centre, browner rim (sRGB)
            px += [tone * 1.1, tone, tone * 0.85, alpha]
    write_png(path, size, size, px)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join("Saved", "Vfx"))
    out = ap.parse_args().out
    os.makedirs(out, exist_ok=True)
    puff_atlas(os.path.join(out, "T_VfxPuff.png"))
    flash(os.path.join(out, "T_VfxFlash.png"))
    glow(os.path.join(out, "T_VfxGlow.png"))
    streak(os.path.join(out, "T_VfxStreak.png"))
    scorch(os.path.join(out, "T_VfxScorch.png"))
    print("vfx textures written to", out)


if __name__ == "__main__":
    main()
