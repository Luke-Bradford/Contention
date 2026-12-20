# West lane foliage · 20 Dec 2026 · #916

On the art machine open `Saved/Art/index.html` and choose **West lane**
then **Compare foliage** (or open `index.html?leaves`).
Start at 150 m, then 40 m. **Before** reuses the [fitted tank](PANNIER.md)
frames. **Leaves** holds the camera, light, vehicle and plant positions.
**Across** turns the sun from −27° to −59° at 24° elevation. **Compare
tank** shows the earlier load and staged hit. All three views use
the HUD-free Unreal 5.8 staging project. Battle tank is separate.

## What changed

The old blades went nearly black in silhouette. Foliage now transmits
a fraction of the painted colour. Black vertex alpha keeps that contribution
off twigs, trunks, soil and the clods at a hedge cut. Use the same RGB
as before for base colour. Preserve each material's original sidedness
and fade graph. The foliage shading model alone does not require enabling
back faces. Export each mask by construction, including isolated two-face
leaf sprays on the hedge, and check it after FBX import.

The standing and fallen oaks share the same ridged trunk, branch layout
and mask. The broadest sprays split into unequal tips. Narrower sprays
and bushes vary in colour and width across a clump. The grass, hedge,
bramble and disturbed states retain their topology. Other tree species,
placements, ground, tank, collision, sight and damage logic stay unchanged.

## Private reproduction

1. Use the [Pannier](PANNIER.md) staging prerequisites including Drive,
   Shoulder, contact.json and a physical private project copy. Keep the
   shared editor lock and a full minute clear between commandlets.
2. With Blender 5.3 run `--factory-startup --python-exit-code 1 --python tools/art/court/alder_mesh.py -- <fresh output folder>`.
   The script reopens every FBX. Export times and object IDs can change
   the byte hashes. Compare the mask, geometry and counts on a rebuild.
   Use the pinned files for import.
3. The delivered folder is `Saved/Court/Alder916Kit`. Verify the Art
   manifest against `alder_release.json`, then the FBX hashes against
   that manifest. In Unreal Python run `alder_import.install(root, kit / "Art")`
   once in the disposable project with Bough, Wattle and Reed loaded.
   Here root is the parent of the private project directory. Alternatively,
   copy the verified Install tree into a fresh project with the same
   prerequisites and no Alder assets. `alder_install.json` pins those 36
   files relative to the kit. Keep every original material and mesh.
4. Finish asset compilation, then call `alder_study.record(root, fresh_destination)`.
   Compare Fitted with Day and OldBack with NewBack (+60°). Control pairs
   keep render sampling aligned. Cross changes only the direction of the
   main light after Day. Keep the order. The study replaces the meshes
   on existing instanced components in this disposable world only.
5. Run `python -B -m unittest discover -s tools/art/court -p test_alder.py`.
   Check the local viewer with `node tools/art/court/check_marl_gallery.cjs Saved/Art/index.html`
   using Playwright and the installed browser.

## Checks and limits

The release has 32 meshes and four materials under `/Game/Bench/Court/Alder`.
All 32 passed Blender reimport and the Unreal geometry checks. Six meshes
exported back from Unreal retained the expected binary masks and thin-face
counts, including an oak, a shrub, bent grass, thorn, a hedge and a cut.
The unchanged Fitted pair matched the published WebPs byte for byte.

In a backlit verge sample at 40 m (x 166, y 174, 435 × 276), pixels below
32/255 display luma fell from 11.1% to 4.2%. The corresponding 150 m sample
(x 502, y 424, 250 × 155) went from 3.4% to 0.9%. The near wheels still
disappear in deep shadow. At 40 m the smaller sprays leave more gaps at
the fork. At 150 m the two isolated oaks, vertical hedge, uniform plough
lines and missing turning strip still dominate. Neither the change in sun
angle nor transmission fixes the flat, mottled field near the camera.

The study switched 20,497 instances in place. The two oaks grew from
30,519 and 25,827 triangles to 36,487 and 30,149 at full detail. The same
counts apply to fallen trees. One draw with synchronous readback took
8.28 → 9.24 ms at 40 m and 8.92 → 8.95 ms at 150 m. The alternate light
gave 7.85 and 7.42 ms. These single samples include editor noise.

**Blocked for acceptance.** The photos support qualitative comparisons
only. Check matched reference cameras, material and depth passes, moving
contact, shadowed readability, live culling and LODs, broken hedge and
tree transitions, and battle CPU/GPU cost with Unreal before adoption.
Keep #916 open for the live comparison and PO decision.
