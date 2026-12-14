# Fitted window planting

Open **Saved/Art/index.html → Village**. These are private Unreal Battle captures.
The shared houses and simulation are unchanged.

- **Planted windows in Battle** opens on a zinc trough and the dried heads of sedum.
  Turn to the side for a glazed pot and a smaller clay pot. **Across the lane**
  shows the bare sill. Compare the earlier boxes under matching light.
- **Pots by the porch** shows the house beside the parked car. Try **Ivy**,
  **Grass** and **Cuttings**. The porch window stays clear.
- **Planting at height** puts each house back under the game camera in overcast
  weather and low sun. The windows have little influence at 90 or 150 metres.
  Look at roof shape, ground edges and the way each garden reaches the road.

## What varies

| Map building | Opening | Arrangement |
|---|---|---|
| village_house_4 | 39 | Trailing ivy over two timber boards on iron brackets |
| village_house_4 | 40 | Two clay pots of dry grass |
| village_house_4 | 50 | Cuttings, a ribbed tin and pots |
| village_house_4 | 51 | Bare |
| village_house_5 | 4 | Green glazed pot with grass and a small bare clay pot |
| village_house_5 | 67 | Sedum in a folded zinc trough |
| village_house_5 | 68 | Bare |

The [fitting plan](bloom_form.py) chooses a composition at each address.
Map, building and opening seed the leaf placement and colour. The assignment is
fixed during export. For repeated instances see [the selector study](SILLS.md)
and [the three plots](LANE.md). Runtime selection, saving and removing individual
attachments as a wall breaks remain engineering work.

The [export](bloom_export.py) locates each old planter by source face. Removing
only those disconnected parts costs 2,000 triangles on the gable and 1,374 on
the hip. The new plants and containers add 21,809 and 9,662 respectively.
The assembled source meshes have 165,383 and 127,962 triangles. Use the counts
for authoring budgets only. The first checked copy uses Nanite and full planting
geometry. No distance switch, performance budget or individual collision test
has been approved.

The export checks the remaining shell's corner positions, all three UV channels,
finish colours and surface assignments across the join. Oak, zinc and clay reuse
the house materials. The additional two-sided slot carries foliage, glaze and soil.
Local projection keeps fine stems away from large UV coordinates. Check both
full and half precision before export and on FBX readback. The import checks
the wall sockets and all 60 opening identities and seeds.

## Checking the images

[The comparison](bloom_battle.py) checks the private package signatures, game
build, level, scenario, lighting, camera metadata, log and 24 pairs at 1920 × 1080.
It shows 22 pairs on the page and retains two checks off the page. The unrelated
grocer changed by zero pixels over the 22-level threshold. On returning to the
sedum view, the mean maximum channel difference was 1.44 for the new plants
and 1.46 for the earlier boxes. This checks a camera return within one run.

The measured windows are projected regions. Background edges inside each region
also count. The comparison counted 72,484 changed pixels near the trough in
the close view, 307 at 40 m, 57 at 90 m and 15 at 150 m. The side window
recorded zero at 40 m in overcast light. The [fitted gardens](FRONTAGE.md)
compare larger changes to the ground around the same doors and gates.
Verify the transition to the [lighter sill meshes](SILLS.md) before
putting small details on more buildings.

## Rebuild

The [house](ROSE.md), [corner house](LINDEN.md), [surface pair](REVEAL.md)
and checked [plant packages](SILLS.md) are prerequisites. Work in the main
checkout using the private area under `Saved/Court/Field/Bloom`. Run `--copy`
only to set up fresh paired trials. Keep both editor builds identical. The
[runtime helper](bloom_runtime.py) accepts a reviewed compatible checkout with
an existing editor build. It restores the two local trial meshes from the
baseline, so run it before import and repeat both captures if the build changes.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
python "$art/bloom_project.py" --copy
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python "$art/bloom_export.py"
# When pinning the reviewed build, substitute its existing checkout path.
python "$art/bloom_runtime.py" .claude/worktrees/design-797 D:/UE/5.8
& "$art/bloom.ps1" -Mode Import
& "$art/bloom.ps1" -Mode Control
& "$art/bloom.ps1" -Mode Bloom
python "$art/bloom_battle.py"
```

Use the [complete gallery command](ROSE.md) to republish in place. The paired
runs use a capped offscreen launcher. Measure frame times separately when the
machine is free. The isolated bevel check below is separate from these images.

## Shading check

The pink gable produced a tangent warning in the earlier house import.
Triangulating a copy and checking MikkTSpace in Blender found 159 affected
triangles before and after planting. The hip had 147 in the equivalent test.
The [bevel export](bevel_export.py) cuts long, millimetre-wide strips into
shorter sections, carries the cuts around adjacent faces and checks coverage
by material. It retains all original vertex positions. Four new roof caps
need centre fans. Four oak faces need integer texture offsets to retain their
mapping at half precision.

The repaired exports add 2,208 and 1,928 triangles respectively. Both have zero
failed tangent checks in Blender after FBX readback. The isolated Unreal
reference under `/Game/Bench/Field/Bevel/Reference` passed with 167,591
fallback triangles on the gable and 6,887 on the hip. The gable retains its
entire mesh in this diagnostic. The [reduction sweep](bevel_probe.py)
reproduced the near-zero tangent and bitangent messages at each reduced target
from 35% down to 3%. Restoring the full mesh is too expensive as a general fix.
Test a dedicated fallback with Claude. The gallery retains the fitted pair
with its original bevels to keep the planting comparison controlled.

```powershell
# Only for a fresh private Bevel directory
Push-Location tools/art/court
python -c "from bloom_project import TRIAL,FIELD,HOUSES,copy_files; copy_files(TRIAL,FIELD/'Bevel',set(HOUSES))"
Pop-Location
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python "$art/bevel_export.py"
& "$art/bevel.ps1" -Mode Import
& "$art/bevel.ps1" -Mode Probe
```

## Garden layout

[The survey](frontage_survey.py) reads the private map, original door schedules
and mineral vertices of both fitted meshes. Each gate spans seven metres between
the mapped fence lines. The path centre passes four metres from the south end
and three from the north. The front step by the car is 1.52 m wide, 1.05 m
directly beyond the track endpoint. The corner step is 1.178 m wide. Its centre
is 1.53 m from the endpoint, including a 0.985 m offset to the north.

These distances describe plan coordinates. The terrain material can extend
past the line endpoints. See the [Battle comparison](FRONTAGE.md) for the
terrain offset, projected tracks and actual path through each opening.

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python "$art/frontage_survey.py"
```

The measured coordinates and source hashes go to
`Saved/Court/Field/Frontage/survey.json`.
