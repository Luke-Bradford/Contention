# Appearance trials in private Battle

## How the checks work

[Claude's appearance build](../../../docs/art/claude-brief.md) passes a
stable set of numbers to each placed model. The visual seed uses the map ID
and the placement ID. Each choice has a separate BLAKE2s draw. The
[material](pigment.ush) uses the first six values in this order.

| Slot | Meaning | What it changes |
|---|---|---|
| 0 | Paint family | Buff, green earth, iron oxide, slate, chalk or grey ochre |
| 1 | Tone | Reflectance within the family |
| 2 | Contrast | Lower coat, sill and opening surrounds |
| 3 | Soil | Dust strength and the colour of the earlier coat |
| 4 | Damp | Moss and salt on the surveyed leak paths |
| 5 | Fade | Chalkiness and erosion at the edge of exposed render |

Slot 6 remains available for fittings. No new windows, doors or collision
appear in this test. Changing colours alone leaves identical patches of
lost masonry. Keep the [separate wear maps](PATINA.md) available for
different repair layouts on the same geometry.

The two fixed comparisons calculate the six floats in Python and bind
them to the materials. **Static** uses each house's own values. **Swap**
exchanges the two sets. Both keep the actual map, texture files and
models intact. **Live** reads directly from the components. A model
without placement data falls back to the surveyed colours.

## Resolution survey

Only six packed textures changed. All figures below come from the same
1920 × 1080 schedule, at scalability 2, with texture streaming disabled.
Unreal reports the resident size of these six resources via ListTextures.
Editor packages contain source data and metadata. Neither value predicts
the size of a cooked build.

| Width | Six editor files | Resident | Pixels above 22 at 40 / 90 / 150 m | Above 22 in the brick sample |
|---|---:|---:|---:|---:|
| 4096 | 29.53 MiB | 42.875 MiB | Reference | Reference |
| 2048 | 9.02 MiB | 10.875 MiB | 1 / 1 / 1 | 32,969 |
| 1024 | 2.56 MiB | 2.875 MiB | 10 / 1 / 0 | 84,586 |

The three intact game views included 41,847, 7,952 and 3,864 selected
wall pixels. The region came from the full-size finish pair. The close
crop includes 654,156 pixels by the red door. Going down to 1024 made
the broken edge ripple and created horizontal bands on the exposed
brick. Even at 2048, that crop gained 23% in adjacent pixel contrast.
Use **Mixed** for the shared material. Keep the two Coat textures
(the exposed brick and losses) at 4096 × 2048. The two Rain and two
Patina textures use 2048 × 1024. The mixed set used 18.875 MiB
in Live, down 56% from the reference. The close sample had 2.1% more
edge contrast than Full. Live also changes the paint, so this last
comparison includes both changes. This test covers only two houses.

## Rendered checks

The frame from the corner changed by 463,737 pixels when the two
addresses exchanged values. Changes at 40, 90 and 150 m totalled
41,382, 7,837 and 3,696 pixels respectively. The control shop had
zero pixels over the 22-level threshold. In all 33 comparisons against
the independently calculated reference, at most 24 pixels per view
crossed the same threshold.

The first house drew five staged models, went back to the opened wall
and reset to intact. In the 98 × 45 patch below the letterbox, the live
finish changed by 1.05 to 1.37 display levels per channel on average
across light damage, opened wall and reset. Shifting the same reference
by 24 pixels changed it by 12.11 to 12.38. This checks the alignment of
the surviving surface. The missing wall is an authored model switch.
Generated fallback surfaces, actual save loading and local damage still
need separate integration work.

## Infantry in the same build

Battle assigned appearances to 112 people on foot in the slice scenario.
The private house copy had no imported kit packages under
`/Game/Units/Kits`. Its log recorded four plain fallbacks despite
the roster assignments. The independent infantry copy uses the same
map and modules, with the tested outfits and four pack assets installed.
The Kit slot on each revised body uses the material with both Cut and
Weather parameters. The other roles keep their original materials.

| Faction | Standard | Extra luggage | People |
|---|---:|---|---:|
| ADC | 20 | 19 bedrolls and 19 dry bags | 58 |
| EDP | 18 | 18 panniers and 18 folded wraps | 54 |

This counts the assignments. The log also records all four package
loads. It does not verify all 74 attachments in every pose. These are
the existing bodies for a runtime check. Luke's review of the
[replacement designs](INFANTRY.md) is still open.

The initial assignment and the rebuilt slice both returned fingerprint
`bfeca5e4c8321303` in Uniform, Personal and Repeat. The three 15-view
runs use a fixed 30 Hz step. Comparing Personal to Repeat, no pixel at
40 or 90 m differed by more than 22 levels on any colour channel, with
or without the team overlay. Switching personal looks off changed
116 to 1,794 pixels in those views. The close group views changed by
32,016 pixels for ADC and 10,474 for EDP, against 5 and 112 on repeat.

The original EDP group showed a bright pack in both modes. The
[uniform check](TWILL.md) traced it to the first role. The
[two-role comparison](SATCHEL.md) now includes the second pack.
ADC still shows nearly identical kneeling poses.
Check all roles in motion and on actual save/load.
The original pose study and this runtime trial use separate levels and
asset copies.

## Timing

Under the same uncapped private Battle settings, the median wall times
per frame in milliseconds were as follows.

| Camera | Original full-size finish | Live mixed finish |
|---|---:|---:|
| 40 m | 17.140 | 17.181 |
| 90 m | 16.924 | 16.464 |
| 150 m | 14.883 | 14.868 |
| Corner | 19.358 | 19.397 |

The two complete runs averaged 57.6 and 57.7 fps. All four pairs of
three-sample ranges overlap. The lower texture residency is measurable.
The trial shows no clear speed change. It combines resolution and
shader changes on two buildings. It also includes background CPU file
verification during parts of the runs. Repeat on a quiet cooked build
before extrapolating. The first reference run logged a Concert plugin
initialisation error and was excluded. Both replacements exited cleanly.

The camera checks, images and logged texture sizes refer to build
`b012d28` in independent copies. See the [live clothing review](SATCHEL.md)
for the current infantry comparisons and checks.

## Reproduce locally

Keep all work under the independent trial root in `Saved/Court/Field`.
These scripts require the retained #862 build and matching editor. The
[archive](wash_runtime.py) pins the module list, scenario files and
capture launcher. The private renderer settings stay fixed. Work from the
main checkout using PowerShell 7. Create each copy once. Check the
editor lock before running an import, capture or timing pass.

1. Use [Patina](PATINA.md) for the source packages. Run
   `python tools/art/court/wash_bake.py Half Quarter`. Each reduced mask
   averages independent linear channels. The fourth channel stores
   paint height. Multiplying the other channels by it loses data.
2. For Full, FullOther, Half and Quarter run
   `python tools/art/court/wash_project.py $mode --create --pin`.
   For the two reduced sizes only run
   `./tools/art/court/wash_stage.ps1 -Mode $mode`.
   Run `./tools/art/court/wash.ps1 -Mode $mode` for each. The full
   versions define the sampling area independently of the small masks.
   Run `python tools/art/court/wash_check.py $mode --full` for each
   reduced size. Quality measurements use the same 33 cameras and
   an unaffected shop. The material contrast calculation uses a
   22-level threshold in the largest display channel.
3. For Live, Static and Swap run
   `python tools/art/court/pigment_project.py $mode --create --stage $size`
   followed by the same stage and capture launchers as above.
   Use `$size="Mixed"`. Keep the chosen size identical across all three. Run
   `python tools/art/court/pigment_check.py --full`.
4. For infantry, run `python tools/art/court/wardrobe_project.py --create`
   then `./tools/art/court/wardrobe_stage.ps1`. The two
   [outfits](CUFF.md) take Cut and Weather through their Kit material.
   The four fitted packs have independent copies under the game's kit paths.
   Run `./tools/art/court/wardrobe.ps1 -Mode $mode` for Uniform,
   Personal and Repeat. Each run rebuilds the slice after the appearance
   switch. Use `python tools/art/court/wardrobe_check.py --full`.
5. Inspect the results before running
   `python tools/art/court/placement_gallery.py`. This replaces existing
   comparisons in [the single local review](PROOF.md).
6. To sample uncapped wall time, run
   `./tools/art/court/wash_perf.ps1 -Mode $mode` and
   `python tools/art/court/wash_perf.py $mode`. Each of three passes
   measures six seconds at each view after settling. Keep other graphics
   work idle. Full and the chosen reduced size isolate resolution. Live
   also changes the shader. Check texture residency separately from frame time.
