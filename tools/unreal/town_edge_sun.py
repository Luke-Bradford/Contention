"""The sun direction of the town-edge target, measured from its shadow lines (#731), not set by eye.

    python tools/unreal/town_edge_sun.py

Three clear shadow lines on the cobbled square, each read as two image points in the target (1672 x 941): the base of the thing that casts it
and the far end of its shadow as far as the shadow can be followed (a lamp post's shadow runs off the 100 px crop, so its end is a lower bound
on length, not on direction). Each pair is taken to the ground plane through the frozen match camera (town_edge_register.to_ground); the vector
between the two ground points is the shadow's direction. Azimuths are compass degrees (0 = north = +Y of the plan, 90 = east).
The engine's light rig takes yaw as the heading of the light's travel in the engine frame (x east, y SOUTH), so
yaw = atan2(-travel_north, travel_east) in the engine's terms; printed below.

Elevation: a person (1.75 m) standing on the square has a shadow of about 3.5 m (150 px of the crop at 3x, 37 px of the target, 10.5 px per metre
at 150 m): atan(1.75 / 3.5) = 26.6 degrees. The lamp posts (4.6 m) cast shadows that run past the crop's edge, at least 3.1 m: consistent with
anything above 25 degrees. A lower bound of 25 and a reading of 27: the rig gets 27. The error of this reading is a few degrees, not tens.
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import town_edge_register as R  # noqa: E402

PAIRS = {
    "lamp, west of the square's middle": ((898.75, 583.0), (866.0, 585.0)),
    "bench by the tree island": ((940.0, 563.75), (918.75, 567.5)),
    "two people on the square": ((875.6, 529.0), (860.0, 530.0)),
}

az = []
for name, (a, b) in PAIRS.items():
    ga, gb = R.to_ground(*a), R.to_ground(*b)
    v = (gb[0] - ga[0], gb[1] - ga[1])
    a_deg = math.degrees(math.atan2(v[0], v[1])) % 360
    az.append(a_deg)
    print(f"{name:<36} shadow vector {v[0]:+.2f} E, {v[1]:+.2f} N, length {math.hypot(*v):.2f} m, azimuth {a_deg:.1f} deg")
mean = sum(az) / len(az)
spread = max(az) - min(az)
print(f"shadow azimuth {mean:.1f} deg (spread {spread:.1f}): the sun is at {(mean + 180) % 360:.1f} deg, east-north-east, behind the scene on the right of the frame")
tx, ty = math.sin(math.radians(mean)), math.cos(math.radians(mean))
print(f"light travel (east, north) = ({tx:.3f}, {ty:.3f}); engine yaw {math.degrees(math.atan2(-ty, tx)):.1f} deg, pitch -27")
