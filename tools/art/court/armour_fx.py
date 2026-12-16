"""Presentation beats for the fixed Vale staging film. All event choices are authored."""

from math import pi
from random import Random
from mathutils import Matrix, Vector
from armour_motion import HITS, LEAD, FPS
from exchange_effects import lamp, lit, piece


def smoke(sc, folder, bind):
    import bpy
    from armour_flow import BINS, START, COUNT, emitters, clouds, STEP

    objects = []
    for side, records in emitters().items():
        grid = bpy.data.volumes.new("Drifting " + side)
        grid.filepath = str(folder / f"{side}_{START:04}.vdb")
        grid.is_sequence = True
        grid.frame_start = START
        grid.frame_offset = START - 1
        grid.frame_duration = COUNT - START
        grid.render.step_size = STEP
        ob = bpy.data.objects.new("Airborne " + side, grid)
        sc.collection.objects.link(ob)
        ob.matrix_world = bind @ Matrix.Translation(BINS[side][0])
        material = bpy.data.materials.new("Volume " + side)
        material.use_nodes = True
        grid.materials.append(material)
        tree = material.node_tree
        tree.nodes.remove(tree.nodes["Principled BSDF"])
        extinction = tree.nodes.new("ShaderNodeVolumeAbsorption")
        extinction.inputs["Color"].default_value = (0.012, 0.012, 0.012, 1)
        scatter = tree.nodes.new("ShaderNodeEmission")
        both = tree.nodes.new("ShaderNodeAddShader")
        for name, port, input in (
            ("density", "Fac", extinction.inputs["Density"]),
            ("light", "Vector", scatter.inputs["Color"]),
        ):
            attr = tree.nodes.new("ShaderNodeAttribute")
            attr.attribute_name = name
            tree.links.new(attr.outputs[port], input)
        tree.links.new(extinction.outputs[0], both.inputs[0])
        tree.links.new(scatter.outputs[0], both.inputs[1])
        tree.links.new(both.outputs[0], tree.nodes["Material Output"].inputs["Volume"])
        objects.append((ob, records, side))

    def pose(frame):
        sc.frame_set(frame)
        for ob, records, side in objects:
            ob.hide_render = not any(True for _ in clouds(frame, records))
            if not ob.hide_render:
                expected = folder / f"{side}_{frame:04}.vdb"
                if not expected.is_file():
                    raise FileNotFoundError(expected)

    return pose


