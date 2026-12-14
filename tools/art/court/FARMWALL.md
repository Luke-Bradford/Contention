# Fieldstone around the farm

Open **Saved/Art/index.html → Village → Farm wall → Compare**.
Look across a joint, along the south wall, round the corner and back
to the gate. Compare overcast with low sun and check the 40, 90 and
150 m game cameras. All 16 pairs are from private copies of Battle.

## What repeats

The procedural mesh starts its surface coordinates again every two
metres. That puts the same bright growth and rock pattern in the same
place on every piece. The [new material](farmwall_import.py) addresses
the existing pieces by their place along the wall. Nothing draws across
an empty cell. There are no extra actors or changes to wall geometry.

The [stone generator](farmwall_stone.py) has a stable seed per run,
different widths and levels, broken joints, local variations in the
stone colour, darker footing and irregular growth. The cap has its own
texture strip, with the grain turning down over each lip. A first trial
stretched the top surface down the front. The atlas halves overlap.
The material uses continuous coordinates to choose the mip at each join.

The map defines the wall from (166, 350) to (246, 420) m. The centres
of the cells on those runs sit one metre farther along each axis. The
projection assumes this one yard and the existing elevation, width,
1.2 m height and 7 cm cap. It needs a new survey for any other run.
Long edges still look straight. Some close courses look soft and the
track by the gate has bright streaks.

## Checks and limits

[Check the captures](farmwall_check.py) against the intact
[roof trial](TILEBED.md). For two lighting conditions compare the mean
RGB values at 1,691 pairs of sample points two metres apart, projected
onto the same visible patch of the south face. A lower absolute Pearson
correlation means less repetition at that interval in this patch. It
doesn't measure realism. Check camera return, the open track, the shop,
a second wall elsewhere, the camera records and the simulation hashes.
The two runs must agree on 367 wall cells and 16 piers.

This trial gives two private material instances new parents. Even uses
of the same material beyond the visible mask can pay for the additional
samples. The two new 4096 × 2048 textures use 32.3 MB of editor packages.
The reference runs use a capped frame rate with streaming disabled.
Cooked cost, filtering in motion, memory and the appearance at runtime
gaps need a separate engine check. Keep the two instances out of shared
content. Use a dedicated binding before considering a rollout.

## Reproduce

From the main checkout with the intact Tilebed trial restored, use
a fresh isolated copy for the copy step. Use the existing editor lock.
The bundle contains the two instances, their active Unreal dependencies,
the generated source images and the manifest. Superseded trial parents
stay outside the dependency list and the archive.

```powershell
$art='tools/art/court'
python "$art/farmwall_stone.py"
python "$art/farmwall_project.py" --copy
& "$art/farmwall.ps1" -Mode Control
& "$art/farmwall.ps1" -Mode Import
& "$art/farmwall.ps1" -Mode Wall
& "$art/farmwall_read.ps1"
python "$art/farmwall_bundle.py"
python "$art/gallery.py"
```
