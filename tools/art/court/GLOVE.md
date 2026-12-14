# Gloves and helmets

Open `Saved/Art/index.html` and choose **Infantry → Sleeves and helmets → Compare**.
The [current fit](CUFF.md) includes the glove treatment described here.
The same two trios wear the same individual kit on both sides of the divider.
Follow the cloth around the sides of the EDP helmet and the outer edge of the
ADC thumb. Each close view shows the hands, cuff and helmet together.

**Individual kit → Compare** changes the print, fading, damp, shade and luggage
while holding the new bodies, poses, camera and light still. The glove backs
and helmet bands use each person's existing cloth choices. The scuffs on
the palms move with the hands. The team markings keep their own colours.
See [individual appearance](MARCH.md) for the saved examples and [the earlier
fit](SEAM.md) for the neck and waist.

**Individual kit**, **Pack details** and **Squad uniforms** also include
the [current chest and waist fit](DRAPE.md). The earlier glove study is
the construction reference for the latest sleeves.

**Squad uniforms** shows the new models moving in a private Battle game.
There is one revised role per faction. These views compare with the original
game bodies. The groups can move between shots. All six posed figures have
empty hands. The live footage has no per-person luggage assignment.

## Construction

The close EDP band had no contact with the helmet. Its vertices lay
3.1 to 27.7 mm from the shell. The ADC band crossed the shell in places
but stood up to 23.7 mm away elsewhere. I removed both loose pieces.
The new bands share the shell's surface, with a raised middle and two
closed edges. I fitted the rear ADC square against the helmet on all
three meshes. The far mesh retains its simpler outline.

The fingers share a mirrored chart measured from the wrist. It keeps
the palm facing, cloth back and finger creases in place as the joints
rotate. A separate set of marks follows the height of the band.
The two sets occupy previously unused ranges on the existing second
UV channel. Both cloth materials use the same shader insert. This adds
arithmetic but no textures, material slots or bones.

| First role | Close triangles | Middle triangles | Far triangles |
|---|---|---|---|
| ADC | 30,570 → 31,834 | 5,899 → 6,021 | 1,500 |
| EDP | 27,660 → 28,922 | 5,612 → 5,716 | 1,507 |

## Motion check

I rounded the highest-curvature finger edges on the close hands. Each
hand gained 173 vertices. The running pose revealed a separate problem
where the thumb meets the wrist. [The adjustment](wrist_relax.py)
uses 42 sampled poses per rig to reduce excessive edge extension and
compression while limiting changes to point positions. Each vertex
keeps its original set of possible joints. The open edge inside the
cuff and the fingertips retain their weights. No clip changes.

[The replay](glove_motion.py) measures the largest increase in length
of a single hand edge relative to the bind pose. Each mesh has 855
sampled frames across walk, run, idle, kneel, prone and crawl,
including the fit samples. Figures below are for the running clip.

| First role | Close peak extension | Middle peak extension |
|---|---|---|
| ADC | 19.14 → 11.65 mm | 20.59 → 11.70 mm |
| EDP | 22.95 → 11.61 mm | 20.96 → 10.48 mm |

The close and middle meshes improved on both the peak and the 99th
percentile in each clip. The far trial made some poses worse, so its
original weights remain. The maximum change in position due to the
weight adjustment across the four revised meshes was 8.84 mm or less.
This check measures extension. It cannot establish freedom from clipping,
the behaviour of animation blends, or visual quality during a fall.

## Check the result

The two 27-camera runs use identical poses, positions, lighting and
camera settings. The repeated starting view checks consistency.
Four additional frames of the earlier fit isolate the changes to the
gloves and helmets. The export checks reopen all six FBXs and verify
the skeleton, weights and the two UV channels, including texture area
after conversion to half precision. Both edges of each sewn band must
form closed loops shared with the shell.

On return to the starting camera, mean differences measured 2.81 and
2.86 on a 255-point scale using the most changed channel per pixel.
All six occupied areas changed between individual and repeated kit in
both lighting setups. In the fixed close views, the median brightness
of an 84 by 28 pixel strip inside the open palm rose from 11 to 62 for
ADC and from 10 to 46 for EDP. This check only covers those areas of
those two frames. The comparison at 150 m shows little fine detail.

The empty hand pose still looks unnatural. The EDP face stays very
dark under the rim. The front pockets look rigid and the waist strap
passes through the jacket in places. [The stitch probe](front_trim.py)
found 24 of 36 individual trim pieces clear of the chest pockets on each
close mesh. The nearest vertices were about 3 mm away. Moving each
corner to follow the pocket surface brought every piece into contact
in memory. The capture and the review bundle retain the original trim.
Try a stitched surface on the folded pocket itself before keeping those
separate pieces. Check the moving wrist, fit, team colours and frame cost
with Claude before extending this work to other roles.

## Private rebuild

Use the intact Seam copies, sources and captures and the matching UE 5.8
build. Create fresh projects once. The reference launcher reads the Seam
copy with the earlier body. All four launches take the shared editor lock.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
python "$art/glove_project.py" Control --create
python "$art/glove_project.py" Individual --create
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/glove_export.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/glove_readback.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/glove_motion.py"
& "$art/glove.ps1" -Mode Individual
& "$art/glove.ps1" -Mode Control
& "$art/glove_field.ps1" -Mode Individual
& "$art/glove_reference.ps1"
python "$art/glove_bundle.py"
python "$art/gallery.py"
```

`Saved/Court/Field/Glove/gloves.zip` carries the two role-zero character
packages, four cloth parents, six source FBXs, the shader insert and a
manifest. Apply over the matching Sleeve and March archives, in that
order, in a closed disposable copy. Keep their paths. It includes the
previous collar and belt work. Keep it out of shared content.
