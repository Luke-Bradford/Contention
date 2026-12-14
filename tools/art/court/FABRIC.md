# Uniform variation on one ADC character

Open **Saved/Art/index.html → Units → Uniform variations → Compare**. The three staged figures
outside the village shop use the same mesh. Use **Same print** and **Varied**
to change the centre and right figures. The figure on the left is a control.
The fixed poses are 8%, 41% and 79% through the same walk cycle.

- **Cloth and wear** compares the original brown [Kit material](KIT.md)
  with the new finish. Check the stitching, knees and boot cuffs. Start
  close, then try roughly 8, 14 and 23 m from the centre figure. The higher
  cameras use game heights of 40, 90 and 150 m.
- **Uniforms in Battle** shows the actual starting squad on the playable
  map. The default finish applies to everyone using ADC 0. Other roles
  keep their own models. The actors are animated, so the poses can differ
  slightly across runs. **Team colours** enables the game overlay at 40 m
  under low sun. The other frames have it off. The blue patches belong to
  the character and are visible in both cases.
- **Pack variations** compares three physical [bag designs](LOADS.md).
  Those models are separate from the clothing comparison here.

## Squad at distance

The [four supplied frames](crew_check.py) from #812 show Battle with
the normal interface. Camera heights of 28, 11 and 64 m at 45 degrees
give approximately 40, 15 and 90 m along the line of sight. These labels
differ from the vertical heights used on the studio cameras. At 40 m
the four figures share a kneeling pose. The sleeves merge with the darker
jackets. At 90 m selection rings and tint dominate a different group.
Keep the next pose and lighting test at the same scale with team tint
on and off. Check independent animation phases before adding new clothing.

The log reports a PythonTestRunner error on editor startup. The game
finished and wrote all eight images. The gallery verifies the hashes,
scenario, camera order and resolution of these supplied references.
They give no controlled comparison of material cost or animation quality.

## Material

The [private trial](fabric_project.py) starts from [Frontage](FRONTAGE.md).
It preserves the existing high, middle and far meshes, animation clips,
face slot, skeleton, physics asset and actor scale. No body was built or
exported. Source and credits for the existing Run 15B character are in
[Kit](KIT.md). The reference is the local **dragoon.jpg** in that study.
Compare the changes of cloth tone, pressure folds and different materials
around the shoulder. The photos have different lighting and poses. This is
a test of the change in game, with acceptance still open.

The [material graph](fabric_material.py) passes the position before
skinning to the [cloth shader](fabric.ush). A print placed in this space
follows the garment through animation. The three [cut values](fabric_cut.py)
come from stable example IDs. They control print placement, the canvas dye
and the degree of fading independently. They do not use time, world position,
draw order or simulation randomness. In the staged study, two material
instances override the same parent. The game has no new roster code.

The garment panels take their colours from a layered print. The earlier
uniform base colour included baked occlusion, and the earlier shader also
applied a gain and further shading. Dirt collects locally around knees and
boot cuffs in the new material. Contact shading uses the occlusion channel,
with surface relief from the existing normals and procedural folds. Straps
use the existing UV rings to follow the stitching around the pack. The kit
atlas still supplies the trims. The face material is unchanged. This does
not certify albedo or establish the cost of the new shader.

The near material moves trouser vertices along their normals by at most
1.65 cm. It uses rest height and local cloth position to keep the folds
attached. The offset fades between 8.6 and 21 m from the object. The three
intermediate views bracket that interval. A moving transition and visible
LOD selection still need an engine check.

## Verification

All three [captures](fabric.ps1) use independent private projects, one
editor reservation at a time. Each [import](fabric_fit.py) reloads the
level and checks actor count, locations, playback phases, material slots
and garment parameters. The comparison reads the assigned vector back.
The installed editor's setter returns false even when the assignment
succeeds. The signed source mesh stays unchanged.

| Run | Staged figures | Live ADC 0 |
|---|---|---|
| Control | Existing Kit | Existing Kit |
| Repeat | Same default cloth on all three | Default cloth |
| Dyed | Default on left, two material overrides | Default cloth |

