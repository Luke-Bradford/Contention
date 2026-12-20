"""Marl strip, lit and framed identically on both sides of the comparison."""

from statistics import median
from time import perf_counter_ns

import unreal as ue

import ardent_study
import bough_study
import brew_study
import coal_import
import coal_study
import marl_field
from muzzle_gpu import R


class Lens(coal_study.Comparison):
    def inspect(self, world, folder, samples, draw, capture, lamps, target, atmosphere):
        capture.set_editor_property("always_persist_rendering_state", True)
        for group in (self.hull, self.fire, self.dust):
            group.set_material(0, self.mats[group, True])
        self.factor = 4.1
        for (sun, _), yaw, pitch, strength in zip(lamps, (-35, -114, 116), (-23, -44, -57), (5.61, 1.56, 1.18)):
            sun.get_owner().set_actor_rotation(ue.Rotator(yaw=yaw, pitch=pitch), False)
            sun.set_intensity(strength)
        atmosphere.set_fog_density(0.058)
        folder.mkdir(parents=True)
        for _ in range(60):
            draw(-1.0)
        for n in samples:
            for _ in range(5):
                draw((n - 30) / 30.0)
            R.export_render_target(world, target, str(folder), f"f{n:04d}.png")
        for t in (-1.0, 4.33):
            costs = []
            for i in range(52):
                start = perf_counter_ns()
                draw(t)
                R.read_render_target_raw_pixel(world, target, 960, 540, False)
                if i >= 12:
                    costs.append((perf_counter_ns() - start) * 1.0e-6)
            ue.log(f"MARL {folder.name} m {t} s draw+read {median(costs):.3f} ms")


def record(root, dest, trace, *, before=False, fallen=False, samples=(0, 41, 97, 160),
           views=(150, 40), fittings=ardent_study.Sides, weather=None, field=marl_field, landing=None):
    if before and fallen:
        raise ValueError("Choose a single study")
    coal_import.build(root, verify=True)
    if before:
        ardent_study.record(root, dest, trace, samples=samples, views=views, comparison=Lens())
        return
    trees, shrubs, grasses = field.planting()
    ue.log(f"MARL {len(trees)} trees {len(shrubs)} shrubs {len(grasses)} grass")

    def place(load, component, vertices):
        bough_study.woodland(load, component, vertices, fallen=fallen, plants=(trees, shrubs, grasses))

    brew_study.record(
        root,
        root.parent / "Hull907",
        dest,
        views=views,
        samples=samples,
        woodland=place,
        margin=field.Edge(woody=(trees, shrubs), **({"landing": landing} if landing else {})),
        landing=landing,
        equipment=fittings(trace),
        track=field,
        trees=trees,
        retain_paint=True,
        weather=weather,
        comparison=Lens(),
    )
