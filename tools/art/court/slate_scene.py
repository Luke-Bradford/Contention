"""Compare the two sets of house meshes in a single camera and fixed lighting."""

import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from street_verify import PARENT, sha, verify
from house_light import lamps, material, product
from house_clock import START, RISE, COUNT
from house_fall import broken
from slate_plan import STATES

LOOKS = ("intact", "bay", "previous", "split", "exposed", "fire", "cold")


def finish(ob, path, stage):
    if not stage:
        return lambda heat: None
    texture = bpy.data.images.load(str(path), check_existing=True)
    texture.colorspace_settings.name = "Non-Color"
    stages = []
    for slot in ob.material_slots:
        m = slot.material.copy()
        slot.material = m
        t = m.node_tree
        make = t.nodes.new
        wire = t.links.new
        bs = t.nodes["Principled BSDF"]
        pigment = bs.inputs["Base Color"]
        uv = make("ShaderNodeUVMap")
        uv.uv_map = "RoomWear"
        tex = make("ShaderNodeTexImage")
        tex.image = texture
        tex.extension = "EXTEND"
        wire(uv.outputs[0], tex.inputs[0])
        layers = make("ShaderNodeSeparateColor")
        wire(tex.outputs[0], layers.inputs[0])
        scale = make("ShaderNodeValue")
        stages.append(scale)
        for i, (tone, amount) in enumerate(
            [
                ((0.221, 0.172, 0.121), 0.72),
                ((0.077, 0.071, 0.066), 1),
                ((0.18, 0.158, 0.138), 0.78),
            ]
        ):
            mix = make("ShaderNodeMixRGB")
            if i == 1:
                mix.blend_type = "MULTIPLY"
            factor = product(t, layers.outputs[i], amount)
            if stage == 1 and not i:
                v = make("ShaderNodeSeparateXYZ")
                wire(uv.outputs[0], v.inputs[0])
                below = make("ShaderNodeMath")
                below.operation = "LESS_THAN"
                wire(v.outputs["Y"], below.inputs[0])
                below.inputs[1].default_value = 0.5
                factor = product(t, factor, below.outputs[0])
            if i:
                factor = product(t, factor, scale.outputs[0])
            wire(factor, mix.inputs[0])
            if pigment.is_linked:
                wire(pigment.links[0].from_socket, mix.inputs[1])
            else:
                mix.inputs[1].default_value = pigment.default_value
            mix.inputs[2].default_value = (*tone, 1)
            wire(mix.outputs[0], pigment)

    def apply(heat):
        for stage in stages:
            stage.outputs[0].default_value = heat

    return apply


def install(folder, record, old):
    path = folder / (record["name"] + ".fbx")
    tex = folder / record["mask"]
    if sha(path) != record["sha256"] or sha(tex) != record["mask_sha256"]:
        raise ValueError("Changed swap")
    bpy.ops.wm.fbx_import(filepath=str(path), import_colors="LINEAR", use_anim=False)
    (ob,) = bpy.context.selected_objects
    ob.matrix_world = old.matrix_world.copy()
    for key in ("Ridge", "Weather"):
        ob[key] = old[key]
    for a, b in zip(ob.material_slots, old.material_slots, strict=True):
        a.material = b.material
    return ob, finish(ob, tex, STATES.index(record["state"]))


def prepare(court, folder, h, samples, views):
    from runoff_scene import basis

    if (
        h not in (40, 150)
        or not 1 <= samples <= 256
        or not views
        or any(k not in LOOKS for k in views)
        or len(set(views)) != len(views)
    ):
        raise ValueError("Unknown view or samples")
    root = court / "Organic"
    verify(root / "StreetDamage")
    records = json.loads((folder / "slate_kit.json").read_bytes())["meshes"]
    sc, rec, _ = basis(court, h, samples)
    suffix = "_Far" if h == 150 else ""
    old = sc.objects[PARENT + "_OpenRoof" + suffix]
    sc.render.fps = 24
    sc.view_settings.exposure += 0.85
    walls = [
        install(
            folder,
            next(m for m in records if m["name"] == PARENT + "_" + s + suffix),
            old,
        )
        for s in STATES
    ]
    ((intact, _), (bay, early), (first, raw), (later, burn)) = walls
    early(0)
    raw(0)
    bay.hide_render = True
    sc.view_layers[0].update()
    origin = old.location.copy()
    if (origin - Vector((481.666667, 577, 11.8109))).length > 0.01:
        raise ValueError(origin)
    fall, _ = broken(sc)
    fire = lamps(sc, origin)
    air = []
    if "fire" in views:
        for side, start in [("Room", START), ("Plume", RISE)]:
            src = (
                root
                / "HouseFire"
                / side
                / "data"
                / f"fluid_data_{131 - start + 1:04}.vdb"
            )
            if not src.is_file():
                raise FileNotFoundError(src)
            air.append(material(sc, root / "HouseFire", origin, side == "Plume"))
    # The two heights share a target on the street side of the house.
    sc.camera.location += Vector((491.0, 576.1, 14.7)) - Vector((501.11, 584.95, 13.64))
    sc.cycles.volume_step_rate = 1.16
    sc.cycles.volume_max_steps = 240
    sc.cycles.volume_bounces = 0
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    return sc, rec, old, walls, fall, fire, air


def render(court, folder, out, h, samples, views):
    sc, rec, old, walls, fall, fire, air = prepare(court, folder, h, samples, views)
    ((intact, _), (bay, _), (first, _), (later, burn)) = walls
    out.mkdir()
    for look in views:
        lit = look == "fire"
        f = 131 if lit else COUNT - 1
        sc.frame_set(f)
        for k, obj in [
            ("intact", intact),
            ("bay", bay),
            ("previous", old),
            ("split", first),
        ]:
            obj.hide_render = look != k
        later.hide_render = look not in ("exposed", "fire", "cold")
        burn(1 if look == "cold" else 0.71 if lit else 0)
        for o in sc.objects:
            if o.get("event", -1) in (2, 3):
                o.hide_render = look == "intact"
        fall(0 if later.hide_render else f)
        fire(f, not lit)
        for pose in air:
            pose(f, not lit)
        sc.view_layers[0].update()
        sc.render.filepath = str(out / (look + ".png"))
        print(look, h, sc.view_settings.view_transform, flush=True)
        bpy.ops.render.render(write_still=True, scene=sc.name)
    rec["eye"] = list(sc.camera.location)
    rec["matrix"] = [list(r) for r in sc.camera.matrix_world]
    rec["looks"] = views
    (out / "pose.json").write_text(json.dumps(rec, indent=2), encoding="utf8")


if __name__ == "__main__":
    court, stage, junction, travel, folder, out, h, samples, *views = sys.argv[
        sys.argv.index("--") + 1 :
    ]
    sys.path.extend(
        str(Path(s).resolve(strict=True)) for s in [stage, junction, travel]
    )
    render(
        Path(court).resolve(strict=True),
        Path(folder).resolve(strict=True),
        Path(out).resolve(),
        int(h),
        int(samples),
        views or list(LOOKS),
    )
