"""Bake falling chips into one position texture and one opaque mesh per cue.

The film and this export sample the same transforms. Renderers can expose
the final pose by binding the plain vertex colour material after playback.
"""

from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from court_fbx import write_fbx, save_json  # noqa: E402
from street_damage import Chips, digest  # noqa: E402
from street_stage import fragments, SOURCE  # noqa: E402
from street_timing import BEATS, FPS  # noqa: E402

WIDTH = 1024
HEIGHT = 512
ROWS = 5
SAMPLES = 101
TABLE = "T_Vale_Fragments.exr"


def sample(sc):
    pose = fragments(sc)
    groups = [
        [o for o in sc.objects if o.get("event") == event]
        for event in range(len(BEATS))
    ]
    total = sum(map(len, groups))
    if total * 8 > WIDTH * ROWS or SAMPLES * ROWS > HEIGHT:
        raise ValueError("Motion table overflow")
    # Every chip has eight geometrical corners. Its actual colour can differ
    # on either side of a hard edge. Store the same address on all loop copies.
    tracks = np.zeros((SAMPLES, total * 8, 3), dtype=np.float32)
    ranges = []
    begin = 0
    for group in groups:
        ranges.append(slice(begin, begin + 8 * len(group)))
        begin += 8 * len(group)
    for frame in range(max(BEATS.values()) + SAMPLES):
        pose(frame)
        for group, offset, start, origin in zip(
            groups, ranges, BEATS.values(), SOURCE, strict=True
        ):
            age = frame - start
            if 0 <= age < SAMPLES:
                coords = tracks[age, offset]
                for j, ob in enumerate(group):
                    if ob.hide_render:
                        # Zero area at the contact until this chip's launch.
                        continue
                    basis = Matrix.LocRotScale(
                        ob.location - origin, ob.rotation_euler, ob.scale
                    )
                    for k, vertex in enumerate(ob.data.vertices):
                        coords[j * 8 + k] = basis @ vertex.co
    if not np.array_equal(tracks[-1], tracks[-2]):
        raise ValueError("Sample window ends in motion")
    return groups, ranges, tracks


def mesh(group, key, first, pose):
    chips = Chips(0)
    chips.vertices = pose.tolist()
    for j, obj in enumerate(group):
        m = obj.data
        if len(m.vertices) != 8:
            raise ValueError("Unexpected chip")
        attr = m.color_attributes["Color"].data
        for poly in m.polygons:
            chips.faces.append(tuple(8 * j + i for i in poly.vertices))
            chips.colors.extend([tuple(attr[i].color) for i in poly.loop_indices])
    ob = chips.make("SM_Vale_Fragments_" + key)
    m = ob.data
    uv = m.uv_layers.new(name="Motion")
    for loop in m.loops:
        row, x = divmod(first + loop.vertex_index, WIDTH)
        uv.data[loop.index].uv = ((x + 0.5) / WIDTH, 1 - (row + 0.5) / HEIGHT)
    return ob


def texture(folder, tracks, *, table=TABLE, height=HEIGHT, rows=ROWS):
    # Signed displacements in local art metres. RGB is data, alpha stays one
    # so that premultiplication cannot change the RGB channels.
    image = bpy.data.images.new(
        table, width=WIDTH, height=height, float_buffer=True, alpha=True
    )
    image.colorspace_settings.name = "Non-Color"
    if len(tracks) * rows > height or tracks.shape[1] > rows * WIDTH:
        raise ValueError("Displacement table overflow")
    values = np.zeros((height, WIDTH, 4), dtype="f")
    values[:, :, 3] = 1
    delta = tracks - tracks[-1]
    for age, d in enumerate(delta):
        values[age * rows : (age + 1) * rows].reshape(-1, 4)[: len(d), :3] = d
    image.pixels.foreach_set(values[::-1].copy().ravel())
    settings = bpy.context.scene.render.image_settings
    settings.file_format = "OPEN_EXR"
    settings.color_depth = "16"
    settings.color_mode = "RGBA"
    settings.exr_codec = "ZIP"
    image.save_render(str(folder / table), scene=bpy.context.scene)
    raw = bpy.data.images.load(str(folder / table), check_existing=False)
    raw.colorspace_settings.name = "Non-Color"
    result = np.empty_like(values)
    raw.pixels.foreach_get(result.ravel())
    result = result[::-1].copy()
    if not np.allclose(result, values.astype(np.float16), atol=2e-5):
        raise ValueError("Signed half-float displacement changed")
    return result


def check(folder, spec, first, poses, values, *, rows=ROWS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(
        filepath=str(folder / (spec["name"] + ".fbx")),
        import_colors="LINEAR",
        use_anim=False,
    )
    (ob,) = bpy.context.scene.objects
    m = ob.data
    if (
        m.materials.keys() != ["ValeFracture"]
        or not np.allclose(ob.matrix_world, np.eye(4), atol=1e-5)
        or len(m.vertices) != poses.shape[1]
        or m.color_attributes["Color"].domain != "CORNER"
    ):
        raise ValueError("Unexpected motion mesh")
    uv = np.array([d.uv[:] for d in m.uv_layers["Motion"].data])
    x = np.floor(uv[:, 0] * WIDTH).astype(int)
    row = np.floor((1 - uv[:, 1]) * len(values)).astype(int)
    idx = row * WIDTH + x - first
    if sorted(set(idx)) != list(range(poses.shape[1])):
        raise ValueError("Incomplete coordinates")
    base = np.array([m.vertices[loop.vertex_index].co[:] for loop in m.loops])
    worst = 0.0
    for age, p in enumerate(poses):
        moved = values[age * rows + row, x, :3] + base
        worst = max(worst, float(np.linalg.norm(moved - p[idx], axis=1).max()))
    if not np.isfinite(base).all() or worst > 0.01:
        raise ValueError("Playback drift " + str(worst))
    return worst


def bake(folder):
    folder.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    groups, ranges, tracks = sample(bpy.context.scene)
    values = texture(folder, tracks)
    assets = []
    for key, group, region, origin in zip(BEATS, groups, ranges, SOURCE, strict=True):
        poses = tracks[:, region]
        ob = mesh(group, key, region.start, poses[-1])
        assets.append(
            write_fbx(
                ob,
                folder,
                cue=key,
                chips=len(group),
                origin_m=list(origin),
                motion_bounds=[poses.min((0, 1)).tolist(), poses.max((0, 1)).tolist()],
            )
        )
    errors = [
        check(folder, s, r.start, tracks[:, r], values)
        for s, r in zip(assets, ranges, strict=True)
    ]
    save_json(
        folder / "motion.json",
        dict(
            table=TABLE,
            sha256=digest(folder / TABLE),
            format="RGBA16F",
            size=[WIDTH, HEIGHT],
            samples=SAMPLES,
            fps=FPS,
            rows_per_sample=ROWS,
            max_error_m=max(errors),
            meshes=assets,
        ),
    )


if __name__ == "__main__":
    bake(Path(sys.argv[sys.argv.index("--") + 1]).resolve() / "StreetDamage" / "Motion")
