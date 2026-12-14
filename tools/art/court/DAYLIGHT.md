# Daylight on the tram line and in Brodek

Open `Saved/Art/index.html`. Choose **City → Street lighting** or
**Village → Village lighting**. **Compare** holds the camera and places
overcast on the left and low sun on the right. At narrow widths overcast
comes first. Change position to inspect both skies at another distance.

The city is the [tram works study](FRONTS.md). The village is a private
copy of Battle with the [grocer](SHOP.md), 13 authored building exteriors
and the same 45 props. Both use the same Unreal game module. No shared
map, package, engine setting, placement or simulation code changed.

## What the light revealed

The street's old sky was almost uniform. Adding a cloud actor alone
left it that way. The saved street had a Mie scattering scale of 0.57,
and the old overcast command inherited that value. Unreal's default in
this build is 0.003996. The [trial settings](daylight.json) explicitly set
the atmosphere for both looks. The street uses an instance of the engine
volume material with coverage 0.115, density 0.007 and layout scale 106.
The village keeps its own cloud material. Sun bearing, sky intensity and
fixed exposure are set for each location. The pair compares complete
lighting conditions, including exposure. It cannot establish a single
cause for every change.

| Street reading | Previous overcast | Current overcast | Previous low sun | Current low sun |
|---|---:|---:|---:|---:|
| Sky, 10th to 90th percentile | 191–192 | 176–201 | 134–134 | 202–214 |
| Photo shop display, median | 82 | 54 | 29 | 90 |
| Above the shop, median | 161 | 113 | 73 | 114 |

These are the same three rectangles and displayed Rec. 709 luma weights
as [the frontage measurements](FRONTS.md). The wet road picks up the
clouds and the shop prints are clearer in sun. The darker overcast
display needs review. Repeated towers, bright flat side walls, the van's
simple rear, the fence across the village shop and the strong blue shade
over the parked car are still conspicuous. Check these before extending
the look to more buildings.

## Meter and evidence

The meter uses the project's two grey cards, one open and one shaded,
in separate runs. Each row below uses the median pre-tonemap luminance
inside a centred 44 by 44 pixel square on each card. The script checks the
base-colour mask and works at full resolution. Read the ratios across
conditions. The exposed channel values depend on the locked EV.

| Location | Overcast open / shaded | Low sun open / shaded |
|---|---:|---:|
| Tram street | 1.103 | 2.565 |
| Brodek | 1.365 | 3.516 |
| Project target | 1.1 to 1.5 | 2.5 to 4 |

The street sits close to both lower limits. The project's full-mask
meter, including the edges, gave 1.10 and 2.66 for the street and 1.40
and 3.45 for Brodek to two decimals. The full-mask street overcast
ratio is just under 1.1 before rounding. Repeat across several cloud
positions, sun bearings and ground types before treating the settings
as a default. The two maps use different sky materials and terrain.
The data do not establish parity between levels.

The import reverses the two window changes in the copied street and
checks 190 static mesh records on reopening, including transforms and
materials. The village map is copied unchanged. Battle used scenario
`slice`, seed 1, data hash `0577f7201ec6d7eb`. Fog of war and texture
streaming were off. The atmospheric fog was on. These are 1920 × 1080
Epic captures at 100 percent screen resolution, with a 60 fps cap.
The 40, 90 and 150 m images use the game cameras. Close views are
fixed. Game height refers to the look target. At 150 m the village
camera sits 149.683 m above the ground below its own position.

## Rebuild on the art machine

From the main checkout, the first copy requires the private Kit trial
and the completed Fronts trial with the two changed windows. The
independent project and evidence live in `Saved/Court/Daylight`.
Keep this project separate. Only run the initial copy once.

```powershell
python tools/art/court/day_project.py --copy --full
```

Use the existing project for later runs. The scripts take the editor
reservation and check the local engine build. Let other editor work
finish first. Keep all four runs on one settings file and one import.

```powershell
python tools/art/court/day_project.py --full
.\tools\art\court\daylight.ps1 -Mode Import
.\tools\art\court\daylight.ps1 -Mode MeterCity
.\tools\art\court\daylight.ps1 -Mode MeterVillage
.\tools\art\court\daylight.ps1 -Mode Village
.\tools\art\court\daylight.ps1 -Mode City
python tools/art/court/day_measure.py MeterCity MeterVillage City
python tools/art/court/day_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon --shop --kit --loads --fronts --daylight
```

The capture launcher counts normal shots separately from manual HDR
dumps. The meter handles only the known count mismatch and verifies
the new EXRs. The launcher keeps its raw buffers in the private project's
screenshot directory. Only the 28 normal captures enter the overview.
An uncapped performance run, live gameplay review and Luke's visual
acceptance remain open.
