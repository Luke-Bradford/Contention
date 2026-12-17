# Three truck cover replacements for Vale · 16 December 2026

The private gallery at `Saved/Art/index.html` opens on **Latest → Truck
fire**. The [film](COOLING.md) shows the original 23-pose Blender
sequence. **Burning** and **Cold wreck** show where to look. This
handoff extracts three static mesh states from that study. The private
reimport tests leave the film unchanged. No Unreal import has run.

## Use with the Motorpool truck

The six FBXs, six sidecars and manifest are in
`Saved/Court/Organic/Canopy/Kit`. Verify the [selection](canopy.json)
before import. Pair these with the existing Motorpool `adc_logistics`
truck, axles and the separate Bodywork cab. Each mesh replaces only
**Cargo cover**, including its straps and the exposed support hoops.
Use exactly one cover at the vehicle pivot. The export basis is metres,
front −Y and Z up, as for the Bodywork frame.

| Cover state | Detail triangles | Distant triangles | Visible change |
| --- | ---: | ---: | --- |
| scorched | 5,710 | 1,394 | The forward edge sags, chars and opens near the cab. |
| open | 4,127 | 988 | A wider tear exposes the front of the bed and bent supports. |
| spent | 1,801 | 395 | Only torn remnants and a deformed frame remain over the bed. |

The suffix `_far` selects the simplified version. Use the original
intact cover until the simulation indicates damage to this area. A lost
door or a stopped vehicle alone does not justify a burnt cover. Never
trigger these states from elapsed film time. The cab, bed, tyre and
road shading in the film are separate from the cover. The static meshes
carry no fire, audio, collision, visibility or gameplay changes.

There is one two-sided material slot, `HaulCover`. Keep UV0 on the
existing haul texture. Import the linear corner colour `Finish`.
Use its alpha to blend from the haul base colour at zero to the linear
vertex RGB at one. Keep the surface opaque. The openings are
real holes. Check the narrow supports against the road. White hoops
mean that the vertex layer or its binding is missing.

## Evidence

In CPU Blender, reimport each file and compare positions, UVs and
colours at every corner. At 40 m replace the staged cover and hide the
original hoops. Repeat at 150 m with the distant meshes. Use the same
camera, truck pose, reflected light and surrounding street as the
source passes. Measure before adding smoke or gas. The reimport check
compares pixels above the load bed rails by reconstructing the first
visible surface from depth. This includes nearby surfaces in that
small volume. It does not measure a player's recognition of damage.

The [results](canopy_views.json) give silhouette intersection over
union, the fraction of that union within 10 cm of the original camera
depth, and the mean absolute channel change in the rendered RGB. Worst
overlap was 99.63% at 40 m and 91.55% at 150 m. The latter is the spent
cover, with 134 pixels in the reimported mask. Fine bars can disappear
at distance. Keep the loss of canvas legible. Check the material and
level transition in battle with smoke off, then on. Measure the full
vehicle and street load before setting any runtime budget.

## Reproduce privately

Use the same checkout layout and tool versions as [the film](COOLING.md).
From the repository root, inspect the pinned kit with

```powershell
$a = 'tools/art/court'
$r = 'Saved/Court/Organic/Canopy'
python -B "$a/canopy_record.py" "$r/Kit"
python -B "$a/canopy_view.py" verify $r
```

For a fresh candidate use an empty sibling directory and keep the current
Kit intact. Generate it from the original yard and compare the six files
and manifest before selecting any new hashes. FBX bytes can differ on a
fresh export. Record a reviewed selection in `canopy.json` before opening
the reimport stage. Run both views with that selection.

```powershell
$v = $a
$s = $a
$b = $a
$r = 'Saved/Court/Organic/CanopyCandidate'
New-Item -ItemType Directory -Path $r -ErrorAction Stop
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$a/canopy_bake.py" -- Saved/Court $v "$r/Proof"
```

After selecting the new manifest, run

```powershell
foreach ($h in 40,150) {
    blender -b -t 15 --factory-startup --disable-autoexec --python-exit-code 1 -P "$a/canopy_stage.py" -- Saved/Court $v $s $b "$r/Proof" "$r/check$h" $h
    if ($LASTEXITCODE) { throw 'Reimport failed' }
}
python -B "$a/canopy_view.py" candidate $r
```

Compare all six renders to the source passes. Keep the measured record
and selected mesh hashes together. A private copy in a fresh `Kit`
directory must pass the two verification commands before handoff.
