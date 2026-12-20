# Turning at the edge of the field · West lane · 20 Dec 2026 · #916

Open `Saved/Art/index.html` on the art machine. Under **West lane**,
compare **Before** and **Fields** at 150 m. Follow the paired wheel marks
at the foot of the green crop and the plough ridges at lower right.
At 40 m switch to **Tank pass** to see a second recorded drive through
the fallow ground. Both drives stop at tick 600. These stills came from
private Unreal 5.8 projects. The battle has its own tab.

## What is in the kit

* `Saved/Court/Till916Kit` contains six files. Match `till.json` to
  [the release](till_release.json), then check the four payload hashes
  and the nested ground record against `ground.json`. Keep the original
  Organic, Furrow, Reed, Tread, Pannier and Alder inputs intact.
* The two Vale maps retain the [Furrow](FURROW.md) import layout.
  At 4 px/m they cover all Vale. Only strips 11 through 14 change.
  The turn follows the smoothed distance to the field boundary and
  checks the neighbouring pass. The cut follows the actual work area.
  Soil colour, roughness and moisture follow the rows, broken headlands
  and depressions in the existing grade. The grade itself stays fixed.
* For the planted lane, use the optional 256 m detail map as the
  `ReedMask` texture at 8 px/m. Only the red relief channel changes.
  This uses the existing material samples. Keep the tread layer last.
* `stubble.json` contains [key, east, north, yaw, width, height] with
  map metres, yaw in radians and dimensionless scales. Keys 0–7 are
  paired Seed, Trash, Bent and Straw variants of the [Alder](ALDER.md)
  meshes. Use `Study.seed` for the transforms on the rendered triangles.
  Only the taller two pairs cast shadows. The study presses the clumps
  once from the recorded pressure. For live work see the [Tread](TREAD.md)
  rules for visibility, page replacement, rewinds and restoring plants.
  Keep the private route and pressure images out of game content.

## Rebuild and check

1. Follow [Tread](TREAD.md) through the Drive and Control traces. Use
   a fresh directory under Saved/Court for `$d`. Keep `$a` and the MSVC
   environment from that recipe. Add the second trace and build both
   the planted lane and the new field inputs.

   ```powershell
   & "$d/trace.exe" "$d/Trample" --fallow
   & "$d/trace.exe" "$d/NoRecord" --fallow --control
   python -B "$a/tread_encode.py" "$d/Trample"
   Copy-Item -LiteralPath "$d/Drive/sward.json" -Destination "$d/Trample/sward.json"
   python -B "$a/reed_field.py" Saved/Court/Organic Saved/Court/Furrow916Kit "$d/Shoulder"
   python -B "$a/till.py" Saved/Court/Organic Saved/Court/Furrow916Kit "$d/Shoulder" "$d/Trial"
   python -B -m unittest discover -s $a -p test_till.py
   ```

2. Follow the [Pannier](PANNIER.md) and [Alder](ALDER.md) private setup,
   including `contact.json`. Copy the verified Install trees into two
   fresh disposable projects under the same root. Start each with the
   original Furrow ground, before installing the tread material. Keep
   the shared editor lock and a full minute between commandlets.
3. In Unreal Python call `till_study.record(root, root / "Trial", root / "Lane")`.
   In the other project use `till_study.record(root, root / "Trial", root / "Field", fallow=True)`.
   Use absolute pathlib paths. Each call checks [the selected trace](till_traces.json),
   installs its tread layer, and changes the baseline material in memory.
   Discard the project after capture. Preserve the control pairs for
   render sampling. Compare Cross with Worked at both heights. Soil
   isolates the map change. Upright holds all new stems at full height
   on the second route. NoPrints and Returned toggle the tread layer.
4. With Playwright and a browser installed, check the private page with
   `node tools/art/court/check_marl_gallery.cjs Saved/Art/index.html`.

## Results and limits

All 501 poses matched each route's unrecorded control. Final simulation
hashes were `1c2decddc68086e6` on the lane and `731744f1c8060968` in the
field. The two original lane frames encoded to identical gallery bytes.
Toggling the tread layer restored three frames exactly. The 150 m field
frame differed at seven pixels by at most 15/255 in any colour channel.

The new growth adds 6,166 instances in eight batches and 587,720 full
detail triangles before culling. The second drive pressed 181 clumps.
At 40 m the difference from Upright exceeded 16/255 on 3,315 pixels
of a 1920 × 1080 frame. At 150 m it exceeded that threshold on 564.
The road drive pressed none of the new clumps. Its single editor draws
with synchronous readback went from 6.80 to 7.08 ms at 40 m and from
7.47 to 7.56 ms at 150 m. Battle cost remains unknown.

The isolated drive starts inside the field, so the marks start abruptly.
The foreground still looks soft between tufts. The straight western hedge,
narrow strip beside it, paired oaks, dark bank and a shrub obscuring the
road tank need work. Compare with matched photos and test live movement,
contact, visibility, LOD transitions and battle CPU/GPU cost with Unreal.
Keep #916 open for battle review and the PO decision.
