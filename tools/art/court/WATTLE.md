# Laid hedges beside the tank · #916 · 20 Dec 2026

The seven two-metre sections keep Vale's existing `hedge_0` through
`hedge_6` choices. They reuse the earlier [Thorn](vale_thorn.py)
stools, leafy tips and ground tufts. Laid stems carry low sprays
between stools. Bent straw breaks up the grass line. Each section
leans around a weaker patch, leaving the originals' peak heights.
The copper and evergreen sections have different lower leaf tones.

Removing a cell removes the whole plant, including its grass.
`hedge_cut_0` through `hedge_cut_2` retain Thorn's broken shoots.
The first two add low heaped earth and pressed straw on opposite
ends. The third leaves the centre clear of extra soil. Putting a pile
in every section made the gap look closed at 150 m. The game selects
by cell position, so the light patch can be anywhere in a run. The pieces
are cosmetic. They cannot change movement, cover, sight, targeting
or damage. This kit contains no opening animation or audio.

## Private installation

On the art machine the candidate is `Saved/Court/Wattle916Kit`.
Check `wattle_install.json` against the kit root. All eleven paths
are for a single trial. The material is the unchanged one-sided
`M_ValeThorn` with instancing enabled. The ten mesh names already
resolve in the game. The seven standing names are shared across
maps. Ask the Unreal lane to compare in a disposable build before
promoting anything or changing the asset set on other maps.

Do not overlay an active editor's Content folder. Use the Unreal
lane's normal asset flow. Keep meshes and textures out of git.
Existing ValeThorn and ValeBriar folders and hash records are
unchanged. FBX files and records sit alongside `Install`, with
the broken sections under `Cut`.

## Reproduce

- Run Blender in background with factory startup. Pass
  `--python tools/art/court/wattle.py -- <new output directory>`.
  It writes the two FBX sets, reopens each file and writes sidecars.
  Blender can change file metadata on export. Compare geometry,
  colour and bounds and review both manifests before repinning.
- To import the pinned delivery, use a separate physical UE 5.8
  Reload project under a study folder in `Saved/Court`. Copy the
  material into `Content/Environment/Dressing/Meshes`, leaving the ten
  target names empty. Use the shared editor lock and leave 60 seconds
  free between commandlets. Use the legacy FBX importer with
  `Interchange.FeatureFlags.Import.FBX=0`.
- Put `tools/art/court` and `tools/unreal` on the script path. With
  absolute pathlib paths call `wattle_import.install(study, kit)`.
  It checks the two sets and their sidecar records and FBX hashes before
  import. Each result must have the expected triangle count and
  reference the one shared material.
- For the optional comparison, include Course's ground and Bough
  dependencies, the original ADC hull and turret with their Run13
  materials and textures, and either set of hedge dependencies.
  The originals need the hedge, dry, holly and bark materials and
  the ScatteredLeaves009 and Ground054 roughness maps.
  Run `wattle_study.record(study, new_output, candidate=False)`
  on the control. Use `candidate=True` on a fresh launch with the kit.
  No house assets are needed for this comparison.

## What the comparison covers

`Saved/Art/index.html?hedges` has an identical camera, lane,
tank and lighting for Original, Standing and Cut at 40 and 150 m.
This is a private UE study of a straight 64 m row with a fixed
sequence of variants, offsets, width and height. It is not a
Vale replay. The three-cell opening is staged. No moving vehicle,
casualties or live engineer actions are shown.

| Study state | Full-detail triangles across the 32 cells | Slots per mesh |
|---|---:|---:|
| Original | 255,680 | 2 |
| Standing | 123,838 | 1 |
| Cut | 113,792 | 1 |

Each standing mesh has 3,807 to 3,888 triangles. Two cut meshes have
634 each and the lighter one has 346. The 51.6% reduction applies
to the standing row's source triangles only. Draws, memory,
overdraw and battle cost still need a matched live measurement. Check ends, gaps, gradients and
diagonal runs against the sim features. The underlying cell line
and the transition between species remain visible on a straight run.
The surrounding grass still looks undisturbed. Ground damage needs
an event-driven mark that follows the actual breach or vehicle path.
