"""Motion-blurred specks in perspective. Positions come from the exported rows."""

import numpy as np

from grit_field import HEIGHT, DZ
from grit_spray import visible


def particles(view, origin, rows, frame, earth):
    layers = [None] * HEIGHT
    idx = visible(rows, frame, view.height == 150)
    if not len(idx):
        return layers
    now, prev = rows[frame, idx], rows[max(1, frame - 1), idx]
    radius, light, end = rows[0, idx].T
    prior = np.where((prev[:, 2] > 0)[:, None], prev, now)
    # Sample the projected sweep during a fraction of a frame.
    dt = np.array([0, 0.077, 0.154, 0.231, 0.308], dtype="f")
    sweep = now[:, None, :] + dt[None, :, None] * (prior - now)[:, None, :]
    v = (sweep + origin - view.eye).astype("f")
    z = -v @ view.back
    if z.min() <= 0:
        raise ValueError("Behind camera")
    scale = view.focal / z
    x = 640 + scale * (v @ view.right)
    y = 360 - scale * (v @ view.up)
    r = radius[:, None] * scale * (1.53 if view.height == 150 else 1)
    alpha = np.minimum(1, np.maximum(0, end - frame) / 3)[:, None]
    half = int(np.ceil(r.max() + 0.6))
    j, i = np.mgrid[-half : half + 1, -half : half + 1].reshape(2, -1)
    xx = x.astype("i")[..., None] + i
    yy = y.astype("i")[..., None] + j
    dx, dy = xx + 0.5 - x[..., None], yy + 0.5 - y[..., None]
    d = np.hypot(dx, dy)
    edge = np.minimum(
        np.clip(r[..., None] + 0.48 - d, 0, 1), np.minimum(1, np.pi * r[..., None] ** 2)
    )
    lit = np.clip(0.68 - 0.33 * (dx + dy) / np.maximum(0.35, r[..., None]), 0.28, 1.24)
    tone = np.array([0.057, 0.034, 0.016] if earth else [0.082, 0.079, 0.072], "f")
    illumination = light[:, None, None] * lit
    if frame <= 2:
        illumination *= 2.1
    a = edge * alpha[..., None] / len(dt)
    live = (xx >= 0) & (xx < 1280) & (yy >= 0) & (yy < 720) & (a > 0.001)
    ix, iy = xx[live], yy[live]
    visible_depth = np.broadcast_to(z[..., None], live.shape)[live] < view.depth[iy, ix]
    layer = np.broadcast_to((sweep[..., 2] / DZ).astype("i")[..., None], live.shape)[
        live
    ]
    addr = iy * 1280 + ix
    value = a[live]
    energy = illumination[live] * value
    for k in np.unique(layer):
        mask = (layer == k) & visible_depth
        unique, inv = np.unique(addr[mask], return_inverse=True)
        total = np.bincount(inv, weights=value[mask])
        c = np.bincount(inv, weights=energy[mask]) / np.maximum(total, 1e-6)
        layers[k] = (unique, np.minimum(total, 1)[:, None], c[:, None] * tone)
    return layers


def draw(rgb, layer):
    if layer is None:
        return
    ids, alpha, colour = layer
    image = rgb.reshape(-1, 3)
    image[ids] += alpha * (colour - image[ids])
