# Roof loads

Open **Saved/Art/index.html → Vehicles → Roof loads → All three**.
**Compare** pairs each new shape with the repeated rolls. Select
a picture to enlarge it and choose **All three** to return. **From the
end** and **In sun** repeat the set at another angle and in low sun.
**Row** and **Row in sun** show the three cabs outside the shop.
The three height buttons offer **Enlarge vehicles** to magnify the
original pixels. All the pictures on Roof loads come from private Battle.
**Three transports → Shop** and **Group at 40–150 m** add different
cab colours. The left roof is bare. The other two carry the same new
loads as in Row. **Same paint** and **Three doors** preserve the earlier
rolls to isolate the [number and wear changes](FOOTBOARD.md).

## A different outline on the same vehicle

The [construction script](haul_form.py) uses the same rack, four feet
and three slats across all three models. The left cab carries two canvas
cases of different widths and heights with separate pockets and handles.
The middle cab carries a long sand holdall behind a slate wool roll.
The right cab carries an uneven load under an olive cover with three
straps. A darker rectangle marks a repaired section of the cover.

The first Blender readback passed the connection test, yet the trim
vanished into the side of a bag, some straps bridged too much space and
the repair floated. The revised seams follow the panel edges. The
strap lies over a broader compression strip. The repair uses the actual
surface faces. [The neutral Blender previews](haul_preview.py) help
check these forms under a soft light. They use flat cloth colours and
an inspection stand. The [studio comparison](haul_look.py)
instead places each assembly on the same exported cab. The grey sky,
three area lights, weave and paint in the [studio file](haul_cloth.py)
are specific to Cycles. The frame at 1,920 × 1,080 includes the roof
hatch and the rack feet.

| Source triangles including rack | Near | Middle | Far |
|---|---:|---:|---:|
| Earlier pair of rolls | 9,392 | 2,088 | 952 |
| Two cases | 16,328 | 3,704 | 1,128 |
| Holdall and roll | 15,416 | 3,312 | 1,128 |
| Patched cover | 9,036 | 2,304 | 796 |

The [export](haul_export.py) intersects the connected sets of triangles
with the corresponding Footboard cab at each detail level. Every piece
must connect directly or indirectly to the cab roof. It also checks the
surface map in half precision, bakes ambient occlusion, saves nine FBXs
and reopens them for scale, triangle, vertex, UV and slot checks.
This test cannot establish cloth tension, clearance under movement or
the strength of the attachment.

An early silhouette check counted vertices in 80 mm bins and missed
long triangles at a distance. [The new test](test_haul.py) intersects
triangle edges with vertical planes at 10 mm intervals across the rack.
The three pairs differ in mean absolute height by 61–69 mm close,
63–70 mm at the middle level and 54–60 mm far. Screen visibility is a
separate question.

The [material](haul.ush) uses the baked sky visibility, a fabric index,
local coordinates and woven surface coordinates. The cover, binding,
webbing and strap slides share a material. The exposed crests bleach
and sheltered folds carry road dirt. The thread pattern fades with pixel
size. The three load meshes include their racks and share a single slot
each. The private importer checks for three detail levels, two UV
channels, a single section per level and no material override.

## Strap fit

A [vertical section test](haul_fit.py) measures the separation between
the woven band and the cloth beneath it. Each strap gets three lines
of 31 samples across the central half of the crown. A negative gap at
the inner surface means the band presses into the cloth. A negative
gap at the outer surface means the cloth can hide it.

The first far cover had a buried strap. The largest gap between the
strap underside and bag on the far cases exceeded 51 mm. Looking at
vertices near a band missed long triangles crossing the band. The
[refit](haul_bind.py) clips the triangles to the actual strap width,
measures the slope across each crown, fits the band on a levelled
surface and restores its tilt. More of the existing far cross sections
now follow the top. The loops and triangle counts stay the same.

