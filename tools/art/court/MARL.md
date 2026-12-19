# The field entrance

19 December 2026 · #916 · Unreal staging

The [pasture comparison](PASTURE.md) at `Saved/Art/index.html?trees`
also shows the [short plates](SPUR.md). The original terrain comparison
below is reproducible from the source.

| Choice | What it tests |
| --- | --- |
| Before | Earlier Ardent strip under the same camera and lights |
| Now | Same intact tank, new ground and planting |
| Hit | Fixed ammunition event, released panel and lifted turret |
| Wreck | Surviving paint, dirt at the turret landing and fire through the ring |
| Fallen | Separate end pose of the oak left of the entrance |

The incoming shot, turret flight, lamp and tree pose are
authored here. Plate contact and settling are solved against a sampled
surface. The light pool, projectile outcome, dynamic tree fall, navigation
and cover in Vale belong to the game. Read [ARDENT.md](ARDENT.md) for
the contact inputs and [COAL.md](COAL.md) for the three volume materials.

The gallery is local. The current ten WebPs live in `Saved/Art/playback`.
Only sources and hashes go in git. The publisher omits missing or
changed files. With Playwright and its Chromium browser installed,
run `node tools/art/court/check_marl_gallery.cjs Saved/Art/index.html`
to test the page, the explicit smoke link and fallback when part or all
of the field set is missing from the published list.

## What carries over

- Give each land use its own direction. The harvest turns into the
  headland. A tractor approach crosses a filled section of ditch.
  The two old wheel cuts vary in depth and dampness along the lane.
  A single 20 cm pitch breaks up in wet mud behind the tank. The base
  tread and earlier Ardent grating are disabled in this variant.
- Sample the ground triangles under each root and under both ends of
  loose litter. Short grass at the wheel track gives way to leaning
  tufts beside the bank. Keep the surrounding tuft roots outside the landing.
  The small pressed patch uses the known trajectory of this study.
- Reserve a test oak, then thin close centres within each layer.
  `marl_field.spaced` checks adjacent buckets across cell boundaries.
  The private strip uses 4.1 m between trees, 1.15 m between shrubs and
  0.235 m between low plants. These are example distances. Keep all
  sim trees, cover and line of sight authoritative in the battle.
- The test strip has an analytic rise and a wet hollow. At (−40, −43)
  and (14, 25) metres relative to the vehicle origin the height function
  gives +7.35 and −2.72 m. Do not copy this geometry, seed or the local
  material coordinates onto a gameplay map. Use the real field boundary,
  elevation, vehicle poses and wheel history. The brief flags the possible
  sightline change for design.
- The comparison holds the sun direction, fills, fog, 50° horizontal FOV
  and manual exposure constant. It uses a stronger local firelight in both
  versions than the exposure test. A slower spread of charring on the new
  wreck leaves some paint away from the opening. This is an approximation
  of the previous livery. The tank mesh is unchanged.

## Wheel visibility

A separate 18 m and 40 m control hid just the mounted plates for the
intact pose. That exposed seven distinct road wheels on the near side.
The hub band in the Steel driving mesh is around 52 cm above ground.
The apron hangs down to 75 cm, almost directly across the view of the
hubs at the 40 m pitch of 42.18°. The lower skirt edge also repeats on
all seven seats per side. Keep this open for an armour revision. Try
shorter, individually bent rubber returns with the matching supports,
then repeat the strike, gap, loose contact and settling tests. Keep
the released collision surfaces and render meshes paired.

## Reproduce on a private stage

Use the physical Reload project from the Coal test. Keep the editor
lock and the 60 second gap. Use a fresh output folder per run.

1. Recreate the original Ardent trace for Before. From the Court Python
   directory run the following for the new grid with a fresh output path.

   ```python
   from pathlib import Path
   import ardent_ground
   import marl_field

   ardent_ground.write(Path("../../../Saved/Court/marl.raw"), strip=marl_field.surface)
   ```

2. Run the same Ardent trace executable with the Steel mesh directory,
   Ardent kit, new grid and a new trace directory. The impact under the
   plate stayed fixed here. Three strong contacts survived coalescing,
   at ticks 71, 90 and 183. The last impulse changed with the ground.
3. In separate Unreal runs use `marl_study.record(root, dest, trace)`.
   Pass `before=True` and the old trace for the control, no flag and the
   new trace for the candidate, then `fallen=True` and the new trace for
   the fallen oak. Export frames 0, 41 and 160 for the comparison. The
   control and the fallen tree use frame 0. Each pose settles for five draws.
   The local WebPs use ffmpeg libwebp quality 85 and the original full
   1920 × 1080 framing, stripping surplus bytes with `brew_encode.frame_bytes`.

## Cost and limits

The earlier layout used 7,447,844 triangles in Bough trees, shrubs and
grass. A dense version reached 10,316,123. The retained layout uses
7,255,170 in 173 trees, 1,566 shrubs and 13,216 grass instances. These
sums use the source counts in `bough_release.json` before culling.
They exclude weeds (888 earlier, 588 now), loose litter, procedural
tufts, the ground and all vehicles and effects.

Separate commandlet runs at 1920 × 1080. Each entry is median ms for
the Python draw, scene capture and a synchronous pixel read over 40
draws after 12 warm-up draws with that pose. No GPU isolation or
streaming test. The variation is large enough to obscure small changes.

| Pose | Earlier | Dense trial | Final |
| --- | ---: | ---: | ---: |
| 150 m intact | 9.127 | 10.078 | 8.739 |
| 150 m burning | 11.700 | 13.105 | 12.635 |
| 40 m intact | 9.188 | 9.271 | 8.300 |
| 40 m burning | 11.895 | 12.861 | 11.814 |

The dense run also predates the final track and gate adjustments.
Before consolidating the tread marks the same layout measured 9.396,
11.695, 8.557 and 12.058 ms in table order. Rerun at battle scale to
check the apparent 150 m burning increase.
The numbers compare entire scenes and do not isolate a vegetation cost.

The meadow still reads too smooth in the distance. Repeated skirt blocks,
the dark wheels, the regular rut edges and the detached turret's level landing
remain visible. Check real motion, sightlines, track history, exposure
transitions and the live cost in Vale. Visual acceptance remains open.
