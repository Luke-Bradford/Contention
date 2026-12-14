# Field uniforms and roadside arrival

Open **Saved/Art/index.html → Infantry → Field uniforms**. The tan soldier
on the left is ADC. The green soldier on the right is EDP. Select **Close up**
for the webbing, faces and collar. **ADC** and **EDP** show four angles each.
Compare **Pair** with **Export** at the same lens and pose. The latter is
rendered after loading the two GLBs in an empty Blender file. **40 m** and
**90 m** show six instances on each side, with different poses and bearings.
They use the [recorded Battle camera angles](INFANTRY.md#distance-and-limits)
on a test road. View the PNGs at 100% for the actual pixel sizes.

**Vehicles → Roadside arrival** has two six-second clips and a still from
each. Watch the axle clearance and the nose as each transport pulls away,
brakes at three seconds and settles beside its soldier. Compare with the
isolated [Starting and stopping](PROTOTYPE.md) shots. The suspension settings
and ten-metre path are identical. These shots restore the fleet material's
roughness and metal channels, add local road dust and put the cab and soldier
under the same sky.

## Deliverables

All binaries are private under `Saved/Court/Field/Patrol`. The original
meshes are in `adc-turn.blend` and `edp-turn.blend`. Open `pair.blend` for
the editable poses. The transport scenes are `adc-road.blend` and
`edp-road.blend`. They include the keyframed wheels, cab and head turn.

| Soldier | Detailed triangles | Export triangles | Helmet to sole | Export |
|---|---:|---:|---:|---|
| ADC | 525,474 | 24,000 | 1.873 m | adc.glb |
| EDP | 576,424 | 23,994 | 1.848 m | edp.glb |

Each GLB carries one material, a 2048² colour atlas, a 2048² tangent-space
normal map and a 15-bone review rig. Reopen in Blender and use Pose Mode.
The two rigs share bone names. The different shoulder, elbow, knee and
neck positions follow each person's proportions. The detailed figures
use four registered views. Their textures include some shading.

## How the figures were made

The earlier ring-built models are retired. [Three original sheets](patrol_sources.json)
supply front, profile and back silhouettes per soldier and a higher-resolution
front for the skin, pockets and webbing. Neither field photographs nor a
third-party human mesh entered the assets. [Depth estimation](patrol_depth.py)
gives relative relief. [The surface builder](patrol_mesh.py) registers those
measurements to the outer contours and local landmarks in the three views.
It separates the sleeves from the torso, adjusts face planes and kit volume,
then extracts a closed triangle surface. The clothing and body form one
surface. Folds are fixed into the shape and textures.

[Blender materials](patrol_render.py) use fixed coordinates and stored
visibility weights. Turning the camera does not turn the texture. The
[pose pass](patrol_pose.py) weights the limbs and keeps the chest load on
the upper body. The [exporter](patrol_export.py) reduces each surface,
resamples its original coordinates, [packs one atlas](patrol_atlas.py), checks triangle centres for overlaps, bakes the material
and checks both reimports. [Roadside staging](patrol_road.py) uses the
original transport FBXs and [motion calculation](suspension.py).

The small model for offline relative depth is
[Depth Anything V2 Small HF](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf)
(Apache 2.0). The local `depth` folder contains its config, processor config
and safetensors. The estimator checks the weights hash. Keep weights out of
the game. Project vehicle and material paths are in [PROTOTYPE.md](PROTOTYPE.md).
The private stages use Poly Haven Tiergarten and Overcast Soil Pure Sky, and
ambientCG Gravel043 and Grass004, all CC0. The original image prompts and
SHA-256 hashes are in the source record. No TRELLIS model or exporter runs.

## Local rebuild

Use the existing Python environment with PyTorch, transformers, NumPy, PIL,
SciPy, scikit-image, xatlas and trimesh. Preserve the matching original sheets.
The existing Blender 5.3 install has the required glTF exporter. Run from
the main checkout. The movie step writes 360 frames. Omit `--gpu` for CPU.

```powershell
$art = 'tools/art/court'
$geo = 'D:/Contention/tools/img3d/trellis/code/venv/Scripts/python.exe'
$blender = 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $geo "$art/patrol_depth.py"
& $geo "$art/patrol_mesh.py"
foreach ($script in 'patrol_render','patrol_pose','patrol_export','patrol_road') {
    & $blender -b --factory-startup --python-exit-code 1 -P "$art/$script.py"
    if ($LASTEXITCODE) { throw $script }
}
& $blender -b --factory-startup --python-exit-code 1 -P "$art/patrol_render.py" -- --study
& $blender -b --factory-startup --python-exit-code 1 -P "$art/patrol_road.py" -- --movie --gpu
python "$art/patrol_gallery.py"
node "$art/check_prototype.cjs"
```

The browser check needs Playwright and Edge. Publication checks all expected
frames against the saved scenes, decodes each encoded stream and compares
sample frames. A full gallery rebuild also reads the local manifest.

## Limits for handoff

One face and load per faction. The gloved fingers are grouped. The sides
of the kit are softer than the front, particularly at the armpits. The
waist and elbows need testing in deep bends. The colour sheets carry shadows
and the bump map is derived from material detail. Check both under changing
light before using them in Battle. The 15-bone rig is for posing. Unreal
skeleton fitting, the actual movement clips, independent gear movement,
distance transitions and frame cost remain open. Only the Blender review
uses the staged suspension. Claude owns runtime integration.
