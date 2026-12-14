# ADC field clothing and repeat study

Open **Saved/Art/index.html → Units → Infantry in Battle → Compare**. The installed and revised
figures are at the same spot on the playable Brodek map. **Field** shows
the group together. **Other role** shows a neighbouring figure with a different
model. The 40 m and 150 m views show the limits of the close work.

**Units → Pack variations → Compare** shows three loads on the same character in Unreal.
The [pack comparison](LOADS.md) builds on the plain pack and the separate
Blender study below. Use its gallery command to include the whole review.

**Field pack**, **Shoulder straps** and **Moving infantry** use the game's
review pad. Check the two lighting conditions, then the walking, running,
kneeling and prone clips. Use the map for a full view of the kneeling figure.
The pad shows the shoulders during that clip. The ADC and EDP tabs still
show the separate source models.

## Why the packs vary

Keep the base shape and decide up front which visible pieces an individual
carries. In the study the first bag has a tied roll in a different cloth.
The next has an olive rain cover with a small pocket. Its opaque shell
replaces the concealed bag and buckles. The third bag exposes its worn canvas.
The first pass drew the buckles through the cover. Leaving out the covered
parts also saves drawing the shell underneath.

[pack_choices.py](pack_choices.py) uses the same cosmetic hash as the
[street](variation.py). It takes three example keys, sorts them and ranks
the available finishes and loads separately per key. Each option appears
once per group of three. The weave offset and soil amount have independent
seeds. This is an authoring rule for comparing the alternatives. Three-item
cycles across the whole army would create their own pattern.

The resulting choices are stored in
**Saved/Court/Field/Kit/Packs/choices.json**. Save each resolved choice with
the individual if the roster can change. Adding a key earlier in the sorted
set can otherwise reshuffle the later choices. Do not use per-frame draws,
world position, selection order, LOD or simulation random streams. Shared
Battle currently selects a model by role. The additional clothing choices
have no game-side selector. The sample IDs are local examples.

## Geometry and constraints

The original ADC 0 bag sat clear of the back padding by about 25 mm in
the rest pose. The shoulder tapes crested at 1.436 m inside the jacket.
I rebuilt the bag, straps, closures and rear belt pockets, added cloth
folds at the joints and baked contact shading and soil into UV1. The
material uses the existing ADC atlas on UV0. Shoulder details follow the
upper spine. The two unequal belt pockets follow the pelvis. A first test
found loose trim. A closer camera then showed two tapes cutting through
the bag. Their paths now follow the two different sides of the loaded bag.

| Source model | Near | Middle | Far |
|---|---:|---:|---:|
| Installed source triangles | 25,868 | 5,175 | 1,434 |
| Private export triangles | 28,254 | 5,403 | 1,500 |
| Added pieces connected in the rest pose | 70 | 11 | 4 |

The inputs are the project's Run 15B ADC 0 MPFB character, its original
three FBX files and the existing ADC textures under
**D:/Contention/work/assets-r15-soldiers-b**. See that delivery's report
and source records for attribution. The local reference
**evidence/refs/dragoon.jpg** is Spc. Zachary Bouvier's *Dragoon Ready 21
dismounted patrol* in the accompanying photo credits. The new cloth parts
are original swept meshes. The reference supplies no model or texture.

## Rebuild and checks

Run from the main checkout after the [grocer comparison](SHOP.md). A fresh
Kit trial copies the original character from the Shop trial and adds a
separate copy of the review pad. Capture the pad control before importing.
An already dressed trial can reuse its signed control when the script,
build and original model are unchanged. The map control runs from the
Shop trial directly. Both captures use the same game DLL, scenario and
dressing. Keep both projects private and use the shared editor reservation.

```powershell
python tools/art/court/kit_project.py --copy
.\tools\art\court\kit.ps1 -Mode Control
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
foreach ($job in 'export_kit','kit_readback','pack_render','pack_fit') {
    & $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python "tools/art/court/$job.py"
    if ($LASTEXITCODE) { throw $job }
}
.\tools\art\court\kit.ps1 -Mode Import
.\tools\art\court\kit.ps1 -Mode Kit
.\tools\art\court\kit_deploy.ps1 -Mode Kit
.\tools\art\court\kit_deploy.ps1 -Mode Control
python tools/art/court/kit_project.py --full
python tools/art/court/kit_check.py
python -m unittest discover -s tools/art/court
```

The Blender check reads back three exports and verifies all 53 bones, their
parents and rest transforms against the original FBXs. It checks weights,
the two material slots, additional UVs and contact between parts in the
saved model. The separate pack check verifies connected surfaces on the
three saved study models. Hardware contact in the rest pose does not prove
clearance in every pose.

The full comparison checks 3,334 copied files, excluding deliberate changes
to the private character. It verifies the separate pad and fresh fabric
material independently. The game importer preserves the original skeleton,
physics asset, face and three detail levels. The captured build uses DLL
hash prefix 82f119c3ba87. The gallery checks 15 matched pad views and eight
matched Battle views per model at 1920 × 1080. Pad tint is off, map tint
is left at the default. The map uses the slice start with fog of war off.

The rear sample changed by 58.7% under cloud and 59.3% in low sun with
a 16-level RGB threshold. Neither background sample crossed that threshold.
Two walking captures 0.46 s apart show motion in both runs. The two
sessions do not lock animation phase. Map evidence shows one role
repeating the revised bag while a neighbouring character keeps the old one.
These pixel checks detect an unchanged or mismatched capture. They cannot
judge realism.

## Still open

The standing head tilt, glove and hand poses, rigid collar and hard sleeve
silhouette need review. The elbows, straps, waist and side pockets need
clearance checks through complete cycles. The shared role still repeats in
the field. The [three-load trial](LOADS.md) checks the roll and rain cover
on that same rig in Battle. At the far camera, check stance,
shape and separation first. Confirm actual LOD selection, shadows and
uncapped cost with Claude. The 60 fps cap and two existing material slots
cannot establish a performance budget. Luke's acceptance remains open.
