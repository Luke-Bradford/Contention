"""Private Ardent field take. Same steel hit and ignition volume, solved turret."""

from math import cos, sin, hypot, tau
from random import Random

import unreal as ue

from ardent_import import DEST
import ardent_verge
import brew
from brew_import import asset
from bough_field import Surface
from brew_fittings import Metal, mul
import keel_field
import keel_skin
from keel_take import Landing, RATE
import marl_study
from spur_ground import scuff
import spur_study


class Throw(Landing):
    def prepare(self, vertices, fit):
        surface = Surface(vertices)
        self.marks = []
        for tick, impulse, x, y, _, vx, vy, _ in self.impacts:
            self.marks.append(fit(scuff(surface, x*.01, y*.01, vx*.01, vy*.01, impulse, tick)))
        # The earlier film clears an entire oval on cue. Partition those
        # same roots by first pressure, and leave untouched stems standing.
        rng = Random(1441)
        r = rng.uniform
        pairs = {}
        for _ in range(328):
            angle, radius = r(0., tau), rng.random()**.5
            x, y = -9.95+2.46*radius*cos(angle), -2.55+1.86*radius*sin(angle)
            tint = mul((.177, .181, .084), r(.53, 1.29))
            hit = next((row for row in self.impacts
                        if hypot(x-row[2]*.01, y-row[3]*.01) < min(2.34, .61+.0032*row[1])), None)
            key = hit[0] if hit else None
            if key not in pairs:
                pairs[key] = Metal(), Metal()
            up, down = pairs[key]
            ardent_verge.tuft(up, surface, rng, x, y, r(.16, .4), .17, .43, tint)
            if hit:
                ardent_verge.tuft(down, surface, rng, x, y, r(.016, .053), .31, angle, mul(tint, .57))
        self.grass = []
        for tick, (up, down) in pairs.items():
            standing = fit(up)
            if tick is not None:
                self.grass.append((tick / RATE, standing, fit(down)))

    def draw(self, t, skid, earth):
        skid.set_scalar_parameter_value("Skid", max(0., t))
        for when, standing, flattened in self.grass:
            standing.set_visibility(t < when, False)
            flattened.set_visibility(t >= when, False)
        for mark, (tick, impulse, x, y, *_) in zip(self.marks, self.impacts):
            age = t - tick / RATE
            mark.set_visibility(age >= 0., False)
            force = min(1., impulse / 525.)
            earth(x*.01, y*.01, age, .28+.48*force, .33+.58*force, (tick % 67)/67.,
                  lift=.55+.39*force, fallout=.82*force)


def record(root, dest, flight, *, samples=range(180), views=(18, 40, 150), fallen=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    spur_study.check(root.parent / "Spur916Kit")
    landing = Throw(flight)
    lib = ue.MaterialEditingLibrary
    for part in ("Plate", "Rail", "Rack"):
        mat = asset(DEST + "/M_Ardent_" + part)
        mask = lib.get_material_property_input_node(mat, ue.MaterialProperty.MP_BASE_COLOR)
        layer, = lib.get_inputs_for_material_expression(mat, mask)
        if not isinstance(layer, ue.MaterialExpressionCustom):
            raise ValueError("Missing Ardent material input")
        layer.set_editor_property("code", keel_skin.FITTINGS)
        lib.recompile_material(mat)
    marl_study.record(root, dest, root / "finalTrace", views=views, samples=samples,
                      fittings=spur_study.Sides, weather=keel_skin, field=keel_field,
                      fallen=fallen, landing=landing)
