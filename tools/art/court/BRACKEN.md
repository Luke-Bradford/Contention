# The two road crossings and the whole Battle map

Open **Saved/Art/index.html → Infantry → Road crossing → Compare**.
**Bracken** opens on the six and seven frond groups at the edge of the
wood. **On the bank** looks along the trees. **Under the trees** moves
closer in overcast light. **EDP in sun** looks across a moving figure.
**Sunlit verge** shows the grass south of the village. **ADC in sun**
is the same material seen from near the road.

**Moving infantry** now has [four lighting and overlay combinations](STEPS.md)
for the six views. The close cameras and the 40 and 90 m cameras are
timed for the two crossings. **Team colours** holds the pose, roster,
ground and light constant while changing the team overlay. Compare
the two squads at each height. The original bodies still share
animations. See [the contact fault](CROSSING.md#foot-contact-on-the-original-road)
at 2.13 seconds. The Landing and Planted comparisons use the original
road and the current moving footage. The check matches both visible
uniform bands independently so changed scenery cannot masquerade as
a different pose.

## Woodland

Two meshes already supplied all 14,183 dead bracken placements. The
originals had 50 and 60 triangles of solid curved strips. The new
[models](bracken_mesh.py) have 144 and 168 triangles. Each blade curls
around a spine with a different bend, twist, height, arch, colour and
tip. A [1024 square texture](bracken_atlas.py) holds four different
branching patterns with broken and folded leaflets. The three channels
carry coverage, light variation and a fibre mask. The [material](bracken_import.py)
keeps the game fade and adds a second level of colour variation using
world position. No simulation random stream, placement list or player
movement changed. The unlit underside of a leaf and its shape through
other leaves need motion review. The straight pale fallen log is still
particularly visible. In this private copy all uses of the two existing
bracken mesh names inherit the change.

The map logs report 699,800 ground cover placements in every run.
The small view behind the EDP soldier changed in 32,160 pixels in low
sun and 34,384 in overcast light. That counts changes above 22 in any
display channel in the rectangle x 1050–1909, y 220–401. It includes
the branches and the ground visible through them. Reopening the two
Blender files gave the expected sizes, triangle counts and one material
slot each, with no collapsed half-precision UVs. Unreal confirmed both
original mesh paths, one new masked material and Nanite off. The
importer used a deprecated editor collision removal function. Migrate
that call to the static mesh editor subsystem on the next import.

## Light on the grass

The first test reduced the specular input of rough, dry ground near
the southern crossing. The sky, EV, surface colour, normal and
roughness inputs stayed fixed. The second also reduced the highlight
on the separate grass blade material. Each change fades out inside
the same local field. The asphalt centre stays unchanged. The gravel
shoulder still has a bright strip and grass breaks through it. The
reduced highlights are a local art trial for this light and exposure.

| Low sun, south | Original | Dry ground | Ground and blades |
|---|---:|---:|---:|
| Verge median | 225.19 | 187.60 | 162.38 |
| Verge above 218 | 99.57% | 8.17% | 0.05% |
| Beside ADC, median | 222.91 | 184.18 | 160.52 |
| Beside ADC, above 218 | 94.42% | 7.75% | 0.00% |

These are display luma values on a 0–255 scale. The two rectangles at
1920 × 1080 span x 50–328, y 285–366 on the empty verge and x 23–237,
y 521–578 beside the ADC squad. The empty view's sky and asphalt
control medians stayed at 223.29 and 186.91. The corresponding values
in the walking view stayed at 202.75 and 174.63. The same comparison
in overcast light shifted the control medians by at most 0.36. The
measurements use the asphalt from [Crossing](CROSSING.md) throughout.
The page uses the earlier road as the visual baseline so the repair
patterns can also be judged.

## Build and verification

Use the matching UE 5.8 build and the private Crossing project after
its reference stills and contact bursts. Start with the editor closed.
The two project creation commands need new trial folders. All new
content is private under `Saved/Court/Field/Bracken`. The three
versions are the same slice with the existing road, then new fronds
and dry ground, then the revised blade material.

```powershell
$art="tools/art/court"
$blender="D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe"
python "$art/bracken_project.py" --create
python "$art/bracken_atlas.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python "$art/bracken_mesh.py"
.\tools\art\court\bracken.ps1 -Mode Tar -Runs Sun,Cloud
.\tools\art\court\bracken_stage.ps1
.\tools\art\court\bracken.ps1 -Mode Wood -Runs Sun,Cloud,Tint
python "$art/bracken_blade.py" --create
.\tools\art\court\bracken_finish.ps1
.\tools\art\court\bracken_edge.ps1 -Runs Sun,Cloud,Tint
python "$art/bracken_check.py"
.\tools\art\court\bracken_motion.ps1
python "$art/bracken_motion.py"
python "$art/crossing_gallery.py"
.\tools\art\court\bracken_perf.ps1
python "$art/bracken_perf.py"
.\tools\art\court\bracken_map.ps1
python "$art/bracken_map.py"
```

The 136 stills include five close woodland views per run. The checks
pin project files, material inputs, roster, movement order, camera,
simulation hash at tick 1200 and sky. For the six game clips the
encoder checks frame order, camera position, midpoint, count, size,
duration and a decode of three frames. Keep the working assets,
screenshots, movie frames and local review media out of public Git.


## Map and landscape

Choose **Map** to see the full 1,024 m square in private Battle.
**Battle** and **Plan** retain the same extent and selected building.
**All** or the reset arrow restores the full map. Choose a region or
building for a closer camera. **Village → Full landscape → Valley**
looks obliquely across the terrain.

[Fourteen vertical views and one oblique view](bracken_map.json) come
from the same low-sun slice as the woodland trial. At zoom changes
the page selects the highest resolution single photograph covering
the area. Each frame has its own simulation time. A moving squad may
shift when the photo changes. The north-up projection uses camera
height, horizontal field of view and the 16:9 image dimensions at
zero terrain height. Building outlines follow their ground footprints.
Raised ground, trees and roofs can diverge from the plan.

[The audit](bracken_map.py) reads the map and scenario used for capture,
checks both Battle loads and compares state-zero draws with the actual
packages. These files agree with the map at d82ba7f. Brodek currently
has 49 terrain records and 116 features, including 15 buildings.
Eleven have a matching installed asset. The independent copy drew
13 authored exteriors. The east and north field barns used generated
geometry. A matching filename alone says nothing about the model's
finish, damage or acceptance. Keep the city study separate.

## Timing at the crossings

[The timing check](bracken_perf.py) uses four uncapped runs with
screenshots disabled. Earlier, revised, revised, earlier. Each cell
averages two runs. Every run used 180 fixed simulation frames after
settling at each camera. The observations below are elapsed milliseconds
per rendered frame. A positive change means a slower sample.

| Camera | Earlier | Revised | First change | Reverse change | Earlier spread |
|---|---:|---:|---:|---:|---:|
| Bracken | 15.864 | 16.030 | +0.311 | +0.022 | 0.194 |
| EDP 40 m | 16.367 | 16.131 | −0.277 | −0.194 | 0.133 |
| EDP 90 m | 17.664 | 17.172 | −0.478 | −0.506 | 0.172 |
| ADC 40 m | 14.720 | 14.755 | +0.177 | −0.105 | 0.227 |
| ADC 90 m | 14.486 | 14.472 | +0.028 | −0.056 | 0.128 |
| Heel | 21.336 | 21.297 | 0.000 | −0.078 | 0.128 |
| Path | 16.806 | 16.889 | +0.105 | +0.062 | 0.077 |

The close view of the new plants had the largest increase. Its
two-run mean difference of 0.166 ms is smaller than the spread on
the unmodified scene. The comparison includes grass and ground
materials. Other CPU work overlapped part of the session. These
figures cannot isolate masked overdraw, establish a speedup or set
a GPU budget. Repeat with cooked content, stable clocks and a GPU
profile, including overcast views. Keep the four raw logs and
`Saved/Court/Field/Bracken/timing.json` together.
