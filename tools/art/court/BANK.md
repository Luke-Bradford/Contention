# Wind-driven screening smoke · 20 Dec 2026 · #916 / #1220

The earlier grey clip represents smoke rising from a building. The
new **screen_smoke** clip is a lower, wider bank with a rolling
upper edge and strips of smoke peeling off downwind. The positions
and density of smoke in a battle still belong to the simulation.

## Handoff

Private kit `Saved/Court/Bank916Kit`. Verify screen.json and the three
sheets against [bank_release.json](bank_release.json). All sheets are
2048 square, 8 by 8 cells of 256 pixels in row-major order from the
top left. Straight alpha, ground pivot (0.5, 0.9609375), 64 frames
in 5 seconds. The current screen player doubles the duration.

| Texture under Textures | Parameter | Encoding |
| --- | --- | --- |
| screen_smoke.png | Atlas | sRGB colour |
| screen_smoke_rlt.png | SixWayRLT | Linear right, left, top |
| screen_smoke_bbf.png | SixWayBBF | Linear bottom, back, front |

For Unreal trial, set all three together on a separate instance of
the existing grey material for smoke screens only. Use the existing
screen shadow setting 0.7 and tint scale 0.9 / 0.038 for the first
comparison. Fall back to the complete grey set if a sheet is absent.
Keep building and wreck smoke, blast dust and other users of the grey
material unchanged. The private project imports to /Game/Bench/Court/Bank.
It never writes the shared effects library.

## Reproduce

Run from the repo with the Court Python environment. Use a new output
directory. The release check compares exact hashes. A new encoder or
NumPy version may require a separately reviewed release.

```powershell
python tools/art/court/bank_smoke.py Saved/Court/ScreenTrial
python tools/art/court/bank_check.py Saved/Court/ScreenTrial
python -m unittest discover -s tools/art/court -p test_bank.py
```

A seeded volume is advected through periodic 3D noise with transverse
shear. Each frame integrates extinction along the camera ray and optical
depth toward six independent sources. The two lighting maps use the
same animated density and exact coverage as the colour sheet. Keep
the light maps linear in the material.

For a paired draw, use the clean private Reload files from [TREAD](TREAD.md)
before its ground import. The study requires the same original Organic,
Furrow916Kit, fitted tank and plants. Supply the original Followup delivery
in Saved/Court/Combat/Followup. Generate sward.json using tread_sward.py in
a scratch folder. Keep both deliveries intact. Use the common 60 second
clear gap and editor lock. With both tools/art/court and tools/unreal on
the Unreal Python path, use absolute pathlib paths and run
`bank_import.install(root, kit)` once. In the same project run
`bank_study.record(root, scratch, dest, movie=True)` with a new destination.
Root is the folder directly under Saved/Court containing the Reload project.

Clear, Column and Screen use the same target grade, transforms, tank,
exposure and camera. SunColumn and SunScreen lower the key to 12 degrees.
The motion pass advances one 10 second cycle in 128 steps per view at
12.8 fps. The individual atlas loops. The entire screen has several
independent drift cycles and should not be spliced into a single loop.

## Limits

The fixture translates nine mortar centres from the three-screen test
to the Vale study patch. It uses independent random draws and the game
flipbook graph. The quad positions are illustrative. The card envelope
allows up to one metre of travel either side of home and constrains
the base, lean and 0.44-width reach to a 17 m radius. This geometric
bound cannot prove the drawn opacity matches gameplay visibility.

Keep #1220 integration checks open for the Unreal lane. At 40 m and
150 m compare the same smoke cells under the live preset and low sun,
log coverage against the sim, and compare three screens with the old
renderer against the 1 ms budget. Inspect the outer cells for detached
puffs, the bank for bands, the base for edge clipping and the low-sun
crest for depth. Recheck transitions at deployment and dissipation.
