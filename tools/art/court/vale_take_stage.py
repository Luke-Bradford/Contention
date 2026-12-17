"""CPU-only assembly of the Vale street, structural drops and vehicle takes."""

import json
from pathlib import Path
import sys
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from junction_clock import TRUCK, FPS, COUNT, REGION
from junction_stage import assemble, deps, prune, sun
from mobility_stage import strips
from mobility_lane import ruts
from vale_take_clock import FALL, IGNITION, selection, state, ROLES


def roof(sc, root, h):
    from slate_scene import install
    from slate_film import play
    from slate_verify import check
    from street_verify import PARENT

    folder = root / "Slate"
    check(folder)
    parts = json.loads((folder / "Kit/slate_kit.json").read_bytes())["meshes"]
    motion = json.loads((folder / "Fall/slate_motion.json").read_bytes())
    suffix = "_Far" if h == 150 else ""
    old = [
        sc.objects[name]
        for name in (
            PARENT,
            PARENT + "_OpenBay" + suffix,
            PARENT + "_OpenRoof" + suffix,
        )
    ]
    patches = [o for o in sc.objects if o.name.startswith("Slipping tiles")]
    if len(patches) != 15 or motion["fps"] != FPS:
        raise ValueError("Wrong original roof or clock")
    groups = []
    for key in ("Pitch", "BrokenBay", "Split"):
        (item,) = [m for m in parts if m["name"] == PARENT + "_" + key + suffix]
        ob, heat = install(folder / "Kit", item, old[2])
        heat(0)
        groups.append(ob)
    fall = play(folder / "Fall", motion["batches"][0], old[2].location.copy())

    def pose(f):
        for ob in old + patches:
            ob.hide_render = True
        role = state(f)
        for ob, key in zip(groups, ROLES, strict=True):
            ob.hide_render = role != key
        fall(f - FALL, 0, motion["samples"])

    return pose


def record(sc, h):
    from street_stage import SOURCE

    cam = sc.camera
    return dict(
        height=h,
        lens=cam.data.lens,
        matrix=[list(r) for r in cam.matrix_world],
        eye=list(cam.location),
        sun=list(sc.objects["Sun"].matrix_world.to_3x3().col[2]),
        points=[list(p) for p in SOURCE[:2]],
    )


def build(court, h, samples):
    from cab_fire import IGNITE

    if TRUCK + IGNITE != IGNITION:
        raise ValueError("Ignition clock")
    sc, pose, _, _ = assemble(court, h, "sun", samples)
    sc.cycles.device = "CPU"
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.render.use_persistent_data = True
    sc.cycles.volume_step_rate = 1.98
    sc.cycles.volume_max_steps = 186
    root = court / "Organic"
    from vale_take_land import profile

    profile(sc)
    ruts(sc)
    track = strips(sc, root / "Mobility/Kit", h)
    house = roof(sc, root, h)

    def place(f, cold=False):
        pose(f, cold)
        track(f)
        house(f)
        sc.view_layers[0].update()

    return sc, place


def depth_pass(sc, out):
    sc.render.use_compositing = True
    sc.view_layers[0].use_pass_z = True
    tree = bpy.data.node_groups.new("Junction depth", "CompositorNodeTree")
    sc.compositing_node_group = tree
    layers = tree.nodes.new("CompositorNodeRLayers")
    files = tree.nodes.new("CompositorNodeOutputFile")
    files.directory = str(out)
    files.file_name = ""
    files.format.media_type = "IMAGE"
    files.format.file_format = "OPEN_EXR"
    files.format.color_depth = "32"
    files.file_output_items.new("FLOAT", "Depth")
    tree.links.new(layers.outputs["Depth"], files.inputs["Depth"])
    tree.interface.new_socket(
        name="Image", in_out="OUTPUT", socket_type="NodeSocketColor"
    )
    tree.links.new(layers.outputs["Image"], tree.nodes.new("NodeGroupOutput").inputs[0])
    return files


def draw(court, out, h, samples, frames, proof=False):
    selected = selection(h, frames, samples)
    out.mkdir()
    sc, pose = build(court, h, samples)
    files = depth_pass(sc, out)
    first = None

    def shot(f, label, cold=False):
        nonlocal first
        pose(f, cold)
        rec = record(sc, h)
        if first is None:
            first = rec
            (out / "pose.json").write_text(json.dumps(rec, indent=2), encoding="utf8")
        if rec != first:
            raise ValueError("View or light shifted")
        folder = out / ("z" + label)
        folder.mkdir()
        files.directory = str(folder)
        sc.render.filepath = str(out / (label + ".png"))
        bpy.ops.render.render(write_still=True, scene=sc.name)
        (path,) = folder.glob("*Depth*.exr")
        img = bpy.data.images.load(str(path), check_existing=False)
        buf = np.empty(len(img.pixels), "f")
        img.pixels.foreach_get(buf)
        w, height = img.size
        z = buf.reshape(height, w, -1)[::-1, :, 0].copy()
        bpy.data.images.remove(img)
        if not np.isfinite(z).all() or z.min() <= 0:
            raise ValueError("Missing Z")
        np.save(out / ("z" + label + ".npy"), z, allow_pickle=False)

    if proof:
        for sky in ("sun", "cloud"):
            sun(sc, sky)
            for f in (0, 50, 89, 121, 163, 232):
                shot(f, f"{sky}-{f}")
            shot(COUNT - 1, sky + "-cold", True)
        return
    if h == 150:
        shot(0, "base")
        prune(sc, 99)
        x, y, w, height = REGION
        r = sc.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = (x + 0.25) / 1280, (x + w + 0.25) / 1280
        r.border_min_y, r.border_max_y = (
            (720 - y - height + 0.25) / 720,
            (720 - y + 0.25) / 720,
        )
    for f in selected:
        shot(f, f"{f:04}")


if __name__ == "__main__":
    court, vehicle, street, fire, out, h, samples, *frames = sys.argv[
        sys.argv.index("--") + 1 :
    ]
    sys.path.append(str(Path(fire).resolve(strict=True)))
    deps(Path(vehicle).resolve(strict=True), Path(street).resolve(strict=True))
    draw(
        Path(court).resolve(strict=True),
        Path(out).resolve(),
        int(h),
        int(samples),
        [] if frames == ["proof"] else list(map(int, frames)),
        frames == ["proof"],
    )
