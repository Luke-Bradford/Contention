"""Animate the imported roofs and displacement tables in the actual street scene."""

from pathlib import Path
import sys
import json
import numpy as np
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_clock import HERE, START, RISE, FPS
from street_timing import FRAMES
from street_stage import fragments, impacts
from house_stage import dust, embers
from street_verify import sha
from slate_clock import CUES, LEAD, ROOM, COUNT, stage, scorch, REGIONS, cropped
from slate_verify import check
from slate_scene import prepare


def load_drop(folder, data):
    spec = data["mesh"]
    path = folder / (spec["name"] + ".fbx")
    table = folder / data["table"]
    if sha(path) != spec["sha256"] or sha(table) != data["sha256"]:
        raise ValueError("Changed motion")
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors="LINEAR", use_anim=False)
    (obj,) = bpy.context.selected_objects
    m = obj.data
    w, h = data["size"]
    image = bpy.data.images.load(str(table))
    image.colorspace_settings.name = "Non-Color"
    buf = np.empty((h, w, 4), "f")
    image.pixels.foreach_get(buf.ravel())
    values = buf[::-1]
    rest = np.array([v.co[:] for v in m.vertices], "f")
    uv = np.zeros((len(rest), 2))
    for loop in m.loops:
        uv[loop.vertex_index] = m.uv_layers["Motion"].data[loop.index].uv
    x = (uv[:, 0] * w).astype(int)
    y = ((1 - uv[:, 1]) * h).astype(int)
    if sorted((y * w + x).tolist()) != list(range(data["vertices"])):
        raise ValueError("Motion coordinates")

    def move(sample):
        row = y + sample * data["rows_per_sample"]
        m.vertices.foreach_set("co", (rest + values[row, x, :3]).ravel())
        m.update()

    return obj, move


def play(folder, data, origin):
    obj, move = load_drop(folder, data)
    obj.location = origin
    mat = bpy.data.materials["ValeFracture"].copy()
    obj.data.materials[0] = mat
    t = mat.node_tree
    base = t.nodes["Principled BSDF"].inputs["Base Color"]
    mix = t.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[2].default_value = (0.115, 0.103, 0.09, 1)
    t.links.new(base.links[0].from_socket, mix.inputs[1])
    t.links.new(mix.outputs[0], base)

    def pose(age, heat, count):
        obj.hide_render = age < 0
        if age < 0:
            return
        move(min(age, count - 1))
        mix.inputs[0].default_value = heat

    return pose


def arrange(court, h, samples):
    root = court / "Organic"
    folder = root / "Slate"
    check(folder)
    motion = json.loads((HERE / "slate_motion.json").read_bytes())
    if motion["fps"] != FPS:
        raise ValueError("Tile playback rate")
    sc, rec, old, walls, fall, fire, air = prepare(
        court, folder / "Kit", h, samples, ["fire"]
    )
    old.hide_render = True
    origin = old.location.copy()
    # Replace only the held structural debris with its original moving cues.
    for obj in list(sc.objects):
        if obj.get("event", -1) in range(4):
            bpy.data.objects.remove(obj, do_unlink=True)
    rubble = fragments(sc)
    grit = impacts(sc)
    plaster = dust(sc, origin)
    flecks = embers(sc, origin)
    drops = [play(folder / "Fall", item, origin) for item in motion["batches"]]

    def pose(frame, cold=False):
        index = stage(frame)
        s = min(FRAMES - 1, frame + LEAD)
        f = max(0, frame - ROOM)
        heat = 1 if cold else scorch(frame)
        sc.frame_set(f)
        for j, (obj, shade) in enumerate(walls):
            obj.hide_render = index != j
            if j == 3:
                shade(heat)
        rubble(s)
        grit(s if frame >= CUES[0] else FRAMES - 1)
        for cue, movement in zip(CUES[1:], drops, strict=True):
            movement(frame - cue, heat, motion["samples"])
        fall(f)
        for action in [fire, plaster, flecks, *air]:
            action(f, cold)
        sc.view_layers[0].update()

    return sc, rec, pose


def render(court, out, h, samples, device, frames):
    if h not in (40, 150) or not 1 <= samples <= 256 or device not in ("GPU", "CPU"):
        raise ValueError("Choose height, samples and GPU or CPU")
    for frame in frames:
        stage(frame)
    if len(frames) != len(set(frames)):
        raise ValueError("Duplicate frame")
    if out.exists():
        raise FileExistsError(out)
    for side, start in [("Room", START), ("Plume", RISE)]:
        for f in range(start, COUNT - ROOM):
            path = (
                court
                / "Organic/HouseFire"
                / side
                / "data"
                / f"fluid_data_{f - start + 1:04}.vdb"
            )
            if not path.is_file():
                raise FileNotFoundError(path)
    sc, rec, pose = arrange(court, h, samples)
    if device == "GPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        if not any(d.type == "OPTIX" for d in prefs.get_devices_for_type("OPTIX")):
            raise ValueError("Use CPU without OptiX")
        sc.cycles.device = "GPU"
        sc.cycles.denoiser = "OPTIX"
    rec["eye"] = list(sc.camera.location)
    rec["matrix"] = [list(r) for r in sc.camera.matrix_world]
    rec["device"] = device
    out.mkdir()
    (out / "pose.json").write_text(json.dumps(rec, indent=2), encoding="utf8")

    def draw(frame, cold=False):
        pose(frame, cold)
        r = sc.render
        r.use_border = r.use_crop_to_border = not cold and cropped(frame)
        if r.use_border:
            x, y, w, ht = REGIONS[h]
            r.border_min_x, r.border_max_x = (x + 0.25) / 1920, (x + w + 0.25) / 1920
            r.border_min_y = (1080 - y - ht + 0.25) / 1080
            r.border_max_y = 1 if y == 0 else (1080 - y + 0.25) / 1080
        label = "cold" if cold else f"{frame:04}"
        sc.render.filepath = str(out / (label + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)

    draw(COUNT - 1, True)
    for frame in frames or [0, *range(CUES[0], COUNT)]:
        draw(frame)


if __name__ == "__main__":
    court, stage_dir, junction, travel, out, h, samples, device, *frames = sys.argv[
        sys.argv.index("--") + 1 :
    ]
    sys.path.extend(
        str(Path(s).resolve(strict=True)) for s in [stage_dir, junction, travel]
    )
    render(
        Path(court).resolve(strict=True),
        Path(out).resolve(),
        int(h),
        int(samples),
        device,
        list(map(int, frames)),
    )
