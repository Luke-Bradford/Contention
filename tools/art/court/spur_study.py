"""Private comparison. Use the station table from the same generator as the supports."""

import ardent_probe
import ardent_study
import marl_field
import marl_study
import spur_skin
from bough_field import Surface
from spur_ground import contacts
from spur_import import DEST
from spur_sheet import BANK, NAMES

PARTS = tuple(DEST + "/SM_Spur_" + n for n in NAMES)


def check(kit):
    for name, path in zip(NAMES, PARTS, strict=True):
        ardent_probe.check(kit, name + ".raw", path)


class Sides(ardent_study.Sides):
    def __init__(self, trace):
        super().__init__(trace, plates=PARTS, stations=BANK)

    def install(self, component, load, origin, fit=None, vertices=None):
        if not callable(fit) or vertices is None:
            raise ValueError("Spur needs a mesh builder and the ground vertices to place contact marks")
        super().install(component, load, origin)
        self.scuffs = [(tick, fit(mesh)) for tick, mesh in contacts(Surface(vertices), self.take)]

    def draw(self, t, pivot, turret, earth):
        super().draw(t, pivot, turret, earth)
        elapsed = 4 * (round(t * 30) + 5)
        for tick, scuff in self.scuffs:
            scuff.set_visibility(elapsed >= tick, False)


def record(root, kit, dest, trace, samples=range(180), views=(18, 40, 150), *,
           fallen=False, field=marl_field):
    check(kit)
    marl_study.record(root, dest, trace, views=views, samples=samples, fittings=Sides,
                      weather=spur_skin, fallen=fallen, field=field)


def profile(root, kit, trace):
    check(kit)
    ardent_probe.run(root, kit, trace, plates=PARTS, stations=BANK)
