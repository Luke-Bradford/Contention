"""Run separately in the original tree stage and the Bough stage. No saved level."""

import json
from math import radians
from pathlib import Path
from random import Random

import unreal as ue

import bough_field
import brew_field
import brew_study
import brew_track
from muzzle_gpu import transform

MESHES = "/Game/Environment/Dressing/Meshes/SM_"


def original(load, component, _vertices):
    patches = {}
    rng = Random(8321)
    for group in (brew_field.woody(), brew_field.grass()):
        for name, x, y, s, *angle in group:
            if name not in patches:
                patches[name] = component(load(MESHES + name))
            z = brew_track.bed(x, y) - (0.19 * s if name.startswith(("tree_", "shrub_")) else 0.032)
            pose = transform(x, y, z, (s, s, s * rng.uniform(0.84, 1.18)),
                             radians(angle[0] if angle else rng.uniform(-180, 180)))
            patches[name].add_instance(pose, world_space=False)


def woodland(load, component, vertices, *, fallen=False, fringe=(), plants=None):
    ground = bough_field.Surface(vertices)
    heights = {row["name"]: row["bounds"][1][2] for row in json.loads(
        Path(__file__).with_name("bough_release.json").read_bytes())}
    patches = {}

    def patch(name):
        if name not in patches:
            patches[name] = component(load(MESHES + name))
        return patches[name]

    if plants is None:
        plants = bough_field.margin_trees(), bough_field.scrub(), bough_field.verge(), fringe
    for group in plants:
        for name, x, y, s, angle in group:
            tree = name.startswith("tree_")
            z = ground.height(x, y) - (0.05 if tree else 0.012)
            if fallen and bough_field.is_fall_oak(name, x, y):
                # One fixed test of the existing #641 transform. Six cardinal
                # cells towards +Y in the view. No simulation outcome implied.
                top = heights["SM_" + name]
                height = top * s
                stump = patch("stump_0")
                bounds = stump.get_editor_property("static_mesh").get_bounds()
                size = 100 * min(1.1, max(0.45, height * 0.05)) / (bounds.origin.z + bounds.box_extent.z)
                stump.add_instance(transform(x, y, z, (size, size, size), radians(angle)), world_space=False)
                pose = transform(x, y, z + 0.05 * height, (s, s, min(height, 12.0) / top))
                # Rz(+90) Ry(+90)
                pose.set_editor_property("rotation", ue.Quat(-0.5, 0.5, 0.5, 0.5))
                name += "_down"
            else:
                pose = transform(x, y, z, (s, s, s), radians(angle))
            patch(name).add_instance(pose, world_space=False)


def record(root, dest, *, before=False, fallen=False):
    if before and fallen:
        raise ValueError("The original field has no corresponding oak")
    def place(load, component, vertices):
        woodland(load, component, vertices, fallen=fallen)
    brew_study.record(root, root.parent / "Hull907", dest,
                      views=(150, 40, 18), samples=(4, 61, 168),
                      woodland=original if before else place, margin=None if before else bough_field.Footprints())
