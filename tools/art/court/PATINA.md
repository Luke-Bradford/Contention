# Different finishes on two houses in Battle

Open **Saved/Art/index.html → Village → Worn plaster → Compare**.
Look at the red door, then Plaster and Plaster in sun. In the first
finish the older bond failure exposes brick. The other finish still
has plaster over the same area. The weather textures change as well as
the colour. The following notes cover that baked comparison.

**House finishes** and **Wear after damage** now use the
[live placement material](WASH.md). Both sides keep the same wall losses.
**Window depth** isolates the [glass and room treatment](REVEAL.md).

## How the addresses work

The surveyed buildings are village_house_4 and village_house_5.
Their wall drawings, trims, openings and drainage come from the
[house by the car](ROSE.md) and the [corner house](LINDEN.md).
The [wall finish](patina_bake.py) starts with the map and building ID.
The second assignment adds a fixed suffix to the visual key. There is
no change to the map IDs. Paint, repairs, exposure, mortar loss and
individual window runs use separate choices. The profiles draw on a
small district palette. Similar colours can recur without repeating
the entire arrangement.

The upper coat, lower paint, trim and old render are separate colours.
The height of the lower coat varies between houses. A lower band can
follow the first storey or end below the sills. Each 4096 × 2048 mask
stores silt, old plaster, moss and salt, and the lower paint boundary.
The height of each patch comes from the measured facade in metres.
Each opening has a repeatable identity from its wall, type, centre
and sill. Moving or resizing the building still needs a fresh survey.

The new [material layer](patina.ush) feeds the existing base colour
and keeps the old texture relief. The [import](patina_import.py)
updates a parent material on the house by the car and its instance on
the corner house. All five authored states use the same parent. A first
test retained identical bare brick patches under both finishes. The
[alternate address](patina_undercoat.py) now redraws the two underlying
coat and rain fields for each house. The [second import](patina_refresh.py)
applies those four replacements only in the separate private copy.

## Evidence

The [launch](patina.ps1) uses the retained 861 runtime with the
private Battle slice. Each trial starts from the same 3,588 files.
Both finished copies change two materials and add two masks. The
alternate copy also changes the four underlying texture packages.
The map, six mesh packages, openings, sockets and all game logic
remain identical. A new editor process opens the saved packages.

Each run records 33 views at 1920 × 1080 with fixed 30 Hz game time.
The [review](patina_check.py) checks inputs, schedules, the actual
model selection log, both lighting rigs, position, lens and image
hashes. The corner house stays intact. State switches on the gabled
house go through 0, 1, 2, 3, 4, 2, reset. The [mesh family](FALL.md)
has prebuilt loss areas. The launcher chooses a state by index.

A changed pixel has at least one channel more than 22 levels apart
on the 0–255 scale. A relaunch of the map finish changed at most 24
pixels in any view. Here are matched frames across both assignments.

| View | Alternate finish against map finish | Map finish after restart |
|---|---:|---:|
| By the car | 463,655 | 1 |
| Red door | 714,656 | 14 |
| Structural damage at the corner | 290,846 | 5 |
| 40 m | 41,841 | 0 |
| 90 m | 7,956 | 2 |
| 150 m | 3,855 | 1 |
| Unchanged shop | 0 | 0 |

The check also follows a 98 × 45 pixel area below the letterbox
through light damage, structural damage and reset. Across both finishes
the mean absolute change from intact was 1.12–1.51 levels per channel.
Rolling the original sample sideways by 24 pixels gave 11.59–12.37.
The sample only covers plaster still standing in those states. Partial
collapse and ruin remove parts of the facade.

For the missing plaster at the red door, a 517 × 356 pixel rectangle
starting at (733, 510) in **Brickwork** covers the main dark patch.
The fraction with mean RGB below 130 is 73.65% in the original,
78.16% in the map finish and 1.36% in the alternate finish. The
fraction measures local contrast and includes shadows in the sample.

The added editor packages in the map copy are 8,115,407 and 8,706,974
bytes. These file sizes give no measurement of video memory or of
cooked game cost.

## Limits

No live save, arbitrary hit position or shared gameplay integration
is implied. The camera repeat starts another Unreal process and loads
the same saved content. The assignment test shuffles the art data
offline. The actual simulation building order stays fixed. Live
instance assignment and keeping the same look on generated fallback
walls still need Claude's integration.

The paint does little to break a repeated silhouette. Pair it with
different setbacks and profiles as in [Nine houses](PLOTS.md). Some
repaired edges look square. The peeling appears soft at the closest
camera, the bush under the corner window is angular and the approach
paths are very even. Check close-up masonry, specular response and the
roof transitions with Luke. A separate 4096 × 2048 mask per house
would be expensive at village scale. Measure memory, mip behaviour,
material cost and cooked size, then compare a lower resolution version
and shared variations before reuse.

## Rebuild

Use an empty private Patina folder, a compatible Unreal build, the
retained [paint trial](ENAMEL.md) and both original wall surveys.
Run the steps in the main checkout, with one quiet editor at a time.

```powershell
$art='tools/art/court'
python "$art/patina_bake.py"
if ($LASTEXITCODE) {throw 'Check wall charts'}
python "$art/patina_undercoat.py"
if ($LASTEXITCODE) {throw 'Check coat losses'}
foreach ($m in 'Original','Current','Other') {
    python "$art/patina_project.py" $m --create
    if ($LASTEXITCODE) {throw $m}
    if ($m -ne 'Original') { & "$art/patina_stage.ps1" -Mode $m }
    if ($m -eq 'Other') { & "$art/patina_refresh.ps1" }
    & "$art/patina.ps1" -Mode $m
}
python "$art/patina_restart.py"
if ($LASTEXITCODE) {throw 'Check first take'}
& "$art/patina.ps1" -Mode Current
python "$art/patina_check.py" --full
if ($LASTEXITCODE) {throw 'Check Battle house runs'}
python "$art/patina_gallery.py"
python -m unittest discover -s tools/art/court
node Saved/Art/checkRim.cjs
node Saved/Art/checkHouses.cjs
```
