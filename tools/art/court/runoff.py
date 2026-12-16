"""Bake a cosmetic wet front over the measured Vale apron. No gameplay state."""

import json
from pathlib import Path
import sys

import numpy as np

from combat_atlas import png
from deck_fire import checked, digest, HERE

N = 256
STEP = 12.0 / N
ORIGIN = (496.0, 589.0)
CONTACT = (502.24, 583.36)
BASE = (500.32, 585.55, 11.960)
GRADE = {
    "grade.npy": "8ef6eb03072970d4515e959465f9f448744ea6ecc38a36a09978850f7e89e64b",
    "asphalt.npy": "36db20a06e97a1a44c17fa2d7f606f65fd268cb336e7b2ad5ddb06a271bde1b1",
}
SMOULDER = "8be6e5f4d6a4daaf460b11fa37ece392ef21a336cbd0335bd036288a49b89058"
TICKS = 1180
FLOW_TIME = 5.0
TEX = "road_film.png"
LABEL = "runoff.json"


def ramp(low, high, v):
    q = np.clip((v - low) / (high - low), 0, 1)
    return q * q * (3 - 2 * q)


def grade(root):
    folder = root / "Grade"
    for file, pin in GRADE.items():
        checked(folder / file, pin)
    z, road = [
        np.load(folder / f, allow_pickle=False) for f in ("grade.npy", "asphalt.npy")
    ]
    if (
        z.shape != (N, N)
        or road.shape != z.shape
        or not np.isfinite(z).all()
        or road.dtype != bool
    ):
        raise ValueError("Invalid survey")
    return z, road


def centres():
    j, i = np.indices((N, N))
    return ORIGIN[0] + (i + 0.5) * STEP, ORIGIN[1] - (j + 0.5) * STEP


def links(mask):
    # Each pair is visited once. Combined outward weight stays below one.
    edges = []
    for dj, di, w in ((1, 0, 0.17), (0, 1, 0.17), (1, 1, 0.072), (1, -1, 0.072)):
        a = np.s_[: mask.shape[0] - dj, max(0, -di) : mask.shape[1] - max(0, di)]
        b = np.s_[dj:, max(0, di) : mask.shape[1] - max(0, -di)]
        valid = mask[a] & mask[b]
        if dj and di:
            # A diagonal cannot connect two isolated pieces of asphalt.
            valid &= mask[a[0], b[1]] | mask[b[0], a[1]]
        edges.append((a, b, valid * np.float32(w)))
    return edges


def step(field, bed, edges, film):
    mobile = np.maximum(0, field - film)
    level = bed + field
    updated = field.copy()
    for a, b, weight in edges:
        change = np.clip(level[a] - level[b], -mobile[b], mobile[a]) * weight
        updated[a] -= change
        updated[b] += change
    return updated


def roughness(n, rng):
    table = rng.standard_normal((n + 1, n + 1))
    coord = (np.arange(N) + 0.5) * n / N
    i = coord.astype(int)
    u = ramp(0, 1, coord - i)
    rows = table[:, i] * (1 - u) + table[:, i + 1] * u
    return rows[i] * (1 - u[:, None]) + rows[i + 1] * u[:, None]