def effects(sc, origin, contacts, view, bind, folder):
    rng = Random(5690)
    r = rng.uniform
    volume = smoke(sc, folder, bind)
    streak = lit("Passing light", (1, 0.53, 0.215), 71)
    white = lit("Glint", (1, 0.71, 0.36), 57)
    red = lit("Ember", (1, 0.208, 0.025), 9)
    solid = lit("Solid chips", (0.093, 0.063, 0.041), 0, 0.43)
    brass = lit("Solid flecks", (0.46, 0.27, 0.12), 0.14, 0.72)
    panel = lit("Solid paint", (0.235, 0.174, 0.092))
    chips = []
    flashes = []
    rebounds = []
    rays = []
    report = lamp(sc, "Short spill", origin, (1, 0.618, 0.231), 0.44)

    def chip(shader, point, start, vector, w, length, life=0):
        chips.append(
            (piece(sc, shader), point, start, vector, w, length, life, r(-10, 10))
        )

    scale = (0.26, 0.18, 0.23, 0.72, 1.37)
    for i, (at, point, delay, s) in enumerate(
        zip(HITS, contacts, LEAD, scale, strict=True)
    ):
        # A brief point, then a broken cue crossing the frame. No beam between units.
        born = at - delay
        axis = (point - origin).normalized()
        light = lamp(
            sc, "Contact spill", point + Vector((-0.24, 0, 0.125)), (1, 0.51, 0.21), 0.4
        )
        rays.append((piece(sc, streak), axis, point, born, at, s, light))
        for j in range(5):
            d = (axis + Vector(tuple(r(-0.32, 0.32) for _ in range(3)))).normalized()
            flashes.append(
                (piece(sc, white if j < 2 else red), origin, d, born, s * r(0.27, 0.87))
            )
        if i < 3:
            for j in range(2):
                chip(
                    brass,
                    origin - axis * 1.48,
                    born + j,
                    Vector((r(-2.0, -1.1), r(-1, 1), r(0.17, 1.8))),
                    0.017,
                    0.046,
                )
                if view != "40":
                    small = chips.pop()
                    small[0].hide_render = True
        if i < 3:
            # A cosmetic skip fades without suggesting a second hit.
            d = Vector((-r(0.23, 0.56), 1, r(0.17, 0.46))).normalized()
            rebounds.append((piece(sc, streak), at, point, d))
        for j in range((11, 8, 14, 36, 71)[i]):
            d = Vector(
                (
                    -r(0.34, 1.46),
                    r(-0.5, 1.7) if i < 3 else r(-1.34, 1.51),
                    r(-0.81, 1.37),
                )
            )
            size = r(0.005, 0.017) * (1 if view == "detail" else 1.64)
            chip(
                white if j % 5 == 0 else red,
                point,
                at + r(0, 0.67),
                d * r(2.9, 10.6),
                size,
                r(0.036, 0.152),
                r(0.047, 0.231),
            )
        if i >= 3:
            for j in range(15 if i == 3 else 49):
                d = Vector((-r(1, 6), r(-5.2, 4.82), r(-1.47, 5.33)))
                chip(
                    solid if j % 3 else panel,
                    point,
                    at + r(0, 1.8),
                    d,
                    r(0.009, 0.04),
                    r(0.036, 0.115),
                )

    def pose(f):
        volume(f)
        report.energy = 0
        for ob, d, p, born, hit, s, light in rays:
            age = f - born
            if age in (0, 1):
                report.energy = (0.98 if not age else 0.13) * s * 2980
            ob.hide_render = not born < f < hit
            if not ob.hide_render:
                ob.location = origin.lerp(p, age / (hit - born))
                ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
                ob.scale = (0.013 + 0.014 * s, 0.013 + 0.014 * s, 0.54 + 0.36 * s)
            light.energy = (
                (1.0, 0.32, 0.05)[f - hit] * s**1.34 * 1320
                if f - hit in (0, 1, 2)
                else 0
            )
        for ob, p, d, born, s in flashes:
            ob.hide_render = f != born
            if not ob.hide_render:
                ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
                ob.location = p + d * s * 0.38
                ob.scale = (0.13 * s, 0.12 * s, 0.6 * s)
        for ob, born, p, d in rebounds:
            age = f - born
            ob.hide_render = age not in (1, 2)
            if not ob.hide_render:
                ob.location = p + d * (age * 2.07)
                ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
                ob.scale = (0.016 / age, 0.016 / age, 0.72 / age)
        for ob, p, born, v, w, length, life, spin in chips:
            t = (f - born) / FPS
            ob.hide_render = t < 0 or bool(life and t > life)
            if ob.hide_render:
                continue
            floor = bind.translation.z + 0.014 + w
            speed = (v.z**2 + 19.62 * max(0, p.z - floor)) ** 0.5
            hit = (v.z + speed) / 9.81
            if life and t > hit:
                ob.hide_render = True
                continue
            air = min(t, hit)
            hop = min(max(0, t - hit), 0.21 * speed / 4.905)
            loc = p + v * (air + 0.43 * hop)
            loc.z = (
                p.z + v.z * t - 4.905 * t * t
                if t < hit
                else floor + 0.21 * speed * hop - 4.905 * hop * hop
            )
            ob.location = loc
            if life:
                ob.scale = (w, w, length * (1.1 - t / life))
                ob.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
            else:
                ob.scale = (w, w, length)
                ob.rotation_euler = (0, pi / 2 + spin * (air - hit), spin * (air + hop))

    return pose
