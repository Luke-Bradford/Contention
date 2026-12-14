# Brodek village shop

Open `Saved/Art/index.html` and choose **Village → Village shop → Compare**. The left view uses
the installed shop and the right one the private grocer. The surrounding village
uses the same private models on both sides. **Around the shop** covers the display,
delivery yard and roof. **Shop at height** pairs each version at 40, 90 and 150 m.

## The building

The storefront faces west. Its entry is centred on the existing shopfront cell.
The east door serves the back yard. The other two entry windows face north and
south. The two-storey block is 10 × 14 m. The adjoining 8 × 8 m store shares
part of the east wall. Battle places the building at the area centroid, about
533.824 m east and 501.941 m north of the map origin. The 8 m parapet matches
the survey. Roof fittings and an aerial extend above it.

On this level plot the rendered terrain sits 10 cm above the survey and the
building pivot sits 10 cm below it. Both shop models add 20 cm at export and
leave the foundation below ground. The placement change leaves the surveyed
texture coordinates alone. Recheck the ground plane before using this offset
on a sloping site. The original apron disappeared into the terrain. The lower
camera now checks for visible changes below the sill and a clear return.

The map service wire arrives over the west face at about 499 m north. The
upstairs window was moved along the frontage to leave solid masonry for the
metal box. The existing entrance cells are unchanged. The apron and the
overhead wire belong to different systems, so inspect both in Battle.

The design uses a village grocer with a flat upstairs. The word POTRAVINY
is drawn with individual raised strokes. Frames, curtains, fixtures, stock,
timber crates, metalwork and the roof are original geometry. The fixed clock,
goods and blinds are scenery. Reproducible choices for upkeep, frames, cloth
and shelves are keyed by address and opening during generation. They remain
baked into this particular building. A second plot would need its own survey,
seed and generated mesh.

The local references in `D:/Contention/work/house-bench/refs/photos` informed
the proportions of reveals, set-back glazing and painted plinths. See
`bonov14.jpg`, `rouch04.jpg`, `urban04.jpg` and `town-1.jpg`. They show local
houses and streets. A matched photograph of this type of shop is still needed.
No photo or model was imported from those references. Surface scans come
from the existing CC0 collection used by Court.

## Checks and rebuild

The 3,321-file comparison project is an independent copy of [the saloon trial](SALOON.md).
Only the shop mesh, the light state, local materials and masks change. Keep the shared
packages and all game data untouched. Use the same editor build for both sweeps.
The scripts reserve the editor, run off screen and keep the original package for
repeat captures. Run from the main checkout after building the saloon comparison.

```powershell
python tools/art/court/shop_project.py --copy
.\tools\art\court\shop.ps1 -Mode Control
python tools/art/court/shop_weather.py
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/export_shop.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/shop_readback.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/export_shop_glass.py
.\tools\art\court\shop.ps1 -Mode Import
.\tools\art\court\shop.ps1 -Mode Shop
.\tools\art\court\shop.ps1 -Mode Glass
python tools/art/court/shop_project.py --full
python tools/art/court/shop_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon --shop
```

The source has nine sections and uses four UV sets. UV0 gives metric texture
coordinates. UV1 maps the seven wall elevations onto the drainage and plaster
charts. UV2 stores the opening ID in the first coordinate and the glass variation
in the second. UV3 maps the baked occlusion, edge and dirt masks for the render,
concrete and roofing felt. The ID is per architectural opening. Smaller panes
of the same casement share one ID.

The separate Blender check casts a ray at each glass triangle centre from
1.9 m outside and a second into the room. The check requires depth behind
every opening and rejects unexpected obstructions. This is an offline geometry
check. It does not drive visibility or other game rules.

## Variation and glass

Use one cosmetic seed per stable plot, then separate draws per task. Here the map
and shop ID identify the address. The wall, horizontal centre and sill identify
the room. Changing stock levels on one shelf cannot change the finish, position
or blinds upstairs. Each batch of goods shares packaging, with gaps where items
have sold. Match upkeep to exposure. A drain and a failed sill leave wear in
different places. Use soil and splash marks near the pavement.

For many copies of a static shed, the [shed test](SHEDS.md) can vary stain and
select visible objects within a single mesh. That saves storing a mesh per plot
and still costs triangles for the hidden options. Use persistent plot IDs for
moving parts and saved state. Only choose between roofs, entrances or wall layouts
if the matching parts, map geometry and state changes exist.

The intact shop has 88,892 triangles. The Blender readback checked depth behind
all 24 glazed openings. Of 232 rays towards the glass, 226 reached it first.
The other six hit the sunblind. The light state removes the two triangles in one
sheet at opening 3 and 1,212 in the case behind it. The other 87,678 retain their
positions, material indices, vertex colours and four UV sets exactly on readback.
The replacement adds glass along the frame, a tilted case, fruit and fragments
for 90,610 triangles in total. Both meshes have the same bounds and pivot.

The Blender check writes `Saved/Court/Field/Build/shop_panes.json` from the
triangles in the saved model. It records 116 sheets in Unreal mesh-local cm.
Opening IDs match UV2. Each sheet key contains wall, centre, sill, column and
height band. Columns start at zero and increase in map coordinates. Only
`W/10.85/0.54/1/lower` changes in the light state. The offline query checks
each centre and returns no sheet between rectangles. Neither the query nor
the register is part of the game.

The private state test requests 0, 1 and release in order. The original state
must return. Each view uses the same camera at all three steps. The pane check
compares the centre against the two adjacent panes and the restored view. This
uses two complete meshes. The glass and fruit are stationary. There is no
location selection, dynamic fracture, rolling fruit or physics test here.

## Battle review

The installed comparison and the grocer use the same 24 cameras. Both runs
use the private village with 13 authored exteriors, 45 dressed props and the
same map and game build. Overcast and low sun are controlled review settings.
The comparison covers the 40, 90 and 150 m game cameras as well as close views.
At the two higher cameras the two roof heights, felt repairs and stacks
carry the differences. The window furnishings need a closer camera.

The state run drew the intact model, `SM_village_shop_s1`, then the original
again. The four matched cameras cover the display, pavement, full frontage
and 40 m view. At the close camera 26.8% of the centre sample changed by
more than 16 levels in at least one RGB channel. Neither neighbouring sample
crossed that threshold. The pavement test found 64,128 changed pixels above
its 18-level threshold and zero after restoration. These tests measure visible
changes at the recorded cameras. They do not measure all possible views.

The rear yard needs more use marks. The front fence interrupts the display,
the interior remains dark, the glass edges are too even and the fallen fruit
looks angular at close range. The roof and older neighbouring houses need a
distance review in motion. Both meshes use nine material sections with
translucent glass. The 60 fps cap precludes a performance verdict.
