"""Prepares a CC0 equirectangular HDRI as the TownEdge sky light (#754, arm B): reads a Radiance .hdr, finds its sun, takes the sun out, turns the sky so the
sun's place is the scene's sun direction, scales it, writes a Radiance .hdr for the engine to import. Pure numpy; nothing it writes goes into git (the
HDRI stays under D:/Contention/work/754).

    python town_edge_hdri.py prep <in.hdr> <out.hdr> --turn <degrees> [--scale k] [--sun-radius 3]   (prints the sun it found and removed)
    python town_edge_hdri.py marker <out.hdr>                                                        (a four-colour test sky: which way the engine turns a long-lat map)

The accounting of "no double sun" (the directional light is the one sun): every pixel within `--sun-radius` degrees of the HDRI's brightest pixel is set to the
median of the ring 1 to 1.5 radii out (colour kept, no hole, no disc), and the irradiance that took out (excess over that ring, on a plane facing the sun) is
printed, so the directional light's strength can be compared with what the HDRI's own sun carried. The sky beyond the radius, including the sun's glow, stays:
it is sky light, not a second sun."""
import argparse
import sys

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def _take(f, n, path):
    """n bytes from the file, or a ValueError naming the file when it ends first (a truncated download must not surface as an IndexError)."""
    data = f.read(n)
    if len(data) != n:
        raise ValueError(f"{path}: file ends early (wanted {n} bytes, got {len(data)})")
    return data


def read_hdr(path):
    """Radiance RGBE (new-style run-length scanlines, as Poly Haven writes them) -> float32 (h, w, 3)."""
    with open(path, "rb") as f:
        while f.readline().strip() != b"":
            pass
        res = f.readline().split()
        if len(res) != 4 or res[0] != b"-Y" or res[2] != b"+X":
            raise ValueError(f"{path}: resolution line {res!r} is not the standard -Y height +X width")
        h, w = int(res[1]), int(res[3])
        img = np.zeros((h, w, 4), np.uint8)
        for y in range(h):
            head = _take(f, 4, path)
            if head[0] != 2 or head[1] != 2 or (head[2] << 8 | head[3]) != w:
                raise ValueError("only run-length scanlines are supported")
            for c in range(4):
                x = 0
                while x < w:
                    n = _take(f, 1, path)[0]
                    if n > 128:
                        n -= 128
                        img[y, x:x + n, c] = _take(f, 1, path)[0]
                    else:
                        img[y, x:x + n, c] = np.frombuffer(_take(f, n, path), np.uint8)
                    x += n
    e = img[..., 3].astype(np.int32)
    mant = np.where(e > 0, np.ldexp(1.0, e - 136), 0.0)
    return (img[..., :3] * mant[..., None]).astype(np.float32)


