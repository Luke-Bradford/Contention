# Civilian saloon in Brodek

Open `Saved/Art/index.html` and choose **Vehicles → Parked cars → Compare**. The red saloon on the
driveway has the ivory car in the background. Both cars and the loaded car on the farm
share one model in Battle. **Burnt saloon** compares two different locations in one run.
The wreck starts burnt. **Cars at height** covers both sites at 40, 90 and 150 metres.

This is a private study of one civilian body. The shared project still uses the installed
fleet. Luke's acceptance, a person next to the car, live state changes, moving views,
distant models and uncapped performance are open.

## How the game picks the car

`ContentionCivilFleet::PickBody` selects saloon, hatch or MPV for the current four-metre
footprints. It uses the stable feature ID and dressing seed 244. The shared prop code places
each civilian component using the parked mesh and the +X long axis. Reorienting the body
to the building convention would reverse the car on the driveway.

| Feature | Centre in map metres | Initial appearance |
|---|---|---|
| village_car_street | 521, 486 | Ivory paint, worn lower panels |
| village_car_drive | 502, 477 | Red paint and a cleaner, shinier finish |
| farm_car | 201, 402 | Blue-green paint, timber carrier and more corrosion |
| village_car_burnt | 521, 458 | Charred shell on bare wheels |
| village_car_yard | 567, 568 | Existing MPV, unchanged |

The paint, upkeep and masked carrier use separate samples of the stationary component
origin. One sample uses the plot coordinates, a second reflects one axis and the third
exchanges them. This avoids giving every car of a particular colour the same cargo.
The layout test samples 94 × 147 positions on the map. It checks for both upkeep
extremes with and without a load in each pure paint colour. Only the three parked
placements above have been checked in Battle.

The main geometry is identical on the first three plots. Normal, roughness and colour use metric surface UVs.
The second chart bakes cavities, grime and edge wear into the actual body. The carrier
is added after baking so that bare roofs have no phantom straps. The weathering uses the
existing generic CC0 scan library. All geometry is original. Local reference photos in
`D:\Contention\work\assets-r12-civ\refs\saloon` informed stance, glazing and steel wheels.
No photo, registration, model name or manufacturer mark was transferred to the cars.

| Model | Source triangles | Sections | Body width | Wheelbase |
|---|---:|---:|---:|---:|
| Parked | 22,716 | 4 | 1.73 m | 2.521 m |
| Burnt shell | 12,566 | 2 | 1.73 m | 2.521 m |

The parked car has a cabin with seats and steering wheel, curved screens, wipers, real
wheel openings and rolled steel rims with eight vents. The shell omits tyres, glazing and
upholstery. The roof sags to one side, the bonnet buckles and the axle centres drop.
In the saved mesh the bottom of each bare rim is level with the local pivot. The tyres
extend 2.6 mm below it. Check contact on hard paving as well as grass before rollout.
A missing carrier on a wreck follows the authored state. No simulated loose cargo or
detachment has been demonstrated.

## Verification and reproduction

The 30-view control and study use the same four positions, height views, lighting,
scenario seed 1, executable and config. Camera and light sidecars, per-file hashes,
original packages, logs and frames stay in `Saved/Court/Field/Saloon`. The gallery
checks both scene populations and the pixels in the door and carrier regions.
These image checks flag an unexpected finish or load in the four front views
under both cloud and low sun.
They cannot verify the identity of every component during a live state change.
The camera-height check uses the same ground, compass bearing, pitch and field of view
as the barn cameras. The actual target points are the two roadside cars.

The editor ran one offscreen sweep per set at 1920 × 1080 with a 60 fps cap.
These figures cannot establish a performance difference.

| Run | Average fps | Peak process memory |
|---|---:|---:|
| Installed saloons | 54.4 | 6,142 MB |
| Private models | 54.3 | 6,024 MB |

The 40 m street view includes the red, ivory and burnt cars together. At 150 m
the paint is easier to read than the fittings. The bumper now curves around
the body. Close up, the square mirror housings and windscreen pillars need
softer joins. The bright windscreen reflection has a jagged edge against the roof.
The rear window seal uses a fixed plane around the opening. The Blender
readback checks every corner for a valid tangent and normal before import.

Use a checked [shed study](SHEDS.md) on the build machine. When the engine changes,
run `saloon_project.py --runtime <matching built checkout>` after copying. Verify that
the fleet code still matches. The selector never reads the art tests. The commandlet
uses the shared FBX loader and verifies the native fleet orientation, dimensions, pivot,
section names and the measured Unreal bounds. All runs use the quiet editor reservation.

```powershell
python tools/art/court/saloon_project.py --copy
.\tools\art\court\saloon.ps1 -Mode Control
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/export_saloons.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/saloon_readback.py
.\tools\art\court\saloon.ps1 -Mode Import
.\tools\art\court\saloon.ps1 -Mode Saloon
python tools/art/court/saloon_project.py --full
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon
```

## Integration questions

The five civilian props are independent static components. The game resolves the other
simulation states through existing fleet paths. A swap into an old mesh could change
panel lines, wheelbase or posture. Keep the two packages private until a full state family
can be verified. Confirm the persistent paint seed if the component moves, debris and
carrier behaviour, masked and glass cost, authored LODs and shadows with Claude.
Use a persistent feature ID for the three choices before moving anything.
The farm shot exposes the simplified trailer and tractor behind it. See
[Yard trailers](TRAILERS.md) for the two new models in the current private trial.
