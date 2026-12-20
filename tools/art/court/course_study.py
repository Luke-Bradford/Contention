"""HUD-free fixed views in an isolated Unreal 5.8 yard. No gameplay or fire."""

import sys
from math import cos, exp, hypot, radians, sin, tan
from random import Random
from statistics import median
from time import perf_counter_ns

import unreal as ue

import brew
import brew_field
from brew_study import track_material
from course_import import load, MESH, run
from eject_gpu import blank_stage
from muzzle_gpu import R, transform

V = ue.Vector
Rot = ue.Rotator


def full_detail(name):
    # Offscreen captures don't tick the Nanite streamer. Only change the
    # in-memory copy, after checking the saved assets on a fresh launch.
    asset = load(name)
    settings = asset.get_editor_property("nanite_settings")
    if settings.get_editor_property("enabled"):
        settings.set_editor_property("enabled", False)
        asset.set_editor_property("nanite_settings", settings)
    return asset


def lane(x):
    return 12.6 + 0.079 * x + 0.92 * cos(x * 0.18)


def bank(x):
    return -12.8 - 0.21 * x + 0.88 * sin(0.2 * x)


def height(x, y):
    d = max(abs(x) - 11, abs(y) - 8)
    amount = min(1.0, max(0.0, d / 14.0))
    edge = y - bank(x)
    along = abs(y - lane(x))
    z = 0.82 * sin(0.091 * x) + 0.67 * sin(0.137 * y + 0.081 * x) + 0.46 * cos(0.059 * x + 0.193 * y)
    z += 0.49 * exp(-0.4 * edge**2) - 0.37 * exp(-0.81 * (edge - 2.7) ** 2)
    z -= 0.28 * exp(-0.11 * along**2)
    return z * amount - 0.06 * exp(-8.0 * (along - 1.09) ** 2)


def soil():
    return brew_field.soil(
        imprint=False,
        shade="head*=smoothstep(11.,21.,length(p));",
        tracking="field*=1.-.23*Wear.b; clay*=1.-.17*Wear.b;",
    )


