"""Matched tank study at two game heights, with the lane's volume handover."""

import unreal as ue

import ardent_study
import brew_import
import coal_import
import eject_import
import hull_fire
import hull_import
from muzzle_gpu import R


class Comparison:
    def __init__(self):
        self.factor = 1.
        self.sky = 1.

    def setup(self, component, cube, fire, dust):
        self.dust = dust
        self.fire = fire
        self.hull = component(cube, len(hull_fire.SLOTS[hull_fire.NAME]))
        self.hull.set_cast_shadow(False)
        self.mats = {}
        for name, group, legacy in (
            ("Brew", fire, brew_import.ROOT), ("HullFire", self.hull, hull_import.ROOT),
            ("verge", dust, eject_import.ROOT),
        ):
            for corrected in (False, True):
                folder = coal_import.ROOT if corrected else legacy
                self.mats[group, corrected] = brew_import.asset(folder + "/M_" + name)

    def inspect(self, world, folder, samples, draw, capture, lamps, target, atmosphere):
        capture.set_editor_property("always_persist_rendering_state", True)
        for label, ev, bias in (("day", -4., -.3), ("low", 12., 0.), ("bench", None, .13)):
            # Offset direct illumination so the same scene remains in range.
            # Only the exposure is being tested. No attempt to reconstruct the sky.
            self.factor = 2.**(.13-bias+(ev or 0.))
            for sun, strength in lamps:
                sun.set_intensity(strength * self.factor)
            atmosphere.set_fog_inscattering_color(ue.LinearColor(
                .162*self.factor, .169*self.factor, .177*self.factor, 1.))
            post = capture.get_editor_property("post_process_settings")
            method = ue.AutoExposureMethod
            post.set_editor_property("auto_exposure_method", method.AEM_MANUAL if ev is None else method.AEM_HISTOGRAM)
            for key in ("auto_exposure_min_brightness", "auto_exposure_max_brightness"):
                post.set_editor_property("override_" + key, ev is not None)
                if ev is not None:
                    post.set_editor_property(key, ev)
            post.set_editor_property("auto_exposure_bias", bias)
            capture.set_editor_property("post_process_settings", post)
            for version, corrected, sky in (("prior", False, 1.), ("slot", False, .075), ("fixed", True, 1.)):
                if version == "slot" and label != "day":
                    continue
                self.sky = sky
                for group in (self.hull, self.fire, self.dust):
                    group.set_material(0, self.mats[group, corrected])
                out = folder / (label + "_" + version)
                out.mkdir(parents=True, exist_ok=False)
                for _ in range(60):
                    draw(4.1)
                for n in samples:
                    for _ in range(5):
                        draw((n-30)/30.)
                    R.export_render_target(world, target, str(out), f"f{n:04d}.png")
                ue.log(f"COAL {folder.name} {out.name}")


def record(root, dest, samples=(41, 62, 97, 98, 160), views=(150, 40)):
    coal_import.build(root, verify=True)
    ardent_study.record(root, dest, root/"Trace", samples=samples, views=views, comparison=Comparison())
