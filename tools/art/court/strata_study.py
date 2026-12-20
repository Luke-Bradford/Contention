"""Isolate terrain response at two failed plane fits. No new gameplay event or terrain edit."""

from math import cos, floor, radians, sin

import unreal as ue

import alder_study
from course_study import V
import eject
import furrow_study
import gun_light
from muzzle_gpu import set_data, transform
import reed_study
from ruin_fire_import import asset
import silt_study
from strata import CHIPS, VOLUME, triangle
from strata_fixture import graded, samples
from strata_import import ROOT, build
from strata_shader import ATLAS_NAME


def height(z, x, y):
    i, j = floor(x), floor(y)
    return triangle(z(i, j), z(i+1, j), z(i, j+1), z(i+1, j+1), x-i, y-j)


class Study(silt_study.Study):
    def __init__(self, root, probe, film):
        super().__init__((), root)
        self.probe = probe
        self.film = film

    def scrub(self, batch, x, y, yaw, scale, z):
        batch.add_instance(transform(x, -y, height(z, x, y) - .04, (scale,) * 3, -yaw))

    blades = scrub

    def batch(self, mesh, material, keys, parameter):
        group = self.make_batch(asset(mesh))
        group.set_num_custom_data_floats(len(keys))
        group.set_cast_shadow(False)
        group.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        mid = group.create_dynamic_material_instance(0, asset(ROOT + "/" + material))
        mid.set_texture_parameter_value(parameter, self.probe)
        if mid.get_texture_parameter_value(parameter) != self.probe:
            raise ValueError("Missing terrain chart on " + material)
        return group

    def render(self, world, frame, armour, z):
        gun_light.daylight(world)
        x, y, yaw = 376, 789.45, -11.4
        self.route = [(x, y, radians(-yaw))]
        self.mask = b"\xff" * (4 * 1024 * 1024)
        reed_study.Study.meadow(self, self.data, z, height_at=height)
        alder_study.replace_plants(world)
        hull = armour("Hull", V(100*x, -100*y, 100*height(z, x, y)-5), yaw)
        if not hull.does_socket_exist("Turret"):
            raise ValueError("Missing tank socket")
        armour("Turret", hull.get_socket_location("Turret"), -36)

        a, b, c, road = samples(z)
        groups = {}
        for cue in eject.CUES:
            groups[cue] = (self.batch("/Engine/BasicShapes/Cube", "M_" + cue, VOLUME, ATLAS_NAME),
                           self.batch(ROOT + "/SM_" + cue, "M_Chip_" + cue, CHIPS, "Bed"))
        ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")

        def place(cue, points):
            for volume, chips in groups.values():
                volume.clear_instances()
                chips.clear_instances()
            volume, chips = groups[cue]
            for i, site in enumerate(points):
                dz, scale = site.cube(cue)
                if (volume.add_instance(transform(site.x, -site.y, site.z+dz, scale, site.yaw)) != i
                        or chips.add_instance(transform(site.x, -site.y, site.z, (1.,)*3, site.yaw)) != i):
                    raise RuntimeError("Out of sync fragment batch")

            def update(age, *, marks=1., fragments=True, busy=0., interval=0., control=False):
                for i, site in enumerate(points):
                    # Slot 25 is zeroed. This negative control puts all landings below the slope.
                    header = site.header()
                    if control:
                        header = (25, *header[1:])
                    # gun_light.daylight points the key down and towards yaw -27.
                    angle = radians(153) - site.yaw
                    sun = (cos(angle)*cos(radians(33)), sin(angle)*cos(radians(33)))
                    elapsed = max(0., age-i*interval)
                    values = eject.data(elapsed, (.23, .78)[i], bed=marks, busy=busy, sun=sun)
                    set_data(volume, i, values+header)
                    set_data(chips, i, (elapsed if fragments else 0., values[1])+header)

            return update

        for h in (150, 40):
            age = place("verge", (a, b))
            age(0.)
            frame("Clear", h, -90)
            if self.film:
                for i in range(112):
                    age((i-9)/30, interval=12/30)
                    frame(f"Run{i:03}", h, -90, moving=True)
                continue
            for name, time in (("Break", .15), ("High", .60), ("Drop", 1.25), ("Rest", 3.)):
                age(time)
                frame(name, h, -90)
            age(3., marks=0.)
            frame("Chips", h, -90)
            age(3., fragments=False)
            frame("Bed", h, -90)
            age(3., control=True)
            frame("Below", h, -90)
            age(.6, busy=1.)
            frame("Busy", h, -90)
            for cue, site in (("verge", c), ("road", road)):
                single = place(cue, (site,))
                for name, time in (("Clear", 0.), ("Break", .15), ("High", .6), ("Rest", 3.)):
                    single(time)
                    frame(cue + name, h, -90, focus=(site.x, -site.y, site.z))


def record(root, dest, *, reopen=True, film=False):
    probe = build(root, reopen=reopen)
    furrow_study.record(root, root.parent / "Organic", dest, travel=Study(root, probe, film), spacing=1, survey=graded)
