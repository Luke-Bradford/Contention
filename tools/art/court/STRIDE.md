# Boots, knees and ADC bag colour

The current **Infantry → Boots and knees → Compare** views use the
[revised pads and ankle weights](BEND.md). The following notes describe
the source comparison. On the EDP heel, look at the bottom of the lifted foot, the
gap above the ankle and the bands on the straight leg. Switch to **ADC
front** for the toe seam and laces. Both sides use the same eight views,
poses, kit assignments and overcast light. The same figures appear in
**Individual kit** with the personal assignments switched on and off.

**Pack shapes → Compare** opens at the sand canvas repair. It compares
the new canvas and [pack shapes](CARRY.md) with the earlier packs on
the same six people, before fitting the new legs. Choose **All six**,
then 40 m and 90 m in both skies. The measured colour test below keeps
the pack geometry fixed while changing the bag material alone.

**Squad uniforms → Compare** uses the running Battle map in private
copies. Compare the new lower legs with the previous boots. Only role
zero on either side has the new footwear. The per-person travel gear
and print choices still belong to the six posed people. The close
ADC camera frames the upper body and one bent leg. EDP close shows
the feet in the grass and a very pale pack at the right of the group.
The actors move between shots. The comparison cannot measure a
precise foot placement error on the ground.

## Fit and movement

[Boot model](stride_boot.py) uses a closed shell with a wider forefoot,
a curved toe, an instep arch, a heel counter and a padded ankle. The
close boot adds heel and forefoot tread, stays and crossed laces.
The foot, toe and calf joints blend through the ankle and ball of the
foot. The [trousers](stride_export.py) narrow inside the boot. Four
separate bands on each close and middle figure used to intersect the
moving trousers. [The new bands](stride.ush) use the trousers' rest
coordinates and follow the garment without extra geometry. The front
pads still have a rectangular profile.

| Mesh | Before | Now | Lowest sole during Walk | Largest edge growth |
|---|---:|---:|---:|---:|
| ADC close | 34,526 | 34,032 | −3.14 cm | 30.35 mm |
| ADC middle | 6,219 | 6,140 | −3.25 cm | 31.42 mm |
| ADC far | 1,538 | 1,520 | −3.31 cm | 42.32 mm |
| EDP close | 31,593 | 30,835 | −3.25 cm | 29.54 mm |
| EDP middle | 6,078 | 6,005 | −3.38 cm | 30.45 mm |
| EDP far | 1,509 | 1,491 | −3.39 cm | 41.13 mm |

Before and Now count triangles for the whole character. The lowest
sole point uses the lower foot in each of 45 frames relative to the
character origin. The old close meshes reached −7.99 and −8.20 cm.
At rest the new soles sit 0.57 to 0.60 mm above the origin plane.
Height still varies through the walk. Check actual ground contact
with Claude before changing actor placement. The far outline is about
10 mm shorter from toe to heel than the close shoe.

[Readback](stride_readback.py) checks the six exported FBXs against
the original bone hierarchy and transforms, body and face slots,
UV precision, footwear, attachments, pockets and wrist joins.
[Movement](stride_motion.py) replays both feet on all three levels
through 855 frames per model in Walk, Run, Idle, Prone, Kneel and
Crawl. No upper intersected its outsole or tread in those samples.
[Contact](stride_contact.py) found a path from each of 35 close trim
pieces per boot to its shell and from each shell to the trousers.
This checks that some surface contact exists. It can miss a partially
lifted edge. All six maxima for edge growth occur on the right foot
in Kneel. Review that bend, blends, falls and changes of detail in play.

## Colour at game height

[The dry bag cover](canvas.ush) replaces the blue-grey centre with sun-faded
canvas. A narrow scuffed base, worn repair and stitched hem leave the
straps exposed. Only the ADC bag's shell uses the selected fabric value.
The other accessory models retain their existing material response.
The hem uses the bag's height in its own frame so that the radial UVs on
the end cap cannot bring a triangle of pale fabric under the bag.

[Measurement](stride_distance.py) uses the same pack anchors and 7 × 7 or
3 × 3 pixel samples as [the previous camera check](CARRY.md). Each number
is the darkest ADC sample minus the lightest EDP sample, in weighted RGB
display levels out of 255. Negative values show overlap. Sand cover
changes just the bag material. Full refit also changes the boots
and trousers.

| Camera | Original | Sand cover | Full refit |
|---|---:|---:|---:|
| 40 m, overcast | −24.47 | 16.95 | 16.78 |
| 40 m, low sun | −38.16 | 8.13 | 7.87 |
| 90 m, overcast | −28.74 | 11.96 | 12.54 |
| 90 m, low sun | −39.71 | 6.55 | 6.36 |

These results cover three figures per faction. Small samples can include
straps and ground. The low sun margin is narrow. Try other grounds,
directions and shadows with team tint off, then check recognition with
Luke. See `Saved/Court/Field/Stride/distance.json` for the sample positions,
pixel counts, repeated group and image hashes.

## Rebuild privately

Use the retained [Carry projects and matching engine](CARRY.md).
The Canvas copy changes only the travel material in the varied group.
Stride builds on that copy and the existing Carry control. Create each
project once. Run the quiet Unreal captures in sequence.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
python "$art/canvas_project.py" Individual --create
& "$art/canvas.ps1" -Mode Individual
foreach ($mode in 'Control','Individual') {
    python "$art/stride_project.py" $mode --create
}
foreach ($job in 'export','readback','motion','contact') {
    & $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/stride_$job.py"
}
& "$art/stride_reference.ps1" -Mode Individual
foreach ($mode in 'Individual','Control') {
    & "$art/stride.ps1" -Mode $mode
}
& "$art/stride_field.ps1" -Mode Individual
python "$art/stride_distance.py"
python "$art/stride_bundle.py"
```

The local archive `Saved/Court/Field/Stride/stride.zip` includes two
skeletal packages, five material packages, six FBXs, six shader inserts
and the manifest. Apply over the matching Sleeve and March packages in
a closed disposable copy. Keep all package paths. It includes the earlier
body and pack changes. The shared game, runtime and map stay outside it.
