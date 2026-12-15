# Brodek Vale exteriors and camera comparison

In a fresh copy of the private BrodekVale.blend study with the survey in
the adjacent maps folder, put tools/art/court on the Blender 5.3 Python
path and call `vale_buildings_stage.apply(folder)` with an existing local
pathlib.Path output directory. The script copies the 45 intact meshes
in memory, splits spanning faces beneath tile and sheet roofs before bending
them and adjusts the materials. Save a separate copy. Reopen the original
for another run. The fitted roof details and weathering controls in
wear.json are relative to each local mesh origin, in metres.
Check this pass independently with
`python tools/art/court/vale_review.py FOLDER data/maps/brodek_vale/map.json`.
This compares the survey, building IDs and generator controls. The fitted
points can differ between Blender versions. They need visual inspection.

The stage found eaves for 21 buildings and added ridge caps to five.
Seven have an interrupted gutter with a dropped end. No additional gutter
is fitted when the high tile edges are too short or vary too far in height.
Inspect a church, farm shed and roadside house separately. The tall church
and low sheds do not all share the tiled house treatment. The Unreal lane
needs to transfer the controls to the actual intact meshes and remove the
extra parts with the parent on damage. This study leaves the live bindings
and damage library unchanged.

## Local review of the 15 December study

Open Saved/Court/Organic/index.html in the art checkout. The comparison
uses four poses from the game camera bands and a real village photo per
pose. It includes the original Blender study and five cumulative passes.
Use the buttons and camera menu, then open a frame at its native size.
The street and village overview include a larger comparison of the
original and final versions. The shadows and foliage differ from Battle.

To check this specific handoff, run
`python tools/art/court/vale_review.py FOLDER MAP --refs REFS` with the Organic
folder, the Vale map.json and the local house benchmark photo directory
containing credits.json. The local artifacts include the outputs of
#917, #921, #923 and #924. The tool checks the hashes in vale_study.json
for the four earlier passes and builds a local page. The survey in the private study has CRLF and
the design worktree has LF. The normalized map must match in either case.
The release record identifies the exact earlier pass files. A different
terrain or planting bake requires a new record. Photos, compiled content
and the editable scene stay local. The building pass can land independently.
For the full gallery, merge the terrain and planting sources in the order
#917, #921, #923 and #924 and then use this viewer.

Use the same order in a combined checkout to regenerate the studies.
Begin each pass from the original scene and call each applicable stage's
apply function in order, with the same folder. Use vale_proof.render from
#917 to render into before, landform, edges, ground, vegetation or buildings.
The two optional 1920 by 1080 pairs use before-full and buildings-full.
The new art still needs to be captured in Battle for PO review.

## Battle baseline

The local page also includes the five original #915 captures and
the five cumulative Blender passes at those settings. For each stage
call `vale_baseline.render(folder/'matched'/stage)` in Blender. Pass
`--battle PATH` alongside `--refs REFS` when building the page. PATH
is the directory of the five PNGs from the Unreal lane. These cameras
follow the original focus points, pitch, yaw and horizontal field of view.
The two filenames containing 5m use the 12 m minimum of the camera bands.
The study uses its own lighting and focus elevation. Its overview is
framed against the low-sun game shot without reproducing that sky.
The inputs are different renderers. Check the entrance opposite the
shop at 40 m and the long runs of hedge and repeated roofs at 150 m.

## Missing models from #915

The first game run used fallback shapes on four cottage and nine barn
plots. The two private Homes exports are shared with map 01. Run
`python tools/art/court/vale_outer.py BUILD VALE OUTPUT` with the private
Field/Build and Field/BrodekVale directories and a fresh destination.
The script checks the two existing FBXs, their records and four mask
hashes, checks the translated footprints, and adds the centred wall
dimensions and material recipes to the importer records. The art
checkout's prepared folder is Saved/Court/Organic/Homes.

Use asset_import.import_mesh with the matching JSON and vertex colours.
Bind each slot by name. The surfaces list for each slot gives the
ambientCG set, repeat in metres already applied in UV0, linear RGB,
roughness multiplier and metallic. Preserve the second UV set for the
linear clamped Rain and Coat masks. Use Rain red for dirt, green for moss.
Coat RGB controls lime wash, chipped plaster and exposed masonry.
These use existing Court materials. The cottage and barn have no new
damage stages. Check sockets and all 45 bindings in the next Battle log.
