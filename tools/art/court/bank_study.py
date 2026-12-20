"""Private screen study. Same lights, view, puff order and placement for each clip."""

from math import radians, tan, dist

import unreal as ue

import bank_import
import bank_layout
import brew
import furrow_study
import glass_gpu
import muzzle_gpu
import tread_study
from tread_grade import fit, on_mesh
from tread_armour import dress

TINT = tuple(((v / 255 + 0.055) / 1.055) ** 2.4 * 0.9 / 0.038 for v in (242, 242, 238))


class Study:
    centre = (376, 786)
    sow = tread_study.Passage.sow

    def __init__(self, folder, movie):
        self.movie = movie
        self.sward = folder / "sward.json"

    def attach(self, component, make_batch):
        self.make_batch = make_batch

    def blades(self, batch, x, y, yaw, scale, z):
        batch.add_instance(muzzle_gpu.transform(x, -y, on_mesh(z, x, y) - 0.012, (scale,) * 3, -yaw))

    scrub = blades

    def render(self, world, frame, armour, z):
        x, y, a = 385, 779, radians(20)
        bed = fit(lambda e, n: on_mesh(z, e, n), x, y, a)
        height = bed.height + bed.low + 0.0175
        hull = armour("Hull", ue.Vector(100 * x, -100 * y, 100 * height), *bed.rotation(a))
        if not hull.does_socket_exist("Turret"):
            raise ValueError("No turret socket")
        turret = armour("Turret", hull.get_socket_location("Turret"), *bed.rotation(radians(66)))
        dress(self.make_batch, hull, turret)
        plane = ue.load_asset("/Engine/BasicShapes/Plane")
        batch = self.make_batch(plane)
        batch.set_num_custom_data_floats(5)
        batch.set_cast_shadow(False)
        lights = []
        for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
            if isinstance(actor, ue.DirectionalLight):
                light = actor.get_component_by_class(ue.DirectionalLightComponent)
                main = light.get_editor_property("intensity") > 4.0
                light.set_editor_property("atmosphere_sun_light", main)
                if main:
                    lights.append(actor)
        (key,) = lights
        ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        for h in (150, 40):
            frame("Clear", h, -90)
        angle = key.get_actor_rotation()
        try:
            for low in (False, True):
                if low:
                    key.set_actor_rotation(ue.Rotator(yaw=-39, pitch=-12), False)
                    batch.clear_instances()
                    for h in (150, 40):
                        frame("SunClear", h, -90)
                for name, clip in (("Column", "building_smoke"), ("Screen", "screen_smoke")):
                    mat = ue.load_asset(bank_import.BASE + "/M_FxFlip_" + clip)
                    if not mat:
                        raise ValueError(clip)
                    mid = batch.create_dynamic_material_instance(0, mat)
                    mid.set_scalar_parameter_value("SixWayShadow", 0.7)
                    ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
                    for param, suffix in (("Atlas", ""), ("SixWayRLT", "_rlt"), ("SixWayBBF", "_bbf")):
                        tex = mid.get_texture_parameter_value(param)
                        if not tex or tex.get_name() != "T_" + clip + suffix:
                            raise ValueError("Unbound screen texture " + param)
                    ue.log("Bank verified " + clip)
                    for h in (150, 40):
                        self.update(batch, z, h, 16.0)
                        frame(("Sun" if low else "") + name, h, -90)
                        if self.movie and name == "Screen" and not low:
                            # Ten seconds of the running screen with 2 samples per tile.
                            for k in range(128):
                                self.update(batch, z, h, 16.0 + k / 12.8)
                                frame(f"Move{k:03}", h, -90, moving=True)
        finally:
            key.set_actor_rotation(angle, False)

    def update(self, batch, z, h, now):
        pitch = brew.PITCH[h]
        axes = bank_layout.camera_axes(pitch)
        x, y = self.centre
        eye = x, -y + (h - 1.45) / tan(radians(pitch)), z(x, y) + h
        points = []
        for seed, (x0, y0) in enumerate(bank_layout.centres()):
            for p in bank_layout.puffs(seed, now):
                x, y = x0 + p.x, y0 + p.y
                foot = x, -y, on_mesh(z, x, y)
                centre = tuple(100 * (q - d * 0.4609375 * p.width) for q, d in zip(foot, axes[1]))
                pose = glass_gpu.transform(centre, axes, (p.width, p.width, 1.0))
                points.append((dist(eye, foot), pose, p.opacity, p.phase))
        batch.clear_instances()
        for _, pose, alpha, t in sorted(points, key=lambda item: -item[0]):
            muzzle_gpu.set_data(batch, batch.add_instance(pose), (*TINT, alpha, t))
        ue.log(f"Screen samples {h} m {len(points)} puffs")


def record(root, folder, dest, *, movie=False):
    furrow_study.record(root, root.parent / "Organic", dest, travel=Study(folder, movie))
