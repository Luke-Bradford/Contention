# Vale west lane, clear view · 20 Dec 2026 · #916

Open `Saved/Art/index.html?verge` on the art machine. Start at 150 m,
then 40 m. Follow the bend through the grass to the tank. The two
**Before** files match the [earlier drive](TREAD.md) after compression,
byte for byte. **Growth** changes the field surface, crop remnants,
verge plants and their contact with the vehicle. **After** changes the
light on that same scene. These are HUD-free Unreal staging frames.

## Scope and ownership

The camera, poses, road, 2 m terrain triangles, tree positions, tank
and fitted armour are unchanged. This is one west lane test using the
target grade. It has no battle deployment, traffic overlay, live height
blend, unit visibility or streaming. Placement and deformation of low
growth are cosmetic. No new cover, obstacles or sight rules.

A bent stem has a span. The old root-only check left tall stems
overhanging the tank prints. For each new spray inside the recorded
64 m window the study checks the root and eight points around it.
The skirts and belly press back brambles. The tracks lower grass
further and concentrate wear near the pressure marks. The normal
layer uses the working direction and disturbed soil of each strip.
The tread layer goes on last. Its extra contrast is specific to
the darker ground in this comparison.

## Private inputs and reproduction

1. Prepare the physical Reload copy and the Drive trace in [TREAD.md](TREAD.md).
   The study root is `Saved/Court/<study>`. Use Drive directly under
   it. Include the originals and kits listed in that document. Start
   before the tread material import. Use the shared editor lock and
   leave at least 60 seconds free between commandlets.
2. The mesh handoff is `Saved/Court/Reed916Kit/Art`. Compare records
   with [reed_release.json](reed_release.json). The 12 meshes and
   their single instanced two-sided material in the private Install
   folder are pinned by [reed_install.json](reed_install.json).
   Install is an alternative to the FBX import. Never combine both.
   To generate new sources run Blender 5.3 in background with
   `--factory-startup --python-exit-code 1 --python tools/art/court/reed_mesh.py -- <new-folder>`.
   Every file is reopened and checked. A fresh export may have new FBX
   metadata and needs its own reviewed pins.
3. With the art Python environment in a checkout where Saved contains
   the private inputs, run the following command. Use a fresh output
   directory. Only the illustration window is generated.

```powershell
python tools/art/court/reed_field.py Saved/Court/Organic Saved/Court/Furrow916Kit Saved/Court/<study>/Shoulder
```

4. Set the same Unreal Python paths and environment as TREAD. Use
   absolute pathlib paths. Run `reed_study.install(root, root/'Drive', kit/'Art')`
   once in the clean project, then on reload
   `reed_study.record(root, root/'Drive', root/'Shoulder', dest)`.
   Use a new destination. Shader edits are in memory for the study.
   The lighting pass keeps fixed exposure and uses a 24 degree key
   with cooler fill. It is an exploratory setting.

## Review and limits

The first trial had stepped road shoulders, black shadows, repeating
straw and plants obscuring both tracks. The rerender softened the
wear boundary, shortened the contact shadows, changed clump height
and direction and restored both prints. The grade still reads flat.
The two mature crowns are isolated, the upper hedge has a repeated
rhythm and low shrubs partly obscure the near belt. A tank silhouette
and equipment pass remains separate work. Do not move trees, change
the grade or edit the map from this example.

The fixture has 12,325 grass and crop instances plus 1,446 woody
instances. In one paired run the median scene draw with synchronous
pixel readback at 40 m went from 5.96 to 8.49 ms with growth, then
7.67 ms with the light change. At 150 m it went from 8.71 to 8.89
and 8.68 ms. Timing varies between runs. This cost includes the
editor and readback. It does not predict the battle frame budget.
Keep this bounded trial out of map-wide deployment pending a measured
near tier, coarser far representation, road and prop exclusions, and
live checks for crushed and removed vegetation. The ground mask
and trace are local comparisons only. Never install either as a live map.
