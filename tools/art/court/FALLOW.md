# Idle strips in Brodek Vale · 20 Dec 2026 · #916

Open `Saved/Art/index.html` on the art machine and choose **More studies
→ Tracks and fallow**, or append `?fallow`. Start at 150 m, look
below the parked tank, then switch to 40 m. **Original** shows Furrow.
**Wet tracks** shows Silt. **Fallow** keeps those wheel ruts and changes
the field surface. These are held Unreal staging views. The new pair
uses the existing camera, plants, light and terrain from the Silt study.

## Why the broad stripes appeared

The field colour itself contained long strokes. In the original
Furrow recipe the coordinates along a pass were scaled by 0.038 for
one layer and 0.075 for another. That stretched small variations along
much of the field. Stubble now breaks up sooner in the idle strips.
Exposed earth changes the grass and soil mix and roughness. A few
interrupted pairs of old wheel marks still follow the working direction.

Only fallow strips 3, 7, 11, 16 and 20 are eligible. The change fades
at the soft outline and on painted verges. It excludes every nonzero
wear and puddle pixel. The full 4096 × 4096 comparison against Silt
on main e6ccd374 changed 1,141,085 colour pixels, 1,118,969 roughness
values and 1,142,484 soil values. The moisture channel stayed identical.
The recipe updates two existing texture inputs. There is no new mesh,
shader, simulation rule or physical rut.

The assessment is local to the west lane. At 150 m the small paired
marks give a direction to the field. They still end before a clear turn.
At 40 m the exposed soil is soft and some tufts stand out sharply.
The maps have four samples per metre. In a 10 m patch near (378,776)
one colour sample projects to roughly 9–11 pixels horizontally in the
1920 × 1080 capture. The detail scans add grain over this broad colour.
The shoulder, hedge, soil contact and other crops need separate work.

## Reproduce

Use the private Organic and Silt deliveries. From the source worktree,
set `$court` to the absolute path of the main checkout's `Saved/Court`.
Use an unused output path.

```powershell
python -B tools/art/court/fallow.py "$court/Organic" "$court/Silt916Kit" data/maps/brodek_vale/map.json "$court/FallowTrial"
python -B -m unittest discover -s tools/art/court -p test_fallow.py
```

The [recipe](fallow_recipe.json) records the Windows bake environment
and LF-normalised source hashes. For identical replay verify
`Saved/Court/Fallow916Kit/ground.json` and both PNGs with
`silt_inputs.textures` against [the issued record](fallow_release.json).
Check the matching Vale map as in [the study](fallow_study.py).
A different encoder or floating-point implementation may change bytes.

Follow the [Silt stage setup](SILT.md) using a fresh disposable UE 5.8
project and the shared editor lock with its 60 s gap. Use
`fallow_study.record(root, folder, dest)` with Path arguments for the
study root, the issued Fallow folder and a new capture directory.
Repeat with `reopen=True` and a second output path. The stage compares
Silt, Fallow, then Silt again on the same 2 m target grade. The game
uses a finer terrain grid. Live camera checks, traffic, vehicle contact,
sun and overcast, performance and PO acceptance are outstanding.