def yard(component, *, hedge=False):
    # The same loose farm lane and headland for every state. Only the
    # house changes. This transient ground is never written to a package.
    rng = Random(1506)
    line = list(range(-142, -24, 2)) + [i * 0.4 for i in range(-60, 61)] + list(range(26, 144, 2))
    pts, uv, faces, colours, normals = [], [], [], [], []
    for j, y in enumerate(line):
        for i, x in enumerate(line):
            k = len(pts)
            pts.append(V(100 * x, 100 * y, 100 * height(x, y)))
            n = (height(x - 0.2, y) - height(x + 0.2, y), height(x, y - 0.2) - height(x, y + 0.2), 0.4)
            normals.append(V(*(v / hypot(*n) for v in n)))
            if i and j:
                a = k - len(line)
                faces.extend((a - 1, k - 1, a, k - 1, k, a))
            uv.append(ue.Vector2D(0.26 * x, 0.26 * y))
            along = abs(y - lane(x))
            cut = max(0.0, 1.0 - 1.58 * abs(along - 1.1))
            noise = 0.23 * sin(0.77 * x - 0.4 * y) + 0.14 * cos(1.44 * y) + rng.uniform(-0.16, 0.16)
            mud = max(0.61 * cut, 0.53 - abs(y - bank(x) - 2.6) * 0.41)
            if hedge:
                shade = max(
                    0.0, 0.84 - 0.21 * abs(y - bank(x)), 0.74 - 0.37 * abs(y - 7) if abs(x) < 32 else 0.0
                )
                bare = max(cut + 0.18 * noise, 0.12 + 0.66 * noise + 0.18 * shade)
            else:
                apron = max(abs(x) - 8.5, abs(y) - 6.0)
                gateway = abs(x - 1.48 + 0.39 * y + 0.81 * sin(0.39 * y))
                bare = max(
                    cut + 0.18 * noise,
                    0.64 - 0.13 * apron + noise,
                    0.94 - 0.26 * gateway if 1 < y < lane(x) else 0.0,
                )
                shade = max(
                    0.84 - 0.21 * abs(y - bank(x)), 0.83 - 0.16 * abs(abs(x) - 14), 0.39 - 0.19 * abs(apron)
                )
            colours.append(
                ue.Color(
                    r=round(255 * min(1.0, max(0.0, bare))),
                    g=round(255 * mud),
                    b=round(255 * max(0.0, shade)),
                    a=255,
                )
            )
    ground = component(None)
    ground.create_mesh_section(0, pts, faces, normals, uv, colours, [], False)
    ground.set_material(0, track_material(sys.modules[__name__]))
    batches = {}

    def plant(name, x, y, scale):
        if name not in batches:
            batches[name] = component(full_detail("/Game/Environment/Vale/Bough/SM_" + name))
        z = height(x, y) - (0.062 if name.startswith("tree") else 0.017)
        batches[name].add_instance(transform(x, y, z, (scale, scale, scale), rng.uniform(0, 6.28)))

    for x in (-82, -63, -54, -53, -41, -30, -25, -16, 16, 27, 36, 39, 53, 74, 82):
        for i in range(rng.randrange(2, 6)):
            u = x + rng.gauss(0, 2.6)
            if abs(u) > 12:
                plant(
                    "tree_" + rng.choice(("alder_0", "birch_0", "birch_1", "oak_1")),
                    u,
                    bank(u) + rng.gauss(0, 1.0),
                    rng.uniform(0.56, 1.17),
                )
    for x, y in ((-48, 32), (36, 26), (66, 31), (-44, -55), (54, -61)):
        for _ in range(28):
            u, v = x + rng.gauss(0, 10.0), y + rng.gauss(0, 5.0)
            if abs(v - lane(u)) > 6.0 and abs(u) > 19:
                plant(
                    "tree_" + rng.choice(("pine_0", "pine_1", "pine_2", "birch_2")),
                    u,
                    v,
                    rng.uniform(0.61, 1.26),
                )
    for _ in range(780):
        u = rng.uniform(-83.0, 83.0)
        v = bank(u) + rng.gauss(0, 1.0)
        if rng.random() < 0.25:
            v = rng.uniform(-21.0, 16.0)
            u = rng.choice((-15, 15)) + sin(0.43 * v) + rng.gauss(0, 1.06)
        if hedge and (v > 1 and abs(u) < 32):
            continue
        if abs(v - lane(u)) < 3 or -8 < u < -3 or (0.7 * sin(0.31 * u) + 0.25 * cos(0.22 * v)) < -0.51:
            continue
        plant("shrub_" + str(rng.randrange(3)), u, v, rng.uniform(0.47, 1.24))
    for _ in range(1400):
        u, v = rng.uniform(-44.0, 44.0), rng.uniform(-27.0, 24.0)
        if v < bank(u) - 3 or (not hedge and abs(u) < 10.5 and abs(v) < 7.9):
            continue
        for _ in range(rng.randint(3, 10)):
            x, y = u + rng.gauss(0, 0.75), v + rng.gauss(0, 0.46)
            if (not hedge and abs(x) < 10.5 and abs(y) < 8.0) or abs(y - lane(x)) < 1.87:
                continue
            if not hedge and 3.0 < y < lane(x) and abs(x - 1.48 + 0.39 * y + 0.81 * sin(0.39 * y)) < 2.0:
                continue
            plant("grass_" + str(rng.randrange(3)), x, y, rng.uniform(0.39, 1.17))


