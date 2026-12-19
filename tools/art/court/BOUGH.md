# Brodek Vale field margins · 19 December 2026

This is an art candidate for #916. The camera study follows the
[Ardent on the track](BREW.md). Keep the landform, shot, fittings, tank,
atmosphere, sun and exposure fixed between takes. Keep the openings
along the ditch, the clear wheel paths and the bare branches of the
earlier study. Compare how much ground shows through the canopies,
whether the woods end abruptly, and how the track reads after a fall.

## What the map can use

[Vale dressing](../../../data/maps/brodek_vale/dressing.json) specifies
late autumn. The new birches have pale bark and drooping branchlets.
Alders have dark bark. Their crowns are bare. The oaks keep some dry
leaves. The pines have orange upper bark with tiers of evergreen
sprays. The scrub grows from a common base. Grass uses 45 folded
blades per clump, with most dry blades in the third variant. The three
clumps each cost 90 triangles, as in the existing grass export.
Each mesh has a single opaque, single-sided vertex colour material.

Use the private delivery in `Saved/Court/Bough916Kit`. Verify the
[FBX records](bough_release.json) against its `bough.json`, each
sidecar and the files before import. The records use the same path
and unit conventions as [Vale Thorn](vale_thorn.py). The existing
kits stay in place. To rebuild, run Blender 5.3 in background with
`--factory-startup --python-exit-code 1 -P tools/art/court/bough_export.py -- <new-directory>`.
Blender reads every exported FBX back. A fresh export can have
different FBX hashes. Keep the release pins for the delivered bytes.

For the UE 5.8 comparison use an empty physical `Reload.uproject`
inside `Saved/Court/<study>/Stage2` with the Python and editor
scripting and procedural mesh plugins. Set DisableEnginePluginsByDefault
and turn off Fab and AndroidFileServer in the disposable project. Follow the [Brew setup](BREW.md) for the other
assets, including the original weeds, grass material, stump and both
RoofSmoke dependencies from Roof1035.
Leave the names in the record and `M_ValeBough` absent under
`Content/Environment/Dressing/Meshes`. With the Court scripts on the
Python path and the legacy FBX importer, call `bough_import.run(folder)`
on the release directory. It verifies the destination and input before
creating anything. Repeat the comparison on a fresh copy for each
candidate. Never point this import at shared Content.

## Field and fall

[The placement study](bough_field.py) is in local metres on one private
strip. It tests woodland and ditch profiles. Do not scatter it as a
tile over the battle. Design owns terrain and tree positions.
[The view](../../../Source/Contention/Private/ContentionMapView.cpp)
can substitute winter street assets for lone trees and at the edge of
woods. Test the mesh actually selected there. Verify the original
height of each tree and the fade when a unit passes behind it.

The nine `_down` pieces keep the standing model's pivot, vertical extent,
colour, face count and branch pattern. The bottom side of the crown
spreads under load. Use the paired mesh only for a lying piece in
[the tree view](../../../Source/Contention/Private/ContentionMapViewTrees.cpp).
Keep the scale denominators from the standing mesh. The simulation
still supplies direction, state, clearance and the limit on length.
The current game uses the standing mesh for a fall.

The contact test in [test_bough.py](test_bough.py) turns the first oak
towards world +Y on this track at x = −19 m. The top is limited to
six 2 m cells. The test interpolates the actual triangles under all
50,888 authored vertices. The rigid rotation puts the lowest point
5.34 m below the road and 27.5% of vertices more than 5 cm below ground.
The folded crown reaches 3.7 cm below the surface at its lowest point.
The flat-ground target assumes the nominal height and the existing 5 cm
root sink. Recheck scaled trees, different slopes, diagonal and truncated
falls in battle. This is a static end pose. It does not animate a fall
or change cover, sight or vehicle movement.

On the wider triangles towards the ends of the strip, using the
underlying height formula left some grass up to 2.4 cm off the ground.
The new planting uses the rendered triangle under each origin. A second
calculation in the test checks all 18,179 heights. A separate local
vertex check found contact on every new tree, shrub and grass clump.
It does not check every individual blade or the legacy weeds.

The meadow takes 3,187 clumps from the verge. Its low patches hold
taller grass and damp soil. They share an elevation mask with the
roughness response. The gate has light tractor marks and the worn
track shows flattening instead of dark mud on some dry stretches.

## Reproduction

Run separate commandlets, leaving the 60 second gap. Use the quiet
offscreen launcher with DX12 SM6, no texture streaming and the same
shader settings for both stages. Put the original models in Stage1,
and the 24 test imports in Stage2. Keep
`<study>/steel.txt` from Brew and supply a fresh destination each time.
Use absolute Path objects for the study root and destination.

- In Stage1 call `bough_study.record(root, dest, before=True)`.
- In Stage2 call `bough_study.record(root, dest)`.
- Reopen Stage2 and call `bough_study.record(root, dest, fallen=True)`.

These calls share [Brew's study](brew_study.py) with a plant callback.
At 1920 × 1080, fixed horizontal FOV 50°, yaw −90°, the cameras are
150 m at −52.78°, 40 m at −42.18° and a diagnostic 18 m at −30.31°.
Use the ungraded comparison settings, manual exposure, warm-up of
60 scene captures and frames 4, 61 and 168. The warm-up is in a
single commandlet tick. It cannot check streaming, temporal stability
or the game's lighting history. The original six stills used frame 4 at
the two game heights. [MARL.md](MARL.md) covers the current field study.

Before the last meadow revision we inspected a 50 × 12 px patch of
wheel and shadow at (939,624) on the raw 40 m frame 4, with the
origin at the top left. On the art machine
the first 8-bit sRGB target at default gamma gave 309 pure black pixels
out of 600. In a separate capture check the plain RGBA8 target with
target gamma 2.2 gave zero. For the same Final Color LDR capture at
gamma 2.2 on an RGBA16F target, read the EXR values without a display
transform and multiply by 255. The plain RGBA8 output had a mean absolute
RGB difference of 0.39 across the frame, versus 15.29 for the original
target. Use the plain target for all six stills. This check concerns the
staging readback. Repeat separately in a battle capture before drawing
any conclusion about the live camera.

## Open review items

A separate viewer checked the field at both heights against local
context photos of farmland, trees and tracks. The new readback separates
the near wheels and tread from the shadow. At 150 m the first pass had a smooth
meadow and long stretches of parallel hedge and ruts. The new
planting breaks up the meadow. The long track still shows through.
At 40 m some oak branches form shelves of leaves and the
birch twigs break up into speckles. The photos have different angles and
lighting. This is progress evidence, with no photorealism verdict.

## Integration notes

The blue and alpha vertex channels carry local scrub and tree cover in
the new treatment. They change the ground around the plants, including
the headland and the worn gateway. Loose earth and crushed grass sit
beside the treads in the study only. None of this records live traffic.
The earlier tank film retains its original field and post settings.
The scripted wreck in the comparison never drives vegetation state.

Log the distinct demands before enabling this over a whole map. One
study contains 154 trees, 1,441 shrubs and 16,584 ground plants. The
new meshes account for 6,885,163 triangles before culling, excluding
the existing weeds, stump and Brew dressing. Loose earth, litter
and crushed grass add 12,048 more triangles. Check dense woods and
an open street with multiple impacts at once. Check crown fade,
damage swaps and camera returns at both heights. Record GPU and
game thread frame time distributions, memory and shadow cost.
The private commandlet provides no battle timings.
