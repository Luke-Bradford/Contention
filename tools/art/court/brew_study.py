"""One transient camera study on the private, empty UE 5.8 stage."""

import json
from pathlib import Path

import unreal as ue

import brew_import as kit
from glass_gpu import transform as oriented
import eject
import brew_track
import brew_finish
from brew_fragments import pieces, FLIGHT, PIVOT, throw
import brew_field
import brew_fittings
from eject_gpu import blank_stage
from muzzle_gpu import R, set_data, transform
from hull_fire import HEIGHT, cue
import brew
import random
import math
from math import sin, tan, radians

V = ue.Vector
Rot = ue.Rotator
FOLDER13 = brew.FOLDER13
VIEWS = (18, 40, 150)


def track_material(margin, landing=False):
    # Only used in the scratch project. Preserve the Vale normal and all
    # world-space sampling. The strip supplies local cover and water masks.
    mat = kit.asset("/Game/Environment/Vale/M_ValeGround")
    lib = ue.MaterialEditingLibrary
    prop = ue.MaterialProperty
    base = lib.get_material_property_input_node(mat, prop.MP_BASE_COLOR)
    rough = lib.get_material_property_input_node(mat, prop.MP_ROUGHNESS)
    if not base or not rough:
        raise RuntimeError("Missing Vale ground inputs")

    def expr(cls, x, y, **kw):
        node = lib.create_material_expression(mat, cls, x, y)
        for k, v in kw.items():
            node.set_editor_property(k, v)
        return node

    def link(a, pin, b, key):
        if not lib.connect_material_expressions(a, pin, b, key):
            raise RuntimeError("Ground input " + key)

    mask = expr(ue.MaterialExpressionVertexColor, -900, 4000)
    sources = dict(Tex=expr(ue.MaterialExpressionTextureCoordinate, -900, 4300), Wear=mask, Base=base)
    if margin:
        rgba = expr(ue.MaterialExpressionAppendVector, -750, 4000)
        link(mask, "", rgba, "A")
        link(mask, "A", rgba, "B")
        sources["Wear"] = rgba
    if landing:
        sources["Slide"] = expr(ue.MaterialExpressionScalarParameter, -900, 5040,
                                parameter_name="Skid", default_value=0.)
    for i, (name, texture) in enumerate([("Turf", "T_Grass004_Color"), ("Loam", "T_Ground112_Color")]):
        sources[name] = expr(
            ue.MaterialExpressionTextureObject,
            -900,
            4600 + i * 240,
            texture=kit.asset("/Game/Environment/Vale/" + texture),
        )
    colour = expr(
        ue.MaterialExpressionCustom,
        -500,
        3800,
        code=margin.soil() if margin else brew_field.SOIL,
        output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    pins = []
    for key in sources:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", key)
        pins.append(pin)
    colour.set_editor_property("inputs", pins)
    for label, src in sources.items():
        link(src, "", colour, label)
    wet = expr(ue.MaterialExpressionLinearInterpolate, -360, 4100, const_b=0.42)
    link(rough, "", wet, "A")
    link(mask, "G", wet, "Alpha")
    for output, p in [(colour, prop.MP_BASE_COLOR), (wet, prop.MP_ROUGHNESS)]:
        if not lib.connect_material_property(output, "", p):
            raise RuntimeError("Ground output")
    lib.recompile_material(mat)
    return mat


def record(root: Path, hull: Path, dest: Path, views=VIEWS, samples=range(180), *,
           woodland=None, margin=None, equipment=None, comparison=None, track=brew_track, trees=None,
           retain_paint=False, weather=None, landing=None):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if dest.exists() or not set(views).issubset(VIEWS):
        raise ValueError("Select new output and known views")
    light = json.loads((hull / "hull_light.json").read_bytes())
    trace_root = equipment.take.folder if equipment else root
    trace = [list(map(float, line.split())) for line in (trace_root / "steel.txt").read_text().splitlines()]
    if len(trace) < 2 or len(trace[0]) != 6 or any(len(v) != 20 for v in trace[1:]):
        raise ValueError("Expected impact and contact trace")
    world, actors = blank_stage()
    asset = kit.asset
    origin = V(79000, -15500, 0)

    # A commandlet evaluates one game tick. The Nanite streaming cache
    # otherwise keeps the coarse root clusters throughout the take.
    # Rebuild only the in-memory copies in this disposable project.
    def full_mesh(path):
        wreck = asset(path)
        settings = wreck.get_editor_property("nanite_settings")
        if settings.get_editor_property("enabled"):
            settings.set_editor_property("enabled", False)
            wreck.set_editor_property("nanite_settings", settings)
        return wreck

    cube = asset("/Engine/BasicShapes/Cube")

    def spawn(kind=ue.StaticMeshActor):
        a = actors.spawn_actor_from_class(kind, V(), Rot(), transient=True)
        if kind == ue.StaticMeshActor:
            a.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        return a

    def move(a, p, y=0, pitch=0, roll=0):
        a.set_actor_location_and_rotation(p + origin, Rot(yaw=y, pitch=pitch, roll=roll), False, True)

    def mesh(path, loc=V(), yaw=0):
        a = spawn()
        a.static_mesh_component.set_static_mesh(full_mesh(path) if isinstance(path, str) else path)
        a.static_mesh_component.set_forced_lod_model(1)
        move(a, loc, yaw)
        return a

    def component(static, fields=0):
        owner = spawn()
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        handle, why = subs.add_new_subobject(
            ue.AddNewSubobjectParams(
                parent_handle=parent,
                new_class=ue.InstancedStaticMeshComponent if static else ue.ProceduralMeshComponent,
            )
        )
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        batch = lib.get_associated_object(lib.get_data(handle))
        if not batch:
            raise ValueError(str(why))
        batch.set_mobility(ue.ComponentMobility.MOVABLE)
        if static:
            batch.set_static_mesh(static)
        if fields:
            batch.set_num_custom_data_floats(fields)
        batch.set_world_location(origin, False, False)
        return batch

    lamps = []

    def sunlight(y, p, n, color, shadow):
        a = spawn(ue.DirectionalLight)
        sun = a.get_component_by_class(ue.DirectionalLightComponent)
        sun.set_mobility(ue.ComponentMobility.MOVABLE)
        move(a, V(), y, p)
        lamps.append((sun, n))
        sun.set_intensity(n)
        sun.set_light_color(ue.LinearColor(*color, 1.0))
        sun.set_cast_shadows(shadow)

    # Soft side light and a cool layer of air over the hollow.
    mist = spawn(ue.ExponentialHeightFog)
    atmosphere = mist.get_component_by_class(ue.ExponentialHeightFogComponent)
    atmosphere.set_mobility(ue.ComponentMobility.MOVABLE)
    move(mist, V(0, 0, 80))
    atmosphere.set_fog_density(0.049)
    atmosphere.set_fog_height_falloff(0.63)
    atmosphere.set_fog_inscattering_color(ue.LinearColor(0.162, 0.169, 0.177, 1.0))
    atmosphere.set_fog_max_opacity(0.27)
    atmosphere.set_start_distance(480.0)
    if woodland is None:
        sunlight(39, -26, 3.95, (1.0, 0.82, 0.63), True)
        sunlight(-106, -20, 3.44, (0.81, 0.851, 0.94), False)
        sunlight(156, -31, 1.26, (0.73, 0.78, 0.88), False)
    elif equipment:
        sunlight(-31, -27, 4.62, (1.0, 0.90, 0.76), True)
        sunlight(-105, -41, 2.07, (0.67, 0.81, 1.0), False)
        sunlight(122, -47, 1.48, (0.67, 0.80, 1.0), False)
    else:
        # Same softer, cooler daylight on both sides of the plant comparison.
        sunlight(39, -32, 3.22, (1.0, 0.94, 0.85), True)
        sunlight(-101, -34, 3.14, (0.73, 0.85, 1.0), False)
        sunlight(156, -24, 1.32, (0.75, 0.85, 0.94), False)
    point = spawn(ue.PointLight)
    bulb = point.get_component_by_class(ue.PointLightComponent)
    bulb.set_mobility(ue.ComponentMobility.MOVABLE)
    bulb.set_cast_shadows(False)
    bulb.set_attenuation_radius(1140.0)
    bulb.set_light_color(ue.LinearColor(1.0, 0.244, 0.045, 1.0))
    ground = component(None)
    vertices, normals, faces = track.surface()
    if margin:
        from bough_field import damp

    def ground_color(x, y, z):
        x, y = x * 0.01, y * 0.01
        soil, water = track.cover(x, y)
        if margin:
            water = max(water, (damp if track is brew_track else track.damp)(x, y, z*.01))
        brush, litter = margin.cover(x, y) if margin else (soil, 1.0)
        return ue.Color(r=round(255 * soil), g=round(255 * water), b=round(255 * brush), a=round(255 * litter))

    ground.create_mesh_section(
        0,
        [V(*p) for p in vertices],
        faces,
        [V(*n) for n in normals],
        [ue.Vector2D(x * 0.0026, y * 0.0026) for x, y, z in vertices],
        [ground_color(*p) for p in vertices],
        [],
        False,
    )
    surface_mat = track_material(margin, bool(equipment))
    ground.set_material(0, surface_mat)
    if equipment:
        skid = ground.create_dynamic_material_instance(0, surface_mat)

    def decal(name, x, y, w, d, yaw):
        a = spawn(ue.DecalActor)
        c = a.get_component_by_class(ue.DecalComponent)
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        c.set_decal_material(asset("/Game/Environment/Dressing/M_Decal_" + name))
        c.set_editor_property("decal_size", V(18, d * 50, w * 50))
        move(a, V(100 * x, 100 * y, track.bed(x, y) * 100), yaw, -90.0)
        return a

    rng = random.Random(8321)
    rand = rng.uniform
    patches = {}

    for leaf in ("grass", "weeds"):
        m = asset("/Game/Environment/Dressing/M_Cover_" + leaf)
        mel = ue.MaterialEditingLibrary
        albedo = ue.MaterialProperty.MP_BASE_COLOR
        old = mel.get_material_property_input_node(m, albedo)
        tint = mel.create_material_expression(m, ue.MaterialExpressionMultiply, -300, 750)
        tint.set_editor_property("const_b", 0.79 if leaf == "grass" else 0.64)
        if (
            not old
            or not mel.connect_material_expressions(old, "", tint, "A")
            or not mel.connect_material_property(tint, "", albedo)
        ):
            raise RuntimeError("Missing plant colour")
        mel.recompile_material(m)

    def plant(name, x, y, s, yaw=None):
        if name not in patches:
            m = full_mesh("/Game/Environment/Dressing/Meshes/SM_" + name)
            ue.log("BURST " + name + " " + str(m.get_bounds().box_extent))
            patches[name] = component(m)
        patches[name].add_instance(
            transform(
                x,
                y,
                track.bed(x, y) - (0.19 * s if name.startswith(("tree_", "shrub_")) else 0.032),
                (s, s, s * rand(0.84, 1.18)),
                radians(rand(-180, 180) if yaw is None else yaw),
            ),
            world_space=False,
        )

    if woodland is None:
        for cluster in (brew_field.woody(), brew_field.grass()):
            for row in cluster:
                plant(*row)
    else:
        woodland(full_mesh, component, vertices)
    scorch = decal("scorch", 0, 0, 13.2, 8.8, -16)
    h0 = mesh("/Game/Units/Vehicles/SM_adc_mbt_Hull", V(), 164.0)
    t0 = mesh(
        "/Game/Units/Vehicles/SM_adc_mbt_Turret",
        h0.static_mesh_component.get_socket_location("Turret") - origin,
        184.0,
    )
    h1 = mesh(FOLDER13 + "/SM_adc_mbt_turret_off", V(), 74.0)
    t1 = mesh(FOLDER13 + "/SM_adc_mbt_detached", V(), 94.0)
    seat = h1.static_mesh_component.get_socket_location(
        "Turret"
    ) - t1.static_mesh_component.get_socket_location("Turret")
    socket = h1.static_mesh_component.get_socket_location("Fire") - origin
    socket_m = tuple(v * 0.01 for v in (socket.x, socket.y, socket.z))
    for a in (h0, t0, h1, t1):
        ue.log(
            "BURST "
            + str(a.get_actor_bounds(False))
            + " "
            + str(a.static_mesh_component.get_socket_location("Turret"))
        )
    ue.log("BURST seat " + str(seat) + " fire " + str(socket))
    lib = ue.MaterialEditingLibrary
    material = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_Equipment", "/Game/Bench/Court/Study", ue.Material, ue.MaterialFactoryNew()
    )
    if not material:
        raise RuntimeError("Expected a blank study folder")
    tint = lib.create_material_expression(material, ue.MaterialExpressionVertexColor, -650, 0)
    # Vary the metal and canvas with the same existing soil scan, in local
    # metres. Contacts, fittings and fabric remain attached through the throw.
    dirt = lib.create_material_expression(material, ue.MaterialExpressionTextureSample, -680, 220)
    dirt.set_editor_property("texture", asset("/Game/Environment/Vale/T_Ground112_Color"))
    grade = lib.create_material_expression(material, ue.MaterialExpressionMultiply, -450, 50)
    gain = lib.create_material_expression(material, ue.MaterialExpressionMultiply, -287, 50)
    gain.set_editor_property("const_b", 3.44)
    for a, port, b, pin in ((tint, "", grade, "A"), (dirt, "RGB", grade, "B"), (grade, "", gain, "A")):
        if not lib.connect_material_expressions(a, port, b, pin):
            raise RuntimeError("Equipment finish")
    if not lib.connect_material_property(gain, "", ue.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("Cannot shade the equipment")
    if equipment:
        for prop, value in ((ue.MaterialProperty.MP_ROUGHNESS, .89), (ue.MaterialProperty.MP_SPECULAR, .11)):
            setting = lib.create_material_expression(material, ue.MaterialExpressionConstant, -180, 550)
            setting.set_editor_property("r", value)
            if not lib.connect_material_property(setting, "", prop):
                raise RuntimeError("Ground litter")
    lib.recompile_material(material)

    def fit(parts):
        tex = [ue.Vector2D(x * 0.87 - y * 0.45, y * 0.66 + z * 0.91) for x, y, z in parts.p]
        c = component(None)
        c.create_mesh_section(
            0,
            [V(*p) * 100 for p in parts.p],
            parts.tri,
            [V(*n) for n in parts.normals],
            tex,
            [ue.Color(r=round(r * 255), g=round(g * 255), b=round(b * 255), a=255) for r, g, b in parts.rgb],
            [],
            False,
        )
        c.set_material(0, material)
        return c

    if equipment:
        equipment.install(component, full_mesh, origin, fit, vertices)
    else:
        fittings = fit(brew_fittings.turret())
        side = fit(brew_fittings.hull())
        side.set_world_rotation(Rot(yaw=164.0), False, False)
    if equipment:
        from ardent_verge import shoulder, contact_grass
        fit((shoulder if track is brew_track else track.shoulder)(vertices))
        if landing:
            landing.prepare(vertices, fit)
        else:
            upright, flattened = [fit(g) for g in contact_grass(vertices)]
    else:
        fit(brew_field.straw(gateway=margin is not None))
    if margin:
        import bough_deposit

        if trees is None:
            fit(bough_deposit.deposit())
        else:
            from bough_field import Surface
            fit(bough_deposit.deposit(height=Surface(vertices).height, trees=trees, broken=bool(landing)))
    fire = component(cube, len(brew.SLOTS[brew.NAME]))
    fire.set_cast_shadow(False)
    fire.set_material(0, asset(kit.ROOT + "/M_Brew"))
    camera = spawn(ue.SceneCapture2D)
    capture = camera.capture_component2d
    width, height = (2880, 1620) if woodland is None else (1920, 1080)
    # Final Color LDR applies display gamma during capture. In the field
    # comparison keep those bytes in a plain target. An sRGB target with
    # default gamma crushes the wheels into the shadow below the hull.
    fmt = ue.TextureRenderTargetFormat
    target = R.create_render_target2d(world, width, height, fmt.RTF_RGBA8 if woodland is not None else fmt.RTF_RGBA8_SRGB)
    if woodland is not None:
        target.set_editor_property("target_gamma", 2.2)
    for k, v in dict(
        capture_every_frame=False,
        capture_on_movement=False,
        fov_angle=50.0,
        texture_target=target,
        capture_source=ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
    ).items():
        capture.set_editor_property(k, v)
    post = capture.get_editor_property("post_process_settings")
    settings = dict(
        auto_exposure_method=ue.AutoExposureMethod.AEM_MANUAL,
        auto_exposure_apply_physical_camera_exposure=False,
        auto_exposure_bias=0.13,
        color_contrast=ue.Vector4(0.94, 0.94, 0.94, 1.0),
        color_offset=ue.Vector4(0.009, 0.013, 0.018, 0.0),
        vignette_intensity=0.21,
        color_saturation=ue.Vector4(0.83, 0.83, 0.83, 1.0),
        bloom_intensity=0.28,
    )
    if woodland is not None:
        for key in ("color_contrast", "color_offset", "color_saturation"):
            del settings[key]
        settings.update(vignette_intensity=0.0, bloom_intensity=0.0, motion_blur_amount=0.0)
    for k, v in settings.items():
        post.set_editor_property("override_" + k, True)
        post.set_editor_property(k, v)
    capture.set_editor_property("post_process_settings", post)

    glints = component(cube, 4)
    glints.set_cast_shadow(False)
    glints.set_material(0, asset("/Game/Bench/Court/Steel/M_Strike"))
    dust = component(cube, 10)
    dust.set_cast_shadow(False)
    dust.set_material(0, asset("/Game/Bench/Court/Eject/M_verge"))
    if comparison:
        comparison.setup(component, cube, fire, dust)
    hit = trace[0][:3]
    under = equipment.hull_point if equipment else hit
    coats = [brew_finish.finish(a, origin + V(*under), origin + socket, a == h1,
                                under_plate=bool(equipment), retain_paint=retain_paint, weather=weather)
             for a in (h0, h1)]
    if weather and hasattr(weather, "TURRET"):
        for actor in (t0, t1):
            part = actor.static_mesh_component
            coat = part.create_dynamic_material_instance(0, part.get_material(0))
            coat.set_scalar_parameter_value("OnTurret", 1.)
            coats.append(coat)
    direction = trace[0][3:]
    incoming = math.degrees(math.atan2(direction[1], direction[0]))

    ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")

    def arrival(t):
        frame = round(t * 30) + 5
        glints.clear_instances()
        if -2 <= frame < 0:
            f = -frame
            mid = [(a - b * (f * 1900.0 - 650.0)) * 0.01 for a, b in zip(hit, direction)]
            k = glints.add_instance(
                transform(*mid, (13.0, 0.068, 0.068), radians(incoming)), world_space=False
            )
            set_data(glints, k, (19.0, 12.0, 5.0, 1.0))
        for row in trace[1:]:
            if row[0] == frame:
                k = glints.add_instance(
                    oriented(row[1:4], [row[n : n + 3] for n in (7, 10, 13)], row[4:7]), world_space=False
                )
                set_data(glints, k, row[16:])
        if 0 <= frame < 4:
            move(point, V(*(a - b * 25 for a, b in zip(hit, direction))) + V(0, 0, 27))
            bulb.set_intensity(198.0 * math.exp(-frame * 1.8))

    def earth(x, y, age, size, volume, seed, lift=1.0, fallout=0.0):
        if age <= 0 or (age >= eject.SECONDS and not fallout):
            return
        k = dust.add_instance(
            transform(
                x, y, track.bed(x, y) + eject.CENTRE * size * lift, (16 * size, 16 * size, 7.6 * size * lift)
            ),
            world_space=False,
        )
        set_data(
            dust,
            k,
            eject.data(
                age, seed, amount=volume, bed=fallout, light=1.03, sun=(-0.7, -0.42), drift=(1.2, 0.25)
            ),
        )

    shards = pieces(907)
    scraps = component(None)
    scraps.set_material(0, asset(FOLDER13 + "/M_Wreck13Char"))

    def fragments(t):
        scraps.clear_all_mesh_sections()
        if t < 0:
            return
        verts, triangles, colours = [], [], []
        for j, part in enumerate(shards):
            age = t - part.release
            if age < 0:
                continue
            x, y, z = part.position(age)
            a = part.yaw + part.spin * min(age, part.landing + 0.15)
            tilt = part.spin * (min(part.landing, age) - part.landing)
            # Fade each moving tip into its own solid, rotating scrap.
            heat = max(0.0, 1.0 - age / (0.24 + 0.07 * (j % 6)))
            if heat > 0 and j % 3:
                i = glints.add_instance(transform(x, y, z, (0.21, 0.052, 0.055), part.yaw), world_space=False)
                set_data(glints, i, (14.0 * heat * heat, 4.5 * heat**3, 0.49 * heat**4, 0.68))
            p = V(x * 100, y * 100, z * 100)
            u = V(math.cos(a), sin(a), 0) * float(part.length * 50)
            v = V(-sin(a) * math.cos(tilt), math.cos(a) * math.cos(tilt), sin(tilt)) * float(part.length * 23)
            k = len(verts)
            verts.extend((p - u - v, p + u - v * 0.33, p + u * 0.52 + v, p - u * 0.69 + v * 0.41))
            triangles.extend((k, k + 1, k + 2, k, k + 2, k + 3, k + 2, k + 1, k, k + 3, k + 2, k))
            shade = 69 + ((j * 47) % 165)
            colours.extend([ue.Color(r=shade, g=shade, b=shade, a=255)] * 4)
        if verts:
            scraps.create_mesh_section(0, verts, triangles, [], [], colours, [], False)

    def draw(t):
        for coat in coats:
            coat.set_scalar_parameter_value("Ignition", t)
        for a in (h0, t0):
            a.set_actor_hidden_in_game(t >= 0)
        for a in (h1, t1, scorch):
            a.set_actor_hidden_in_game(t < 0)
        if not equipment:
            side.set_visibility(t < 0, False)
        if t < 0 and not equipment:
            fittings.set_world_location_and_rotation(
                t0.get_actor_location(), t0.get_actor_rotation(), False, False
            )
        fire.clear_instances()
        if comparison:
            comparison.hull.clear_instances()
        bulb.set_intensity(0.0)
        arrival(t)
        fragments(t)
        dust.clear_instances()
        earth(hit[0] * 0.01, hit[1] * 0.01 + 0.21, t + 5.0 / 30.0, 0.43, 0.48, 0.73, lift=0.72)
        if t >= 0:
            if not landing:
                earth(-8.851, -2.699, t - FLIGHT, 0.71, 0.89, 0.23, fallout=0.99)
            # The pressure throws loose matter sideways before the heavy
            # parts land. Keep the dust low against the ruts.
            for i, (x, y, delay, seed) in enumerate(
                ((-1.1, 2.18, 0.013, 0.83), (1.85, 1.41, 0.065, 0.38), (-0.44, -2.12, 0.039, 0.12))
            ):
                earth(x, y, (t - delay) * 1.21, 0.84 - 0.06 * i, 0.78, seed, lift=0.39)
            for j, shard in enumerate(shards):
                if shard.length > 0.212:
                    x, y, _ = shard.position(shard.landing)
                    earth(x, y, 1.74 * (t - shard.release - shard.landing), 0.21, 0.47, j / len(shards))
            centre, angles = landing.pose(t) if landing else throw(t)
            yaw, pitch, roll = angles
            orient = Rot(yaw=yaw, pitch=pitch, roll=roll)
            location = V(*centre) if landing else V(*centre) * 100 - (V(*PIVOT) * 100).rotate(orient)
            move(t1, location, yaw, pitch, roll)
            pivot = t1.static_mesh_component.get_socket_location("Turret")
            fitting_angle = Rot(yaw=90.0).combine(orient)
            if not equipment:
                fittings.set_world_location_and_rotation(pivot, fitting_angle, False, False)
            s = 0.6 + 0.4 * min(1, t / 1.4)
            scorch.set_actor_scale3d(V(1, s, s))
            phase = 0.814
            centre, scale, data, lamp, gain = cue(
                socket_m,
                t,
                phase,
                1.0,
                (1.5, 0.3),
                5.2,
                light,
                oil=1.0,
                bottom=0.0,
                top=min(HEIGHT, t * 5.2),
                sky=comparison.sky if comparison else 0.88,
                sun=(-0.71, -0.55),
            )
            draw_fire = comparison.hull if comparison and t >= brew.END else fire
            i = draw_fire.add_instance(transform(*centre, scale), world_space=False)
            values = brew.instance(data, t, phase, brewed=True) if draw_fire is fire else data
            set_data(draw_fire, i, values)
            move(point, V(*(100 * a for a in lamp)))
            bulb.set_intensity((31 * gain + 235 * math.exp(-t * 4)) * (.59 if equipment else 1.)
                               * (comparison.factor if comparison else 1.))
        if equipment:
            if landing:
                landing.draw(t, skid, earth)
            else:
                slide = min(1., max(0., (t - FLIGHT)/.285))
                skid.set_scalar_parameter_value("Skid", slide)
                upright.set_visibility(t < FLIGHT, False)
                flattened.set_visibility(t >= FLIGHT, False)
            if t < 0:
                pivot, fitting_angle = t0.get_actor_location(), t0.get_actor_rotation()
            equipment.draw(t, pivot, fitting_angle, earth)
        capture.capture_scene()

    for h in views:
        pitch = brew.PITCH[h]
        aim = V(-195.0 if h == 18 else -140.0, 0.0, 235.0)
        d = (h * 100 - aim.z) / tan(radians(pitch))
        move(camera, V(aim.x, d, h * 100), -90, -pitch)
        if comparison:
            comparison.inspect(world, dest / str(h), samples, draw, capture, lamps, target, atmosphere)
            continue
        sub = dest / str(h)
        sub.mkdir(parents=True, exist_ok=False)
        for i in range(6 if woodland is None else 60):
            draw(0.42)
        for n in samples:
            draw((n - 30) / 30)
            R.export_render_target(world, target, str(sub), f"f{n:04d}.png")
            if n % 30 == 0:
                ue.log(f"BURST rendered {h} {n}")