def scene(dest, *, hedge=False, surface=None, origin=(0.0, 0.0, 0.0)):
    """Set up a matched camera and return the world, scene helpers and fixed view renderer."""
    world, actors = blank_stage()
    dest.mkdir()

    def spawn(kind):
        return actors.spawn_actor_from_class(kind, V(), Rot(), transient=True)

    def component(static):
        owner = spawn(ue.StaticMeshActor)
        owner.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        subs = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
        parent = subs.k2_gather_subobject_data_for_instance(owner)[0]
        kind = ue.InstancedStaticMeshComponent if static else ue.ProceduralMeshComponent
        handle, why = subs.add_new_subobject(ue.AddNewSubobjectParams(parent_handle=parent, new_class=kind))
        lib = ue.SubobjectDataBlueprintFunctionLibrary
        c = lib.get_associated_object(lib.get_data(handle))
        if not c:
            raise ValueError(str(why))
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        if static:
            c.set_static_mesh(static)
        return c

    for yaw, pitch, intensity, tint, casts in (
        (-39, -28, 5.42, (1.0, 0.922, 0.806), True),
        (-115, -48, 1.87, (0.68, 0.83, 1.0), False),
        (104, -57, 1.31, (0.773, 0.82, 0.945), False),
    ):
        a = spawn(ue.DirectionalLight)
        sun = a.get_component_by_class(ue.DirectionalLightComponent)
        sun.set_mobility(ue.ComponentMobility.MOVABLE)
        a.set_actor_rotation(Rot(yaw=yaw, pitch=pitch), False)
        sun.set_intensity(intensity)
        sun.set_light_color(ue.LinearColor(*tint, 1.0), True)
        sun.set_cast_shadows(casts)
    mist = spawn(ue.ExponentialHeightFog).get_component_by_class(ue.ExponentialHeightFogComponent)
    mist.set_mobility(ue.ComponentMobility.MOVABLE)
    mist.set_fog_density(0.042)
    mist.set_fog_height_falloff(0.63)
    mist.set_fog_inscattering_color(ue.LinearColor(0.162, 0.169, 0.177, 1.0))
    mist.set_fog_max_opacity(0.27)
    mist.set_start_distance(480.0)
    if surface is None:
        yard(component, hedge=hedge)
    else:
        surface(component)
    camera = spawn(ue.SceneCapture2D)
    capture = camera.capture_component2d
    target = R.create_render_target2d(world, 1920, 1080, ue.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    for k, v in dict(
        capture_every_frame=False,
        capture_on_movement=False,
        fov_angle=50.0,
        texture_target=target,
        always_persist_rendering_state=True,
        capture_source=ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
    ).items():
        capture.set_editor_property(k, v)
    post = capture.get_editor_property("post_process_settings")
    for k, v in dict(
        auto_exposure_method=ue.AutoExposureMethod.AEM_MANUAL,
        auto_exposure_apply_physical_camera_exposure=False,
        auto_exposure_bias=0.13,
        vignette_intensity=0.0,
        bloom_intensity=0.0,
        motion_blur_amount=0.0,
    ).items():
        post.set_editor_property("override_" + k, True)
        post.set_editor_property(k, v)
    capture.set_editor_property("post_process_settings", post)

    def frame(path, h, yaw, offset_y=0.0, *, moving=False, focus=None):
        pitch = brew.PITCH[h]
        d = (100 * h - 145.0) / tan(radians(pitch))
        ox, oy, oz = origin if focus is None else focus
        camera.set_actor_location_and_rotation(
            V(100 * ox - d * cos(radians(yaw)), 100 * (oy + offset_y) - d * sin(radians(yaw)), (h + oz) * 100),
            Rot(yaw=yaw, pitch=-pitch),
            False,
            True,
        )
        for _ in range(1 if moving else 60):
            capture.capture_scene()
        key = f"{path}_{h}_{yaw}"
        R.export_render_target(world, target, str(dest), key + ".png")
        if moving:
            return
        times = []
        for _ in range(22):
            start = perf_counter_ns()
            capture.capture_scene()
            R.read_render_target_raw_pixel(world, target, 960, 540, False)
            times.append((perf_counter_ns() - start) * 1.0e-6)
        ue.log(f"COURSE {key} draw+read {median(times[4:]):.3f} ms")

    return world, spawn, component, frame


def record(root, folder, dest):
    run(root, folder, reopen=True)
    world, spawn, _, frame = scene(dest)
    house = spawn(ue.StaticMeshActor)
    c = house.static_mesh_component
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    house.set_actor_location(V(0, 0, -10), False, True)
    for bid in ("village_house_1", "farmhouse"):
        for state in ("", "_s3_low", "_s3_high"):
            path = "SM_" + bid + state
            asset = full_detail(MESH + path)
            c.set_static_mesh(asset)
            c.set_forced_lod_model(1)
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for h, yaw in ((150, -90), (40, -90), (40, 76), (40, -65), (150, -65)):
                frame(path, h, yaw)
