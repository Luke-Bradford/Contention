"""Look-dev street for the hybrid art pipeline (#52): panel blocks from a painted facade, CC0 ground and props,
an overcast sky, rendered from the gameplay (RTS) camera and from street level.

Run inside Blender 5.x:
    blender -b -P tools/art/buildings/street_scene.py -- --spec D:/Contention/tools/gen/facades/panel9_layout.json
        --texture D:/Contention/tools/gen/facades/panel9_a.png --cc0 D:/Contention/tools/cc0 --out build/art/street [--samples 96]

Uses ambientCG materials (<cc0>/ambientcg) and Poly Haven models and skies (<cc0>/polyhaven), fetched by
tools/assets/fetch_cc0.py and fetch_polyhaven.py. Outputs street_rts.png and street_ground.png.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import sys

import bpy
from mathutils import Vector

HERE = pathlib.Path(__file__).resolve().parent
for p in (HERE, HERE.parent, HERE.parent / "vegetation"):  # panel_block, facade_spec, bare_tree
    sys.path.insert(0, str(p))
import bare_tree  # noqa: E402
import panel_block as pb  # noqa: E402
from facade_spec import Facade  # noqa: E402


def args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--texture", required=True)
    ap.add_argument("--cc0", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--hdri", default="overcast_soil_puresky")
    ap.add_argument("--seed", type=int, default=11)
    return ap.parse_args(argv)


def maps(nt, folder: pathlib.Path, scale: float):
    """ambientCG maps (Color x AO, Roughness, NormalGL) box-projected in world space, `scale` metres per tile.
    Returns (color, roughness, normal) output sockets; any may be None."""
    geo = nt.nodes.new("ShaderNodeNewGeometry")  # world position: tiles stay square on scaled slabs
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / scale,) * 3
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])

    def tex(suffix, cs):
        f = next(folder.glob(f"*_{suffix}.jpg"), None)
        if f is None:
            return None
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(f), check_existing=True)
        t.image.colorspace_settings.name = cs
        t.projection = "BOX"  # walls and kerb sides get their own projection instead of smeared XY
        t.projection_blend = 0.2
        nt.links.new(mp.outputs[0], t.inputs["Vector"])
        return t

    col, rough, nor, ao = tex("Color", "sRGB"), tex("Roughness", "Non-Color"), tex("NormalGL", "Non-Color"), \
        tex("AmbientOcclusion", "Non-Color")
    c = col.outputs["Color"] if col else None
    if col and ao:
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 0.8
        nt.links.new(col.outputs["Color"], mul.inputs[6]); nt.links.new(ao.outputs["Color"], mul.inputs[7])
        c = mul.outputs[2]
    n = None
    if nor:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nor.outputs["Color"], nm.inputs["Color"])
        n = nm.outputs[0]
    return c, (rough.outputs["Color"] if rough else None), n


def mix(nt, kind: str, fac, a, b):
    node = nt.nodes.new("ShaderNodeMix"); node.data_type = kind
    nt.links.new(fac, node.inputs["Factor"])
    i = {"RGBA": (6, 7), "FLOAT": (2, 3), "VECTOR": (4, 5)}[kind]
    nt.links.new(a, node.inputs[i[0]]); nt.links.new(b, node.inputs[i[1]])
    return node.outputs[{"RGBA": 2, "FLOAT": 0, "VECTOR": 1}[kind]]


def noise_mask(nt, scale: float, lo: float, hi: float, detail=4.0):
    """World-space noise squeezed to a 0..1 mask between `lo` and `hi`."""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = lo, hi
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
    return mr.outputs[0]


def tint(nt, sock, value: float):
    """Darken/brighten a colour socket by a constant factor."""
    node = nt.nodes.new("ShaderNodeMix"); node.data_type = "RGBA"; node.blend_type = "MULTIPLY"
    node.inputs["Factor"].default_value = 1.0
    nt.links.new(sock, node.inputs[6]); node.inputs[7].default_value = (value, value, value, 1)
    return node.outputs[2]


def pbr(name: str, folder: pathlib.Path, scale: float, value=1.0, wet=0.0):
    """One ambientCG material. `value` scales its albedo; `wet` (0..1) adds dark glossy puddle patches."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = pb.principled(m)
    c, r, n = maps(nt, folder, scale)
    if c is not None:
        c = tint(nt, c, value)
    if wet > 0 and c is not None and r is not None:
        puddle = noise_mask(nt, 0.08, 0.62 - 0.12 * wet, 0.66 - 0.12 * wet)
        c = mix(nt, "RGBA", puddle, c, tint(nt, c, 0.45))
        flat = nt.nodes.new("ShaderNodeValue"); flat.outputs[0].default_value = 0.04
        r = mix(nt, "FLOAT", puddle, r, flat.outputs[0])
    if c is not None:
        nt.links.new(c, b.inputs["Base Color"])
    if r is not None:
        nt.links.new(r, b.inputs["Roughness"])
    if n is not None:
        nt.links.new(n, b.inputs["Normal"])
    return m


