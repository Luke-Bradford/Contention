# Fuel reaching the road · #907 and #916

The [earlier study](RUNOFF.md) has one painted location. This kit
solves a new footprint at a stopped vehicle's leak. On level pavement
it gathers around the release. On a grade, shallow channels carry
it downhill. The thicker areas stay glossy. Small flames can rise
from the wet film and lean in the wind. When heat goes to zero the
presenter can retain a matte, darkened residue.

This is presentation work. Nothing in this kit detects fuel loss,
authorises ignition, spreads damage, changes sight or obstructs movement.
The heat field is animated from [Hull907](HULL_FIRE.md). The spill's
shape and wetting times come from the surface and event. The method
doesn't model moving leaks, splashing, drains or interaction between
pools. Smoke and lighting still belong to the wreck.

## Unreal trial

Use the private `Saved/Court/Spill907` delivery. Check the four
[SHA-256 values](spill_release.json) and overlay its Install/Content
preserving paths. Reuse the [Rim904](rim_release.json) receiver grid
and the [Hull907](hull_fire_release.json) gas field and their dependencies.
Set material overrides on the instance components. Leave the shared
mesh's material alone.

1. Admit a mark only for a visible stationary wreck with a supported
   leak point and road contact. Use an observed damaged opening and
   project the release onto the drawn road below it. The test uses
   a torn door for a known origin. A missing door alone does not
   establish fuel loss. No leak or no valid grade means no mark.
   Associate it with the wreck's recorded visibility, clock and seed.
   Don't infer the side from the camera or add the effect to every kill.
2. Call [CourtSpill::fit](spill.h) once per release with a free slot
   0–63, world XY in cm (+Y south), visual load 0.05–1 and the event
   seed. The callback returns drawn road Z in cm at 841 vertices
   on a 25 cm grid, or NaN for unsupported vertices. Mask the footprint
   of obstructions, water, soft ground and unsupported structures,
   including narrow gaps that the grid would miss. Keep the source
   outside the blocked cells. The receiver must match the [Rim
   grid](RIM.md) origin, spacing and diagonal. Reject other meshes.
   The fitter excludes quads touching a void and rejects a height
   span over 200 cm. A failed fit clears its output. Omit both draws.
3. Upload the returned RGBA8 tile once, before exposing the slot.
   Both materials share one linear, uncompressed, bilinear, clamp,
   unmipped 1024² texture bound as `SpillAtlas` on two dynamic material
   instances. Use 128² tiles at (128 × (slot % 8), 128 × (slot / 8))
   with integer division. Convert RGBA to BGRA on upload if the native
   format requires it. The red channel is coverage. Green and blue
   hold first arrival and pooled depth multiplied by coverage. Alpha
   is height. Keep the slot until the mark retires. Clear stale draws
   before overwriting a tile. Don't re-solve for camera changes.
4. Use two unrotated movable instanced components with nine custom
   floats each, collision, navigation and shadow casting off. Apply
   `/Game/Bench/Court/Spill/M_Spill` to `/Game/Bench/Court/Rim/SM_Rim`
   at the returned XYZ with unit scale and world position offset
   enabled. Apply `M_SpillFire` from the same Spill folder to an
   engine 100 cm cube at the same XY and Draw.fireZ with scale
   (9, 9, Draw.height/100). Skip the cube once heat is zero.
5. Call `CourtSpill::pose` with seconds since release, current approved
   pool heat and retained scorch in [0,1], and downwind XY displacement
   per metre of rise. Lean is capped at 0.58. On success set both
   instances from Draw.data in [slot order](spill_shader.py). On
   failure hide both. Apply heat only if the host admits a burning
   spill. Keep heat zero on a cold leak. Increase scorch only with
   recorded burning and keep its value after extinction. Reapply the
   same inputs on replay or return to view. Refit or retire affected
   marks if the road changes. A refit can change the flow path.
   Leave hull fire and the existing sound event on their own clocks.

The solver takes 72 limited, simultaneous transfers over a local
6.25 cm lattice. The feed lasts 30 steps. The 5.4 s spread is an art
clock. A thin retained layer and sub-grid roughness break the edge.
The wet front softens over 0.23 s. A separate ramp delays flame at
a newly wetted sample. Each pixel uses the surface profile and the
opaque depth cutoff. The solver can route around a sampled barrier.
The rising gas cannot physically collide with a wall.

## Recheck

Build `test_spill.cpp` in C++20 mode and run it without arguments.
The [public tests](../test_spill.py) also check the release and slot
order. For the private fixture, use a new output directory.

```text
python -B tools/art/court/spill_fixture.py <test_spill executable> <pinned Vale grade.rg32f> <fixture>
```

Copy `Hull907/hull_light.json` into the fixture. In a blank private
UE 5.8 SM6 project use the same plugins and offscreen settings as
[the gun tests](MUZZLE.md). Include the Rim and HullFire dependencies
above, `Roof1035` smoke slices and volume, `Char907` door kit, and
Vale's M_Vale_Metalling with its road textures. Add tools/art/court to
Python's module path. Use pathlib Paths below. For a rebuild omit
the three Spill packages, call `spill_import.run(bake)` with the
Spill907/Bake directory and reopen. Otherwise copy the tested packages.
Observe the shared editor lock and 60 s gap on each turn.

```python
import spill_import
import spill_gpu
spill_import.run(bake, verify=True)
spill_gpu.run(fixture)
spill_gpu.run(fixture, timing=True)
```

Use a fresh project copy for the check. It imports a private test atlas.
Keep that atlas out of the delivery. Check the log for shader errors.

## Measurements on 18 December 2026

Private UE 5.8 on an RTX 2080 Ti, with the four pinned files copied
into a fresh project. No battle verdict.

- Tested five flat patterns, opposite 4% grades and six full-weight
  height patches sampled from the Vale fixture used for #1081. The
  six exercise relief under a road material. They do not establish
  where asphalt exists on the map. The largest measured vertex
  reconstruction error was 0.358 cm. In a separate overhead depth
  readback, changed pixels were 0.25–1.25 cm above the surface.
  The two reversed grades shifted the centre of the changed pixels
  by +42.03 and −41.66 pixels in a 320 × 256 crop.
- At game pixel scale on a level road, an ADC light wreck with the
  right front panel gone retained a visible surface change at both
  40 and 150 m. The absolute red-channel change on ignition at
  0.82 s was 7.7% and 7.5% of the same comparison at 6.5 s.
  Wet, burning and cold responses differed. Wet and cold readbacks
  repeated after seeking. The reset, dry hot input, blocked view
  and duplicate pattern at a row boundary passed. Player recognition of the
  damage state still needs a live check.
- At 1920 × 1080, five separate flat spills with both materials
  visible over five burning light vehicles added 0.209–0.263 ms at
  40 m and 0.051–0.103 ms at 150 m. These are two medians per height,
  each over 34 comparisons with the spill components hidden. Hull
  fire and smoke remained on. Values include synchronous pixel
  readback. The textures and instances were already populated.
  Measure solve time, real road queries, uploads, culling, moving
  camera and simultaneous ignition in the battle before budgeting.
