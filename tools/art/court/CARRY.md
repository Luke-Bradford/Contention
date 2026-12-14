# Varying a repeated squad

Open **Infantry → Compare** on `Saved/Art/index.html`. Compare an
identically dressed trio per side with [individual finishes and
accessories](MARCH.md). The six people keep the same poses. Each has
a stable study ID. The ID picks the cut of the print, fading, soil,
dye and one of three carry options. Save the choices when members join
or leave. The same person should still have the same kit when the
camera returns, the detail level changes or a save is restored.

Choose **Pack shapes → Compare** to keep those assignments fixed and
change only the pack design. Look at the tan side pocket on ADC, then
the ends of the low blanket roll on EDP. Try 40 m and 90 m with and
without low sun. **Pack details** shows the optional accessories.
The empty hands and repeated head angles still stand out close up.

**Squad uniforms → Compare** shows moving characters in two private
copies of Battle. Only role zero on each side wears the new base pack.
The other roles use their existing assets. The personal accessories
and varying fabric remain on the six posed people. Tint enables the
game's team overlay. People can move between captures. [The close
cameras](carry_field.json) follow the changed EDP route. Look at the
rightmost figure in **EDP close**. The pale pack also shows up at 40 m
with the overlay off. Confirm its role and material before adjusting
the new fabric. The close
comparisons for sleeves, collars and pockets each keep their own
original pair of matching builds to isolate those changes.

## Model and material

- [ADC](carry_shapes.py) has an asymmetric pocket with side folds, a
  worn flap, webbing, a clasp and a loose end. A single pocket volume
  remains at the far detail level. [EDP](carry_shapes.py) swaps the
  narrow lower roll and small raised stitches for a sagging 44 cm
  blanket, with folded ends and two pressure points under webbing.
- [Fabric](carry.ush) uses the second UV channel for cloth parts on
  the existing material slot. Broad differences in canvas, seams,
  dust and the darker lower edges survive after fine thread and
  pilling fade out. The programmed colour range varies within a
  faction. A dark accessory can still obscure a lighter pack.
- [The six FBXs](carry_readback.py) retain the same 53 bones, bind
  transforms, two material slots, two UV sets and four-influence
  limit. The added pieces connect to the pack and clear both optional
  accessories at each detail level. [The replay](carry_motion.py)
  found no contacts with the tested moving body surfaces in 855
  frames per level, covering walking, running, idle, kneeling, prone
  and crawling. Check blends, falls, clipping against other equipment,
  detail switches and cost in play before expanding to further roles.

| Triangles | Close | Middle | Far |
|---|---:|---:|---:|
| ADC before | 33,322 | 6,029 | 1,490 |
| ADC now | 34,526 | 6,219 | 1,538 |
| EDP before | 30,397 | 5,776 | 1,499 |
| EDP now | 31,593 | 6,078 | 1,509 |

## Distance and visibility

[The camera check](carry_distance.py) counts changes over 20 levels
in any RGB channel across the group. The rectangles cover 228 × 144
pixels at 40 m and 132 × 90 at 90 m on 1920 × 1080 captures. The
flanks are equally sized adjacent rectangles. Ground, shadows and
temporal noise can affect these counts. The first comparison isolates
the pack change. The second changes the six assignments on the new
models. A large difference alone cannot establish recognition.

| Game camera | Pack shape and canvas | Personal kit | Either flank |
|---|---:|---:|---:|
| 40 m, overcast | 283 | 1,199 | 0–3 |
| 40 m, low sun | 401 | 1,341 | 0–1 |
| 90 m, overcast | 61 | 259 | 0 |
| 90 m, low sun | 91 | 301 | 0 |

The check also projects one point on each pack from the nearest
sampled walking frame through the recorded Unreal camera. It samples
a 7 × 7 square at 40 m and 3 × 3 at 90 m. Values use display RGB
with weights 0.2126, 0.7152 and 0.0722. These small samples may include
straps, shoulders or ground. They are approximate screen values.

Across the four cameras, the average ADC patch was 19–36 levels lighter
than EDP, yet the ADC dry bag was 24–40 levels darker than the lightest
EDP patch. The dark accessory nearly covers the middle of this pack.
Try a lighter canvas cover with the darker cloth confined to the base.
Review on different ground with the overlay off before settling the
allowed range. Records and image hashes live in
`Saved/Court/Field/Carry/distance.json`.

## Lower body findings

The [stride check](carry_stride.py) replays the two close meshes in
component space. Both boot uppers extend about 2.5 cm below the
character origin at rest, with the soles 0.2 cm above it. During the
45 sampled walk frames the low sole point ranges from −7.99 to −1.66 cm
on ADC and −8.20 to −1.65 cm on EDP, taking the lower foot each frame.
These are signed distances to the origin plane. Actual penetration
depends on ground height, the actor transform and any foot placement
adjustment. A single constant offset would leave a varying gap.

All four knee bands intersect the trouser surface in every sampled
walking frame. Crossings at a seam can be deliberate. The visible
triangular patches under the knees warrant checking those bands
against the moving cloth. The upper, bands and ground placement still
need work. The per-frame data are in `Build/stride.json`.

## Private rebuild

The editor build changed after [Cuff](CUFF.md). The three copies
use a retained snapshot from `sim-821` at
`f9b024b362a4d6fff0b2cb49329d9135cb941704`. Its build ID is
`e8861c12-17e5-4243-b6d4-6c699d86bf1d`. [The copy check](carry_project.py)
verifies the 11 files in `Saved/Court/Field/Carry/Runtime821`, including
the six changed data and schema files. Use a matching installed UE 5.8
editor. If the build changes again, retain the new build and inputs
in a separate folder, then recapture every side of the comparison.
Do not change a module ID to force a match.

Run from the main checkout. Create the three projects only once from
the retained Cuff trials. Reference copies the original assets without
reimport. The Unreal runs reserve the editor in sequence.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
foreach ($mode in 'Control','Individual','Reference') {
    python "$art/carry_project.py" $mode --create
}
foreach ($job in 'export','readback','motion') {
    & $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/carry_$job.py"
}
foreach ($mode in 'Individual','Control','Reference') {
    & "$art/carry.ps1" -Mode $mode
}
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/carry_stride.py"
foreach ($mode in 'Individual','Reference') {
    & "$art/carry_field.ps1" -Mode $mode
}
python "$art/carry_distance.py"
python "$art/current_infantry.py"
python "$art/carry_bundle.py"
```

The local archive `Saved/Court/Field/Carry/profiles.zip` overlays the
matching Sleeve and March packages in a closed disposable copy.
It includes the two skeletal assets, four clothing materials, six
FBXs, four shader inserts and a manifest. Preserve paths. The shared
game content, runtime and levels stay outside this archive.
