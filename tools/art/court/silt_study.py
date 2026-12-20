"""Stage a held pair of ground maps against the same Vale grade, plants, vehicle and daylight."""

from math import radians
import os
from pathlib import Path

import unreal as ue

import alder_study
import brew
from course_study import V
import furrow_study
import gun_light
from gun_observe import verify
import reed_study
from muzzle_gpu import transform
from till_study import load_maps
from tread_grade import on_mesh
from silt_inputs import KEYS, pair


def maps(files, reopen):
    if not reopen:
        return load_maps(files)
    out = {}
    for k, (_, name) in files.items():
        tex = ue.load_asset("/Game/Environment/Vale/" + name)
        if not isinstance(tex, ue.Texture2D) or tex.get_editor_property("srgb") != (k == "albedo"):
            raise ValueError(name)
        out[k] = tex
    return out


class Study:
    centre = (381, 786)

    def __init__(self, maps, root):
        self.root = root
        self.maps = maps

    def attach(self, component, make_batch):
        self.ground = component
        self.make_batch = make_batch

    def sow(self, add, wanted, plants, trees):
        extra, _, _ = verify(self.root.parent / "Gun916Kit", wanted)
        gun_light.plants(self, self.root, wanted, plants, trees, verge=extra)

    def scrub(self, batch, x, y, yaw, scale, z):
        batch.add_instance(transform(x, -y, on_mesh(z, x, y) - .04, (scale,) * 3, -yaw))

    blades = scrub

    def render(self, world, frame, armour, z):
        gun_light.daylight(world)
        x, y, yaw = 376, 789.45, -11.4
        # Stationary tank. Only suppress stems at the parked hull in both conditions.
        self.route = [(x, y, radians(-yaw))]
        self.mask = b"\xff" * (4 * 1024 * 1024)
        reed_study.Study.meadow(self, self.data, z)
        alder_study.replace_plants(world)
        hull = armour("Hull", V(100 * x, -100 * y, 100 * on_mesh(z, x, y) - 5), yaw)
        if not hull.does_socket_exist("Turret"):
            raise ValueError("Turret")
        armour("Turret", hull.get_socket_location("Turret"), -36)
        mid = self.ground.create_dynamic_material_instance(0, self.ground.get_material(0))
        for label, material_maps in self.maps:
            for k, name in KEYS.items():
                mid.set_texture_parameter_value(name, material_maps[k])
                if mid.get_texture_parameter_value(name) != material_maps[k]:
                    raise ValueError("Ground material needs the #1234 parameters")
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            for h in (150, 40):
                frame(label, h, -90)
            frame(label, 40, 74)
            for place, east, north in (("West", 362, 787), ("East", 425, 800)):
                frame(label + place, 40, -90, focus=(east, -north, on_mesh(z, east, north)))


def record(root, folder, dest, *, reopen=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    source = os.environ.get("CONTENTION_REPO")
    if not source:
        raise ValueError("Set CONTENTION_REPO to the source worktree before rendering")
    repo = Path(source).resolve(strict=True)
    before, after = pair(root.parent / "Furrow916Kit", folder, repo=repo)
    original = maps(before, reopen)
    revised = maps(after, reopen)
    views = [("Before", original), ("After", revised), ("Return", original)]
    furrow_study.record(root, root.parent / "Organic", dest, travel=Study(views, root))