| Top of strap above cloth, minimum in mm | Near | Middle | Far |
|---|---:|---:|---:|
| Cases | 5.8 | 4.5 | 4.7 |
| Holdall and roll | 3.6 | 4.4 | 4.4 |
| Repaired cover | 3.8 | 5.3 | 4.5 |

All 2,046 samples across the six simplified assemblies cleared 4 mm
on the outside. The largest remaining gap inside was 18.3 mm on the
middle cover. The old far cover reached −16.8 mm on the outside.
The edges and undersides of these loops still need visual review. The
[second export](haul_repack.py) reads back the six changed files and
checks their connections with the matching cab again. The three close
meshes in the studio review stay unchanged.

## Controls

The [three private projects](haul_project.py) each copied 3,588 files
from the signed b012d28 Battle trials. Repeat and Packed start from the
same Footboard Ochre project. Mixed starts from Tyre. Only the private
map and the new Haul material and meshes can change. The [importer](haul_import.py)
reopens the map and checks the actor count, cabin finishes, luggage
parents, mesh names, collision and parked poses. No empty vehicle was
converted into an occupied one.

The first camera test aimed past each roof because the forward component
was reversed. [The camera checks](haul_check.py) now project the middle
of the load from the saved Unreal camera and enforce the framing in
addition to comparing the camera pairs. The comparison centre is 37 cm
behind the cabin origin and 2.60 m above it. Only the corrected cameras
are suitable for review.


## What changed in Battle

All 66 views passed the capture and framing checks. The nine group
views of the mixed colours also match the earlier uniform cabs by camera.
Both runs with the new luggage preserve three mesh levels and one
material section per load at each level. The three new loads together
add 12,604 triangles near, 3,056 at the middle level and 196 far
compared with three copies of the earlier rolls. This is a geometry
count. No timing or memory improvement is claimed.

The two 22-frame runs of the ochre cabs match by recorded camera.
For the table below the reference uses the original rolls and the other
picture uses the individual loads. A pixel counts when any colour
channel differs by more than 22 display values. Three squares around
the projected roof centres use a half-width of 77 cm. This includes
the deck, local shadows and part of the surroundings. It measures
how much of a picture changes. It cannot identify a load for a player.

| Camera | Cases | Bedroll | Cover |
|---|---:|---:|---:|
| Row | 7,175 | 4,518 | 4,562 |
| Row in sun | 7,771 | 4,660 | 4,976 |
| 40 m | 868 | 661 | 753 |
| 40 m in sun | 851 | 687 | 760 |
| 90 m | 214 | 168 | 207 |
| 90 m in sun | 209 | 184 | 219 |
| 150 m | 79 | 67 | 79 |

At 40 m look for the two side-by-side colours on the left, the long
light bag behind the roll and the olive cover. At 90 m the darker blue
shape and the green patch carry most of the difference. At 150 m the
cover still differs in colour. The individual bags are easy to confuse.
Up close the seams have a dark outline, particularly at the ends.
The repair nearly disappears in strong light. Refine the seam occlusion
and soften the corners on the cover before treating it as finished.

Forcing the middle then far detail from the near view of the centre cab
changed 104,316 and 194,513 pixels in the full frame. The repeat near
view changed seven. This test also changes the surrounding objects. It
does not establish the active luggage mesh at each game height.

## Projected size

[Projecting the source triangles](haul_screen.py) with the saved
Footboard cameras gives this estimate for the far meshes at 1,920 ×
1,080. The calculation fills the triangles at 16 times the horizontal
and vertical resolution. It counts the silhouette area that changes
when swapping the earlier rolls for one of the new assemblies at the
same pose. The rack stays in each calculation. Height is the game
camera setting, measured in metres.

| Height | Width of rack and luggage in pixels | Changed area in pixels, cases | Bedroll | Cover |
|---|---:|---:|---:|---:|
| 40 | 41–49 | 226 | 101 | 128 |
| 90 | 21–24 | 58 | 31 | 33 |
| 150 | 13–15 | 23 | 13 | 13 |

