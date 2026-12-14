# Tyres and rims on the parked ADC transport

Open **Saved/Art/index.html → Vehicles → Tyres and rims → Compare**.
The first picture looks squarely at the forward wheel beside the grocer.
**Tread** looks along the body. **Both wheels** shows the contact with
paving and grass. **Sun** and **Both in sun** repeat the front and side views in
low sun. Select **40 m**, **90 m** or **150 m** for game distance.
**Enlarge** magnifies both frames at the same centre by 3×, 5× or 8×
respectively. Choose **Full frame** to return to the original scale.
This note documents the original wheel comparison with a matching cab
finish. The [current page](ENAMEL.md) also shows changes to the paint on
the revised vehicle. The position, luggage, road and camera still match.

**Three transports** and **Group at 40–150 m** use the new wheels on both
sides of the comparison. Select **Identical** to give all three the same
appearance, then **Varied** to change the two outer finishes and
[all three loads](HAUL.md). **Cab details**
compares the revised front and wheels with the earlier [fleet cab](FLEET.md).
The [starting transport](DRIVE.md) uses the same cab in a separate private
Battle copy. **On the move** shows the vehicle responding to a move order.

## Shape and surface

The old tyre had a square-edged tread and the rim and sidewall shared
a dusty brown tone. The wheels in the project reference photographs
`pickup/shape/pickup_103.jpg` and `box_lorry/shape/box_lorry_101.jpg`
under `D:/Contention/work/assets-r12-civ/refs` have darker rubber, a clearer
break at the lip and a recessed steel centre. The photographs served as
visual references only. All new geometry and textures were made here.

The [sculpt](rim_bake.py) uses a 2,048 × 512 surface grid around a curved
section. The shoulder blocks alternate, narrow cuts run through the middle
and a band of ridges runs around the side. The source scene has 1,046,528
quads. The bake uses the surface derivatives for tangent normals, samples
the horizon in eight directions for local occlusion and stores curvature
and relief with it. Both maps wrap around the axle. The profile, groove
spacing and shoulder cuts share the same coordinates on the [game
meshes](rim_form.py). The near rim is pierced in eight places and each
opening has a rolled lip. The middle rim keeps the openings. The far
hub, rim and backing form a single piece. Its material approximates
the openings at the same angles and filters them as they get smaller.

[Wear](rim.ush) uses the existing saved paint and soil inputs. The tread
carries dirt in recesses. Dust, scuff marks and chipped steel vary in
wheel coordinates. The two axles and the sides have different starting
angles. The [material](rim_material.py) keeps the original animation
connection. The cab still has three sections and five UV channels on
all levels. This adds two sampled textures to the existing paint section.
The cargo remains a separate optional mesh.

| Cab without luggage | Near | Middle | Far |
|---|---:|---:|---:|
| Previous cab triangles | 47,144 | 19,712 | 5,224 |
| Revised cab triangles | 49,040 | 18,872 | 5,304 |
| Of which four wheels | 26,720 | 8,320 | 1,280 |
| Change | +1,896 | −840 | +80 |

The pilot used 2,080 triangles for four far wheels and lost the holes at
middle distance. The revised version saves 800 at the far level and keeps
the openings one level longer. The [tests](test_rim.py) check each closed
shell, winding, UV area, eight openings, maximum radius, tread continuity,
baked channels and placement through a complete turn at one-degree intervals.
[Blender](rim_export.py) reopens the two saved scenes and the three FBXs.
The stationary corners and their UV coordinates match the source to
0.00001 in exported units.

## Rotation

The old FBXs specified radii of 548.25, 545.64 and 526.14 mm for the same
wheel. Using the presentation material's distance divided by radius gives
a near-to-far difference of about 44 degrees after 10 m of travel. This is
a prediction from the inputs. The revised UV2 uses 525 mm on all levels
and UV1 retains the original axle positions. Tests sweep the wheel against
a plane through the actor origin. They bound the geometric contact error
to about 8 mm on that plane. The kerb, slopes, suspension, animated normals
and contact during live travel need further checks. The [movement
study](DRIVE.md) measures the visible rotation on the starting field.

## Private Battle evidence

Four isolated projects use UE 5.8 build
`8dc5dcb6-b4f8-43d0-bfd0-11d44641bbc1`, slice seed 1, data hash
`b497d74c34d627d5`, 1920 × 1080, 100% screen percentage and scalability 2.
Fog of war, HUD, dynamic resolution, texture streaming and motion blur
are off. The Control and Tyre projects start from [the same level](NOSE.md).
Tyre replaces only the cab and its fleet material and adds two bakes.
Identical reuses those four packages byte for byte on the matching parked
level. The [validator](rim_check.py) checks hashes, positions, import and
capture logs, material sections, cameras, lights and the 26 frames per run.
Stock brings the verified Nose control onto the same build for Cab details.
All changes stay in the art area.

### What changes on screen

