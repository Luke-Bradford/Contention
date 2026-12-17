# A second fall through the same roof

**Brodek Vale · 16 December 2026 · Blender staging · #916**

Open **Latest → Watch roof collapse** in `Saved/Art/index.html`. At
150 m, play once without stopping. Look for the falling chimney and the
second loss at the corner. Pause at **Roof falls**, switch to 40 m and
play at quarter speed. The camera change keeps the same time.

**Old roof** and **Revised** isolate the first roof opening with the
same house, light, camera and lawn debris. Both leave out the moving
groups. **After fire** is a separate later still with the settled tiles
and the burn deposits. The film ends while the room is burning. The
street is already damaged at the start. Use **Junction under fire** in
the gallery for the wider exchange.

## What to judge

- At 40 m the old opening had an even orange border. The new one breaks
  across courses and exposes boarding, broken battens and the room. The
  gutter kinks at the break. The remaining tiles follow the sag in the
  roof. Compare the variation across a pitch with the private Slepotice
  oblique reference in HouseFire.
- At 150 m judge the change of outline and the dark room first. The
  individual tiles largely merge. The Drslavice aerial makes the
  simplified gardens, broad mottling and straight church wall in this
  staging scene particularly apparent. Those surroundings need work.
- Check the light through the opening on **Room fire**. The room and
  lower column use the existing #978 volume caches and lights. The upper
  curls use #985 density, a fixed sun and the recorded perspective.
  The additional curls blend after the view transform in clear air for
  these two locked views. They have no depth buffer or moving shadow.
  Moving cameras, overcast and low sun remain untested here.
- These are staged contacts and guide sounds. The room fire follows a
  chosen clock. It proves no ignition, material response, spread,
  visibility, structural stability or gameplay result. The tiles
  follow grouped trajectories to a debris bed above the room slab and
  can intersect other debris and wood. The standing structure changes
  in discrete steps. Only this order of damage on west_6 is authored.

## Handoff

Keep #975 and #978 in place. The additional 31 files under
`Saved/Court/Organic/Slate/{Kit,Fall,Rest}` total 16,995,315 bytes.
Use the matching records in this folder and validate with
`slate_verify.py`. No changes to the shared imported assets are required
for the offline review.

| Staging frame at 24 fps | Kit suffix | Near triangles | Far triangles | Visible change |
| --- | --- | ---: | ---: | --- |
| 0 | Pitch | 44,974 | 10,193 | Intact eastern pitch |
| 24 | BrokenBay | 52,352 | 12,847 | First opening below the eaves |
| 36 | Split | 66,792 | 16,099 | Release StackDrop once |
| 104 | Exposed | 75,692 | 18,485 | Keep the first debris and release CornerDrop once |
| 130 | Exposed | 75,692 | 18,485 | Room begins to burn in this take |

**Body.** Use one SM_Vale_west_6 body at its original plot transform.
The distance versions end in `_Far`. Preserve all ten slot names, linear
corner colour, original weather on UV2 and RoomWear on UV3. Use the
mask named in the sidecar, sampled linearly as data. The 512² textures
store dust in red, soot in green, ash in blue and constant alpha. Pitch
ignores all three. BrokenBay uses only red on the wall half of the
texture (Blender V below 0.5). Split uses red across both halves.
Exposed uses the larger red footprint. Only an actual burn history
should drive green and blue. See `slate_scene.finish` for the blend.
Omit thermal emission in the cold state and preserve the deposits.

**Falls.** Each event adds one ValeFracture mesh, with the final position
as the rest mesh. StackDrop contains 342 tiles and five chimney blocks
in 33 groups, CornerDrop another 82 tiles in 12 groups. Preserve the
Motion coordinates. The EXRs hold **signed local XYZ offsets in metres**
in RGB half floats with alpha one. Read data at level zero with point
sampling. The zero-based address in a top-down texture is
`floor(U * width), floor((1 - BlenderV) * height) + sample * rows_per_sample`.
Check the importer's V conversion once. Use full precision UVs and the
motion bounds. Convert offsets along the same axes as the mesh. Both
tables are 40 samples at 24 fps. Clamp at 39, then stop sampling.
A late arrival can use the resting state. Replaying the second event
must leave the first group where it settled. The listening guide
follows the same landing times and uses the pinned #802 cuts plus the
procedural #978 glass, timber and fire sounds.

