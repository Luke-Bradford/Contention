"""Private Unreal check on Spur's moving sheet, using the actual exported geometry."""

import math

import unreal as ue

import ardent_study
import bough_study
import brew_study
import coal_import
from brew_fittings import Metal
from brew_import import asset
import hay_field
import marl_study
from skid_import import DEST, NAME
import spur_skin
import spur_study


def patches(take):
    expected = [row[0] for row in take.impacts[:3]]
    meshes = {}
    for line in (take.folder / "scuffs.txt").read_text().splitlines():
        tick, *data = line.split()
        key = int(tick)
        values = list(map(float, data))
        if (key not in expected or len(values) != 13 or not all(map(math.isfinite, values))
                or max(map(abs, values[:9])) > 1200 or not all(0 <= q <= 1 for q in values[9:])):
            raise ValueError("Invalid scuff face")
        if key not in meshes:
            meshes[key] = Metal(), []
        mesh, colours = meshes[key]
        if len(mesh.tri) >= 96*3:
            raise ValueError("Patch too large")
        mesh.face([tuple(a*.01 for a in values[j:j+3]) for j in (0, 3, 6)], values[9:12])
        r, g, b, a = [round(255*v) for v in values[9:]]
        colours.extend([ue.Color(r=r, g=g, b=b, a=a)]*3)
    if list(meshes) != expected:
        raise ValueError("Expected a patch at each selected Spur contact")
    return meshes


class Plates(spur_study.Sides):
    def install(self, component, load, origin, fit=None, vertices=None):
        ardent_study.Sides.install(self, component, load, origin)
        self.scuffs = []
        material = asset(DEST + "/" + NAME)
        for tick, (mesh, colours) in patches(self.take).items():
            mark = component(None)
            mark.set_cast_shadow(False)
            mark.create_mesh_section(0, [ue.Vector(*p)*100 for p in mesh.p], mesh.tri,
                                     [ue.Vector(*n) for n in mesh.normals], [], colours, [], False)
            mark.set_material(0, material)
            self.scuffs.append((tick, mark))


class Pair(marl_study.Lens):
    def __init__(self, parts):
        super().__init__()
        self.parts = parts

    def inspect(self, world, folder, samples, draw, capture, lamps, target, atmosphere):
        # Rewarm at each change. Same light, trace, dust and terrain on both sides.
        marks = self.parts.scuffs
        for _, mark in marks:
            mark.set_visibility(False, False)
        try:
            self.parts.scuffs = []
            ue.log("SKID bare")
            super().inspect(world, folder/"bare", samples, draw, capture, lamps, target, atmosphere)
        finally:
            self.parts.scuffs = marks
        ue.log("SKID contact")
        super().inspect(world, folder/"contact", samples, draw, capture, lamps, target, atmosphere)


def record(root, dest, trace, *, views=(150, 40, 18), samples=(44, 45, 54, 55, 65, 66, 97)):
    coal_import.build(root, verify=True)
    spur_study.check(root.parent / "Spur916Kit")
    parts = Plates(trace)
    trees, shrubs, grasses = hay_field.planting()

    def place(load, component, vertices):
        bough_study.woodland(load, component, vertices, plants=(trees, shrubs, grasses))

    brew_study.record(root, root.parent / "Hull907", dest, views=views, samples=samples,
                      woodland=place, margin=hay_field.Edge(woody=(trees, shrubs)),
                      equipment=parts, track=hay_field, trees=trees, retain_paint=True,
                      weather=spur_skin, comparison=Pair(parts))
