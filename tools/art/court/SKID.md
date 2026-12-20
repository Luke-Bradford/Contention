# Loose plate strikes on ground

20 December 2026 · #916 · Spur handoff for the Unreal lane

The battle currently counts plate contacts. The older private film
approximated a scrape direction from the panel hinge. The new mark
starts at the solver's loaded support and follows the incoming velocity
there, including spin. Soil gets a torn lip, crushed stems and a dark
cut. On paving the rub is narrower and interrupted by light chips.
Wetness changes the value and roughness. There is no new game damage,
terrain deformation, collision, fire or sound decision.

## Install in the battle

1. Check the private material against [the pin](skid_release.json).
   The staged install root is `Saved/Court/Skid916Kit/Install`.
   The object is `/Game/Bench/Court/Skid/M_PlateScuff`. It needs no
   other assets. The existing [Spur](SPUR.md) and Ardent kits stay
   unchanged. Missing material means skip these marks.
2. Include [plate_scuff.h](plate_scuff.h). Keep one
   `CourtDoor::Scuff::Trail` and an integer tick on each loose piece.
   Reset both at release. In `ContentionPlates.cpp`, increment the
   tick for each 120 Hz step, even in air. Immediately after
   `P.Body.tick(Sample, &Strike)`, before clearing the piece, use
   `Strike` to emit the patch. The rest callback has lost the impact
   velocity and point. Use a stable cosmetic seed per released plate.
3. Classify the visible contact point on the drawn ground. Supply
   `Receiver::soil` or `Receiver::paving` with wetness in [0,1].
   Use `Receiver::none` on water, missing ground, unsupported surfaces
   or unknown material. Use the same centimetre coordinate space for
   `Strike` and the terrain height callback. Return a nonfinite height
   on missing triangles. Reject the entire mark if it crosses a drop.
   Limit to pieces the viewer can see. Respect reveal and retirement
   rules for persistent evidence.

```cpp
// Reuse one scratch buffer across contacts. Copy faces before reuse.
CourtDoor::Scuff::Patch patch;
if (strike.impulse>75 && trail.record(tick, strike, surface, wetness, seed, heightCm, patch))
{
    for (int i=0; i<patch.count; ++i)
    {
        const auto& face = patch.faces[i];
        // Copy a,b,c and their geometric normal. Emit indices 0,2,1 for UE.
        // Pack RGB and roughness into linear FColor RGBA, no sRGB transfer.
    }
}
```

4. Subtract the batch origin once. Use the normal of
   `(b-a) cross (c-a)` at all three vertices. Share an opaque mesh
   section per visible ground batch, no collision or shadow casting.
   Update changed sections on new contact or eviction only. Do not
   replay flight to redraw a mark. The test uses separate sections
   to isolate each strike. It does not measure production batching.
5. Retain at most three patches per plate. Ignore weak contacts
   and impulses within 12 ticks of the last accepted one. Keep a
   bounded pool and retire marks with the owning evidence. One piece
   can contribute at most 276 triangles. Each current patch is 92
   triangles, 123 height evaluations and 9,992 bytes of reusable
   scratch on MSVC x64. A simple plane averaged about 1 microsecond
   per patch over four 20,000-patch trials with /O2. Terrain lookup,
   mesh upload, game frame and GPU costs remain to be measured.

## Reproduce

Run the public tests with a C++20 compiler on PATH.

```powershell
python -B -m unittest discover -s tools/art -p test_ardent_contact.py
```

For the private comparison use a physical empty Reload project
with Spur, [Pasture](PASTURE.md), Coal and their dependencies.
Compile the Spur version of `ardent_trace.cpp` as in SPUR.md and
append `--scuffs` after the fresh trace directory. The optional
`scuffs.txt` contains one face per row with the release-relative
tick, three world positions in cm, linear colour and roughness.

Run `skid_import.run(root)` once in this private project. In a second
locked commandlet after the continuous 60-second gap run
`skid_study.record(root, root/"comparison", root/"trace")`.
Use absolute Path objects. Compare bare and contact at each height.
Both passes rewarm the same scene. The only switch is mark visibility.

The original contact and flight files matched byte for byte. The first
cut is about 53 by 99 cm in world XY. A second contact at tick 80 is
suppressed. The next two cuts measure about 52 by 53 and 32 by 47 cm.
Ticks 78, 117 and 163 correspond to the existing plate guide cues.
First visible frames are 45, 55 and 66 at 30 Hz. Frame 44 is a control.
Check a fast camera return, overlapping hits and elevation changes in
Vale before making any claims about game cost or visibility.
