"""Short lived lighting, wake, particulate and contact effects for the authored take."""

from math import sin, exp, cos, pi
from random import Random

import bpy
from mathutils import Vector

from bodywork_stage import BASE, BEATS, sphere
from exchange_timing import FPS, CONTACTS, FLIGHTS, MISS


def lit(name, rgb, power=0, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes["Principled BSDF"]
    node.inputs["Base Color"].default_value = (*rgb, 1)
    node.inputs["Metallic"].default_value = metallic
    node.inputs["Roughness"].default_value = 0.41
    node.inputs["Emission Color"].default_value = (*rgb, 1)
    node.inputs["Emission Strength"].default_value = power
    return mat


def piece(sc, mat, detail=1):
    ob = sphere(sc, detail)
    ob.data.materials.append(mat)
    ob.visible_shadow = mat.name.startswith("Solid")
    return ob


def aerosol(rgb, frequency=4.0):
    mat = bpy.data.materials.new("Low dust")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])

    def node(name):
        return nt.nodes.new("ShaderNode" + name)

    def wire(a, b):
        nt.links.new(a, b)

    def calc(op, a, b):
        n = node("Math")
        n.operation = op
        for socket, term in zip(n.inputs, [a, b]):
            if isinstance(term, float):
                socket.default_value = term
            else:
                wire(term, socket)
        return n.outputs[0]

    coord = node("TexCoord").outputs["Generated"]
    obj = node("ObjectInfo")
    noise = node("TexNoise")
    noise.noise_dimensions = "4D"
    wire(coord, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = frequency
    noise.inputs["Detail"].default_value = 3.2
    noise.inputs["Roughness"].default_value = 0.69
    wire(
        calc(
            "ADD", obj.outputs["Random"], calc("MULTIPLY", obj.outputs["Alpha"], 0.64)
        ),
        noise.inputs["W"],
    )
    d = node("VectorMath")
    d.operation = "DISTANCE"
    d.inputs[1].default_value = (0.5, 0.5, 0.5)
    wire(coord, d.inputs[0])
    radial = calc("SUBTRACT", 0.455, d.outputs["Value"])
    plume = calc(
        "ADD", radial, calc("MULTIPLY", calc("SUBTRACT", noise.outputs[0], 0.59), 0.98)
    )
    alpha = calc("MULTIPLY", calc("MAXIMUM", radial, 0.0), calc("MAXIMUM", plume, 0.0))
    density = calc("MULTIPLY", alpha, calc("MULTIPLY", obj.outputs["Alpha"], 45.0))
    gas = node("VolumePrincipled")
    gas.inputs["Color"].default_value = (*rgb, 1)
    wire(density, gas.inputs["Density"])
    wire(gas.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    return mat


def lamp(sc, name, location, colour, size):
    light = bpy.data.lights.new(name, "POINT")
    light.color = colour
    light.shadow_soft_size = size
    ob = bpy.data.objects.new(name, light)
    sc.collection.objects.link(ob)
    ob.location = location
    return light


def rig_fx(sc, origin, drive, height):
    rng = Random(819)
    r = rng.uniform
    wake = aerosol((0.52, 0.524, 0.536), 4.8)
    dust = aerosol((0.45, 0.363, 0.254))
    cloud = aerosol((0.377, 0.345, 0.30), 5.5)
    flash = lit("Core", (1, 0.39, 0.057), 124)
    trace = lit("Flight", (1, 0.578, 0.183), 43)
    incandescent = lit("Hot material", (1, 0.243, 0.039), 14)
    brass = lit("Solid glints", (0.69, 0.39, 0.102), 0.32, 0.62)
    chip = lit("Solid road", (0.086, 0.076, 0.064))
    ash = lit("Solid carbon", (0.016, 0.013, 0.012))
    emitters = []
    particles = []
    shots = []
    firelight = lamp(sc, "Firing light", origin, (1, 0.59, 0.197), 0.54)
    miss = BASE @ Vector(MISS)
    secondary = lamp(sc, "Kick", (miss + Vector((0, 0, 0.43))), (1, 0.475, 0.12), 0.36)
    for i, (hit, delay) in enumerate(zip(CONTACTS, FLIGHTS, strict=True)):
        start = hit - delay
        end = BASE @ (Vector(BEATS[i][1]) + Vector((drive.x(hit), 0, 0)))
        if i == 2 and not drive.broken:
            end = miss
        axis = (end - origin).normalized()
        scale = (0.82, 0.69, 1.28)[i]
        # The visible travel is an animation cue between two supplied points.
        # A few tapered highlights replace a continuous line across the road.
        star = []
        for j in range(6):
            ray = (
                axis + Vector((r(-0.36, 0.36), r(-0.22, 0.22), r(-0.32, 0.32)))
            ).normalized()
            bulb = piece(sc, flash, 2)
            bulb.rotation_euler = ray.to_track_quat("Z", "Y").to_euler()
            length = r(0.164, 0.39) * scale
            width = r(0.032, 0.137) * scale
            star.append((bulb, ray, width, length))
        beam = piece(sc, trace)
        beam.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()
        shots.append((star, beam, start, hit, end, axis, scale))
        for j in range(4):
            v = axis * r(0.46, 2.42) + Vector(
                (r(-0.87, 0.87), r(-0.42, 0.4), r(-0.21, 0.86))
            )
            emitters.append(
                (
                    piece(sc, wake, 2),
                    start,
                    origin.copy(),
                    v,
                    r(0.73, 1.27),
                    r(0.78, 1.35),
                    0.74,
                )
            )
        for sign in (-1, 1):
            p = origin + axis * 0.7 + Vector((sign * 0.91, 0, -2.38))
            v = Vector((sign * r(1.3, 2.37), r(-1, 1.76), 0.26))
            emitters.append(
                (piece(sc, dust, 2), start + 2, p, v, 0.89, 1.71 * scale, 0.23)
            )
        if height == 40:
            for j in range(2):
                p = origin - axis * 1.58 + Vector((-0.38, 0, 0.11))
                v = Vector((r(-3.1, -1.36), r(-2.0, 0.71), r(1.31, 2.42)))
                particles.append(
                    (piece(sc, brass), start + j + 1, p, v, 0.021, 0.066, True)
                )
    # Keep the artwork anchored at the third event after the truck carries on.
    last = CONTACTS[-1]
    p = shots[-1][4]
    heavy = drive.broken
    for i in range(7):
        v = Vector((r(-2.12, 0.41), r(-2.25, 2.43), r(0.34, 2.87)))
        if heavy:
            v.z *= 0.68
        emitters.append(
            (
                piece(sc, cloud, 2),
                last + r(0, 1.9),
                p.copy(),
                v,
                r(1.14, 1.74),
                r(1.21, 2.19),
                1.0,
            )
        )
    for j in range(48):
        theta = r(0, 2 * pi)
        v = Vector((cos(theta) * r(1.6, 6.8), sin(theta) * r(2.0, 7.34), r(0.76, 6.07)))
        if heavy:
            v.x = -abs(v.x)
        hot = j % 3 == 0
        particles.append(
            (
                piece(sc, incandescent if hot else chip),
                last + r(0, 1.87),
                p.copy(),
                v,
                r(0.014, 0.045),
                r(0.033, 0.183),
                not hot,
            )
        )
    scar = []
    if not heavy:
        for i in range(37):
            theta = r(0, 2 * pi)
            radius = 0.04 + r(0, 0.68) ** 2
            mark = piece(sc, ash if i % 5 else chip, 1)
            mark.location = miss + Vector(
                (cos(theta) * radius, sin(theta) * radius, 0.016)
            )
            mark.scale = (r(0.035, 0.116), r(0.046, 0.267), r(0.012, 0.068))
            mark.rotation_euler.z = theta
            scar.append(mark)

    def pose(f):
        firelight.energy = 0.0
        for star, beam, start, hit, end, axis, scale in shots:
            age = f - start
            for ob, ray, w, length in star:
                ob.hide_render = age not in (0, 1)
                if not ob.hide_render:
                    factor = 1.0 - 0.73 * age
                    ob.scale = (w * factor, w * factor, length * factor)
                    ob.location = origin + ray * length * factor * 0.88
            if age in (0, 1, 2):
                firelight.energy = scale * (3840, 759, 68)[age]
            beam.hide_render = not start < f < hit
            if not beam.hide_render:
                u = (f - start) / (hit - start)
                beam.location = origin.lerp(end, u)
                beam.scale = (0.032, 0.032, 0.76 * scale)
        for ob in scar:
            ob.hide_render = f < last
        secondary.energy = 0.0
        if not heavy and f - last in (0, 1, 2):
            secondary.energy = (3500, 690, 75)[f - last]
        for ob, start, p, v, duration, size, strength in emitters:
            t = (f - start) / FPS
            ob.hide_render = not 0 <= t < duration
            if ob.hide_render:
                continue
            q = t / duration
            grow = 1 - exp(-6 * t)
            radius = size * (0.24 + 0.81 * grow + 0.53 * q)
            ob.location = p + v * grow + Vector((0.33, 0.95, 0.51)) * t
            ob.rotation_euler = (0, 0.14 * t, 0.34 * sin(q * 2))
            ob.scale = (
                radius * 0.84,
                radius,
                radius * (0.35 if strength < 0.3 else 0.77),
            )
            ob.color = (1, 1, 1, strength * (1 - q) ** 2)
        for ob, start, p, v, w, length, solid in particles:
            t = (f - start) / FPS
            ob.hide_render = t < 0 or (not solid and t > 0.154)
            if ob.hide_render:
                continue
            # Analytic fall and short rebound to a parked pose at road height.
            floor = BASE.translation.z + 0.012 + w
            speed = (v.z * v.z + 19.62 * max(0, p.z - floor)) ** 0.5
            hit = (v.z + speed) / 9.81
            air = min(t, hit)
            hop = min(max(0, t - hit), 0.19 * speed / 4.905)
            where = p + v * (air + 0.39 * hop)
            where.z = (
                p.z + v.z * air - 4.905 * air * air
                if t < hit
                else floor + 0.19 * speed * hop - 4.905 * hop * hop
            )
            ob.location = where
            ob.scale = (w, w, length)
            if solid:
                ob.rotation_euler = (0, pi * 0.5 + 12 * (air - hit), 18 * (air + hop))
            else:
                ob.rotation_euler = v.to_track_quat("Z", "Y").to_euler()

    return pose