def ground(name: str, a: pathlib.Path, b_: pathlib.Path, scale_a: float, scale_b: float, value=1.0):
    """Two ambientCG grounds (e.g. dead grass and mud) blended by large world-space noise patches."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = pb.principled(m)
    ca, ra, na = maps(nt, a, scale_a)
    cb, rb, nb = maps(nt, b_, scale_b)
    f = noise_mask(nt, 0.05, 0.42, 0.58, detail=6.0)
    nt.links.new(tint(nt, mix(nt, "RGBA", f, ca, cb), value), bsdf.inputs["Base Color"])
    nt.links.new(mix(nt, "FLOAT", f, ra, rb), bsdf.inputs["Roughness"])
    nt.links.new(mix(nt, "VECTOR", f, na, nb), bsdf.inputs["Normal"])
    return m


def slab(name, x0, y0, x1, y1, z, mat, thick=0.15):
    bpy.ops.mesh.primitive_cube_add(location=((x0 + x1) / 2, (y0 + y1) / 2, z - thick / 2))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = ((x1 - x0) / 2, (y1 - y0) / 2, thick / 2)
    ob.data.materials.append(mat)
    return ob


def import_model(models: pathlib.Path, aid: str):
    """Import a Poly Haven glTF once; returns its root objects (hidden template)."""
    f = models / aid / f"{aid}.gltf"
    if not f.exists():
        print(f"[street] missing {f}", flush=True)
        return []
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(f))
    new = [o for o in bpy.data.objects if o not in before]
    return [o for o in new if o.parent is None or o.parent not in new]


def place(roots, loc, rot_z=0.0, scale=1.0):
    """Linked duplicate of an imported model's hierarchy at a location."""
    out = []
    for r in roots:
        dup = r.copy()
        if r.data is not None:
            dup.data = r.data
        bpy.context.scene.collection.objects.link(dup)
        for c in r.children_recursive:
            cc = c.copy(); bpy.context.scene.collection.objects.link(cc); cc.parent = dup
        for o in [dup, *dup.children_recursive]:
            o.hide_render = False
        dup.location = Vector(loc)
        dup.rotation_euler = (0, 0, rot_z)
        dup.scale = (scale,) * 3
        out.append(dup)
    return out


def world(hdri: pathlib.Path):
    w = bpy.data.worlds.new("sky"); bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(str(hdri))
    nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value = 0.7


