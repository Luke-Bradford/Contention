"""Private UE tank study. Use the released FBXs in all states including in flight."""

from math import radians

import unreal as ue

from ardent_import import DEST
from ardent_take import Take
from ardent_verge import Landing, fringe
import bough_study
import brew_study
from glass_gpu import transform
from muzzle_gpu import set_data, transform as place


class Sides:
    def __init__(self, folder):
        self.take = Take(folder)
        self.hull_point = self.take.hull_point

    def install(self, component, load, origin):
        self.origin = origin
        self.rail, self.rack, self.plates = [
            component(load(DEST + '/SM_Ardent_' + name), 6) for name in ("Rail", "Rack", "Plate")]
        for group in (self.rail, self.rack, self.plates):
            group.set_forced_lod_model(1)

    def draw(self, t, pivot, turret, earth):
        for group in (self.rail, self.rack, self.plates):
            group.clear_instances()
        frame = round(t * 30) + 30
        i = self.rail.add_instance(place(0., 0., 0., (1., 1., 1.), radians(74.)))
        set_data(self.rail, i, (.17, 0., 0., 0., min(.92, max(0., t)*.35), 0.))
        angle = ue.Rotator(yaw=-90.).combine(turret)
        x = ue.Transform(location=pivot - self.origin)
        x.set_editor_property("rotation", angle.quaternion())
        i = self.rack.add_instance(x)
        set_data(self.rack, i, (.35, 0., 0., 0., min(.73, max(0., t)*.91), 0.))
        for row, values in self.take.plates(frame):
            # Physical frame to the kit's -90 yaw.
            axes = [[-x for x in row[6:9]], row[3:6], row[9:12]]
            i = self.plates.add_instance(transform(row[:3], axes))
            set_data(self.plates, i, values)
        for tick, impulse, x, y, _ in self.take.impacts:
            dt = (frame - 25) / 30. - tick / 120.
            earth(x*.01, y*.01, 1.8*dt, .24, min(.49, impulse*.0014), .725, lift=.48)


def record(root, dest, folder, samples=range(180), views=(40, 150, 18), *, comparison=None):
    edges = list(fringe())

    def place(load, component, vertices):
        bough_study.woodland(load, component, vertices, fringe=edges)

    brew_study.record(root, root.parent / "Hull907", dest, views=views, samples=samples,
                      woodland=place, margin=Landing(fringe=edges),
                      equipment=Sides(folder), comparison=comparison)