def write_hdr(path, rgb):
    """float32 (h, w, 3) -> Radiance RGBE, new-style scanlines with literal runs only (valid, a little larger than a packed one)."""
    h, w, _ = rgb.shape
    m = rgb.max(-1)
    frac, exp = np.frexp(np.maximum(m, 1e-38))
    scale = np.where(m > 1e-32, frac * 256.0 / np.maximum(m, 1e-38), 0.0)
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.clip(rgb * scale[..., None], 0, 255).astype(np.uint8)
    out[..., 3] = np.where(m > 1e-32, exp + 128, 0).astype(np.uint8)
    with open(path, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n" % (h, w))
        for y in range(h):
            f.write(bytes([2, 2, w >> 8, w & 255]))
            for c in range(4):
                row = out[y, :, c].tobytes()
                for x in range(0, w, 128):
                    chunk = row[x:x + 128]
                    f.write(bytes([len(chunk)]) + chunk)


def directions(h, w):
    """Unit vectors (x, y toward azimuth 90 degrees of the file, z up) per pixel, and each pixel's solid angle."""
    el = (90.0 - (np.arange(h) + 0.5) / h * 180.0) * np.pi / 180.0
    az = (np.arange(w) + 0.5) / w * 2 * np.pi
    elg, azg = np.meshgrid(el, az, indexing="ij")
    d = np.stack([np.cos(elg) * np.cos(azg), np.cos(elg) * np.sin(azg), np.sin(elg)], -1)
    return d, np.cos(elg) * (np.pi / h) * (2 * np.pi / w)


def find_sun(rgb):
    """(row, column, elevation deg, azimuth deg) of the brightest pixel (luminance)."""
    h, w, _ = rgb.shape
    y, x = np.unravel_index((rgb @ LUMA).argmax(), (h, w))
    return int(y), int(x), 90.0 - (y + 0.5) / h * 180.0, (x + 0.5) / w * 360.0


def remove_sun(rgb, radius_deg):
    """(sky without the sun, the sun's irradiance on a plane facing it in the file's own units). The disc inside the radius takes the median colour of the
    ring from one to 1.5 radii; the irradiance is the sum over the disc of the excess of luminance over that ring, times the pixel's solid angle."""
    h, w, _ = rgb.shape
    y0, x0, _, _ = find_sun(rgb)
    d, dom = directions(h, w)
    ang = np.degrees(np.arccos(np.clip(d @ d[y0, x0], -1, 1)))
    lum = rgb @ LUMA
    ring = (ang >= radius_deg) & (ang < radius_deg * 1.5)
    fill = np.median(rgb[ring], axis=0)
    inside = ang < radius_deg
    excess = np.maximum(lum - float(fill @ LUMA), 0.0)
    irradiance = float((excess * dom)[inside].sum())
    out = rgb.copy()
    out[inside] = fill
    return out, irradiance


def turn(rgb, degrees):
    """Turns the sky about the vertical axis by `degrees` (to larger file azimuth), to the nearest pixel."""
    shift = int(round(degrees / 360.0 * rgb.shape[1]))
    return np.roll(rgb, shift, axis=1)


def horizontal_irradiance(rgb):
    """Luminance irradiance on an up-facing plane from the upper hemisphere (the sky's, in the file's units)."""
    h, w, _ = rgb.shape
    d, dom = directions(h, w)
    up = d[..., 2] > 0
    return float(((rgb @ LUMA) * d[..., 2] * dom)[up].sum())


def marker_sky(h=512, w=1024, elevation=50.0):
    """A dim sky with three bright 15-degree discs at `elevation` (above the roofs), at file azimuth 0, 120 and 240 degrees: red, green, blue. Rendered, the
    probe sphere shows which world azimuth each one lights: that is how the engine turns a long-lat map (the horizon is blocked by houses, so not there)."""
    rgb = np.full((h, w, 3), 0.02, np.float32)
    d, _ = directions(h, w)
    for az, colour in ((0, (1, 0, 0)), (120, (0, 1, 0)), (240, (0, 0, 1))):
        e = np.radians(elevation)
        c = np.array([np.cos(e) * np.cos(np.radians(az)), np.cos(e) * np.sin(np.radians(az)), np.sin(e)])
        near = np.degrees(np.arccos(np.clip(d @ c, -1, 1))) < 15
        rgb[near] = np.array(colour, np.float32) * 30.0
    return rgb


def main(argv):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep")
    p.add_argument("src")
    p.add_argument("dst")
    p.add_argument("--turn", type=float, required=True, help="degrees to turn the sky (added to the file's azimuth)")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--sun-radius", type=float, default=3.0)
    p.add_argument("--keep-sun", action="store_true", help="leave the HDRI's own sun in (the 'HDRI-only render' the directional light is matched to)")
    m = sub.add_parser("marker")
    m.add_argument("dst")
    a = ap.parse_args(argv)
    if a.cmd == "marker":
        write_hdr(a.dst, marker_sky())
        return 0
    rgb = read_hdr(a.src)
    y, x, el, az = find_sun(rgb)
    sky, sun_e = remove_sun(rgb, a.sun_radius)
    if a.keep_sun:
        sky = rgb
    e_h = horizontal_irradiance(sky)
    print(f"sun found at elevation {el:.2f} azimuth {az:.2f} (row {y}, column {x}); removed within {a.sun_radius} deg: irradiance {sun_e:.4f} (file units, plane facing it)")
    print(f"sky left: horizontal irradiance {e_h:.4f}; the removed sun is {sun_e * np.sin(np.radians(el)) / e_h * 100:.1f} % of it on a horizontal plane")
    out = turn(sky, a.turn) * a.scale
    write_hdr(a.dst, out.astype(np.float32))
    print(f"wrote {a.dst}: turned {a.turn:+.2f} deg, scale {a.scale:g}, horizontal irradiance {horizontal_irradiance(out):.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