The [checks](fabric_check.py) compare the camera records and lighting across
three sets of 24 frames at 1920 × 1080. They require the same map hash,
faction model counts, runtime, script and poses. Captures use the same
[Village lighting](DAYLIGHT.md), scalability 2, fixed exposure per sky,
100% screen percentage, no texture streaming and fog of war off. The game
DLL has SHA-256 prefix `22f0764755cc`. The first attempt exposed a very
dark image while the sky loaded. The current schedule leaves 28 seconds
on the game clock before the first camera. The review opens on the return
to that camera.

The return view compares rectangles around the three figures. Of the
pixels changing by more than 22 levels on any 8-bit colour channel between
**Repeat** and **Dyed**, 2 fell inside the left rectangle, 43,533 in the
centre and 30,258 on the right. The camera and pose are held constant here.
This isolates the print and canvas changes. It does not measure realism.
The live view has no lock on animation time. The runs are capped and the
machine also ran other GPU work. Use a separate run to measure frame cost.

## Fit during movement

[Unreal](fabric_pose.py) reads the existing ADC 0 skeleton and component
space transforms from the private Control copy. [The motion check](fabric_motion.py)
aligns the 53 joint origins and applies the reference pose inverse and
skin weights in memory. It compares triangles on the garment and the load.
The largest joint alignment residual was 0.000022 cm. A triangle contact
can be intentional at a seam or fastening. This check does not establish
how much of a contact is visible.

| Clip | Poses | Original pockets through bag | Revised pockets through bag |
|---|---:|---:|---:|
| Walk | 45 | 0 | 0 |
| Run | 45 | 0 | 0 |
| Idle | 240 | 0 | 0 |
| Kneel | 239 | 0 | 0 |
| Prone | 239 | 239 | 0 |
| Crawl | 47 | 47 | 0 |

The [clearance test](fabric_clearance.py) holds the bag still and moves
the belt relative to it. This second calculation includes the straps and
trim. Testing from 0 to 6 cm in half-centimetre steps, the first lift
that cleared the pockets was 3 cm at high detail and 2.5 cm at middle
detail. The far model omits the belt. The [revised bag](fabric_pack.py)
lifts the bottom edge by 3.5 cm, tapering to zero at 1.27 m. This leaves
the shoulder anchors, belt, face order, joint assignments and UVs in
place. The extra half centimetre of lift is not a minimum gap.

In the full high-detail check, sleeves stayed clear of bag and pockets.
The tabs, outer back panel and upper lid stayed clear of the torso.
Contact remains at the shoulder straps, belt and inside of the bag.
The [reopened source](fabric_source.py) has 70, 11 and 4 connected parts
at each detail level, with 5,116, 672 and 166 triangles respectively.
Only the authored load is saved in `FittedLoad.blend`. The shared assets,
signed Kit source and uniform comparison still use the original fit.
Blended poses, skinning in Unreal, vertex displacement and visible
clearance during play remain to be checked.

## Rebuild

Run from the main checkout after the [garden trial](FRONTAGE.md).
Use the copy command only to prepare a fresh directory for each mode.
Keep exports, game projects and captures in `Saved/Court/Field/Fabric`.
Never load the level from the shared project for these tests.

```powershell
$art='tools/art/court'
foreach ($m in 'Control','Dyed','Repeat') {
    python "$art/fabric_project.py" $m --copy
    if ($LASTEXITCODE) { throw $m }
}
foreach ($m in 'Control','Dyed','Repeat') {
    & "$art/fabric.ps1" -Mode $m
    if ($LASTEXITCODE) { throw $m }
}
python "$art/fabric_check.py"
& "$art/fabric_pose.ps1" -Mode Check
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
foreach ($script in 'fabric_motion','fabric_clearance') {
    & $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 4 --python "$art/$script.py"
    if ($LASTEXITCODE) { throw $script }
}
python -m unittest discover -s tools/art/court
```

Use the [combined gallery command](ROSE.md#rebuild) to update the single
private page. See the [production list](PRODUCTION.md) and the
[engineering brief](../../../docs/art/claude-brief.md#codex--repeated-characters)
for remaining work. The hands and the angle of the head still read stiffly,
the bent elbows taper too sharply and the helmet band stands away from the
shell in profile. The pack outline repeats even when the surrounding cloth
changes. Check how a saved roster ID survives reordering, movement and
detail changes before using this more widely.
