"""Match the actual moving depth plates to the density and deposits in #987."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image

from junction_review import screen, SIZE
from junction_clock import (
    LENS,
    BACK,
    ANGLE,
    CENTRE,
    REGION,
    STREET,
    HOUSE,
    VIEWS,
    trace,
)
from vale_take_clock import state


def camera(rec, h, *, centre=CENTRE, angle=ANGLE):
    if (
        h not in VIEWS
        or rec["height"] != h
        or not np.isclose(rec["lens"], LENS, rtol=0, atol=1e-5)
    ):
        raise ValueError("Lens or camera")
    matrix = np.array(rec["matrix"], dtype=float)
    eye = np.array(rec["eye"])
    expected = np.array(centre) + [BACK[h] * np.cos(angle), BACK[h] * np.sin(angle), h]
    if (
        matrix.shape != (4, 4)
        or eye.shape != (3,)
        or not np.allclose(expected, eye, atol=0.0001, rtol=0)
        or not np.allclose(matrix[:3, 3], eye, atol=0.0001, rtol=0)
    ):
        raise ValueError("Camera moved")
    axes = matrix[:3, :3]
    if not np.allclose(axes.T @ axes, np.eye(3), atol=1e-5) or np.linalg.det(axes) < 0:
        raise ValueError("Camera axes")
    sun = np.array(rec["sun"])
    if sun.shape != (3,) or not np.isclose(np.linalg.norm(sun), 1) or sun[2] < 0.2:
        raise ValueError("Sun")
    return eye, axes, sun


def locate(rec, h, *, centre=CENTRE, angle=ANGLE):
    import grit_view as g

    class Moving(g.View):
        def __init__(self):
            self.eye, axes, self.sun = camera(rec, h, centre=centre, angle=angle)
            self.right, self.up, self.back = axes.T
            self.height = h
            self.focal = rec["lens"] * SIZE[0] / 36
            self.points = np.array(rec["points"])
            events = trace()
            anchors = [e["to_m"] for e in events if e["contact"] in HOUSE[:2]]
            if self.points.shape != (2, 3) or not np.allclose(
                anchors, self.points, atol=0.001, rtol=0
            ):
                raise ValueError("Wrong ground anchors")
            for e in events if angle == ANGLE and centre == CENTRE else []:
                for pt in ("from_m", "to_m"):
                    x, y, _ = self.project(np.array(e[pt]))
                    if max(abs(np.array((x, y)) / 4 - screen(e[pt], h))) > 0.501:
                        raise ValueError("Screen correspondence")
            y, x = np.indices(SIZE[::-1], dtype="f")
            self.rays = (
                (
                    (x[..., None] + 0.5 - 640) * self.right
                    + (360 - y[..., None] - 0.5) * self.up
                )
                / self.focal
                - self.back
            ).astype("f")
            if self.rays[..., 2].max() >= 0:
                raise ValueError("Horizon")

    return Moving()


def read(folder, name, size):
    with Image.open(folder / (name + ".png")) as img:
        if img.size != size:
            raise ValueError("Wrong colour dimensions")
        rgb = np.array(img.convert("RGB"))
    z = np.load(folder / ("z" + name + ".npy"), allow_pickle=False)
    if (
        z.shape != size[::-1]
        or z.dtype != np.float32
        or not np.isfinite(z).all()
        or z.min() <= 0
    ):
        raise ValueError("Wrong depth")
    return rgb, z


def join(background, patch):
    from slate_encode import feather

    x, y, w, h = REGION
    box = np.s_[y : y + h, x : x + w]
    rgb, z = (v.copy() for v in background)
    edge = feather(*REGION)
    dst = rgb[box]
    dst[:] = np.rint(dst * (1 - edge) + patch[0] * edge).astype("u1")
    z[box] = patch[1]
    return rgb, z


def shade(rgb, depth, before, depth0, diffuse):
    """Transfer a paired Cycles light difference only onto static surfaces.

    Exclude moving silhouettes by Z. An independent colour gate protects
    particles, shadow, fragments and reflected firelight at the same Z.
    """
    if (
        rgb.shape != diffuse.shape
        or rgb.shape != before.shape
        or depth.shape != depth0.shape
        or depth.shape != rgb.shape[:2]
    ):
        raise ValueError("Surface and original view differ")
    delta = np.max(abs(rgb.astype(np.int16) - before), axis=2)
    stable = np.clip((0.145 - np.abs(depth - depth0)) * 9, 0, 1)
    energy = np.clip((42 - delta.astype("f")) / 31, 0, 1)
    amount = stable * energy * energy * (3 - 2 * energy)
    result = rgb + diffuse * amount[..., None]
    return np.rint(np.clip(result, 0, 255)).astype("u1")


def surface_layer(folder, h, sky, view):
    """View-locked terrain from matching intact poses at the same sample count."""
    lane = folder / f"lane{h}"
    proof = folder / f"proof{h}"
    for root in (lane, proof):
        eye, axes, sun = camera(json.loads((root / "pose.json").read_bytes()), h)
        if not (
            np.array_equal(view.eye, eye)
            and np.array_equal(axes.T, np.stack((view.right, view.up, view.back)))
            and np.array_equal(view.sun, sun)
        ):
            raise ValueError("Ground plate drifted")
    before, depth = read(proof, sky + "-0", SIZE)
    with Image.open(lane / (sky + ".png")) as img:
        if img.size != SIZE:
            raise ValueError("Wrong surface dimensions")
        after = np.array(img.convert("RGB"))
    altitude = view.eye[2] + depth * view.rays[..., 2]
    diffuse = after.astype("f") - before
    # Limit the new dressing to the ground. Avoid transferring any
    # sampling difference from the trees, building or vehicles.
    diffuse[(altitude < 9.4) | (altitude > 12.45)] = 0
    diffuse[np.max(abs(diffuse), axis=2) < 3] = 0
    if np.count_nonzero(diffuse) < 5000:
        raise ValueError("Surface did not change")
    return before, depth, diffuse


class Film:
    def __init__(self, organic, folder, h, proof=False):
        import grit_view as g
        from grit_kit import check, tiles, points
        from grit_field import unpack, unpack_far
        from grit_layout import CUES, DX, RISE

        rec = json.loads((folder / "pose.json").read_bytes())
        self.view = locate(rec, h)
        self.folder = folder
        self.terrain = {}
        self.proof = proof
        self.base = read(folder, "base", SIZE) if h == 150 and not proof else None
        self.fields = {}
        grit = organic / "Grit"
        check(grit)
        # The junction sun is lower than in the road study. Allow the whole
        # maximum horizontal shadow displacement, including filtering.
        sun = self.view.sun
        self.pad = int(np.ceil(RISE / DX * max(abs(sun[:2])) / sun[2])) + 5
        for cue in CUES:
            table = tiles(grit / "Kit", cue, h == 150)
            with Image.open(grit / "Kit" / (cue + "_fallout.png")) as img:
                mark = np.array(img)

            def density(age, source=table):
                return (unpack_far if h == 150 else unpack)(source[age])

            self.fields[cue] = (density, points(grit, cue), mark)
        self.compose = g.compose

    def plate(self, frame, name=None):
        state(frame)
        if self.proof != (name is not None):
            raise ValueError("Wrong frame set")
        label = name or f"{frame:04}"
        if self.base is not None:
            return join(self.base, read(self.folder, label, REGION[2:]))
        return read(self.folder, label, SIZE)

    def cook(self, frame, name=None):
        from grit_ground import surface
        import grit_view as g

        rgb, z = self.plate(frame, name)
        sky = name.partition("-")[0] if name else "sun"
        if sky not in self.terrain:
            self.terrain[sky] = surface_layer(
                self.folder.parent, self.view.height, sky, self.view
            )
        rgb = shade(rgb, z, *self.terrain[sky])
        if frame <= HOUSE[0]:
            return rgb
        self.view.depth = z
        fields = {
            cue: (density, points, surface(self.view, cue, mark))
            for cue, (density, points, mark) in self.fields.items()
        }
        previous = g.PAD
        try:
            g.PAD = self.pad
            result, _ = self.compose(self.view, rgb, fields, frame - STREET)
            return result
        finally:
            g.PAD = previous


if __name__ == "__main__":
    root, stage, folder, height, *frames = sys.argv[1:]
    sys.path.append(str(Path(stage).resolve(strict=True)))
    root = Path(root).resolve(strict=True)
    film = Film(root, Path(folder), int(height))
    for f in map(int, frames):
        Image.fromarray(film.cook(f)).save(
            root / "ValeTake" / f"detail{height}-{f}.png"
        )