The [same vehicle probes](nose_check.py) take a small sample of paint
ahead of each windscreen. The wheel change moved the average of any
bonnet channel by at most one display level in all seven group views.
The next table compares three identical vehicles with three individual
finishes on the new wheels. It counts pixels with any RGB channel
changing by more than 22 out of 255. Each square is centred on a cab
and uses an 83 cm half-width projected onto the image.

| Camera | Left | Centre | Right |
|---|---:|---:|---:|
| Shop | 10,021 | 0 | 12,848 |
| Shop in sun | 11,024 | 0 | 13,588 |
| 40 m | 1,403 | 0 | 1,568 |
| 90 m | 355 | 0 | 432 |
| 150 m | 112 | 0 | 165 |
| 40 m in sun | 1,440 | 0 | 1,719 |
| 90 m in sun | 381 | 0 | 450 |

At 90 m in overcast light, the three bonnet RGB averages were (129,
139, 95), (146, 134, 85) and (183, 170, 123). Applying 0.2126 R +
0.7152 G + 0.0722 B gives 133.7, 133.0 and 169.4. The green and
ochre cabs have similar brightness. Their different roof profiles
matter for recognition. The sand finish reads much lighter.

The face-on view samples the sidewall in an annulus 284–369 pixels
from the hub. A second annulus 149–196 pixels out crosses the metal
and the openings. Values are on the same 0–255 scale.

| Light | Sidewall mean, previous → revised | Inner band 10th–90th percentile, previous → revised |
|---|---:|---:|
| Overcast | 99.10 → 78.15 | 43.67–87.33 → 11.67–98.00 |
| Low sun | 150.25 → 125.72 | 39.33–161.67 → 14.67–181.00 |

Using the same 22-level threshold across the whole frame, the wheel
change affected 15.27% face-on, 12.68% along the tread and 4.14% on
the side. It affected 0.0615%, 0.0136% and 0.0040% at the three game
heights. Forcing the middle and far models from the close camera changed
4.11% and 13.28% relative to the near model. Repeating near changed
0.00082%. These fractions include lighting and temporal variation.

## Detail at game height

The [distance run](rim_distance.py) took another 15 captures. At each
height it used automatic selection, forced the near, middle and far
levels, then restored automatic selection. It sampled a square at each of
six street-facing hubs, using the camera projection and a 30.5 cm
half-width. These squares range from 22 pixels across at 40 m to six
pixels at 150 m. The table weights each wheel equally. It gives the mean absolute
RGB difference from the first automatic frame in display levels out of 255.

| Height | Near | Middle | Far | Automatic repeat |
|---|---:|---:|---:|---:|
| 40 m | 12.25 | 12.03 | 0.99 | 0.94 |
| 90 m | 9.16 | 8.83 | 1.11 | 1.14 |
| 150 m | 7.54 | 7.41 | 1.14 | 1.12 |

All 18 samples most closely matched the far model. The test requires
the winning distance to be within one display level of the repeat
error, with a lead over the runner-up larger than that error plus one.
Forcing a level applies to the whole scene. This gives image evidence
for three stationary cameras. It cannot establish exact per-actor
selection, transition thresholds or the moving behaviour.

An early run found that the plain far hub looked too dark at all three
heights. I adjusted its shape and added filtered openings to the shader.
In the latest run all pixels across the six samples averaged 63.60,
63.67 and 69.69 with automatic selection. Forcing the near model gave 59.30, 62.68 and 68.82.
At 40 m the automatic result is still about four levels brighter and
the rim loses depth. Giving each wheel equal weight changes the three
brightness differences from 4.30, 0.99 and 0.87 to 4.23, 1.03 and 0.87.
`Distance/review.json` records both and the hashes of each frame and camera.
The earlier run used a different executable and map.
All comparisons in the table use the retained build above.

## Frame rate on the parked group

The [timing pass](rim_perf.ps1) ran the revised wheels first, then the
previous wheels with the same cab. Each uncapped offscreen run used the
overcast rig and three vehicles in the same parking positions on a
GeForce RTX 2080 Ti. The first marker came three seconds after each camera command. Four camera
records two seconds apart gave six seconds of frame counts. The
[check](rim_perf.py) compares the cameras against the still capture
positions, rejects screenshots and verifies the build inputs. The
table gives three observations and the median frame time change.

| Camera | Previous fps | Revised fps | Previous median fps | Revised median fps | Change in ms |
|---|---|---|---:|---:|---:|
| Front quarter | 55.90, 55.42, 54.94 | 55.86, 55.50, 54.90 | 55.42 | 55.50 | −0.03 |
| 40 m | 62.53, 61.56, 58.97 | 62.20, 59.81, 61.50 | 61.56 | 61.50 | +0.02 |
| 90 m | 63.92, 62.65, 57.95 | 62.26, 59.28, 59.31 | 62.65 | 59.31 | +0.90 |
| 150 m | 62.20, 61.10, 59.31 | 60.33, 59.57, 60.19 | 61.10 | 60.19 | +0.25 |

