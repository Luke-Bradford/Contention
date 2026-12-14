# Starting and stopping

Open `Saved/Art/index.html` and select **Vehicles → Starting and stopping**.
For the same drive beside a soldier, select [Roadside arrival](PATROL.md). Choose **ADC** or
**EDP** and play the six-second clip. Scrub from the initial rest to the
pull-away at 0.5 s. Watch the clearance over the rear wheels. The vehicle
coasts from 2.5 s, brakes at 3 s and comes to rest at 4 s. Both takes use
the same ten-metre path and tracking camera. The last two seconds show
the body returning to level.

These are offline Blender studies with the project's original game
transport bodies. The earlier **On the move** clips still show the
private Battle version. No simulation, runtime, materials in shared
Content or vehicle statistics changed.

## What moves

The [art model](suspension.py) integrates a damped spring in angle and
angular speed. Signed acceleration gives the desired pitch. The travel
of each axle relative to the body bounds the angle. These are two
visual tuning choices for comparison, independent of faction balance.

| Transport | Frequency | Damping ratio | Peak nose up | Peak nose down | Largest tyre gap |
|---|---:|---:|---:|---:|---:|
| ADC | 1.39 Hz | 0.57 | 1.93° | 2.21° | 0.235 mm |
| EDP | 1.14 Hz | 0.64 | 2.11° | 2.56° | 0.151 mm |

The [scene script](suspension_render.py) separates the two axles from
the body with the existing UV markers. It reads a 3.22 m wheelbase.
The parked mesh's compressed lower tread allowed other points to sink
28 mm when rotated. For these trials the rolling surface is limited to
a 0.52 m radius around the axle. Each wheel turns through travelled
distance divided by radius. The chassis pitches about the midpoint.
The script checks the lowest vertex of every tyre at all 180 frames
per vehicle. This measures contact with flat ground only.

For the Unreal trial with Claude, use acceleration along the local
heading, preserve the underlying slope and leave the wheel centres
out of the pitch transform. Keep cab attachments with the cab. Clear
cosmetic motion on a discontinuity such as a pooled vehicle appearing
elsewhere. Check arches, distance changes, turns, reverse, slopes and
the response to an actual move order. The repeated test drive does
not verify those behaviours.

## Local rebuild

The meshes come from `D:/Contention/work/634/army` and paint from
`D:/Contention/work/assets-r13-army/textures`. Lighting uses Poly Haven
Overcast Soil Pure Sky and the road uses ambientCG Asphalt031, both CC0.
The private Blender files, recorded transforms and video are in
`Saved/Court/Field/Prototype`. Keep these local.

From the checkout in PowerShell with the installed Blender and Python
environment, run the following commands. The last check uses Playwright
and headless Edge with Playwright available on Node's module path.

```powershell
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' -b --factory-startup --python-exit-code 1 -P tools/art/court/suspension_render.py
python tools/art/court/test_suspension.py
python tools/art/court/test_prototype_gallery.py
python tools/art/court/prototype_gallery.py
node tools/art/court/check_prototype.cjs
```

The [publisher](prototype_gallery.py) rejects incomplete or stale takes,
checks the recorded motion and decodes the H.264 output against three
source frames per clip. The shared gallery rebuild reads the same local
manifest when present. The discarded infantry experiment is excluded.
