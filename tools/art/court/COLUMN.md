# Squad equipment and field transports

The [current studies](DEPOT.md) include the revised faces and complete teams.
Open **Saved/Art/index.html** from this checkout. In **Infantry** select
**Squad equipment**. Choose **ADC** or **EDP** for three poses per faction
rendered from the reimported rigs. The helmet buttons show the detailed
source models. **ADC head scale** and **EDP head scale** show the same
pose at 100%, 90% and 83% from left to right. The groups use 90%.
**40 m** and **90 m** use the [Battle camera angles](INFANTRY.md#distance-and-limits)
on a Blender road. **Field uniforms** keeps the [earlier pair](PATROL.md)
available for comparison.

In **Vehicles** select **Field transports**. The clips show each truck starting,
braking after three seconds and settling beside a soldier. The front photos
show the detailed Blender bodies. The rear photos use the reopened transport
exports. **Roadside arrival** keeps the previous cab in the same setting.

## Local files

All binary deliverables are private in `Saved/Court/Field/Column`.
Use the same filenames with `edp` for the second faction.

| ADC file | Contents |
|---|---|
| adc-section.glb | Posed group of three. Orbit this version to inspect the hand and collar contact. |
| adc-squad.blend | Editable rigged group, ground, lighting and camera |
| adc0.glb, adc1.glb, adc2.glb | Individual 15-bone rigs in their bind poses with separate head, uniform and fictional hand prop. Apply the poses in the Blender scene for hand contact. |
| adc-faces.blend | Higher resolution head meshes and their registered textures |
| adc-transport.glb | Truck body with separate front and rear axles, 28,200 triangles |
| adc-truck.blend | Detailed cab materials including scalar bump relief |
| adc-drive.blend, adc-drive.mp4 | Editable suspension animation and 144-frame, 24 fps movie |
| range40.blend | Both groups and vehicles on a level road |

## What changed

The [head builder](column_heads.py) reconstructs three helmet, scarf and
face combinations per team. Each has front, profile and rear surfaces
from new original views. There is one open face, one masked face with
visible eyes and one masked face with goggles down. The lower brow,
shell edges and gaps above the ear covers have their own contours.
The [costume script](column_cast.py) fits them to the earlier bodies.
On the same pose a 10% reduction above the scarf left a clearer jaw
than the first pass. A 17% reduction made the neck look too wide.
The mask tucks under the chin. A continuous cut through the original
collar removes spikes previously left by the texture seams.
The crown is now about 1.82 m above ground in the neutral pose.
Height, shoulder width, bearing, arm position and stride vary in the
group. The triangle weights on the glove were reaching the EDP thigh.
The corrected weights follow connected clothing, including across UV seams.

The [truck builder](column_fleet.py) makes new shells, doors, glazing,
flares, mirror housings, wipers, roof fittings and tyres with separate
tread blocks. It keeps the original 3.22 m wheelbase. Both vehicles share
the same basic body. Roof and side finishes differ. The original sheets
include baked shadows and reflections. The GLBs keep colour, roughness
and metallic response. They omit the renderer's fine scalar bump layer.
The rear paint behind the spare tyre was cleaned up after recording the
drives. That area faces away from the tracking camera. The bystander in
the two drive scenes predates the final collar and mask adjustments.

[Motion](column_drive.py) uses the same [damped suspension](PROTOTYPE.md)
with a new rolling radius. ADC peaks at 1.93° nose up and 2.21° down.
EDP peaks at 2.11° and 2.56°. All four tyres stay within 0.1 mm of the
flat road in the sampled poses. Minimum clearance to the measured arch
segments is 50 mm for ADC and 46 mm for EDP. This checks the arch profile
on the staged path only. The code does not drive the simulation.

## Review limits

The face and helmet are one fitted mesh per look. The collar and headset
need another check in extreme turns. The gloved fingers are grouped and
the torso, pocket layout and legs repeat within a faction. The props
follow the chest. The hand poses are staged. There is no individual finger
animation, cloth simulation, cab interior, terrain suspension test or
Battle integration in these files. The 40 m and 90 m views repeat the
three identities. Claude owns the engine rig, movement and performance
checks. Luke's visual acceptance is open.

## Sources and rebuilding

[Image prompts, dependencies and hashes](column_sources.json) record
original OpenAI imagegen plates for the heads and fleet. Earlier soft
covers are retained only as image inputs to the revised shells. The
[Patrol pipeline](PATROL.md) supplies the self-built bodies, depth model
and CC0 lighting and road materials. The hand props are existing project
FBXs and kit textures from `D:/Contention/work/assets-r15-soldiers`.
No third-party body or face atlas is used. Assets and weights stay local.

Run from the main checkout with the [Patrol prerequisites](PATROL.md#local-rebuild)
in place. Blender 5.3 runs in background mode. The movie pass needs time
for both 144-frame drives. Omit `--gpu` for CPU. The browser check requires
Edge and Playwright.

```powershell
$art = 'tools/art/court'
$geo = 'D:/Contention/tools/img3d/trellis/code/venv/Scripts/python.exe'
$blender = 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $geo "$art/column_depth.py"
& $geo "$art/column_heads.py"
function Invoke-ColumnStage($script, $options) {
    & $blender -b --factory-startup --python-exit-code 1 -P "$art/column_$script.py" -- @options
    if ($LASTEXITCODE) { throw $script }
}
Invoke-ColumnStage cast @('--bake')
Invoke-ColumnStage cast @()
Invoke-ColumnStage cast @('--portraits')
Invoke-ColumnStage cast @('--compare')
Invoke-ColumnStage fleet @()
Invoke-ColumnStage check @()
Invoke-ColumnStage drive @('--range')
Invoke-ColumnStage drive @()
Invoke-ColumnStage drive @('--movie','--gpu')
python "$art/column_gallery.py"
node "$art/check_prototype.cjs"
```

[Reimport checks](column_check.py) verify per-pose floor contact and
edge stretch, section triangle counts, axle pivots, texture slots and
vehicle geometry. [Publication](column_gallery.py) checks the manifest
and motion results, decodes both movies and compares representative
frames before refreshing the local gallery.