**Distance option.** The review films keep the complete falling groups
even at rest. After the first fall try SplitRest_Far in place of the
settled StackDrop. During the second fall keep the first group visible.
After both settle use ExposedRest_Far alone in place of both groups.
Both static options use one slot and no displacement. Keep the near
version on inspection. The two RGBA16F tables occupy 1.5 MiB and the two
RGBA8 masks 2 MiB before mips and compression, shared for this house.

## Visibility and cost

The imported bodies passed six opening and wall probes apiece plus
6,788 roof probes away from the torn borders. Maximum position error
after replaying both exported tables was 1.97 mm rounded up. The
[visibility record](slate_cost.json) compares pixel centres in the
1920 by 1080 views against the opaque house and earlier fallen tiles.
The two active counts describe different moments. The final count
includes both groups. No smoke, surrounding scene, other debris,
lighting, shadows or anti-aliasing enters this check.

| Stage | Peak pixels on this fall at 40 / 150 m | Settled pixels at 150 m | Shared with static mesh | Lost / added | Triangles before / after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Split | 27,183 / 2,847 | 585 | 578 | 7 / 7 | 4,164 / 540 |
| Exposed | 7,142 / 713 | 824 | 812 | 12 / 7 | 5,148 / 768 |

Seven extra azimuths at 45° intervals changed at most 13 pixel centres
per view per settled state. Test the swap under motion and changing
light. The settled far body plus both groups drops from 23,633 to
19,253 triangles. That leaves a substantial building cost. The figures
exclude street, room effects and other debris. GPU time, batching,
overdraw, replay and battle-scale cost remain open in the
[art brief](../../../docs/art/claude-brief.md).

## Rebuild in staging

Use Blender 5.3, Python 3.12 or later, NumPy, Pillow, FFmpeg and ffprobe.
The scene also needs the private ValeOrganic scene, the previous house
and street deliveries, Room and Plume caches, Drift kit, #802 audio and
the scene inputs listed with #979, #980 and #985. Set `$blender` and
`$ffmpeg` to the executable paths. Run from the repository root
with a **fresh** private output tree. Keep reviewed releases intact. Blender exports can have
different hashes on a rebuild. Inspect candidates and select the
matching records before running the pinned checks.

```powershell
$c = "tools/art/court"
$r = "Saved/Court/Organic/Slate"
$drift = $c
$scene = @("Saved/Court", $drift, $c, $c)
$bg = @("-b", "-t", "20", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1")
New-Item -ItemType Directory -Path $r
& $blender @bg -P "$c/slate_bake.py" -- Saved/Court/Organic "$r/Kit"
& $blender @bg -P "$c/slate_motion.py" -- "$r/Fall"
& $blender @bg -P "$c/slate_rest.py" -- "$r/Fall" "$r/Rest"
python -B "$c/slate_verify.py" $r
foreach ($h in 40,150) {
    & $blender @bg -P "$c/slate_scene.py" -- @scene "$r/Kit" "$r/final$h" $h 16 cold split intact exposed fire previous
    $samples = if ($h -eq 40) { 8 } else { 10 }
    & $blender @bg -P "$c/slate_film.py" -- @scene "$r/movie$h" $h $samples GPU
    python -B "$c/slate_review.py" encode $r $drift $ffmpeg D:/Contention/work/802/wav $h
}
& $blender @bg -P "$c/slate_cost.py" -- $r
python -B "$c/slate_review.py" verify $r $drift $ffmpeg
python -B -m unittest discover -s $c -p test_slate.py
```

The encoder writes candidates under `Slate/light`. During publication,
`deck_review.snapshot` from #985 copies those nine files to a temporary
sibling of `Slate/review`, checks their digests and installs the directory
by rename. The player points only to `Slate/review`. A different existing
release fails the check. Worktree paths are resolved before comparison
and the published directories must remain direct children.

The selected movies use OptiX. CPU is available as a separate candidate.
Compare the geometry report and review the encoded files before selecting
`candidate.json` as `slate_review.json`. With the private gallery present,
run `python -B "$c/slate_review.py" publish $r $drift $ffmpeg` to install
the verified page and one immutable media set. Refresh via the #971
publisher with the selected HTML hash. It requires all nine files.
Run `node "$c/check_slate_gallery.cjs" Saved/Art/index.html` with
Playwright and Edge to test the live links from the private home page.