The largest change was at 90 m. We repeated the whole comparison in
reverse order, starting with the previous wheels.

| Camera | Previous fps | Revised fps | Previous median fps | Revised median fps | Change in ms |
|---|---|---|---:|---:|---:|
| Front quarter | 46.76, 32.71, 55.59 | 56.08, 55.21, 55.08 | 46.76 | 55.21 | −3.27 |
| 40 m | 32.00, rejected, 59.63 | 62.80, 59.51, 60.47 | — | — | — |
| 90 m | 38.15, 61.95, 61.02 | 60.25, 60.34, 59.13 | 61.02 | 60.25 | +0.21 |
| 150 m | 31.38, 60.10, 59.87 | 60.11, 59.93, 59.90 | 59.87 | 59.93 | −0.02 |

These are frame rates for the whole scene. The second run on the
previous wheels alone ranged from 38.15 to 61.95 fps at 90 m.
One marker interval at 40 m was 1.832 s. The [frame counter](sky_perf.py)
requires a two-second interval within 0.12 s. The [comparison](rim_perf.py)
reports the rejected sample and withholds the entire 40 m row's medians.
All four processes finished successfully. The time variation on the same
asset is larger than the first 90 m difference. These measurements cannot
isolate the cost of the wheel change. Before rollout, compare GPU timings
and cooked memory on a quiet machine with a larger repeated group.
Peak process memory includes the rest of the editor and game.
In the first comparison it was 6,423 MiB for the previous wheels
and 6,476 MiB for the revised ones. In the repeat it was 6,437 MiB
and 6,456 MiB respectively.

## Review still open

The three vehicles keep an identical silhouette below the luggage. The
paint looks soft beside the new tread. The doors and bonnet still have
sharp edges and the cabin is empty. The far wheel keeps a 16-sided
silhouette and approximates its openings on a single surface. Magnifying
the game view reveals those limits. Compare the paint and load choices
with Luke at game height and inspect the wheel against the arch close up.
Before wider use, check the actual game vehicle in motion, across changes
in detail and after damage. Test restoration of the same appearance on
save and rejoin with Claude. Keep the shared game packages unchanged
until review.

## Rebuild privately

Use the verified [cab projects](NOSE.md#rebuild-privately) and the
retained executable, launcher, project descriptor and data under
`Saved/Court/Field/Rim/Runtime824`. The [runtime check](rim_runtime.py)
records commit `ef6f226584e8c656a4e7dfdebdfa96551ea29cfa` and checks
the SHA-256 digest of the full file list and hashes. The extra proof
court map stays out of the slice. The original build changed mid-study,
so I repeated all four comparisons on the same build and data.
The shared project remains unchanged. Use a matching
engine and close the editor for captures. Run one job at a time.

For new private copies only, create and pin each project once. For a
retained set, skip the creation loop and check each copy with
`python tools/art/court/rim_project.py Tyre --full`, substituting each
mode. For publication alone, run the two `rim_check.py` commands and
the browser test. Changes to the sculpt or textures require fresh
texture imports in the Tyre copy. The import
commandlet tries the normal static mesh subsystem first. On this build
the fallback issues a deprecation warning. The resulting import log
and all three mesh readbacks should be checked when changing UE versions.

```powershell
foreach ($mode in "Control","Tyre","Identical","Stock") {
    python tools/art/court/rim_project.py $mode --create --pin --full
}
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec -t 5 --python-exit-code 2 --python tools/art/court/rim_export.py
.\tools\art\court\rim.ps1 -Mode Tyre
.\tools\art\court\rim_distance.ps1
python tools/art/court/rim_distance.py
.\tools\art\court\rim.ps1 -Mode Control
.\tools\art\court\rim.ps1 -Mode Stock
.\tools\art\court\rim.ps1 -Mode Identical
python tools/art/court/rim_check.py
python tools/art/court/rim_check.py --publish
python tools/art/court/fleet_parking.py
python -m unittest discover -s tools/art/court
node Saved/Art/checkRim.cjs
.\tools\art\court\rim_perf.ps1 -Mode Tyre
.\tools\art\court\rim_perf.ps1 -Mode Control
python tools/art/court/rim_perf.py
```

For the two-order timing check, preserve the complete first
`Saved/Court/Field/Rim/Bench` directory alongside it as
`BenchTyreFirst` before repeating the runs. The first results are
already there for this study. Run `rim_perf.ps1` with Control then
Tyre. Run `python tools/art/court/rim_perf.py --both` to verify the
sequence and print the two comparisons separately.

`Build/wheels.json` records the hashes of the source, bakes and FBXs.
The four `model.json` files record the imported packages. `review.json`
holds the capture hashes, colour samples and counts. The local browser
test uses Edge and the existing Playwright installation.