def main():
    a = args()
    rng = random.Random(a.seed)
    cc0 = pathlib.Path(a.cc0)
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    spec_d = json.loads(pathlib.Path(a.spec).read_text(encoding="utf-8")); spec_d["bays"] = tuple(spec_d["bays"])
    spec = Facade(**spec_d)
    tex = pathlib.Path(a.texture).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    hdri = next((cc0 / "polyhaven" / "hdri" / a.hdri).glob("*.hdr"))
    world(hdri)

    # --- blocks: a shelled one north of the road, a ruined one south of it, facing each other
    tm = pb.TexMap(spec, tex)
    amb = cc0 / "ambientcg"
    wall = tm.wall_rgb(spec, tex)
    print(f"[street] painted wall colour (linear) {tuple(round(v, 3) for v in wall)}", flush=True)
    mats = [pb.facade_material("facade", tex, glass=False), pb.facade_material("facade_glass", tex, glass=True),
            pb.concrete_material("concrete", wall), pbr("plinth", amb / "Concrete042A", 2.0, value=0.3),
            pb.interior_material(), pbr("debris", amb / "Gravel043", 1.5, value=0.6), pb.rust_material()]
    L = 2 * spec.width
    # A block is built with its front facade on y=0 facing -y, extending to +y.
    north, _ = pb.block(spec, tm, argparse.Namespace(sections=2, depth=12.0, state="damaged", seed=a.seed), mats)
    north.location = (-L / 2 - 6, 9.5, 0)
    south = pb.block(spec, tm, argparse.Namespace(sections=2, depth=12.0, state="ruined", seed=a.seed), mats)
    for o in filter(None, south):  # block and its rubble: turn to face the road from the south
        o.rotation_euler = (0, 0, math.pi)
        o.location = (L / 2 + 4, -9.5, 0)

    # --- ground: asphalt road along x, concrete pavements, mud and grass verges
    asphalt = pbr("asphalt", amb / "Asphalt031", 4.0, value=0.45, wet=0.6)
    pave = pbr("pavement", amb / "Concrete042A", 2.5, value=0.6, wet=0.3)
    mud = ground("verge", amb / "Grass004", amb / "Ground110", 3.0, 2.5, value=0.6)
    slab("road", -120, -5, 120, 5, 0.0, asphalt)
    slab("pave_n", -120, 5, 120, 8, 0.12, pave)
    slab("pave_s", -120, -8, 120, -5, 0.12, pave)
    slab("verge_n", -120, 8, 120, 120, 0.05, mud)
    slab("verge_s", -120, -120, 120, -8, 0.05, mud)

    # --- props from Poly Haven
    models = cc0 / "polyhaven" / "models"
    kit = {k: import_model(models, k) for k in ("concrete_road_barrier", "concrete_road_barrier_02", "covered_car",
                                                 "modular_electricity_poles", "street_lamp_01", "metal_trash_can",
                                                 "old_tyre", "rusted_wheel_rim_01", "water_manhole_cover",
                                                 "utility_box_01")}
    for roots in kit.values():  # templates stay out of the render; placed copies are what you see
        for r in roots:
            for o in [r, *r.children_recursive]:
                o.hide_render = True
                o.location.z -= 1000
    for i in range(7):  # a checkpoint chicane across the road
        k = "concrete_road_barrier" if i % 2 else "concrete_road_barrier_02"
        place(kit[k], (-6 + i * 1.9 + rng.uniform(-0.3, 0.3), -1.5 + (i % 3) * 1.6, 0), rng.uniform(-0.4, 0.4))
    place(kit["covered_car"], (12, 3.2, 0), math.radians(8))
    place(kit["covered_car"], (-22, -3.4, 0), math.radians(185))
    for x in range(-60, 61, 30):
        place(kit["modular_electricity_poles"], (x, 6.5, 0.12), 0)
        place(kit["street_lamp_01"], (x + 15, -6.5, 0.12), math.pi)
    for x in (-14, 3, 21):
        place(kit["metal_trash_can"], (x, 7.2, 0.12), rng.uniform(0, 6))
    for _ in range(6):
        place(kit["old_tyre"], (rng.uniform(-10, 10), rng.uniform(-4, 4), 0), rng.uniform(0, 6))
    place(kit["water_manhole_cover"], (4, 0, 0.005))
    place(kit["utility_box_01"], (-3, 7.0, 0.12), math.pi)

    # --- bare trees on the verges, kept off the road, the blocks and the rubble
    variants = [bare_tree.tree(f"tree_{i}", a.seed * 100 + i, 7.5 + 1.5 * i) for i in range(4)]
    for t in variants:
        t.hide_render = True
        t.location.z -= 1000
    # footprints + 3 m: north block x -L/2-6 .. L/2-6; south block x -L/2+4 .. L/2+4 with rubble spilling
    # ~11 m past its broken (west) end. Boxes are x0, y0, x1, y1.
    keep_out = [(-L / 2 - 9, 6.5, L / 2 - 3, 24.5), (-L / 2 - 10, -24.5, L / 2 + 7, -6.5)]
    planted = 0
    for _ in range(10_000):  # rejection sampling, capped in case the keep-out boxes ever cover the area
        if planted == 40:
            break
        x, y = rng.uniform(-90, 90), rng.choice((-1, 1)) * rng.uniform(9, 60)
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in keep_out):
            continue
        t = rng.choice(variants)
        dup = t.copy(); dup.data = t.data; sc.collection.objects.link(dup)
        dup.hide_render = False
        dup.location = (x, y, 0.0)
        dup.rotation_euler = (rng.gauss(0, 0.03), rng.gauss(0, 0.03), rng.uniform(0, 2 * math.pi))
        dup.scale = (rng.uniform(0.85, 1.25),) * 3
        planted += 1
    if planted < 40:
        print(f"[street] only {planted} trees fit outside the keep-out boxes", flush=True)

    # --- render
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"

    def shoot(name, loc, target, lens, w=1920, h=1080):
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name)); sc.collection.objects.link(cam)
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.clip_end = 2000
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = w, h
        sc.render.filepath = str(out / f"{name}.png")
        bpy.ops.render.render(write_still=True)

    # gameplay camera: ~85 m from the focus, pitched ~30 degrees (the target frame's angle), looking north-east
    shoot("street_rts", (-62, -48, 44), (4, 2, 4), 32)
    shoot("street_ground", (-34, 1.0, 1.7), (10, 1, 6), 24)


if __name__ == "__main__":
    main()
