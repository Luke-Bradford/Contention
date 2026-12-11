"""One buffer dump of a HighResShot as a picture (#725), for ContentionCapture.ps1 -BufferViews.

usage: python buffer_pngs.py <buffer.exr> <out.png> <base|roughness|normal>
base: the base colour buffer, sRGB-encoded; roughness: the roughness channel as grey; normal: the world normal, as colour
(a buffer holding -1..1 is mapped to 0..1 first)."""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exr_read  # noqa: E402


def to_srgb(linear):
    a = np.clip(linear, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def convert(exr, kind):
    """The 8-bit RGB picture of a buffer read by exr_read.read_exr (a dict of channel planes)."""
    rgb = np.stack([exr[c] for c in "RGB"], axis=-1)
    if kind == "base":
        arr = to_srgb(rgb)
    elif kind == "roughness":
        arr = np.repeat(exr["R"][..., None], 3, axis=-1)
    elif kind == "normal":
        arr = rgb * 0.5 + 0.5 if rgb.min() < 0 else rgb
    else:
        raise ValueError(f"unknown buffer view '{kind}' (base, roughness, normal)")
    return (np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    Image.fromarray(convert(exr_read.read_exr(sys.argv[1]), sys.argv[3])).save(sys.argv[2])
