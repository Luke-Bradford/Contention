# Three transports outside the village shop

Open **Saved/Art/index.html → Vehicles → Compare**. The left picture uses
the same ochre paint, dust and canvas rolls on all three cabs. In the right
picture the left cab is green with a clear roof. The centre stays ochre
with a [holdall and a roll](HAUL.md). The right has a sand finish
and a tied cover. Choose **Group at 40–150 m**
for the game cameras. The page shows [the latest cab and wheels](RIM.md). This note
describes the underlying choices and the first measurements with the
earlier exterior.

These are parked display models in two private copies of Battle. No change
to the shared game, the vehicle roster, the simulation or save files.
Luke's review remains open.

## Reusing the model

The styling comes from [fleet_livery.py](fleet_livery.py). Choose a paint
family and a load independently. Rank combinations by how often the neighbours
use either choice, how often each has appeared and how often the pair has
appeared. Break ties using the stable ID. A complete initial roster is sorted
by ID. The three samples use IDs 11, 22 and 32 to show a range of dirt levels.
Adjacent IDs in the sorted list need not be neighbours on a moving map.

Store the selected combination when first assigned. A different subset of
the roster can yield different combinations if initialised from scratch.
Keep the existing record when a vehicle leaves the view, enters a new group,
returns after a save or changes damage state. The IDs supply independent
paint fading, two pattern offsets and a soil weight. Material coordinates
are local to the mesh. Dirt collects low on the doors. The same assignment
drives all three levels of detail. The art code uses no simulation RNG.

The repeat test assigned 4,096 examples. Every paint and load pairing
occurred 455 or 456 times. All soil records were distinct. It reloaded
a shuffled list, loaded one third of the list from saved JSON and added a
new vehicle without changing any existing assignments. These checks cover
the art records. Claude still needs to verify the live identity contract.

## Parked neighbours

