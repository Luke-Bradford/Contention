# Sleeves and helmets

Open `Saved/Art/index.html` and choose **Infantry → Sleeves and helmets →
Compare**. The EDP close view opens first. Look for both eyes under the
rim, then follow the sleeve from shoulder to glove. **ADC close** shows the
stitching and the old open wrist. **EDP group** and **ADC group** show three
phases of the same walk. **EDP profile** and **ADC profile** show the shape
of the upper arm against the pack. The six people keep the same positions,
poses, saved finishes and bags. They have empty hands. Their open fingers
and fixed head angle still make the poses look awkward.

**Individual kit → Compare** shows the same refit with and without [individual
clothing and luggage](MARCH.md). **Squad uniforms** compares the first role
in each faction in a running private Battle project against the original
game models. Only the posed cast uses the per-person extras.

## What changed

- [The forearm](cuff_export.py) originally ended in an open ring around
  another open ring on the glove. There was a separate band and a block
  at each wrist. The [new cuff](cuff_pattern.py) shares vertices with the
  existing garment and the shortened glove. The join follows each rim in
  order and chooses diagonals to avoid thin and inward-facing triangles.
  Close, middle and far meshes have nine, three and one new rows per wrist.
  Left and right gathers differ. [The shader](cuff.ush) uses the second UV
  channel to keep the binding, seam and tab on the cloth.
- [The jacket](cuff_arm.py) tapers through the elbow and slopes away from
  the shoulder. On the close mesh, midpoints follow the sleeve curvature
  and folds pull diagonally into the inner elbow. [Wrist weights](cuff_fit_skin.py)
  use the existing joints and keep the finger tips unchanged. The pose,
  skeleton, team tape, face materials and lighting remain as supplied.
- [The EDP brim](cuff_brim.py) rises by up to 35 mm and moves back by up
  to 11.2 mm at the front. The top and rear stay in place. From each eye
  centre, the close helmet had blocked all 32 sampled forward and upward
  directions. It now blocks 12. This is a geometry check in the resting
  pose. The eyes are visible in the new Unreal close shot. The face and
  the front of the vest are still dark in shadow.

## Bounds of the checks

[FBX readback](cuff_readback.py) checks all six exports, including edge
connectivity and winding around each cuff, the 53 joints, skin weights,
the two slots and both UV sets. The original band and pocket checks run
on the exports too. The middle and far EDP head and helmet still intersect
in places. The close shell has no intersections with the face mesh in
the resting pose.

| Body | Triangles before → after | Peak extension on new cuff | Peak extension on glove |
|---|---|---|---|
| ADC close | 32,540 → 33,322 | 4.02 mm | 11.71 mm |
| EDP close | 29,616 → 30,397 | 5.06 mm | 11.49 mm |
| ADC middle | 6,139 → 6,029 | 3.97 mm | 13.19 mm |
| EDP middle | 5,884 → 5,776 | 3.90 mm | 12.23 mm |
| ADC far | 1,500 → 1,490 | 26.05 mm | 15.99 mm |
| EDP far | 1,507 → 1,499 | 23.47 mm | 15.34 mm |

[Offline replay](cuff_motion.py) uses 855 saved frames per mesh across
walking, running, idle, kneeling, prone and crawling. The new cuff faces
showed no crossings with one another, either glove or the adjoining
sleeve row. The check skips pairs that share vertices. The outer pockets
also cleared the moving surfaces on the two nearer meshes per faction.
The table measures maximum growth of an edge from its resting length.
On the far models, some edges reach from the elbow to the cuff. Check
those bends in motion, along with detail switches, blends and falls.
The tested poses also informed the fit. Live runtime costs remain open.

## Game cameras

[The distance check](cuff_distance.py) measures how many pixels changed
by more than 20 levels in any colour channel inside the same rectangle
around the six figures at 1920 × 1080. It includes the ground between
them and any temporal noise. **Fit** changes the sleeves and helmet
with the assignments held fixed. **Kit** holds the fitted bodies fixed
and switches between individual and repeated finishes and luggage.
The two side rectangles have the same dimensions and show how much of
the background changed. This measurement cannot establish recognition.

| Camera and light | Fit | Kit | Each flanking box |
|---|---|---|---|
| 40 m, overcast | 33 | 1,296 | 0 |
| 40 m, low sun | 84 | 1,496 | 0–1 |
| 90 m, overcast | 5 | 281 | 0 |
| 90 m, low sun | 21 | 334 | 0–1 |

Both sets used fixed 228 × 144 boxes at 40 m and 132 × 90 at 90 m.
The captures and camera hashes for these counts are recorded in
`Saved/Court/Field/Cuff/distance.json`. At 90 m the EDP trio blends
into the churned verge. The next distance study should vary the upper
body outline and value against grass, earth and paving, then check both
factions in moving groups with and without tint.

## Rebuild in private copies

Use matching Drape projects, meshes, clips, captures and UE 5.8.
Run the two creation commands once. The quiet Unreal launches use the
shared editor reservation. Keep the original Drape captures.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
python "$art/cuff_project.py" Control --create
python "$art/cuff_project.py" Individual --create
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/cuff_export.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/cuff_readback.py"
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/cuff_motion.py"
& "$art/cuff.ps1" -Mode Individual
& "$art/cuff.ps1" -Mode Control
& "$art/cuff_field.ps1" -Mode Individual
python "$art/cuff_distance.py"
python "$art/current_infantry.py"
python "$art/cuff_bundle.py"
```

The local archive `Saved/Court/Field/Cuff/sleeves.zip` contains two
skeletal assets, four cloth parents, six FBXs, three shader inserts and
a manifest. In a closed disposable copy apply the matching Sleeve and
March archives first, then this package with the original paths. The
collar, glove and pocket changes are included. Leave shared content alone.
