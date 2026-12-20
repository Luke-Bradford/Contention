# Brodek Vale west lane · 20 December 2026 · #916

Open `Saved/Art/index.html` on the art machine. **West lane** opens on
**After**. Toggle **Before** and **After** at 150 m, then 40 m.
**Earlier gun test** uses a separate observation. **Battle tank** remains
the live reference. Both new views are Unreal staging with a stationary
intact tank. The lighting, camera, parked pose and attachments match.
The two old farm wheel paths are narrower than the tank. Only the two
contact patches under its belts belong to the tank.

## How it works

The west lane crosses the area bounded by eastings 321–419 m and
northings 760–808 m. The outer mesh keeps the original two metre grade.
A 12.5 cm lattice in the affected cells follows the same winding and
diagonal. A fan splits each adjoining coarse edge at the same points.
The generated five metre end fades, drainage hollows and raised lips use
the centreline and wheel pressure in [gun_lane.py](gun_lane.py). They
carry no collision, cover, sight or movement change.

Each local node stores four bytes in order. The first is the signed
millimetre offset plus 128. The remaining channels are coverage of
the track, growth on the crown and the raised or wet edge. In the
staged mesh those become vertex RGB. Alpha and a separate 26 mm
depression follow the one stationary belt footprint. They are a test
of contact only. Derive them from observed belt positions and the
persistent traffic system before trying moving vehicles. Clear the
static footprint for that test. Do not stamp this pose into a map.

The stage uses the existing CC0 scans in [GROUND.md](GROUND.md), the
Fallow map pair, Till relief and roots, the Gun survey, Alder plants
and Pannier gear. Rock, mud and grass samples already computed by the
ground material are reused for colour. The study uses the existing
tread helper for the relief layer. New shader inputs are optional.
ADC paint has a smoother normal and its own roughness. The sleeve
animation and failure response still use the original gun code.

## Replay in a private project

1. Prepare a **fresh** physical [Silt stage](SILT.md) with the
   [Pannier install](PANNIER.md), Gun, Fallow and Till deliveries
   beside the study directory. Use the physical #1264 ground material
   with its ValeAlbedo and ValeSubstrate parameters. Keep the original
   generated Shoulder directory. Keep the 60 s editor gap.
2. Using the workstation Python with NumPy and Pillow, run
   `python -B tools/art/court/alloy_lane.py Saved/Court/Trial/lane.bin`
   with `Trial` replaced by the private study directory. Existing output
   is refused. The pin in [alloy_grade.py](alloy_grade.py) checks the
   exact 1,208,900 byte profile. Spacing, map and floating point changes
   require a fresh comparison.
3. In the isolated commandlet described in SILT.md, call
   `alloy_study.record(root, dest)` with absolute Paths. Use fresh
   output directories. Close the editor and repeat with `reopen=True`.
   The study changes its material graphs in memory. Discard the
   project afterwards. Nothing should be saved to game packages.
4. Compare Before, Plate and After, then OriginalLight and East.
   Plate isolates the tank material. The last two cameras hold the new
   ground and vary the sun. Check the fork, near tread, straw clumps and
   field boundary. Run
   `python -B -m unittest discover -s tools/art/court -p test_alloy.py`
   for the source checks.

## Limits

The fixture uses a 2 m outer grid, different from the battle grid.
This mesh is a close study. A large map needs a distance budget and
streamed sections with edge stitching, plus an alternative for distant
ruts. The engine lane needs to measure battle cost under traffic,
check casts from several sun directions and review moving contact.
The planted crop, orchard and repeated hedge silhouettes still need
work. This comparison does not establish visual acceptance.