A loading order or sorted list can put matching vehicles side by side
when their IDs have no relation to the parking plan. For an authored
group, [arrange](fleet_parking.py) takes the complete list of IDs,
pairs of neighbouring bays by ID and any previous records. Start with
the existing balanced choices. Only swap whole paint and load pairs
between new vehicles. First reduce full matches, then the total number
of matching features. Prefer different roof profiles when those counts
tie. The [green and ochre bonnets](RIM.md#what-changes-on-screen) have
almost equal brightness at 90 m.

The number of each combination stays fixed. Fading, dirt and local
surface offsets stay with each ID. A swap must improve the score across
both vehicles' neighbours. Stop when a pass makes no change. This is
an offline check for a small group. It can settle on a local optimum.
A full pass considers every pair of new vehicles. Run it once when
laying out the group, store the result, then let vehicles move without
changing their appearance. Use only approved cosmetic options for a
given vehicle. The game owns its actual cargo and state.

The actual three shop placements sort along the verge by world Y. The
result matches all three records in `Fleet/Build/loads.json`. No change
to the parked renders was needed. The larger test shuffles 24 IDs across
four rows of six bays 100 times using seed 417. It checks 38 pairs per
layout along rows and columns. This is a test of art records. The
gallery shows the three transports in Battle.

| Shared feature across 3,800 neighbours | By ID only | Using the parking layout |
|---|---:|---:|
| Same paint and roof load | 284 | 0 |
| Same paint, including full matches | 1,116 | 172 |
| Same roof load, including full matches | 1,164 | 96 |

[Tests](test_fleet_parking.py) cover reordered IDs, repeated or reversed
edges, distinct wear, saved records, absent vehicles, late arrivals and
the same shop bay order. Full matches remain possible when existing
records are fixed, the options are limited or the group moves.

## Geometry

The [revised ADC cab](MOTOR.md) had identical rear luggage in the mesh.
Blender separates whole connected pieces above the back of the roof in
a display copy. It checks the surviving triangles and all five UV sets
after FBX reimport, including the wheel data. Three copies share one mesh.
Each optional load adds a rack and luggage together in one material section.
The cover has a pleated outline and three retaining straps. The rolls have
compressed bands and spiral ends. The rack meets the roof at four feet.

| Triangles | Near | Middle | Far |
|---|---:|---:|---:|
| Cab with fixed bags removed | 40,492 | 18,004 | 4,744 |
| Paired rolls and rack | 9,392 | 2,088 | 952 |
| Tied cover and rack | 5,992 | 1,692 | 836 |

The first version let the bottom of the cover strap sink into the roof at
distance. Fixing the horizontal and vertical limits of the strap path kept
it above the roof at all three levels. Blender tested contact between connected
pieces. This allows small overlaps. Unreal verified three cab sections,
one luggage section and the geometry counts at each distance. The parked cab
is a static mesh for review. Keep it out of the live vehicle package.

## What survives at distance

The runs use the same Battle slice, seed 1 and data hash
`27ef677eb96c789c` on UE build `e8861c12-17e5-4243-b6d4-6c699d86bf1d`.
Both are 1920 × 1080, 100% resolution, scalability 2 with dynamic resolution,
texture streaming, overlays and fog of war off. All 14 camera records
matched with up to one micrometre allowed in height for ground rounding.
The two runs use identical input FBXs, camera paths and light commands.

For each cab the test projects a sample centred 1.44 m above its origin.
The box is a square in screen space with the projected half width of
0.83 m at that depth. A pixel counts when any RGB channel changes by
more than 22 out of 255. The boxes shrink with distance. Counts do not
measure all visible changes or indicate whether a player likes the model.

| View | Clear roof | Same rolls | Tied cover |
|---|---:|---:|---:|
| Shop | 10,276 | 0 | 12,768 |
| Shop in sun | 11,125 | 0 | 13,502 |
| 40 m | 1,416 | 0 | 1,556 |
| 90 m | 356 | 0 | 424 |
| 40 m in sun | 1,478 | 0 | 1,725 |
| 90 m in sun | 396 | 0 | 446 |

Coming back to the same close camera produced zero changed pixels above
the threshold in each sample in both runs. The green cab and the change
in roof load are clear. The paint on the other two looks closer together
in sun. Fine grime loses definition at 90 m. The shared angular arches,
flat mirrors, grilles and empty seats remain obvious close up.
The flat village verge cannot demonstrate wheel travel.

## Timing on 14 December

The screenshot sessions ran at different speeds, 54.9 fps for identical
cabs and 46.0 fps for varied ones. They included capture work and a
60 fps cap. For an independent check, the second pair ran uncapped
with the HUD off and no screenshots. The identical row went first.
Each result is the median of three six-second windows at that camera,
using four frame markers per window.

| View | Identical fps | Varied fps | Change in median ms per frame |
|---|---:|---:|---:|
| Shop | 61.48 | 61.47 | +0.00 |
| 40 m | 73.07 | 72.86 | +0.04 |
| 90 m | 65.75 | 66.44 | −0.16 |

Peak process memory was 6,469 MiB and 6,503 MiB respectively. The slow
screenshot pass did not recur. The timing ranges overlap for each view.
Both sets use the custom cab and paint shader. The change here is going
from three identical loads to two different loads and one bare cab.
This cannot establish the cost of the shader against the installed model.
Check more vehicles, live movement, shadows, material instances, distance
transitions, cooked memory and GPU timings before any expansion.

## Rebuild privately

The source is the verified Bend Individual project. The staging script
loads the clean Tilebed level in each new copy to avoid the six posed
figures. Run the two create commands only for fresh copies. Keep all
output under `Saved/Court/Field/Fleet`. These are inputs to the
[exterior study](NOSE.md#rebuild-privately). Rebuild that study and
the [wheels](RIM.md#rebuild-privately) with the same source before
refreshing the page if these files change.

```powershell
python tools/art/court/fleet_project.py Control --create --full
python tools/art/court/fleet_project.py Individual --create --full
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec -t 5 --python-exit-code 2 --python tools/art/court/fleet_export.py
.\tools\art\court\fleet.ps1 -Mode Individual
.\tools\art\court\fleet.ps1 -Mode Control
python tools/art/court/fleet_check.py
python tools/art/court/fleet_parking.py
.\tools\art\court\fleet_perf.ps1 -Mode Control
.\tools\art\court\fleet_perf.ps1 -Mode Individual
python tools/art/court/fleet_perf.py
python -m unittest discover -s tools/art/court
```

`Build/loads.json` holds the geometry counts, input hashes and cosmetic
records. Each `fit.json` has the resulting actor placements, material and
attachment paths, input hashes and package hashes. `review.json` holds the
capture hashes and pixel counts. The two projects import the meshes
independently, so the package files can have different hashes.