At 150 m, even the biggest change is small. Reserve the catches, straps
and stitching for close views. Vary the bare roof, large colour areas
and overall outline first. This calculation ignores the cab, obstructions,
shading and image filtering. It cannot establish which level the game
selects or whether a person will recognise the change.

## Breaking up a group

[The parking example](haul_layout.py) takes stable vehicle IDs, the
permitted roof choices on each cab and the order of bays along each
row and column. It keeps previously saved selections, including those
currently out of sight. The most constrained cabs choose first. Prefer
a different outline to an immediate neighbour, then try to avoid the
same outline two places along. This second check discourages a row of
alternating pairs. Favour less common loads to break ties. A separate
hash of each ID decides between otherwise equal options. All choices are
cosmetic. Keep the actual inventory and vehicle rules with the game.

A bare roof and the earlier rolls give five options with the new three.
Each yard has four rows of six, different IDs and a shuffle of their
positions. For each of 100 yards both methods see the same options,
vehicles, positions and hashing scheme. The second method also sees
the row and column order.

| Matching roofs | Independent draws | With neighbours |
|---|---:|---:|
| Adjacent bays out of 3,800 | 796 | 0 |
| Two bays apart out of 2,800 | 578 | 0 |

The assignments had 472 clear roofs, 489 pairs of rolls, 476 pairs of
cases, 477 bedrolls and 486 covers. These tests concern the order of art
records. There are three parked vehicles in the actual Battle review.
Saved choices can force a match, as can missing options. There is no
guarantee for every arrangement. Store the result once for the complete
authored group. When vehicles move, the same roof should travel with each
cab even if two similar ones meet. The [tests](test_haul.py) cover
reversed layout and option order, restricted loads, partial returns from
a saved record and adding a vehicle.


## Rebuild and verification

Work from the signed [Footboard trials](FOOTBOARD.md). The studio check
only needs the meshes from Fleet and Footboard. It makes a Cycles file
and four matching pictures. A draft only writes Study.png. Use the
studio publisher once before Battle review. It refuses to overwrite the
Unreal result.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 5 --python "$art/haul_export.py"
if ($LASTEXITCODE) {throw 'Check luggage export'}
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 5 --python "$art/haul_repack.py" -- --publish
if ($LASTEXITCODE) {throw 'Check distance levels'}
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 5 --python "$art/haul_preview.py"
if ($LASTEXITCODE) {throw 'Check neutral lighting'}
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 5 --python "$art/haul_cloth.py"
if ($LASTEXITCODE) {throw 'Check studio views'}
python "$art/haul_look.py"
python "$art/haul_layout.py"
python "$art/haul_screen.py"
```

Only use the next block in fresh private trial folders. Creation checks
the source and refuses to reuse an existing copy. Keep the editor free
for the import and off-screen runs. The control keeps its old load.

```powershell
foreach ($mode in 'Repeat','Packed','Mixed') {
    python "$art/haul_project.py" $mode --create
    if ($LASTEXITCODE) {throw 'Check the cab copy'}
    if ($mode -ne 'Repeat') {& "$art/haul_stage.ps1" -Mode $mode}
    & "$art/haul.ps1" -Mode $mode
}
python "$art/haul_check.py"
if ($LASTEXITCODE) {throw 'Check the 66 captures and camera records'}
python "$art/haul_gallery.py"
```

With Repeat and Packed checked, `python tools/art/court/haul_gallery.py --pair`
publishes just the matching ochre cabs. Use the full publisher for the
mixed colours once all three runs pass.

The [publisher](haul_gallery.py) replaces the studio item on the same
page and keeps the door comparisons and clips. The [tests](test_haul.py)
exercise both paths. Wait for the complete comparison to pass before
reporting the new shapes at 40, 90 and 150 m.