def solve(z, road):
    # A shallow spreading layer with pinned residue in the broken aggregate.
    x, y = centres()
    rng = np.random.default_rng(916)
    grit = roughness(96, rng)
    bed = (
        (z - 12) * 1000
        + 2.17 * roughness(21, rng)
        + 1.65 * roughness(52, rng)
        + 1.25 * grit
    ).astype("f")
    # Shallow wear in the last wheel-width of asphalt follows the surveyed kerb.
    outer = np.where(road, x, -1000).max(axis=1, keepdims=True)
    bed -= 5.5 * np.exp(-(((x - outer + 0.11) / 0.163) ** 2))
    film = (0.23 + 0.19 * ramp(-0.75, 0.88, grit)).astype("f")
    edges = links(road)
    arrival = np.full(z.shape, TICKS, dtype="i")
    peak = np.zeros_like(z, dtype="f")
    field = np.zeros_like(peak)
    supplied = 0.0
    for i in range(TICKS):
        if i < 365:
            t = i / TICKS
            q = (x - CONTACT[0] - 0.064 * np.sin(34 * t)) ** 2 + (
                y - CONTACT[1] - 0.085 * np.cos(62 * t)
            ) ** 2
            pulse = (
                np.exp(-q / 0.029)
                * road
                * (1 - ramp(0.16, 0.304, t))
                * (1 + 0.36 * np.sin(46 * t))
            )
            field += pulse.astype("f") * 0.61
            supplied += pulse.sum() * 0.61
        field = step(field, bed, edges, film)
        peak = np.maximum(peak, field)
        arrival[(arrival == TICKS) & (field > 0.33)] = i
    if np.any(field < 0) or not np.isclose(field.sum(), supplied, rtol=1e-4):
        raise ValueError("Lost mass")
    wet = ramp(0.33, 1.13, peak) * road
    residue = np.clip(0.27 + np.sqrt(field / 5) * 0.56 + 0.098 * grit, 0.07, 1.0)
    edge = ramp(0.45, 3.25, peak) * (0.64 + 0.36 * ramp(-0.96, 0.67, grit))
    rgb = np.stack((np.minimum(arrival / (TICKS - 1), 1), residue, edge, wet), axis=2)
    rgb[wet == 0, :3] = 0
    return np.rint(np.clip(rgb, 0, 1) * 255).astype("uint8")


def check_pixels(pixels, road):
    if pixels.shape != (N, N, 4) or pixels.dtype != np.uint8:
        raise ValueError("Format")
    active = pixels[..., 3] > 0
    if (active & ~road).any():
        raise ValueError("Crossed road boundary")
    if not active.any():
        raise ValueError("Missing film")
    y, x = np.nonzero(active)
    if min(x.min(), y.min(), N - 1 - x.max(), N - 1 - y.max()) < 5:
        raise ValueError("Clipped perimeter")
    times = pixels[..., 0][active].astype(int)
    if times.min() > 3 or times.max() < 145:
        raise ValueError("Unusable clock")
    return [
        round(float((times <= n).sum() * STEP**2), 3)
        for n in (0, 51, 102, 153, 204, 255)
    ]


def bake(root, dest):
    z, road = grade(root)
    image = solve(z, road)
    areas = check_pixels(image, road)
    dest.mkdir(parents=True, exist_ok=False)
    png(dest / TEX, image)
    record = dict(
        texture=TEX,
        sha256=digest(dest / TEX),
        survey=GRADE,
        size_px=N,
        span_m=N * STEP,
        corner_xy_m=ORIGIN,
        uv_axes=["+X", "-Y"],
        art_contact_xy_m=CONTACT,
        stage_body_m=BASE,
        colour="linear",
        channels=["arrival", "residue", "scorch", "coverage"],
        staged_s=FLOW_TIME,
        touched_m2_at_age_fifths=areas,
        presentation_only=True,
    )
    (dest / LABEL).write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print(areas)


def verify(root):
    from PIL import Image

    dest = root / "Kit"
    record = json.loads((dest / LABEL).read_bytes())
    if record != json.loads((HERE / LABEL).read_bytes()):
        raise ValueError("Unselected runoff data")
    if record.get("survey") != GRADE:
        raise ValueError("Incorrect survey hashes")
    checked(dest / TEX, record["sha256"])
    with Image.open(dest / TEX) as image:
        pixels = np.array(image)
    if check_pixels(pixels, grade(root)[1]) != record["touched_m2_at_age_fifths"]:
        raise ValueError("Changed footprint")
    return pixels.astype("f") / 255


if __name__ == "__main__":
    base, mode = sys.argv[1:]
    root = Path(base).resolve(strict=True)
    if mode == "verify":
        verify(root)
    elif mode in ("Kit", "trial"):
        bake(root, root / mode)
    else:
        raise ValueError(mode)
