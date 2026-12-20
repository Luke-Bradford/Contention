# Wet wheel marks · Brodek Vale · 20 Dec 2026 · #916

On the art machine open `Saved/Art/index.html`, choose **More studies**
then **Tracks and fallow** (or **Wet tracks** on a Silt-only install),
or append `?ruts`. Compare **Original** and **Wet tracks**
at 40 m and 150 m. **Back to west lane** keeps the height. This pair
isolates the two ground maps in Unreal staging. Both views have the same
light, plants, fixed tank and underlying surface. There is no battle
traffic layer or incoming shot.

## What changed

The ten wet spots reported along the west lane are on or near the
wheel lines. Nine have no blue puddle paint within a metre. The old
bake also drew wear in groups of straight strokes of different widths.
Changing only the puddle paint would leave abrupt ends in the wear.

`silt.py` measures distance to each bent wheel path and to the middle
of each track. This lets the dark cut narrow and fade while a lighter
rim, displaced earth and grass remain. Roughness drops in the hollows.
The original wear mask bounds the change. The blend is zero within
3 m of the road centre and fades in over the next 70 cm.

On the Vale map from main 0df95ee9 there are 24 tracks. Comparing
all 4096 × 4096 pixels with Furrow, 163,450 change colour, 159,218
change roughness and 160,618 change exposed soil. None change outside
the wear mask. The moisture channel is identical to Furrow. This leaves
the separate Organic moisture question in #1263 open. The cuts are
shaded on the existing ground. They have no physical depth.

## Rebuild and check

Use the two private deliveries under the main checkout. From the root
of the source worktree, set `$court` to the absolute path of that
shared private folder. Use a fresh output name. A failed write leaves
the requested name free for another attempt.

```
python tools/art/court/silt.py "$court/Organic" "$court/Furrow916Kit" data/maps/brodek_vale/map.json "$court/SiltTrial"
python -m unittest discover -s tools/art/court -p test_silt.py
```

The private release contains `ground.json` and the two PNGs named in
`silt_release.json`. Check both packages with `silt_inputs.pair` against
the recorded hashes. The map comes from the worktree specified by
`CONTENTION_REPO` in the editor, or by the `repo` keyword in Python.
The default in Python is the checkout containing `silt_inputs.py`.

The hashes identify the reviewed Windows files. Floating-point maths
in the shared wheel path and different image encoders can change a
fresh bake on another machine. Use the issued files for exact replay.
`silt_recipe.json` records the rebuild environment and LF-normalised
hashes of the generator with its parameters, the common ground and
path functions, and the input and output release records. The map pin
keeps the line endings of the matching Furrow source. The edge pin
comes directly from the verified Organic record.

The four viewer WebPs stay private. The local publisher checks their
bytes against the gallery pins. Public CI can check the loader with
fixtures and the recipe against git. It has no private captures.

Keep earlier deliveries intact. The Unreal lane can use the #1234
variant path with tag `Silt` after this check. The importer has a
built-in release record for Furrow only.

## Reproduce the staging pair

Use a new study directory under `Saved/Court` next to the kits.
Prepare a physical Reload project inside it with the Vale ground
material from #1264 and its parameters, terrain textures, Bough,
the Ardent hull and turret with their materials, and the Wattle,
Reed and Alder install files. Build `Shoulder` with the
`reed_field.py` command in [REED.md](REED.md) using Furrow in both
conditions. Keep `Gun916Kit` alongside the study for its verge plants.
The Gun material overlay would cover the comparison and stays off.

Follow the shared editor lock with at least 60 seconds clear between
runs. Set `CONTENTION_REPO` to the source checkout. In the disposable
project use the rendering commandlet with both art and Unreal Python
paths, SM6 and texture streaming off. Pass absolute Paths to
`silt_study.record(study, kit, new_output)` with `kit` pointing to
`Silt916Kit`. Reopen in a second run with fresh output and
`reopen=True`. Each pass renders Furrow, Silt and a return to Furrow.
Check the west and east 40 m views as well as the central pair and
reverse angle. The study uses the target grade. Battle terrain joins,
visibility through live grass, wet reflections, cost and PO acceptance
remain open.
