# Five courtyard blocks on the tram line

Open **Saved/Art/index.html → City → Compare**. The two cameras are the same live
150 m game view across the service road. The foreground shops and street stay put.
Use **Courtyard · 90 m** to see the paths and **Stepped wing** for the differences
between flats. **Street lighting → District** compares skies at the same angle.

This is a private copy of BenchmarkCourtWorks, a small part of a city. The ground
plane ends beyond the back row. Battle and its streaming, visibility, collision and
damage rules are unchanged. Luke has yet to accept the look.

## What varies

The plan, height and street relationship are designed per plot. Three plots share
a 22 × 14 m base. A stable plot ID and a separate key for each decision in each bay
drive the detail. Changing a blind leaves every other household alone. These
choices are made in the art build. No simulation random state is consumed.

| Plot | Replacement | Distinguishing feature |
|---|---|---|
| Court | Exchange | Green eight and five storey wings with a step in the roofline |
| Crown | Estate | Ochre eleven-storey block with a wider run of balconies at the top |
| Canal | Estate | Six and nine storeys with a stair entrance on the end wall |
| Cooperative | Estate | Seven storeys with narrow balconies and enclosed bays |
| Foundry | Weavers | Four storeys of brick and plaster below a hipped roof with dormers |

The five address records in `Skyline/Build/plots.json` cover 725 glazed openings
with a wall, local rectangle, sill position and tint code. Windows sit back from
the wall. The bay controls frame finish, curtains, planter boxes, air conditioners,
enclosures and washing. Each building has four elevation charts for dirt, relief
and surface normals. The 15 imported textures are linear, with normal compression
only on the normals. The five mesh replacements keep the old transforms. Another
185 static mesh records match after saving and reopening the level. One extra
mesh adds access paths, drains, six benches and four bin groups.

The 31 path segments connect 14 landings to the service road. Their nearest tree
pivot is 1.39 m from a centreline. These are layout checks only. Cold grass still
meets some paths abruptly. Look for the two stacked condenser units in **Windows**,
dark flat glazing and angular hanging cloth in **Stepped wing**, repeated plant
rooms and the uncomplicated garages from above. Next, vary the fixtures by
stack, give the cloth weight and improve glazing depth before extending the area.

## Cost on this workstation

The five old placements totalled 61,120 source triangles and 87 material slots.
The five new buildings total 112,468 and 84 respectively. The courtyard adds
17,608 triangles and 12 slots. These are sums across placements. Three originals
shared one asset. Slots alone cannot predict draw calls.

Unreal Editor in game mode ran off screen at 1920 × 1080, Epic, full resolution,
overcast, no texture streaming, no launcher cap. Both runs used the same project
DLL (SHA-256 prefix `8b3181edeb88`). Each pass visited all three cameras. Four
timestamped frame markers two seconds apart give each six-second sample, starting
over two seconds after camera movement. No screenshots were taken during timing.

| Live camera | Repeated blocks, median fps | Mixed blocks, median fps | Frame time change |
|---|---:|---:|---:|
| Tram line 40 m | 57.62 | 57.51 | +0.03 ms |
| Courtyard 90 m | 60.76 | 59.60 | +0.32 ms |
| District 150 m | 61.18 | 60.42 | +0.20 ms |

Peak process working set rose from 4,161 to 4,271 MiB. One process per map,
three samples per camera, control first. Local load and run order can influence
the difference. The numbers include all courtyard work and omit a running battle.
Repeat in alternating order with GPU, streaming and draw counts before adopting
an instancing or distance strategy.

## Rebuild in the private checkout

Run from the repository root with the signed [daylight](DAYLIGHT.md) trial
available. Keep the engine build compatible with the isolated DLL. Create the
separate project once with `python tools/art/court/sky_project.py --copy --full`.
The scripts reserve the editor. Wait for any other job to finish.

```powershell
python tools/art/court/sky_project.py --full
.\tools\art\court\skyline.ps1 -Mode Control
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/sky_export.py
python tools/art/court/sky_bake.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/sky_readback.py
.\tools\art\court\skyline.ps1 -Mode Blocks
python tools/art/court/sky_check.py
.\tools\art\court\sky_perf.ps1 -Mode Control
.\tools\art\court\sky_perf.ps1 -Mode Blocks
python tools/art/court/sky_perf.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon --shop --kit --loads --fronts --daylight --skyline --motor --picket
node Saved/Art/one.cjs
```

Each capture starts from the Daylight map. Timing reads the unchanged Daylight
copy for Control and the Skyline copy for Blocks, checking their map and runtime
hashes against the captures. Keep both under Saved/Court. The gallery validates
the build and all 72 views but only includes the selected comparisons and details.
The last command uses the local Edge test harness on the build machine.
